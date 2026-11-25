"""
Query Execution Bridge and Engine Coordinator for Akasic-Hybrid.

Coordinates Parser -> Binder -> ALQP Planner -> Storage Substrate -> Vectorized Operators.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from akasic.catalog.entity_id import pack_entity_id
from akasic.catalog.schema import Catalog, ColumnDef, VectorIndexDef
from akasic.execution.strategies.strategy_runners import (
    StrategyResult,
    run_strategy_a_simd_prefilter,
    run_strategy_b_factorized_join,
    run_strategy_c_adaptive_navigation,
)
from akasic.planner.cost_model.gls import compute_global_selectivity, compute_gls
from akasic.planner.cost_model.model import AnalyticalCostModel
from akasic.planner.ecqo.prober import ECQOMicroProber, ProbeResult
from akasic.planner.gbdt.router import GBDTStrategyRouter, RouterFeatures
from akasic.planner.recall.predictor import DeclarativeRecallPredictor
from akasic.planner.telemetry.logger import PlanAuditRecord, TelemetryLogger
from akasic.spatial.encoding import haversine_distance
from akasic.storage.buffer_manager.pool import BufferManager
from akasic.storage.graph.csr import CSRGraph
from akasic.storage.graph.delta import INF_TS, EdgeDeltaBuffer
from akasic.storage.graph.traversal import bfs_k_hop, dijkstra_shortest_path
from akasic.storage.relational.kernels import eval_predicate
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.txn.mvcc import Transaction, TransactionManager
from akasic.storage.vector.compactor import VectorCompactor
from akasic.storage.vector.distance import compute_distance
from akasic.storage.vector.lsm import HNSWLSMTree
from akasic.storage.wal.wal import WALManager


def _py_scalar(val: Any) -> Any:
    """Convert NumPy scalars to native Python primitives for clean JSON/table serialization."""
    if hasattr(val, "item"):
        return val.item()
    return val


def _py_row(row: dict[str, Any]) -> dict[str, Any]:
    return {k: _py_scalar(v) for k, v in row.items()}


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[dict[str, Any]]
    total_count: int
    execution_time_ms: float
    plan_record: PlanAuditRecord | None = None
    explain_output: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class EngineCoordinator:
    def __init__(
        self,
        data_dir: str | Path = "./data/default_db",
        catalog: Catalog | None = None,
    ):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.catalog = catalog or Catalog()
        self.relational_stores: dict[str, RelationalTableStore] = {}
        self.graph_csrs: dict[str, CSRGraph] = {}
        self.graph_deltas: dict[str, EdgeDeltaBuffer] = {}
        self.vector_trees: dict[str, HNSWLSMTree] = {}

        # Core subsystems
        wal_path = self.data_dir / "akasic.wal"
        self.wal_manager = WALManager(wal_path)
        self.txn_manager = TransactionManager()
        self.buffer_manager = BufferManager(data_dir=self.data_dir / "pages")

        # Planner subsystems
        self.cost_model = AnalyticalCostModel()
        self.ecqo_prober = ECQOMicroProber()
        self.gbdt_router = GBDTStrategyRouter(cost_model=self.cost_model)
        self.recall_predictor = DeclarativeRecallPredictor()
        self.telemetry_logger = TelemetryLogger()

        # Explicit transaction tracking (BEGIN / COMMIT / ROLLBACK)
        self._explicit_txn: Transaction | None = None
        self._explicit_undo: list[tuple[Any, ...]] = []

        self._init_catalog_stores()

        # Replay WAL if durable records exist (Recovery on open)
        from akasic.storage.wal.recovery import RecoveryManager
        recovery = RecoveryManager(self.wal_manager, self.catalog)
        stats = recovery.recover(
            relational_stores=self.relational_stores,
            graph_deltas=self.graph_deltas,
            vector_trees=self.vector_trees,
        )
        self.txn_manager.advance_clocks(min_ts=stats.max_commit_ts, min_txn_id=stats.max_txn_id)

    def _init_catalog_stores(self):
        for t_name, t_def in self.catalog.tables_by_name.items():
            if t_def.is_relationship:
                csr_file = self.data_dir / f"csr_{t_name}.npz"
                if csr_file.exists():
                    self.graph_csrs[t_name] = CSRGraph.load_npz(csr_file)
                elif t_name not in self.graph_csrs:
                    self.graph_csrs[t_name] = CSRGraph.from_edges(num_nodes=0, edges=[])
                if t_name not in self.graph_deltas:
                    self.graph_deltas[t_name] = EdgeDeltaBuffer()
            else:
                if t_name not in self.relational_stores:
                    self.relational_stores[t_name] = RelationalTableStore(t_def)

        for v_name, v_def in self.catalog.vector_indexes.items():
            if v_name not in self.vector_trees:
                self.vector_trees[v_name] = HNSWLSMTree(dim=v_def.dim, metric=v_def.metric)

    def save_state(self):
        """Persist graph CSRs and metadata to disk."""
        for t_name, csr in self.graph_csrs.items():
            csr_file = self.data_dir / f"csr_{t_name}.npz"
            csr.save_npz(csr_file)

    def _resolve_param(self, val: Any, params: dict[str, Any]) -> Any:
        if isinstance(val, str) and val.startswith("$"):
            key = val.lstrip("$")
            if key in params:
                return params[key]
        return val

    def _resolve_predicates(
        self,
        preds: list[tuple[Any, ...]],
        params: dict[str, Any],
    ) -> list[tuple[Any, ...]]:
        resolved = []
        for item in preds:
            if len(item) == 4:
                col, op, val, high = item
                resolved.append((col, op, self._resolve_param(val, params), self._resolve_param(high, params)))
            else:
                alias, col, op, val, high = item
                resolved.append((alias, col, op, self._resolve_param(val, params), self._resolve_param(high, params)))
        return resolved

    def execute_ast(self, ast: Any, params: dict[str, Any] | None = None) -> QueryResult:
        params = params or {}
        start_t = time.perf_counter()

        # 0. Explicit Transaction Control
        if ast.query_type == "BEGIN":
            if self._explicit_txn is None:
                self._explicit_txn = self.txn_manager.begin()
                self._explicit_undo = []
                self.wal_manager.append(
                    txn_id=self._explicit_txn.txn_id,
                    op_type="BEGIN",
                    entity_id=0,
                    store_tag="SYS",
                    payload={},
                    commit_ts=self._explicit_txn.snapshot_ts,
                )
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(
                columns=["status", "txn_id", "snapshot_ts"],
                rows=[{"status": "TRANSACTION STARTED", "txn_id": self._explicit_txn.txn_id, "snapshot_ts": self._explicit_txn.snapshot_ts}],
                total_count=1,
                execution_time_ms=elapsed_ms,
            )

        if ast.query_type == "COMMIT":
            if self._explicit_txn is None:
                return QueryResult(columns=["status"], rows=[{"status": "NO ACTIVE TRANSACTION"}], total_count=1, execution_time_ms=0.0)
            txn = self._explicit_txn
            commit_ts = self.txn_manager.commit(txn)
            self.wal_manager.append(
                txn_id=txn.txn_id,
                op_type="COMMIT",
                entity_id=0,
                store_tag="SYS",
                payload={},
                commit_ts=commit_ts,
            )
            self._explicit_txn = None
            self._explicit_undo = []
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(
                columns=["status", "txn_id", "commit_ts"],
                rows=[{"status": "COMMITTED", "txn_id": txn.txn_id, "commit_ts": commit_ts}],
                total_count=1,
                execution_time_ms=elapsed_ms,
            )

        if ast.query_type == "ROLLBACK":
            if self._explicit_txn is None:
                return QueryResult(columns=["status"], rows=[{"status": "NO ACTIVE TRANSACTION"}], total_count=1, execution_time_ms=0.0)
            txn = self._explicit_txn
            for action in reversed(self._explicit_undo):
                kind = action[0]
                if kind == "rel_delete":
                    _, tbl, off, ts = action
                    st = self.relational_stores.get(tbl)
                    if st:
                        st.delete_row(off, commit_ts=ts)
                elif kind == "vec_delete":
                    _, vname, off = action
                    vt = self.vector_trees.get(vname)
                    if vt:
                        vt.delete(off)
                elif kind == "rel_restore":
                    _, tbl, new_off, old_row, ts = action
                    st = self.relational_stores.get(tbl)
                    if st:
                        st.delete_row(new_off, commit_ts=ts)
                        st.insert(old_row, commit_ts=ts)
            self.wal_manager.append(
                txn_id=txn.txn_id,
                op_type="ABORT",
                entity_id=0,
                store_tag="SYS",
                payload={},
                commit_ts=txn.snapshot_ts,
            )
            self.txn_manager.abort(txn)
            self._explicit_txn = None
            self._explicit_undo = []
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(
                columns=["status", "txn_id"],
                rows=[{"status": "ROLLED BACK", "txn_id": txn.txn_id}],
                total_count=1,
                execution_time_ms=elapsed_ms,
            )

        # 0.5 Utility & Maintenance Statements
        if ast.query_type == "SHOW_TABLES":
            rows = []
            for t_name, t_def in self.catalog.tables_by_name.items():
                if t_def.is_relationship:
                    csr = self.graph_csrs.get(t_name)
                    delta = self.graph_deltas.get(t_name)
                    r_cnt = (len(csr.fwd_indices) if csr else 0) + (len(delta) if delta else 0)
                    t_type = "RELATIONSHIP (CSR)"
                else:
                    st = self.relational_stores.get(t_name)
                    r_cnt = st.active_row_count() if st else 0
                    t_type = "NODE (COLUMNAR)"
                v_idxs = ", ".join(t_def.vector_indexes.keys()) or "-"
                rows.append({"table_name": t_name, "type": t_type, "row_count": r_cnt, "vector_indexes": v_idxs})
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["table_name", "type", "row_count", "vector_indexes"], rows=rows, total_count=len(rows), execution_time_ms=elapsed_ms)

        if ast.query_type == "DESCRIBE":
            t_def = self.catalog.get_table(ast.table_name)
            if not t_def:
                raise ValueError(f"Table '{ast.table_name}' does not exist.")
            rows = [
                {
                    "column": c.name,
                    "data_type": c.data_type,
                    "primary_key": bool(c.is_pk),
                    "nullable": bool(c.nullable),
                    "references": c.references or "-",
                    "check": c.check_expr or "-",
                }
                for c in t_def.columns.values()
            ]
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["column", "data_type", "primary_key", "nullable", "references", "check"], rows=rows, total_count=len(rows), execution_time_ms=elapsed_ms)

        if ast.query_type == "STATS":
            rows = [
                {"store": "WAL", "metric": "current_lsn", "value": self.wal_manager.current_lsn},
                {"store": "BUFFER", "metric": "hit_rate", "value": round(self.buffer_manager.hit_rate, 4)},
                {"store": "BUFFER", "metric": "allocated_pages", "value": len(self.buffer_manager.page_table)},
                {"store": "TXN", "metric": "active_transactions", "value": len(self.txn_manager.active_transactions)},
            ]
            for t_name, st in self.relational_stores.items():
                rows.append({"store": "RELATIONAL", "metric": f"rows.{t_name}", "value": st.active_row_count()})
            for g_name, csr in self.graph_csrs.items():
                delta = self.graph_deltas.get(g_name)
                rows.append({"store": "GRAPH_CSR", "metric": f"edges.{g_name}", "value": len(csr.fwd_indices) + (len(delta) if delta else 0)})
            for v_name, tree in self.vector_trees.items():
                total_v = len(tree.memtable) + sum(s.num_vectors for s in tree.segments)
                tomb_v = len(tree.memtable.tombstones) + sum(s.tombstone_count for s in tree.segments)
                rows.append({"store": "HNSW_LSM", "metric": f"vectors.{v_name}", "value": total_v})
                rows.append({"store": "HNSW_LSM", "metric": f"tombstones.{v_name}", "value": tomb_v})
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["store", "metric", "value"], rows=rows, total_count=len(rows), execution_time_ms=elapsed_ms)

        if ast.query_type == "SHOW_WAL":
            recs = list(self.wal_manager.read_all_records())[-ast.limit_k:]
            rows = [
                {
                    "lsn": r.lsn,
                    "txn_id": r.txn_id,
                    "op_type": r.op_type,
                    "store_tag": r.store_tag,
                    "entity_id": r.entity_id,
                    "commit_ts": r.commit_ts,
                    "crc32": hex(r.crc32),
                }
                for r in recs
            ]
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["lsn", "txn_id", "op_type", "store_tag", "entity_id", "commit_ts", "crc32"], rows=rows, total_count=len(rows), execution_time_ms=elapsed_ms)

        if ast.query_type == "SHOW_SEGMENTS":
            rows = []
            for v_name, tree in self.vector_trees.items():
                rows.append({
                    "index_name": v_name,
                    "level": 0,
                    "segment_id": "MEMTABLE",
                    "vectors": len(tree.memtable),
                    "tombstones": len(tree.memtable.tombstones),
                    "flushed_lsn": self.wal_manager.current_lsn,
                })
                for s in tree.segments:
                    rows.append({
                        "index_name": v_name,
                        "level": s.level,
                        "segment_id": str(s.segment_id),
                        "vectors": s.num_vectors,
                        "tombstones": s.tombstone_count,
                        "flushed_lsn": s.flushed_lsn,
                    })
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["index_name", "level", "segment_id", "vectors", "tombstones", "flushed_lsn"], rows=rows, total_count=len(rows), execution_time_ms=elapsed_ms)

        if ast.query_type == "SHOW_BUFFER":
            frames = self.buffer_manager.get_sys_buffer_frames()[:25]
            rows = frames if frames else [{"frame_id": "-", "page_id": "POOL READY", "pin_count": 0, "is_dirty": False, "ref_bit": False, "pool_size": self.buffer_manager.pool_size, "hit_rate": round(self.buffer_manager.hit_rate, 4)}]
            cols = list(rows[0].keys())
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=cols, rows=rows, total_count=len(rows), execution_time_ms=elapsed_ms)

        if ast.query_type == "COMPACT":
            compactor = VectorCompactor()
            rows = []
            for v_name, tree in self.vector_trees.items():
                if len(tree.memtable) > 0:
                    tree.flush_memtable(flushed_lsn=self.wal_manager.current_lsn)
                job = compactor.compact(tree, force=True)
                if job:
                    rows.append({
                        "index_name": v_name,
                        "segments_merged": job.segments_merged,
                        "tombstones_pruned": job.tombstones_pruned,
                        "duration_ms": round(job.duration_ms, 2),
                    })
            if not rows:
                rows.append({"index_name": "all", "segments_merged": 0, "tombstones_pruned": 0, "duration_ms": 0.0})
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["index_name", "segments_merged", "tombstones_pruned", "duration_ms"], rows=rows, total_count=len(rows), execution_time_ms=elapsed_ms)

        if ast.query_type == "CHECKPOINT":
            txn = self.txn_manager.begin()
            commit_ts = self.txn_manager.commit(txn)
            rec = self.wal_manager.append(
                txn_id=txn.txn_id,
                op_type="CHECKPOINT",
                entity_id=0,
                store_tag="SYS",
                payload={"flushed_pages": len(self.buffer_manager.page_table)},
                commit_ts=commit_ts,
            )
            self.buffer_manager.flush_all()
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["status", "checkpoint_lsn"], rows=[{"status": "CHECKPOINT FLUSHED", "checkpoint_lsn": rec.lsn}], total_count=1, execution_time_ms=elapsed_ms)

        # 1. DDL: CREATE TABLE
        if ast.query_type == "CREATE_TABLE":
            if ast.table_name in self.catalog.tables_by_name:
                return QueryResult(columns=["status"], rows=[{"status": f"Table {ast.table_name} already exists"}], total_count=1, execution_time_ms=0.0)
            cols = [ColumnDef(**c) for c in ast.columns_def]
            t_def = self.catalog.create_node_table(ast.table_name, cols)
            self.relational_stores[t_def.name] = RelationalTableStore(t_def)
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["status"], rows=[{"status": f"Table {ast.table_name} created"}], total_count=1, execution_time_ms=elapsed_ms)

        # 2. DDL: CREATE REL TABLE
        if ast.query_type == "CREATE_REL_TABLE":
            if ast.table_name in self.catalog.tables_by_name:
                return QueryResult(columns=["status"], rows=[{"status": f"Relationship table {ast.table_name} already exists"}], total_count=1, execution_time_ms=0.0)
            cols = [ColumnDef(**c) for c in ast.columns_def]
            t_def = self.catalog.create_relationship_table(ast.table_name, "Node", "Node", "src", "dst", cols)
            self.graph_csrs[t_def.name] = CSRGraph.from_edges(num_nodes=0, edges=[])
            self.graph_deltas[t_def.name] = EdgeDeltaBuffer()
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["status"], rows=[{"status": f"Relationship table {ast.table_name} created"}], total_count=1, execution_time_ms=elapsed_ms)

        # 3. DDL: CREATE VECTOR INDEX
        if ast.query_type == "CREATE_INDEX":
            if ast.index_name in self.catalog.vector_indexes:
                return QueryResult(columns=["status"], rows=[{"status": f"Vector index {ast.index_name} already exists"}], total_count=1, execution_time_ms=0.0)
            v_def = self.catalog.create_vector_index(
                name=ast.index_name,
                table_name=ast.table_name,
                column_name=ast.order_by_vector_col,
                dim=ast.index_dim,
                metric=ast.index_metric,
                M=ast.index_M,
                ef_construction=ast.index_ef_construction,
            )
            self.vector_trees[v_def.name] = HNSWLSMTree(dim=v_def.dim, metric=v_def.metric)
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["status"], rows=[{"status": f"Vector index {ast.index_name} created"}], total_count=1, execution_time_ms=elapsed_ms)

        # 4. DML: INSERT (supports multi-row + explicit txn + $params)
        if ast.query_type == "INSERT":
            t_name = ast.table_name
            store = self.relational_stores.get(t_name)
            if not store:
                raise ValueError(f"Table '{t_name}' does not exist.")

            rows_to_insert = ast.insert_rows if getattr(ast, "insert_rows", None) else [ast.insert_values]
            is_auto = self._explicit_txn is None
            txn = self.txn_manager.begin() if is_auto else self._explicit_txn
            write_ts = txn.snapshot_ts if not is_auto else self.txn_manager.commit(txn)

            inserted_out = []
            for raw_row in rows_to_insert:
                row_vals = {k: self._resolve_param(v, params) for k, v in raw_row.items()}
                # Keep embedding vectors out of scalar row dict if table_def doesn't expect array in columnar dict
                vec_overrides: dict[str, Any] = {}
                for v_name, v_def in store.table_def.vector_indexes.items():
                    if v_def.column_name in row_vals:
                        vec_overrides[v_def.column_name] = row_vals.pop(v_def.column_name)

                off = store.insert(row_vals, commit_ts=write_ts)
                t_id = store.table_def.table_id
                eid = pack_entity_id(t_id, off)
                if not is_auto:
                    self._explicit_undo.append(("rel_delete", t_name, off, write_ts))

                for v_name, v_def in store.table_def.vector_indexes.items():
                    tree = self.vector_trees.get(v_name)
                    if tree is not None:
                        vec_val = vec_overrides.get(v_def.column_name)
                        if vec_val is None:
                            vec_val = params.get(v_def.column_name)
                        if vec_val is not None:
                            vec_arr = np.asarray(vec_val, dtype=np.float32)
                        else:
                            vec_arr = np.random.default_rng(off).normal(size=v_def.dim).astype(np.float32)
                        tree.insert(vec_arr, entity_offset=off, lsn=self.wal_manager.current_lsn + 1)
                        if not is_auto:
                            self._explicit_undo.append(("vec_delete", v_name, off))
                        self.wal_manager.append(
                            txn_id=txn.txn_id,
                            op_type="INSERT_VEC",
                            entity_id=eid,
                            store_tag="VEC",
                            payload={"index_name": v_name, "vector": vec_arr.tolist()},
                            commit_ts=write_ts,
                        )

                self.wal_manager.append(
                    txn_id=txn.txn_id,
                    op_type="INSERT_REL",
                    entity_id=eid,
                    store_tag="REL",
                    payload={"table": t_name, "row": row_vals},
                    commit_ts=write_ts,
                )
                inserted_out.append({"entity_id": eid, "offset": off})

            if is_auto:
                self.wal_manager.append(
                    txn_id=txn.txn_id,
                    op_type="COMMIT",
                    entity_id=0,
                    store_tag="SYS",
                    payload={},
                    commit_ts=write_ts,
                )
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["entity_id", "offset"], rows=inserted_out, total_count=len(inserted_out), execution_time_ms=elapsed_ms)

        # 4.5 DML: UPDATE
        if ast.query_type == "UPDATE":
            t_name = ast.table_name
            store = self.relational_stores.get(t_name)
            if not store:
                raise ValueError(f"Table '{t_name}' does not exist.")
            preds = self._resolve_predicates(ast.predicates, params)
            updates = {k: self._resolve_param(v, params) for k, v in ast.update_values.items()}

            matching_offsets, _ = store.scan(predicates=preds)
            is_auto = self._explicit_txn is None
            txn = self.txn_manager.begin() if is_auto else self._explicit_txn
            write_ts = txn.snapshot_ts if not is_auto else self.txn_manager.commit(txn)

            updated_count = 0
            for off_np in matching_offsets:
                off = int(off_np)
                old_row = store.get_row_by_offset(off)
                new_off = store.update_row(off, updates, commit_ts=write_ts)
                if new_off is not None:
                    updated_count += 1
                    eid = pack_entity_id(store.table_def.table_id, off)
                    if not is_auto and old_row:
                        self._explicit_undo.append(("rel_restore", t_name, new_off, _py_row(old_row), write_ts))
                    self.wal_manager.append(
                        txn_id=txn.txn_id,
                        op_type="UPDATE_REL",
                        entity_id=eid,
                        store_tag="REL",
                        payload={"table": t_name, "offset": off, "updates": updates},
                        commit_ts=write_ts,
                    )
                    # Propagate vector mapping to new offset cleanly
                    for v_name, v_def in store.table_def.vector_indexes.items():
                        tree = self.vector_trees.get(v_name)
                        if tree is not None:
                            vec = self._find_vector_for_offset(tree, off)
                            if vec is not None:
                                tree.delete(off)
                                tree.insert(vec, entity_offset=new_off, lsn=self.wal_manager.current_lsn + 1)

            if is_auto:
                self.wal_manager.append(
                    txn_id=txn.txn_id,
                    op_type="COMMIT",
                    entity_id=0,
                    store_tag="SYS",
                    payload={},
                    commit_ts=write_ts,
                )
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["updated_rows", "commit_ts"], rows=[{"updated_rows": updated_count, "commit_ts": write_ts}], total_count=1, execution_time_ms=elapsed_ms)

        # 4.6 DML: DELETE
        if ast.query_type == "DELETE":
            t_name = ast.table_name
            store = self.relational_stores.get(t_name)
            if not store:
                raise ValueError(f"Table '{t_name}' does not exist.")
            preds = self._resolve_predicates(ast.predicates, params)
            matching_offsets, _ = store.scan(predicates=preds)
            is_auto = self._explicit_txn is None
            txn = self.txn_manager.begin() if is_auto else self._explicit_txn
            write_ts = txn.snapshot_ts if not is_auto else self.txn_manager.commit(txn)

            deleted_count = 0
            for off_np in matching_offsets:
                off = int(off_np)
                if store.delete_row(off, commit_ts=write_ts):
                    deleted_count += 1
                    eid = pack_entity_id(store.table_def.table_id, off)
                    self.wal_manager.append(
                        txn_id=txn.txn_id,
                        op_type="DELETE_REL",
                        entity_id=eid,
                        store_tag="REL",
                        payload={"table": t_name, "offset": off},
                        commit_ts=write_ts,
                    )
                    for v_name, v_def in store.table_def.vector_indexes.items():
                        tree = self.vector_trees.get(v_name)
                        if tree is not None and tree.delete(off):
                            self.wal_manager.append(
                                txn_id=txn.txn_id,
                                op_type="DELETE_VEC",
                                entity_id=eid,
                                store_tag="VEC",
                                payload={"index_name": v_name, "offset": off},
                                commit_ts=write_ts,
                            )

            if is_auto:
                self.wal_manager.append(
                    txn_id=txn.txn_id,
                    op_type="COMMIT",
                    entity_id=0,
                    store_tag="SYS",
                    payload={},
                    commit_ts=write_ts,
                )
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["deleted_rows", "commit_ts"], rows=[{"deleted_rows": deleted_count, "commit_ts": write_ts}], total_count=1, execution_time_ms=elapsed_ms)

        # 5. Hybrid SELECT Query
        if ast.query_type == "SELECT":
            return self._execute_select(ast, params, start_t)

        raise ValueError(f"Unhandled query type: {ast.query_type}")

    @staticmethod
    def _find_vector_for_offset(tree: HNSWLSMTree, offset: int) -> np.ndarray | None:
        if offset in tree.memtable.index.offset_to_node:
            nid = tree.memtable.index.offset_to_node[offset]
            return tree.memtable.index.vectors[nid]
        for seg in tree.segments:
            if offset in seg.index.offset_to_node:
                nid = seg.index.offset_to_node[offset]
                return seg.index.vectors[nid]
        return None

    def _build_alias_and_preds(self, ast: Any, params: dict[str, Any]) -> tuple[dict[str, str], dict[str, list[tuple[str, str, Any, Any | None]]]]:
        p_alias = ast.alias or ast.table_name
        alias_to_table = {p_alias: ast.table_name, ast.table_name: ast.table_name}
        for j in getattr(ast, "joins", []):
            if j.get("alias") and j.get("table"):
                alias_to_table[j["alias"]] = j["table"]
                alias_to_table[j["table"]] = j["table"]

        preds_by_table: dict[str, list[tuple[str, str, Any, Any | None]]] = {t: [] for t in self.relational_stores}
        q_preds = getattr(ast, "qualified_predicates", None)
        if q_preds:
            for item in q_preds:
                alias, col, op, val, high = item
                val = self._resolve_param(val, params)
                high = self._resolve_param(high, params)
                tbl = alias_to_table.get(alias, ast.table_name) if alias else ast.table_name
                preds_by_table.setdefault(tbl, []).append((col, op, val, high))
        else:
            for col, op, val, high in ast.predicates:
                val = self._resolve_param(val, params)
                high = self._resolve_param(high, params)
                preds_by_table.setdefault(ast.table_name, []).append((col, op, val, high))

        return alias_to_table, preds_by_table

    def _scan_table_rows(
        self,
        table_name: str,
        predicates: list[tuple[str, str, Any, Any | None]],
        snapshot_ts: int,
        spatial_preds: list[dict[str, Any]] | None = None,
    ) -> list[tuple[int, dict[str, Any]]]:
        store = self.relational_stores.get(table_name)
        if not store:
            raise ValueError(f"Table '{table_name}' does not exist.")
        offsets, _ = store.scan(predicates=predicates, snapshot_ts=snapshot_ts)
        results: list[tuple[int, dict[str, Any]]] = []
        for off_np in offsets:
            off = int(off_np)
            row = store.get_row_by_offset(off, snapshot_ts=snapshot_ts)
            if row is None:
                continue
            row_py = _py_row(row)
            if spatial_preds:
                lat = row_py.get("latitude")
                lon = row_py.get("longitude")
                if lat is not None and lon is not None:
                    ok = True
                    for sp in spatial_preds:
                        if sp.get("type") == "WITHIN_RADIUS":
                            dist_m = float(haversine_distance(float(lat), float(lon), sp["latitude"], sp["longitude"])) * 1000.0
                            if dist_m > sp["radius_meters"]:
                                ok = False
                                break
                    if not ok:
                        continue
            results.append((off, row_py))
        return results

    def _execute_joins(
        self,
        ast: Any,
        params: dict[str, Any],
        primary_rows: list[tuple[int, dict[str, Any]]],
        preds_by_table: dict[str, list[tuple[str, str, Any, Any | None]]],
        snapshot_ts: int,
    ) -> list[dict[str, Any]]:
        """
        Execute graph traversals and relational equijoins accurately.
        Returns list of contexts: { "_primary_off": off, alias: (table, off, row_dict), ... }
        """
        p_alias = ast.alias or ast.table_name
        contexts: list[dict[str, Any]] = [
            {"_primary_off": off, p_alias: (ast.table_name, off, r), ast.table_name: (ast.table_name, off, r)}
            for off, r in primary_rows
        ]

        joins_list = list(getattr(ast, "joins", []))
        if ast.graph_pattern and not any(j.get("type") == "graph" for j in joins_list):
            # Graph pattern came from WHERE clause (e.g. WHERE (n)-[:REL*1..2]->(:Table {id: 1}))
            pat = ast.graph_pattern
            joins_list.append({
                "type": "graph_filter",
                "table": pat.dst_table,
                "alias": pat.dst_table or "__dst__",
                "pattern": pat,
            })

        for j in joins_list:
            j_type = j["type"]
            if not contexts:
                break

            if j_type in ("graph", "graph_filter"):
                pat = j["pattern"]
                csr = self.graph_csrs.get(pat.rel_type)
                delta = self.graph_deltas.get(pat.rel_type)
                if csr is None:
                    contexts = []
                    break

                dst_table = j.get("table")
                dst_alias = j.get("alias") or dst_table or "__dst__"
                anchor_val = self._resolve_param(pat.dst_anchor_val if pat.dst_anchor_val is not None else pat.dst_anchor_param, params)

                # Index surviving target rows by their id (or node_id if road_edges -> charging_stations)
                dst_by_id: dict[Any, tuple[int, dict[str, Any]]] = {}
                if dst_table and dst_table in self.relational_stores:
                    dst_rows = self._scan_table_rows(dst_table, preds_by_table.get(dst_table, []), snapshot_ts)
                    for d_off, d_row in dst_rows:
                        key = d_row.get("id", d_off)
                        if pat.rel_type == "road_edges" and dst_table == "charging_stations" and "node_id" in d_row:
                            key = d_row["node_id"]
                        dst_by_id[key] = (d_off, d_row)

                new_contexts: list[dict[str, Any]] = []
                for ctx in contexts:
                    src_entry = ctx.get(pat.src_alias)
                    if not src_entry:
                        continue
                    src_tbl, src_off, src_row = src_entry
                    if pat.rel_type == "road_edges" and src_tbl == "vehicles" and "road_node_id" in src_row:
                        start_node = int(src_row["road_node_id"])
                    else:
                        start_node = int(src_row.get("id", src_off))

                    # Bipartite direct 1-hop reachability (vehicles -> charging_stations via CAN_REACH)
                    is_bipartite_rel = pat.rel_type == "CAN_REACH" or (dst_table and src_tbl != dst_table and pat.rel_type != "road_edges")
                    if is_bipartite_rel:
                        if delta is not None:
                            nbrs, props_list, _ = delta.out_neighbors(csr, start_node, snapshot_ts=snapshot_ts)
                        else:
                            nbrs = csr.out_neighbors(start_node)
                            start_ptr = csr.fwd_indptr[start_node] if start_node < csr.num_nodes else 0
                            props_list = [{k: arr[start_ptr + i] for k, arr in csr.edge_properties.items()} for i in range(len(nbrs))]
                        reached: dict[int, int] = {}
                        for idx_n, nbr in enumerate(nbrs):
                            p = props_list[idx_n] if idx_n < len(props_list) else {}
                            h_val = int(_py_scalar(p.get("hops", 1)))
                            if pat.min_hops <= h_val <= pat.max_hops:
                                reached[int(nbr)] = h_val
                    else:
                        bfs_map = bfs_k_hop(csr, delta, start_nodes=[start_node], max_hops=pat.max_hops, snapshot_ts=snapshot_ts)
                        reached = {nid: h for nid, h in bfs_map.items() if pat.min_hops <= h <= pat.max_hops}

                    if j_type == "graph_filter":
                        if anchor_val is not None:
                            if int(anchor_val) in reached:
                                n_ctx = dict(ctx)
                                n_ctx["_hops"] = reached[int(anchor_val)]
                                new_contexts.append(n_ctx)
                        elif reached:
                            if not dst_table:
                                new_contexts.append(ctx)
                            else:
                                for r_id, h in reached.items():
                                    if r_id in dst_by_id:
                                        n_ctx = dict(ctx)
                                        n_ctx[dst_alias] = (dst_table, *dst_by_id[r_id])
                                        n_ctx["_hops"] = h
                                        new_contexts.append(n_ctx)
                    else:
                        for r_id, h in reached.items():
                            if anchor_val is not None and r_id != int(anchor_val):
                                continue
                            if dst_table and dst_table in self.relational_stores:
                                if r_id in dst_by_id:
                                    d_off, d_row = dst_by_id[r_id]
                                    n_ctx = dict(ctx)
                                    n_ctx[dst_alias] = (dst_table, d_off, d_row)
                                    n_ctx[dst_table] = (dst_table, d_off, d_row)
                                    n_ctx["_hops"] = h
                                    new_contexts.append(n_ctx)
                            else:
                                n_ctx = dict(ctx)
                                n_ctx[dst_alias] = (dst_table or "node", r_id, {"id": r_id})
                                n_ctx["_hops"] = h
                                new_contexts.append(n_ctx)
                contexts = new_contexts

            elif j_type == "equi":
                j_tbl = j["table"]
                j_alias = j["alias"]
                l_alias, l_col = j["left_alias"], j["left_col"]
                r_alias, r_col = j["right_alias"], j["right_col"]

                j_rows = self._scan_table_rows(j_tbl, preds_by_table.get(j_tbl, []), snapshot_ts)
                # Build hash table indexed by join key on j_tbl
                key_on_j = l_col if l_alias in (j_alias, j_tbl) else r_col
                ctx_alias = r_alias if l_alias in (j_alias, j_tbl) else l_alias
                key_on_ctx = r_col if l_alias in (j_alias, j_tbl) else l_col

                ht: dict[Any, list[tuple[int, dict[str, Any]]]] = {}
                for j_off, j_r in j_rows:
                    ht.setdefault(j_r.get(key_on_j), []).append((j_off, j_r))

                new_contexts = []
                for ctx in contexts:
                    src_entry = ctx.get(ctx_alias)
                    if not src_entry:
                        continue
                    val = src_entry[2].get(key_on_ctx)
                    for j_off, j_r in ht.get(val, []):
                        n_ctx = dict(ctx)
                        n_ctx[j_alias] = (j_tbl, j_off, j_r)
                        n_ctx[j_tbl] = (j_tbl, j_off, j_r)
                        new_contexts.append(n_ctx)
                contexts = new_contexts

            elif j_type == "cross":
                j_tbl = j["table"]
                j_alias = j["alias"]
                j_rows = self._scan_table_rows(j_tbl, preds_by_table.get(j_tbl, []), snapshot_ts)
                new_contexts = []
                for ctx in contexts:
                    for j_off, j_r in j_rows:
                        n_ctx = dict(ctx)
                        n_ctx[j_alias] = (j_tbl, j_off, j_r)
                        n_ctx[j_tbl] = (j_tbl, j_off, j_r)
                        new_contexts.append(n_ctx)
                contexts = new_contexts

        return contexts

    def _resolve_field_from_ctx(self, expr: str, ctx: dict[str, Any], default_alias: str) -> Any:
        expr = expr.strip()
        if "." in expr:
            a, c = expr.split(".", 1)
            entry = ctx.get(a)
            if entry:
                return entry[2].get(c)
        # Try default alias then any alias in context
        entry = ctx.get(default_alias)
        if entry and expr in entry[2]:
            return entry[2][expr]
        for k, v in ctx.items():
            if not k.startswith("_") and isinstance(v, tuple) and expr in v[2]:
                return v[2][expr]
        if expr == "hops" and "_hops" in ctx:
            return ctx["_hops"]
        return None

    def _project_context_row(
        self,
        ast: Any,
        ctx: dict[str, Any],
        extra_expr_vals: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        p_alias = ast.alias or ast.table_name
        extra_expr_vals = extra_expr_vals or {}

        if not ast.projections or ast.projections == ["*"]:
            merged = {}
            entry = ctx.get(p_alias)
            if entry:
                merged.update(entry[2])
            if "_hops" in ctx:
                merged["hops"] = ctx["_hops"]
            return merged

        projected: dict[str, Any] = {}
        for p in ast.projections:
            parts = re.split(r"\s+AS\s+", p, flags=re.IGNORECASE)
            expr = parts[0].strip()
            alias = parts[1].strip() if len(parts) > 1 else None
            out_key = alias or p

            if expr in extra_expr_vals:
                val = extra_expr_vals[expr]
            elif alias and alias in extra_expr_vals:
                val = extra_expr_vals[alias]
            elif expr.lower().startswith("distance("):
                val = extra_expr_vals.get("_distance")
            elif expr.lower().startswith("dijkstra_distance("):
                val = extra_expr_vals.get("_dijkstra_distance")
            else:
                val = self._resolve_field_from_ctx(expr, ctx, p_alias)

            projected[out_key] = _py_scalar(val)
            # Only also set bare col name if simple col reference (not function call)
            if "(" not in expr and "." in expr:
                bare_col = expr.split(".")[-1]
                if bare_col not in projected:
                    projected[bare_col] = _py_scalar(val)
        return projected

    def _execute_select(self, ast: Any, params: dict[str, Any], start_t: float) -> QueryResult:
        plan_t0 = time.perf_counter()
        snapshot_ts = ast.snapshot_ts if getattr(ast, "snapshot_ts", None) is not None else INF_TS
        table_store = self.relational_stores.get(ast.table_name)
        if not table_store:
            raise ValueError(f"Table '{ast.table_name}' does not exist.")

        alias_to_table, preds_by_table = self._build_alias_and_preds(ast, params)
        primary_preds = preds_by_table.get(ast.table_name, [])

        # Primary relational + spatial scan
        primary_rows = self._scan_table_rows(
            ast.table_name,
            primary_preds,
            snapshot_ts=snapshot_ts,
            spatial_preds=ast.spatial_predicates,
        )
        total_primary_rows = max(1, table_store.active_row_count(snapshot_ts))
        sigma_g = compute_global_selectivity(len(primary_rows), total_primary_rows)

        # Execute real graph + relational joins
        has_joins = bool(getattr(ast, "joins", [])) or ast.graph_pattern is not None
        contexts = self._execute_joins(ast, params, primary_rows, preds_by_table, snapshot_ts)

        # Detect whether vector ranking is actually requested
        has_vector_order = ast.order_by_vector_col is not None and (
            ast.order_by_param is not None or getattr(ast, "order_by_text", None) is not None
        )
        # Also detect SELECT distance(...) without ORDER BY (e.g. WHERE distance(...) or projection)
        dist_proj = next((p for p in ast.projections if "distance(" in p.lower() and "dijkstra_distance(" not in p.lower()), None)

        if not has_vector_order and dist_proj is None:
            # --- MODE 1: EXACT RELATIONAL / GRAPH / DIJKSTRA / AGGREGATION ---
            plan_ms = (time.perf_counter() - plan_t0) * 1000.0
            hw_snap = BufferManager.calibrate_hardware_state()
            qid = self.telemetry_logger.next_query_id()
            pred_strs = [f"{col} {op} {val}" for _, col, op, val, _ in getattr(ast, "qualified_predicates", [])] or [
                f"{c} {op} {val}" for c, op, val, _ in ast.predicates
            ]

            plan_rec = PlanAuditRecord(
                query_id=qid,
                query_text=ast.raw_sql,
                target_recall=1.0,
                predicates=pred_strs,
                sigma_g=sigma_g,
                sigma_l_hat=sigma_g,
                confidence_width=0.0,
                gls=0.0,
                chosen_strategy="A",
                router_confidence=1.0,
                fallback_used=False,
                planning_time_ms=plan_ms,
                probe_overhead_ms=0.0,
                cost_estimates={"A": float(total_primary_rows)},
                hardware_snapshot=hw_snap,
            )

            # Check GROUP BY or aggregates
            is_agg = bool(getattr(ast, "group_by", [])) or any(
                re.search(r"\b(COUNT|SUM|AVG|MIN|MAX)\s*\(", p, re.IGNORECASE) for p in ast.projections
            )
            if is_agg:
                rows_out, col_names = self._execute_aggregates(ast, contexts)
                total_exec_ms = (time.perf_counter() - start_t) * 1000.0
                plan_rec.actual_latency_ms = total_exec_ms
                plan_rec.distance_computations = 0
                plan_rec.nodes_visited = len(contexts)
                self.telemetry_logger.record_plan(plan_rec)
                explain_str = TelemetryLogger.format_explain(plan_rec, analyze=ast.is_explain_analyze) if ast.is_explain else None
                return QueryResult(
                    columns=col_names,
                    rows=rows_out,
                    total_count=len(rows_out),
                    execution_time_ms=total_exec_ms,
                    plan_record=plan_rec,
                    explain_output=explain_str,
                )

            # Check dijkstra_distance(...) projection
            dijk_meta: list[dict[str, Any]] = []
            hydrated_rows: list[dict[str, Any]] = []
            p_alias = ast.alias or ast.table_name

            for ctx in contexts:
                extra: dict[str, Any] = {}
                for p in ast.projections:
                    expr = re.split(r"\s+AS\s+", p, flags=re.IGNORECASE)[0].strip()
                    m_d = re.match(
                        r"dijkstra_distance\s*\(\s*['\"]([a-zA-Z0-9_]+)['\"]\s*,\s*([^,]+)\s*,\s*([^,\)]+)(?:\s*,\s*['\"]([a-zA-Z0-9_]+)['\"])?\s*\)",
                        expr,
                        re.IGNORECASE,
                    )
                    if m_d:
                        g_name = m_d.group(1)
                        src_expr = m_d.group(2).strip()
                        dst_expr = m_d.group(3).strip()
                        w_prop = m_d.group(4) or "length_m"
                        src_val = self._resolve_param(src_expr, params)
                        if isinstance(src_val, str) and not src_val.isdigit():
                            src_val = self._resolve_field_from_ctx(src_expr, ctx, p_alias)
                        dst_val = self._resolve_param(dst_expr, params)
                        if isinstance(dst_val, str) and not dst_val.isdigit():
                            dst_val = self._resolve_field_from_ctx(dst_expr, ctx, p_alias)

                        csr = self.graph_csrs.get(g_name)
                        delta = self.graph_deltas.get(g_name)
                        if csr and src_val is not None and dst_val is not None:
                            d_m, p_nodes, p_edges = dijkstra_shortest_path(
                                csr, delta, int(src_val), int(dst_val), weight_prop=w_prop, snapshot_ts=snapshot_ts
                            )
                            val_out = round(float(d_m), 2) if np.isfinite(d_m) else None
                            extra[expr] = val_out
                            extra["_dijkstra_distance"] = val_out
                            if p_nodes:
                                dijk_meta.append({"src": int(src_val), "dst": int(dst_val), "distance_m": val_out, "path_nodes": p_nodes})
                        else:
                            extra[expr] = None
                            extra["_dijkstra_distance"] = None

                # Filter out unreachable Dijkstra destinations when ordering by dijkstra distance
                if "_dijkstra_distance" in extra and extra["_dijkstra_distance"] is None:
                    continue
                hydrated_rows.append(self._project_context_row(ast, ctx, extra))

            # Optional SQL ORDER BY column
            if ast.order_by_col and hydrated_rows:
                ocol = ast.order_by_col
                hydrated_rows.sort(
                    key=lambda r: (r.get(ocol) is None, r.get(ocol, 0)),
                    reverse=not ast.order_by_asc,
                )

            if ast.has_explicit_limit:
                hydrated_rows = hydrated_rows[:ast.limit_k]

            col_names = self._resolve_projection_col_names(ast, hydrated_rows)
            total_exec_ms = (time.perf_counter() - start_t) * 1000.0
            plan_rec.actual_latency_ms = total_exec_ms
            plan_rec.distance_computations = 0
            plan_rec.nodes_visited = len(contexts)
            self.telemetry_logger.record_plan(plan_rec)
            explain_str = TelemetryLogger.format_explain(plan_rec, analyze=ast.is_explain_analyze) if ast.is_explain else None

            return QueryResult(
                columns=col_names,
                rows=hydrated_rows,
                total_count=len(hydrated_rows),
                execution_time_ms=total_exec_ms,
                plan_record=plan_rec,
                explain_output=explain_str,
                metadata={"routes": dijk_meta} if dijk_meta else {},
            )

        # --- MODE 2: VECTOR / HYBRID TOP-K SEARCH (WITH ALQP + DECLARATIVE RECALL) ---
        vec_alias = getattr(ast, "order_by_vector_alias", None)
        vec_table_name = alias_to_table.get(vec_alias, ast.table_name) if vec_alias else ast.table_name
        target_vec_tree: HNSWLSMTree | None = None
        target_vdef: VectorIndexDef | None = None

        for v_name, v_def in self.catalog.vector_indexes.items():
            if v_def.table_name == vec_table_name and (
                ast.order_by_vector_col is None or v_def.column_name == ast.order_by_vector_col
            ):
                target_vec_tree = self.vector_trees.get(v_name)
                target_vdef = v_def
                break
        if target_vec_tree is None and self.vector_trees:
            for v_name, v_def in self.catalog.vector_indexes.items():
                if v_def.table_name == ast.table_name:
                    target_vec_tree = self.vector_trees.get(v_name)
                    target_vdef = v_def
                    vec_table_name = ast.table_name
                    break
        if target_vec_tree is None and self.vector_trees:
            v_name, target_vec_tree = next(iter(self.vector_trees.items()))
            target_vdef = self.catalog.vector_indexes[v_name]

        dim = target_vdef.dim if target_vdef else 64
        query_vec: np.ndarray | None = None
        if ast.order_by_param:
            param_key = ast.order_by_param.lstrip("$")
            if param_key in params:
                query_vec = np.asarray(params[param_key], dtype=np.float32)
        if query_vec is None and getattr(ast, "order_by_text", None):
            from akasic.datagen.ev_workload import embed_text_deterministic
            query_vec = embed_text_deterministic(ast.order_by_text, dim=dim)
        if query_vec is None:
            query_vec = np.ones(dim, dtype=np.float32) / np.sqrt(float(dim))

        target_store = self.relational_stores.get(vec_table_name, table_store)
        target_total_rows = max(1, target_store.active_row_count(snapshot_ts))

        # Map each surviving joined context to its physical vector entity offset
        vec_key_alias = vec_alias or vec_table_name
        context_by_vec_off: dict[int, dict[str, Any]] = {}
        for ctx in contexts:
            entry = ctx.get(vec_key_alias) or ctx.get(vec_table_name) or ctx.get(ast.alias or ast.table_name)
            if entry:
                v_off = int(entry[1])
                if v_off not in context_by_vec_off:
                    context_by_vec_off[v_off] = ctx

        valid_vec_offsets = set(context_by_vec_off.keys())
        joined_sigma_g = compute_global_selectivity(len(valid_vec_offsets), target_total_rows) if has_joins else sigma_g

        # ECQO Micro-Probing using ONLY predicates valid on target_store
        target_store_preds = preds_by_table.get(vec_table_name, [])
        if target_vec_tree is not None and (len(target_vec_tree.memtable) > 0 or len(target_vec_tree.segments) > 0):
            probe_res: ProbeResult = self.ecqo_prober.probe(
                vector_tree=target_vec_tree,
                table_store=target_store,
                query_vector=query_vec,
                predicates=target_store_preds,
            )
            sigma_l_hat = probe_res.sigma_l_hat if target_store_preds else joined_sigma_g
            ci_w = probe_res.confidence_width
            probe_ms = probe_res.overhead_ms
        else:
            sigma_l_hat = joined_sigma_g
            ci_w = 0.05
            probe_ms = 0.0

        gls = compute_gls(sigma_l_hat, joined_sigma_g)
        hw_snap = BufferManager.calibrate_hardware_state()

        hops = ast.graph_pattern.max_hops if ast.graph_pattern else 0
        feats = RouterFeatures(
            sigma_l_hat=sigma_l_hat,
            ci_width=ci_w,
            gls=gls,
            sigma_g=joined_sigma_g,
            num_pred_cols=max(1, len(ast.predicates)),
            k=ast.limit_k,
            target_recall=ast.target_recall,
            graph_hops=hops,
            l3_saturation=hw_snap.get("l3_saturation", 0.3),
            mem_bandwidth=hw_snap.get("mem_bandwidth_gbps", 25.0),
            buffer_hit_rate=self.buffer_manager.hit_rate,
        )

        routing_dec = self.gbdt_router.route(feats, total_objects=target_total_rows)
        chosen_strategy = routing_dec.strategy
        _, cost_estimates = self.cost_model.choose_best_strategy(
            total_objects=target_total_rows,
            num_predicate_cols=max(1, len(ast.predicates)),
            sigma_g=joined_sigma_g,
            sigma_l_hat=sigma_l_hat,
            gls=gls,
            k=ast.limit_k,
        )
        plan_ms = (time.perf_counter() - plan_t0) * 1000.0

        qid = self.telemetry_logger.next_query_id()
        pred_strs = [f"{col} {op} {val}" for _, col, op, val, _ in getattr(ast, "qualified_predicates", [])] or [
            f"{c} {op} {val}" for c, op, val, _ in ast.predicates
        ]
        plan_rec = PlanAuditRecord(
            query_id=qid,
            query_text=ast.raw_sql,
            target_recall=ast.target_recall,
            predicates=pred_strs,
            sigma_g=joined_sigma_g,
            sigma_l_hat=sigma_l_hat,
            confidence_width=ci_w,
            gls=gls,
            chosen_strategy=chosen_strategy,
            router_confidence=routing_dec.confidence,
            fallback_used=routing_dec.fallback_to_cost_model,
            planning_time_ms=plan_ms,
            probe_overhead_ms=probe_ms,
            cost_estimates={k: v.total_cost for k, v in cost_estimates.items()},
            hardware_snapshot=hw_snap,
        )

        # Declarative Recall beam width
        ef_search = self.recall_predictor.predict_initial_ef(ast.target_recall, k=ast.limit_k, dim=dim)
        pre_valid = valid_vec_offsets if (has_joins or ast.spatial_predicates or snapshot_ts != INF_TS) else None

        strat_res: StrategyResult
        has_vectors = target_vec_tree is not None and (len(target_vec_tree.memtable) > 0 or len(target_vec_tree.segments) > 0)
        if has_vectors and valid_vec_offsets:
            if chosen_strategy == "A":
                strat_res = run_strategy_a_simd_prefilter(
                    table_store=target_store,
                    vector_tree=target_vec_tree,
                    query_vector=query_vec,
                    predicates=target_store_preds,
                    k=ast.limit_k,
                    metric=target_vdef.metric if target_vdef else "cosine",
                    snapshot_ts=snapshot_ts,
                    precomputed_valid_offsets=pre_valid,
                )
            elif chosen_strategy == "C":
                strat_res = run_strategy_c_adaptive_navigation(
                    table_store=target_store,
                    vector_tree=target_vec_tree,
                    query_vector=query_vec,
                    predicates=target_store_preds,
                    k=ast.limit_k,
                    ef_search=ef_search,
                    snapshot_ts=snapshot_ts,
                    precomputed_valid_offsets=pre_valid,
                )
            else:
                strat_res = run_strategy_b_factorized_join(
                    table_store=target_store,
                    vector_tree=target_vec_tree,
                    query_vector=query_vec,
                    predicates=target_store_preds,
                    k=ast.limit_k,
                    ef_search=ef_search,
                    snapshot_ts=snapshot_ts,
                    precomputed_valid_offsets=pre_valid,
                )
        else:
            strat_res = StrategyResult(
                strategy_code=chosen_strategy,
                results=[],
                latency_ms=0.0,
                distance_computations=0,
                nodes_visited=0,
            )

        total_exec_ms = (time.perf_counter() - start_t) * 1000.0
        plan_rec.actual_latency_ms = total_exec_ms
        plan_rec.distance_computations = strat_res.distance_computations
        plan_rec.nodes_visited = strat_res.nodes_visited
        self.telemetry_logger.record_plan(plan_rec)

        rows: list[dict[str, Any]] = []
        route_meta: list[dict[str, Any]] = []
        for dist, off in strat_res.results:
            ctx = context_by_vec_off.get(int(off))
            if ctx is None:
                row_d = _py_row(target_store.get_row_by_offset(int(off), snapshot_ts=snapshot_ts) or {"id": int(off)})
                ctx = {vec_key_alias: (vec_table_name, int(off), row_d)}
            extra = {"_distance": round(float(dist), 4)}
            rows.append(self._project_context_row(ast, ctx, extra))

        col_names = self._resolve_projection_col_names(ast, rows)
        explain_str = TelemetryLogger.format_explain(plan_rec, analyze=ast.is_explain_analyze) if ast.is_explain else None

        return QueryResult(
            columns=col_names,
            rows=rows,
            total_count=len(rows),
            execution_time_ms=total_exec_ms,
            plan_record=plan_rec,
            explain_output=explain_str,
            metadata={"ef_search": ef_search, "strategy": chosen_strategy, "routes": route_meta},
        )

    def _resolve_projection_col_names(self, ast: Any, rows: list[dict[str, Any]]) -> list[str]:
        if ast.projections and ast.projections != ["*"]:
            col_names = []
            for p in ast.projections:
                parts = re.split(r"\s+AS\s+", p, flags=re.IGNORECASE)
                col_names.append(parts[1].strip() if len(parts) > 1 else p.strip())
            return col_names
        if rows:
            return list(rows[0].keys())
        return ["id"]

    def _execute_aggregates(self, ast: Any, contexts: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
        p_alias = ast.alias or ast.table_name
        group_cols = list(getattr(ast, "group_by", []))

        # Bucket contexts by group_by tuple
        buckets: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
        for ctx in contexts:
            key = tuple(self._resolve_field_from_ctx(g, ctx, p_alias) for g in group_cols)
            buckets.setdefault(key, []).append(ctx)

        if not group_cols and not buckets:
            buckets[()] = []

        rows_out: list[dict[str, Any]] = []
        for g_key, g_ctxs in buckets.items():
            out_row: dict[str, Any] = {}
            for p in ast.projections:
                parts = re.split(r"\s+AS\s+", p, flags=re.IGNORECASE)
                expr = parts[0].strip()
                alias = parts[1].strip() if len(parts) > 1 else expr

                m_agg = re.match(r"^(COUNT|SUM|AVG|MIN|MAX)\s*\(\s*([^\)]+)\s*\)$", expr, re.IGNORECASE)
                if m_agg:
                    fn = m_agg.group(1).upper()
                    arg = m_agg.group(2).strip()
                    if fn == "COUNT" and arg == "*":
                        val = len(g_ctxs)
                    else:
                        vals = [self._resolve_field_from_ctx(arg, c, p_alias) for c in g_ctxs]
                        vals = [v for v in vals if v is not None]
                        if fn == "COUNT":
                            val = len(vals)
                        elif not vals:
                            val = None
                        elif fn == "SUM":
                            val = round(float(np.sum(vals)), 4)
                        elif fn == "AVG":
                            val = round(float(np.mean(vals)), 4)
                        elif fn == "MIN":
                            val = round(float(np.min(vals)), 4)
                        elif fn == "MAX":
                            val = round(float(np.max(vals)), 4)
                        else:
                            val = None
                    out_row[alias] = _py_scalar(val)
                else:
                    col_raw = expr.split(".")[-1]
                    if col_raw in group_cols:
                        idx = group_cols.index(col_raw)
                        val = g_key[idx]
                    else:
                        val = self._resolve_field_from_ctx(expr, g_ctxs[0], p_alias) if g_ctxs else None
                    out_row[alias] = _py_scalar(val)
                    if "." in expr and col_raw not in out_row:
                        out_row[col_raw] = _py_scalar(val)
            rows_out.append(out_row)

        if ast.order_by_col and rows_out:
            ocol = ast.order_by_col
            rows_out.sort(key=lambda r: (r.get(ocol) is None, r.get(ocol, 0)), reverse=not ast.order_by_asc)

        if ast.has_explicit_limit:
            rows_out = rows_out[:ast.limit_k]

        col_names = self._resolve_projection_col_names(ast, rows_out)
        return rows_out, col_names
