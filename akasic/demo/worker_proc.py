"""
Standalone TCP worker process for the simulated conventional multi-store baseline.
Runs as a real separate OS process communicating via length-prefixed pickle over 127.0.0.1 TCP.

Modes:
  - graph: serves BFS/reachability (CAN_REACH) and Dijkstra shortest paths (road_edges)
  - vector: serves HNSW vector search (uses hnswlib if installed, otherwise isolated HNSWIndex)
"""

from __future__ import annotations

import argparse
import heapq
import os
import pickle
import socket
import struct
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np


def _recv_exact(conn: socket.socket, n: int) -> bytes | None:
    buf = bytearray()
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            return None
        buf.extend(chunk)
    return bytes(buf)


def send_frame(sock: socket.socket, payload_bytes: bytes) -> int:
    header = struct.pack("!I", len(payload_bytes))
    sock.sendall(header + payload_bytes)
    return 4 + len(payload_bytes)


def recv_frame(sock: socket.socket) -> tuple[Any, int] | None:
    hdr = _recv_exact(sock, 4)
    if hdr is None:
        return None
    (length,) = struct.unpack("!I", hdr)
    body = _recv_exact(sock, length)
    if body is None:
        return None
    return pickle.loads(body), 4 + length


class GraphWorkerHandler:
    def __init__(self, snapshot_path: Path):
        self.snapshot_path = snapshot_path
        self.graphs: dict[str, dict[int, list[tuple[int, dict[str, Any]]]]] = {}
        self._load()

    def _load(self):
        if self.snapshot_path.exists():
            with open(self.snapshot_path, "rb") as f:
                data = pickle.load(f)
            self.graphs = data.get("graphs", {})

    def handle(self, req: dict[str, Any]) -> dict[str, Any]:
        op = req.get("op")
        if op == "ping":
            return {
                "ok": True,
                "mode": "graph",
                "pid": os.getpid(),
                "graphs": {k: sum(len(v) for v in adj.values()) for k, adj in self.graphs.items()},
            }

        if op == "reload":
            self._load()
            return {"ok": True, "pid": os.getpid()}

        if op == "can_reach":
            src_ids = [int(x) for x in req.get("src_ids", [])]
            min_hops = int(req.get("min_hops", 1))
            max_hops = int(req.get("max_hops", 3))
            adj = self.graphs.get("CAN_REACH", {})
            matches: list[dict[str, Any]] = []
            for s in src_ids:
                for dst, props in adj.get(s, []):
                    h = int(props.get("hops", 1))
                    if min_hops <= h <= max_hops:
                        matches.append({
                            "src_id": s,
                            "dst_id": int(dst),
                            "hops": h,
                            "energy_cost": float(props.get("energy_cost", 1.5 * h)),
                        })
            return {"ok": True, "matches": matches}

        if op == "dijkstra":
            g_name = req.get("graph", "road_edges")
            src_id = int(req.get("src_id", 0))
            dst_ids = [int(x) for x in req.get("dst_ids", [])]
            w_prop = req.get("weight_prop", "length_m")
            adj = self.graphs.get(g_name, {})

            # Single-source Dijkstra over adjacency dict
            dist: dict[int, float] = {src_id: 0.0}
            parent: dict[int, int] = {}
            pq: list[tuple[float, int]] = [(0.0, src_id)]
            targets = set(dst_ids)
            while pq:
                d, u = heapq.heappop(pq)
                if d > dist.get(u, float("inf")):
                    continue
                for v, props in adj.get(u, []):
                    w = float(props.get(w_prop, 1.0))
                    nd = d + w
                    if nd < dist.get(v, float("inf")):
                        dist[v] = nd
                        parent[v] = u
                        heapq.heappush(pq, (nd, v))

            out: dict[int, dict[str, Any]] = {}
            for dst in dst_ids:
                if dst in dist:
                    path = []
                    cur: int | None = dst
                    while cur is not None:
                        path.append(cur)
                        if cur == src_id:
                            break
                        cur = parent.get(cur)
                    path.reverse()
                    out[dst] = {"distance_m": round(dist[dst], 2), "path_nodes": path}
            return {"ok": True, "paths": out}

        if op == "add_edge":
            g_name = req.get("graph", "CAN_REACH")
            src = int(req["src"])
            dst = int(req["dst"])
            props = dict(req.get("props", {}))
            self.graphs.setdefault(g_name, {}).setdefault(src, []).append((dst, props))
            return {"ok": True}

        if op == "has_edge":
            g_name = req.get("graph", "CAN_REACH")
            src = int(req["src"])
            dst = req.get("dst")
            nbrs = self.graphs.get(g_name, {}).get(src, [])
            if dst is None:
                return {"ok": True, "exists": len(nbrs) > 0, "count": len(nbrs)}
            return {"ok": True, "exists": any(n == int(dst) for n, _ in nbrs)}

        return {"ok": False, "error": f"Unknown graph op: {op}"}


class VectorWorkerHandler:
    def __init__(self, snapshot_path: Path):
        self.snapshot_path = snapshot_path
        self.backend = "hnsw_worker"
        self.indexes: dict[str, Any] = {}
        self.raw_vecs: dict[str, dict[int, np.ndarray]] = {}
        self.tombstones: dict[str, set[int]] = {}
        self._load()

    def _load(self):
        self.indexes = {}
        self.raw_vecs = {}
        self.tombstones = {}
        if not self.snapshot_path.exists():
            return

        with open(self.snapshot_path, "rb") as f:
            data = pickle.load(f)

        try:
            import hnswlib  # type: ignore

            use_hnswlib = True
            self.backend = "hnswlib"
        except Exception:
            use_hnswlib = False
            import importlib.util
            import types

            vec_dir = Path(__file__).resolve().parents[1] / "storage" / "vector"
            if "akasic.storage.vector.hnsw" not in sys.modules:
                for mod_name in ("akasic", "akasic.storage", "akasic.storage.vector"):
                    if mod_name not in sys.modules:
                        stub = types.ModuleType(mod_name)
                        stub.__path__ = []
                        sys.modules[mod_name] = stub
                dist_spec = importlib.util.spec_from_file_location("akasic.storage.vector.distance", str(vec_dir / "distance.py"))
                dist_mod = importlib.util.module_from_spec(dist_spec)  # type: ignore
                sys.modules["akasic.storage.vector.distance"] = dist_mod
                dist_spec.loader.exec_module(dist_mod)  # type: ignore
                hnsw_spec = importlib.util.spec_from_file_location("akasic.storage.vector.hnsw", str(vec_dir / "hnsw.py"))
                hnsw_mod = importlib.util.module_from_spec(hnsw_spec)  # type: ignore
                sys.modules["akasic.storage.vector.hnsw"] = hnsw_mod
                hnsw_spec.loader.exec_module(hnsw_mod)  # type: ignore
            HNSWIndex = sys.modules["akasic.storage.vector.hnsw"].HNSWIndex
            self.backend = "HNSWIndex (isolated TCP worker)"

        for idx_name, payload in data.get("indexes", {}).items():
            dim = int(payload.get("dim", 64))
            metric = str(payload.get("metric", "cosine"))
            items: list[tuple[int, list[float]]] = payload.get("vectors", [])
            vec_map: dict[int, np.ndarray] = {}
            for off, vec in items:
                vec_map[int(off)] = np.asarray(vec, dtype=np.float32)
            self.raw_vecs[idx_name] = vec_map
            self.tombstones[idx_name] = set()

            if use_hnswlib and items:
                space = "cosine" if metric == "cosine" else "l2"
                p = hnswlib.Index(space=space, dim=dim)
                p.init_index(max_elements=max(len(items) * 4, 256), ef_construction=100, M=16)
                arr = np.vstack([vec_map[off] for off, _ in items])
                ids = np.array([int(off) for off, _ in items], dtype=np.int64)
                p.add_items(arr, ids)
                p.set_ef(64)
                self.indexes[idx_name] = ("hnswlib", p)
            else:
                idx = HNSWIndex(dim=dim, metric=metric, M=16, ef_construction=100, random_seed=42)
                for off, _ in items:
                    idx.insert(vec_map[int(off)], entity_offset=int(off))
                self.indexes[idx_name] = ("hnsw", idx)

    @staticmethod
    def _cos_dist(a: np.ndarray, b: np.ndarray) -> float:
        na = float(np.linalg.norm(a))
        nb = float(np.linalg.norm(b))
        if na <= 1e-12 or nb <= 1e-12:
            return 1.0
        return float(1.0 - np.dot(a, b) / (na * nb))

    def handle(self, req: dict[str, Any]) -> dict[str, Any]:
        op = req.get("op")
        if op == "ping":
            return {
                "ok": True,
                "mode": "vector",
                "backend": self.backend,
                "pid": os.getpid(),
                "indexes": {k: len(v) - len(self.tombstones.get(k, set())) for k, v in self.raw_vecs.items()},
            }

        if op == "reload":
            self._load()
            return {"ok": True, "pid": os.getpid(), "backend": self.backend}

        if op == "search":
            idx_name = req.get("index", "report_embeddings")
            q = np.asarray(req["query_vec"], dtype=np.float32)
            k = int(req.get("k", 5))
            ef = int(req.get("ef", max(50, k * 4)))
            mode = req.get("mode", "ann")
            filter_ids = req.get("filter_ids")

            vec_map = self.raw_vecs.get(idx_name, {})
            tombs = self.tombstones.get(idx_name, set())

            filter_set = {int(x) for x in filter_ids} if filter_ids is not None else None
            if filter_set is not None and mode == "prefilter_exact":
                scored = []
                for fid_i in filter_set:
                    if fid_i in tombs or fid_i not in vec_map:
                        continue
                    scored.append((round(self._cos_dist(q, vec_map[fid_i]), 4), fid_i))
                scored.sort()
                return {"ok": True, "backend": self.backend, "hits": [{"id": i, "dist": d} for d, i in scored[:k]]}

            entry = self.indexes.get(idx_name)
            if not entry:
                return {"ok": True, "backend": self.backend, "hits": []}
            kind, idx_obj = entry
            hits: list[dict[str, Any]] = []
            if kind == "hnswlib":
                idx_obj.set_ef(max(ef, k))
                fetch_k = min(len(vec_map), max(k, ef))
                if fetch_k > 0:
                    labels, dists = idx_obj.knn_query(q, k=fetch_k)
                    for lbl, dst in zip(labels[0], dists[0]):
                        li = int(lbl)
                        if li in tombs:
                            continue
                        if filter_set is not None and li not in filter_set:
                            continue
                        hits.append({"id": li, "dist": round(float(dst), 4)})
                        if len(hits) >= k and mode == "ann":
                            break
            else:
                fetch_k = max(k, ef) if filter_set is not None else k
                tomb_nodes = {idx_obj.offset_to_node[t] for t in tombs if t in idx_obj.offset_to_node}
                res = idx_obj.search(q, k=fetch_k, ef_search=ef, tombstones=tomb_nodes)
                for dst, off in res:
                    oi = int(off)
                    if filter_set is not None and oi not in filter_set:
                        continue
                    hits.append({"id": oi, "dist": round(float(dst), 4)})
                    if len(hits) >= k:
                        break
            return {"ok": True, "backend": self.backend, "hits": hits}

        if op == "insert_vec":
            idx_name = req.get("index", "vehicle_embeddings")
            off = int(req["id"])
            v = np.asarray(req["vec"], dtype=np.float32)
            self.raw_vecs.setdefault(idx_name, {})[off] = v
            self.tombstones.setdefault(idx_name, set()).discard(off)
            entry = self.indexes.get(idx_name)
            if entry and entry[0] == "hnsw":
                entry[1].insert(v, entity_offset=off)
            elif entry and entry[0] == "hnswlib":
                entry[1].add_items(np.expand_dims(v, 0), np.array([off], dtype=np.int64))
            return {"ok": True}

        if op == "delete_vec":
            idx_name = req.get("index", "vehicle_embeddings")
            off = int(req["id"])
            self.tombstones.setdefault(idx_name, set()).add(off)
            return {"ok": True}

        if op == "compact":
            t0 = time.perf_counter()
            reclaimed = 0
            for idx_name, tombs in self.tombstones.items():
                reclaimed += len(tombs)
                for oid in tombs:
                    self.raw_vecs.get(idx_name, {}).pop(oid, None)
                tombs.clear()
            return {"ok": True, "reclaimed": reclaimed, "ms": round((time.perf_counter() - t0) * 1000.0, 2)}

        if op == "has_vec":
            idx_name = req.get("index", "vehicle_embeddings")
            off = int(req["id"])
            exists = off in self.raw_vecs.get(idx_name, {}) and off not in self.tombstones.get(idx_name, set())
            return {"ok": True, "exists": exists}

        return {"ok": False, "error": f"Unknown vector op: {op}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["graph", "vector"], required=True)
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=0)
    args = ap.parse_args()

    snap = Path(args.snapshot)
    handler: Any = GraphWorkerHandler(snap) if args.mode == "graph" else VectorWorkerHandler(snap)

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((args.host, args.port))
    srv.listen(16)
    bound_port = srv.getsockname()[1]

    print(f"READY {bound_port}", flush=True)

    try:
        while True:
            client, _ = srv.accept()
            with client:
                while True:
                    got = recv_frame(client)
                    if got is None:
                        break
                    req, _ = got
                    if req.get("op") == "shutdown":
                        send_frame(client, pickle.dumps({"ok": True, "shutdown": True}))
                        return
                    try:
                        resp = handler.handle(req)
                    except Exception as e:
                        resp = {"ok": False, "error": str(e)}
                    send_frame(client, pickle.dumps(resp))
    finally:
        srv.close()


if __name__ == "__main__":
    main()
