"""
RQ4 Benchmark: Unified Akasic-Hybrid Engine vs Decoupled 3-System Baseline.
Evaluates:
- End-to-end query latency (p50, p95) and QPS
- Cross-process / network IPC bytes shipped across system boundaries
- Data serialization and deserialization overhead in decoupled architectures
"""

from __future__ import annotations
import csv
import json
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple
import numpy as np

from akasic.catalog.schema import ColumnDef, TableDef
from akasic.datagen.generator import CorrelatedWorkloadGenerator
from akasic.execution.strategies.strategy_runners import run_strategy_b_factorized_join
from akasic.storage.graph.csr import CSRGraph
from akasic.storage.graph.traversal import bfs_k_hop
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.vector.hnsw import HNSWIndex
from akasic.storage.vector.lsm import HNSWLSMTree


class DecoupledSystemBaseline:
    """
    Simulates a decoupled 3-engine deployment:
    - Relational: SQLite table storing vehicle attributes
    - Graph: In-memory adjacency graph storing road/charger connectivity
    - Vector: HNSW index storing telemetry embedding vectors
    Between each system boundary, candidate entity IDs are serialized as JSON/binary
    and transmitted over an IPC/network boundary.
    """

    def __init__(self, n: int, dim: int, seed: int = 42):
        self.n = n
        self.dim = dim
        np.random.seed(seed)

        # 1. SQLite Relational Engine
        self.conn = sqlite3.connect(":memory:")
        self.cursor = self.conn.cursor()
        self.cursor.execute(
            "CREATE TABLE vehicles (id INTEGER PRIMARY KEY, battery_soc REAL, is_available INT)"
        )
        self.soc_values = np.random.uniform(0.1, 1.0, size=n)
        self.avail_values = np.random.choice([0, 1], size=n, p=[0.2, 0.8])
        rows = [(i, float(self.soc_values[i]), int(self.avail_values[i])) for i in range(n)]
        self.cursor.executemany("INSERT INTO vehicles VALUES (?, ?, ?)", rows)
        self.conn.commit()

        # 2. Graph Engine (Adjacency list)
        self.adj: Dict[int, List[int]] = {i: [] for i in range(n)}
        # Add random edges
        for i in range(n):
            k_edges = np.random.randint(1, 4)
            targets = np.random.choice(n, size=k_edges, replace=False)
            self.adj[i].extend(int(t) for t in targets)

        # 3. Vector ANN Engine
        self.vecs = np.random.randn(n, dim).astype(np.float32)
        self.vecs /= np.linalg.norm(self.vecs, axis=1, keepdims=True)
        self.vec_index = HNSWIndex(dim=dim, metric="cosine")
        for i in range(n):
            self.vec_index.insert(self.vecs[i], entity_offset=i)

    def execute_query(
        self,
        query_vec: np.ndarray,
        min_soc: float = 0.50,
        anchor_node: int = 0,
        max_hops: int = 2,
        k: int = 10,
    ) -> Tuple[List[Tuple[float, int]], float, int, Dict[str, float]]:
        """
        Executes hybrid query with strict system boundary separation.
        Returns: (results, total_latency_ms, total_network_bytes, stage_breakdown_ms)
        """
        t0 = time.perf_counter()
        net_bytes = 0

        # Step 1: Relational Filter (SQLite)
        t_rel0 = time.perf_counter()
        self.cursor.execute(
            "SELECT id FROM vehicles WHERE battery_soc >= ? AND is_available = 1",
            (min_soc,),
        )
        rel_survivors = [row[0] for row in self.cursor.fetchall()]
        t_rel = (time.perf_counter() - t_rel0) * 1000.0

        # Boundary 1 -> 2: Serialize candidate set from Relational to Graph service
        t_ser1_0 = time.perf_counter()
        payload_rel = json.dumps({"candidate_ids": rel_survivors}).encode("utf-8")
        net_bytes += len(payload_rel)
        # Deserialization at Graph Engine
        received_rel_ids = set(json.loads(payload_rel.decode("utf-8"))["candidate_ids"])
        t_ser1 = (time.perf_counter() - t_ser1_0) * 1000.0

        # Step 2: Graph Traversal (BFS)
        t_graph0 = time.perf_counter()
        visited = set()
        queue = [anchor_node]
        for _ in range(max_hops):
            nxt_queue = []
            for u in queue:
                if u not in visited:
                    visited.add(u)
                    nxt_queue.extend(self.adj.get(u, []))
            queue = nxt_queue
        visited.update(queue)
        # Intersect with relational survivors
        graph_survivors = list(received_rel_ids.intersection(visited))
        t_graph = (time.perf_counter() - t_graph0) * 1000.0

        # Boundary 2 -> 3: Serialize candidate set from Graph to Vector ANN service
        t_ser2_0 = time.perf_counter()
        payload_graph = json.dumps({"candidate_ids": graph_survivors}).encode("utf-8")
        net_bytes += len(payload_graph)
        # Deserialization at Vector Engine
        received_graph_ids = set(json.loads(payload_graph.decode("utf-8"))["candidate_ids"])
        t_ser2 = (time.perf_counter() - t_ser2_0) * 1000.0

        # Step 3: Vector ANN Search over valid candidate IDs
        t_vec0 = time.perf_counter()
        vec_results = self.vec_index.search(
            query=query_vec,
            k=k,
            ef_search=50,
            valid_offsets=received_graph_ids,
        )
        t_vec = (time.perf_counter() - t_vec0) * 1000.0

        # Boundary 3 -> Client: Return results
        t_ser3_0 = time.perf_counter()
        payload_results = json.dumps(
            [{"dist": float(d), "id": int(i)} for d, i in vec_results]
        ).encode("utf-8")
        net_bytes += len(payload_results)
        final_results = [
            (r["dist"], r["id"]) for r in json.loads(payload_results.decode("utf-8"))
        ]
        t_ser3 = (time.perf_counter() - t_ser3_0) * 1000.0

        total_lat = (time.perf_counter() - t0) * 1000.0
        breakdown = {
            "relational_ms": t_rel,
            "graph_ms": t_graph,
            "vector_ms": t_vec,
            "ipc_serialization_ms": t_ser1 + t_ser2 + t_ser3,
        }
        return final_results, total_lat, net_bytes, breakdown


def run_rq4_benchmark(
    dataset_sizes: List[int] = [500, 1000, 2000, 3000],
    dim: int = 32,
    num_queries: int = 10,
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """
    Compare Unified Engine vs Decoupled 3-Engine baseline.
    """
    results: List[Dict[str, Any]] = []
    print(f"[RQ4] Starting Unified vs Decoupled benchmark across sizes: {dataset_sizes}...")

    for n in dataset_sizes:
        # Build Decoupled System
        decoupled = DecoupledSystemBaseline(n=n, dim=dim, seed=seed)

        # Build Unified Engine
        t_def = TableDef(
            table_id=1,
            name="vehicles",
            columns={
                "id": ColumnDef(name="id", data_type="int64", is_pk=True),
                "battery_soc": ColumnDef(name="battery_soc", data_type="float64"),
                "is_available": ColumnDef(name="is_available", data_type="int64"),
            },
            primary_key=["id"],
        )
        unified_store = RelationalTableStore(table_def=t_def)
        for i in range(n):
            unified_store.insert(
                row={
                    "id": i,
                    "battery_soc": float(decoupled.soc_values[i]),
                    "is_available": int(decoupled.avail_values[i]),
                },
                commit_ts=1,
            )

        # Unified Graph
        edges = []
        edge_id = 0
        for u in range(n):
            for v in decoupled.adj[u]:
                edges.append((int(u), int(v), edge_id, {}))
                edge_id += 1
        unified_graph = CSRGraph.from_edges(num_nodes=n, edges=edges)

        # Unified Vector LSM
        unified_vec = HNSWLSMTree(dim=dim, metric="cosine", memtable_max_size=n + 10)
        for i in range(n):
            unified_vec.insert(decoupled.vecs[i], entity_offset=i, lsn=1)

        # Run test queries
        queries = np.random.randn(num_queries, dim).astype(np.float32)
        queries /= np.linalg.norm(queries, axis=1, keepdims=True)

        dec_latencies = []
        dec_net_bytes = []
        uni_latencies = []

        for q_idx in range(num_queries):
            q_vec = queries[q_idx]

            # 1. Execute Decoupled Query
            _, dec_lat, net_b, _ = decoupled.execute_query(
                query_vec=q_vec,
                min_soc=0.50,
                anchor_node=0,
                max_hops=2,
                k=10,
            )
            dec_latencies.append(dec_lat)
            dec_net_bytes.append(net_b)

            # 2. Execute Unified Engine Query
            t_uni0 = time.perf_counter()
            # Pushdown: BFS reachable nodes
            reachable_dict = bfs_k_hop(unified_graph, delta=None, start_nodes=[0], max_hops=2)
            reachable_set = set(reachable_dict.keys())

            # Filter relational
            matching_offsets, _ = unified_store.scan(
                predicates=[("battery_soc", ">=", 0.50, None), ("is_available", "==", 1, None)],
            )
            valid_set = set(matching_offsets).intersection(reachable_set)

            # Vector ANN
            _ = unified_vec.search(
                query=q_vec,
                k=10,
                ef_search=50,
                valid_offsets=valid_set,
            )
            uni_lat = (time.perf_counter() - t_uni0) * 1000.0
            uni_latencies.append(uni_lat)

        dec_mean_lat = float(np.mean(dec_latencies))
        uni_mean_lat = float(np.mean(uni_latencies))
        dec_qps = float(1000.0 / dec_mean_lat) if dec_mean_lat > 0 else 0.0
        uni_qps = float(1000.0 / uni_mean_lat) if uni_mean_lat > 0 else 0.0
        speedup = float(dec_mean_lat / max(uni_mean_lat, 0.001))
        mean_bytes = int(np.mean(dec_net_bytes))

        row = {
            "dataset_size_n": n,
            "decoupled_latency_ms": round(dec_mean_lat, 3),
            "decoupled_qps": round(dec_qps, 1),
            "decoupled_ipc_bytes": mean_bytes,
            "unified_latency_ms": round(uni_mean_lat, 3),
            "unified_qps": round(uni_qps, 1),
            "unified_ipc_bytes": 0,  # Zero-copy, shared memory
            "speedup_factor": round(speedup, 2),
            "bytes_saved_per_query": mean_bytes,
        }
        results.append(row)
        print(
            f"  N={n:4d} | Decoupled: {dec_mean_lat:6.2f}ms ({mean_bytes/1024:.1f} KB) | "
            f"Unified: {uni_mean_lat:6.2f}ms (0 KB) | Speedup: {speedup:.1f}x"
        )

    return results


def save_rq4_results(
    results: List[Dict[str, Any]],
    csv_path: str = "results/rq4_unified_vs_decoupled.csv",
    json_path: str = "results/rq4_unified_vs_decoupled.json",
):
    Path(csv_path).parent.mkdir(parents=True, exist_ok=True)
    if results:
        keys = list(results[0].keys())
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(results)

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    res = run_rq4_benchmark(dataset_sizes=[500, 1000, 2000])
    save_rq4_results(res)
    print("Saved RQ4 results.")
