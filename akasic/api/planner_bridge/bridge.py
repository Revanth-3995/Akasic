"""
Query Execution Bridge and Engine Coordinator for Akasic-Hybrid.

Coordinates Parser -> Binder -> ALQP Planner -> Storage Substrate -> Vectorized Operators.
"""

from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from akasic.api.binder import validate_ast
from akasic.api.parser.grammar import BoolAnd, BoolNot, BoolOr, BoolPred
from akasic.catalog.entity_id import pack_entity_id
from akasic.catalog.schema import Catalog, ColumnDef, VectorIndexDef
from akasic.execution.operators.sip import SIPContext
from akasic.execution.strategies.strategy_runners import (
    StrategyResult,
    run_strategy_a_simd_prefilter,
    run_strategy_b_factorized_join,
    run_strategy_c_adaptive_navigation,
)
from akasic.execution.wco_join.leapfrog import LeapfrogArrayIterator, find_triangles_wco, leapfrog_intersect
from akasic.planner.alqp_v2 import ALQPv2Config, ALQPv2Planner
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
from akasic.storage.relational.store import IntegrityError, RelationalTableStore
from akasic.storage.txn.mvcc import Transaction, TransactionManager, WriteConflictError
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

        # Planner subsystems (alqp_v1 default preserves EV demo regime compatibility; alqp_v2 selectable)
        self.planner_mode: str = "alqp_v1"
        self._data_generation: int = 0
        self.cost_model = AnalyticalCostModel()
        self.ecqo_prober = ECQOMicroProber()
        self.gbdt_router = GBDTStrategyRouter(cost_model=self.cost_model)
        self.alqp_v2 = ALQPv2Planner(ALQPv2Config())
        self.recall_predictor = DeclarativeRecallPredictor()
        self.telemetry_logger = TelemetryLogger()

        # Explicit transaction tracking per session (BEGIN / COMMIT / ROLLBACK)
        self._commit_lock = threading.Lock()
        self._sessions: dict[str, dict[str, Any]] = {
            "default": {"txn": None, "undo": [], "commit_checks": []}
        }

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
                    self.relational_stores[t_name] = RelationalTableStore(t_def, buffer_manager=self.buffer_manager)

        for v_name, v_def in self.catalog.vector_indexes.items():
            if v_name not in self.vector_trees:
                self.vector_trees[v_name] = HNSWLSMTree(
                    dim=v_def.dim,
                    metric=v_def.metric,
                    M=v_def.M,
                    ef_construction=v_def.ef_construction,
                )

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

    def _get_session(self, session_id: str = "default") -> dict[str, Any]:
        if session_id not in self._sessions:
            self._sessions[session_id] = {"txn": None, "undo": [], "commit_checks": []}
        return self._sessions[session_id]

    @property
    def _explicit_txn(self) -> Transaction | None:
        return self._get_session("default")["txn"]

    @_explicit_txn.setter
    def _explicit_txn(self, val: Transaction | None) -> None:
        self._get_session("default")["txn"] = val

    @property
    def _explicit_undo(self) -> list[tuple[Any, ...]]:
        return self._get_session("default")["undo"]

    @_explicit_undo.setter
    def _explicit_undo(self, val: list[tuple[Any, ...]]) -> None:
        self._get_session("default")["undo"] = val

    def _rollback_session(self, sess: dict[str, Any]) -> Transaction | None:
        txn = sess.get("txn")
        if txn is None:
            return None
        for action in reversed(sess["undo"]):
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
                _, tbl, new_off, old_off, old_row, ts = action
                st = self.relational_stores.get(tbl)
                if st:
                    st.delete_row(new_off, commit_ts=ts)
                    st.restore_deleted_row(old_off, ts, expected_txn_id=txn.txn_id)
            elif kind == "rel_restore_deleted":
                _, tbl, off, ts = action
                st = self.relational_stores.get(tbl)
                if st:
                    st.restore_deleted_row(off, ts, expected_txn_id=txn.txn_id)
            elif kind == "vec_restore":
                _, vname, off, vec = action
                vt = self.vector_trees.get(vname)
                if vt is not None and vec is not None:
                    vt.insert(vec, entity_offset=off, lsn=self.wal_manager.current_lsn + 1)
            elif kind == "vec_restore_update":
                _, vname, old_off, new_off, vec = action
                vt = self.vector_trees.get(vname)
                if vt is not None:
                    vt.delete(new_off)
                    if vec is not None:
                        vt.insert(vec, entity_offset=old_off, lsn=self.wal_manager.current_lsn + 1)
            elif kind == "edge_delete":
                _, rel_name, edge_id, ts = action
                delta = self.graph_deltas.get(rel_name)
                if delta is not None:
                    delta.tombstone_edge(edge_id, tombstone_ts=ts)
            elif kind == "edge_restore":
                _, rel_name, edge_id, src, dst, props, ts = action
                delta = self.graph_deltas.get(rel_name)
                if delta is not None:
                    delta.unmark_tombstone(edge_id, expected_txn_id=txn.txn_id)
        for delta in self.graph_deltas.values():
            delta.abort_txn(txn.txn_id)
        for vt in self.vector_trees.values():
            vt.abort_txn(txn.txn_id)
        self.wal_manager.append(
            txn_id=txn.txn_id,
            op_type="ABORT",
            entity_id=0,
            store_tag="SYS",
            payload={},
            commit_ts=txn.snapshot_ts,
        )
        if txn.status == "ACTIVE":
            self.txn_manager.abort(txn)
        sess["txn"] = None
        sess["undo"] = []
        sess["commit_checks"] = []
        return txn

    @staticmethod
    def _stable_conflict_eid(store: RelationalTableStore, off: int, row: dict[str, Any] | None = None) -> int:
        """Compute a stable 64-bit conflict ID (PK-based if available so updates keep same lock key)."""
        t_id = store.table_def.table_id
        if row and store.table_def.primary_key:
            pk_cols = store.table_def.primary_key
            if len(pk_cols) == 1 and isinstance(row.get(pk_cols[0]), (int, np.integer)):
                return pack_entity_id(t_id, int(row[pk_cols[0]]) & 0xFFFFFFFFFFFF)
            import zlib
            pk_key = tuple(row.get(k) for k in pk_cols)
            return pack_entity_id(t_id, zlib.crc32(repr(pk_key).encode("utf-8")) & 0xFFFFFFFFFFFF)
        return pack_entity_id(t_id, off)

    def _validate_fk_on_write(
        self,
        table_name: str,
        row_vals: dict[str, Any],
        snapshot_ts: int = INF_TS,
        reader_txn_id: int = 0,
        txn: Transaction | None = None,
    ) -> None:
        t_def = self.catalog.get_table(table_name)
        if not t_def:
            return
        for col_name, col_def in t_def.columns.items():
            if not col_def.references:
                continue
            val = row_vals.get(col_name)
            if val is None:
                continue
            if "." not in col_def.references:
                continue
            parent_tbl, parent_col = col_def.references.split(".", 1)
            parent_store = self.relational_stores.get(parent_tbl)
            if parent_store is None:
                raise ValueError(
                    f"Foreign key reference '{col_def.references}' on '{table_name}.{col_name}' "
                    f"points to unknown parent table '{parent_tbl}'."
                )
            if not parent_store.has_active_key(
                parent_col, val, snapshot_ts=snapshot_ts, reader_txn_id=reader_tid if False else reader_txn_id
            ):
                raise ValueError(
                    f"Foreign key violation on '{table_name}.{col_name}': "
                    f"referenced key {parent_tbl}.{parent_col}={val!r} does not exist."
                )
            if txn is not None:
                self.txn_manager.record_ref(
                    txn, self._stable_conflict_eid(parent_store, 0, {parent_col: val})
                )

    def _validate_fk_on_delete_or_pk_update(
        self,
        table_name: str,
        old_row: dict[str, Any],
        is_delete: bool = True,
        updates: dict[str, Any] | None = None,
        snapshot_ts: int = INF_TS,
        reader_txn_id: int = 0,
    ) -> None:
        t_def = self.catalog.get_table(table_name)
        pk_cols = t_def.primary_key if t_def else []
        for child_name, child_def in self.catalog.tables_by_name.items():
            if child_def.is_relationship:
                if child_def.src_table == table_name or child_def.dst_table == table_name:
                    node_col = pk_cols[0] if pk_cols else "id"
                    old_val = old_row.get(node_col)
                    if old_val is None or not isinstance(old_val, (int, np.integer)):
                        continue
                    if not is_delete:
                        if updates is None or node_col not in updates or updates[node_col] == old_val:
                            continue
                    csr = self.graph_csrs.get(child_name)
                    delta = self.graph_deltas.get(child_name)
                    if csr is not None and delta is not None:
                        has_ref = (
                            (child_def.src_table == table_name and delta.has_outgoing_edges(
                                csr, int(old_val), snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id
                            ))
                            or (child_def.dst_table == table_name and delta.has_incoming_edges(
                                csr, int(old_val), snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id
                            ))
                        )
                        if has_ref:
                            raise ValueError(
                                f"Graph referential integrity RESTRICT violation: '{table_name}.{node_col}={old_val!r}' "
                                f"has incident edges in relationship '{child_name}'."
                            )
                continue
            child_store = self.relational_stores.get(child_name)
            if child_store is None:
                continue
            for c_name, c_def in child_def.columns.items():
                if not c_def.references or "." not in c_def.references:
                    continue
                p_tbl, p_col = c_def.references.split(".", 1)
                if p_tbl != table_name:
                    continue
                old_val = old_row.get(p_col)
                if old_val is None:
                    continue
                if not is_delete:
                    if updates is None or p_col not in updates or updates[p_col] == old_val:
                        continue
                if child_store.has_active_key(
                    c_name, old_val, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id
                ):
                    raise ValueError(
                        f"Foreign key RESTRICT violation: '{table_name}.{p_col}={old_val!r}' "
                        f"is still referenced by '{child_name}.{c_name}'."
                    )

    def execute_ast(self, ast: Any, params: dict[str, Any] | None = None, session_id: str = "default") -> QueryResult:
        params = params or {}
        start_t = time.perf_counter()
        sess = self._get_session(session_id)

        # 0. Explicit Transaction Control
        if ast.query_type == "BEGIN":
            if sess["txn"] is None:
                sess["txn"] = self.txn_manager.begin()
                sess["undo"] = []
                sess["commit_checks"] = []
                self.wal_manager.append(
                    txn_id=sess["txn"].txn_id,
                    op_type="BEGIN",
                    entity_id=0,
                    store_tag="SYS",
                    payload={},
                    commit_ts=sess["txn"].snapshot_ts,
                )
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(
                columns=["status", "txn_id", "snapshot_ts"],
                rows=[{"status": "TRANSACTION STARTED", "txn_id": sess["txn"].txn_id, "snapshot_ts": sess["txn"].snapshot_ts}],
                total_count=1,
                execution_time_ms=elapsed_ms,
            )

        if ast.query_type == "COMMIT":
            if sess["txn"] is None:
                return QueryResult(columns=["status"], rows=[{"status": "NO ACTIVE TRANSACTION"}], total_count=1, execution_time_ms=0.0)
            txn = sess["txn"]
            with self._commit_lock:
                try:
                    for chk in sess.get("commit_checks", []):
                        ckind = chk[0]
                        if ckind == "fk":
                            _, c_tbl, c_row = chk
                            self._validate_fk_on_write(c_tbl, c_row, snapshot_ts=INF_TS, reader_txn_id=txn.txn_id)
                        elif ckind == "restrict":
                            _, p_tbl, p_old, p_del, p_upd = chk
                            self._validate_fk_on_delete_or_pk_update(
                                p_tbl, p_old, is_delete=p_del, updates=p_upd, snapshot_ts=INF_TS, reader_txn_id=txn.txn_id
                            )
                        elif ckind == "edge_endpoint":
                            _, r_name, n_tbl, pk_c, n_val = chk
                            n_st = self.relational_stores.get(n_tbl)
                            if n_st is not None and not n_st.has_active_key(
                                pk_c, n_val, snapshot_ts=INF_TS, reader_txn_id=txn.txn_id
                            ):
                                raise WriteConflictError(
                                    f"Graph referential integrity conflict on '{r_name}': "
                                    f"entity {n_tbl}.{pk_c}={n_val} no longer exists."
                                )
                    commit_ts = self.txn_manager.commit(txn)
                except (WriteConflictError, ValueError, IntegrityError):
                    self._rollback_session(sess)
                    raise
                self.wal_manager.append(
                    txn_id=txn.txn_id,
                    op_type="COMMIT",
                    entity_id=0,
                    store_tag="SYS",
                    payload={},
                    commit_ts=commit_ts,
                )
                for st in self.relational_stores.values():
                    st.publish_txn(txn.txn_id, commit_ts)
                for delta in self.graph_deltas.values():
                    delta.publish_txn(txn.txn_id, commit_ts)
                for vt in self.vector_trees.values():
                    vt.publish_txn(txn.txn_id, commit_ts)
                self._data_generation += 1
                self.alqp_v2.prober.invalidate()
                sess["txn"] = None
                sess["undo"] = []
                sess["commit_checks"] = []
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(
                columns=["status", "txn_id", "commit_ts"],
                rows=[{"status": "COMMITTED", "txn_id": txn.txn_id, "commit_ts": commit_ts}],
                total_count=1,
                execution_time_ms=elapsed_ms,
            )

        if ast.query_type == "ROLLBACK":
            if sess["txn"] is None:
                return QueryResult(columns=["status"], rows=[{"status": "NO ACTIVE TRANSACTION"}], total_count=1, execution_time_ms=0.0)
            txn = self._rollback_session(sess)
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(
                columns=["status", "txn_id"],
                rows=[{"status": "ROLLED BACK", "txn_id": txn.txn_id if txn else 0}],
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
            self.relational_stores[t_def.name] = RelationalTableStore(t_def, buffer_manager=self.buffer_manager)
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["status"], rows=[{"status": f"Table {ast.table_name} created"}], total_count=1, execution_time_ms=elapsed_ms)

        # 2. DDL: CREATE REL TABLE
        if ast.query_type == "CREATE_REL_TABLE":
            if ast.table_name in self.catalog.tables_by_name:
                return QueryResult(columns=["status"], rows=[{"status": f"Relationship table {ast.table_name} already exists"}], total_count=1, execution_time_ms=0.0)
            cols = [ColumnDef(**c) for c in ast.columns_def]
            src_tbl = getattr(ast, "src_table", "Node")
            dst_tbl = getattr(ast, "dst_table", "Node")
            t_def = self.catalog.create_relationship_table(ast.table_name, src_tbl, dst_tbl, "src", "dst", cols)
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
            self.vector_trees[v_def.name] = HNSWLSMTree(
                dim=v_def.dim,
                metric=v_def.metric,
                M=v_def.M,
                ef_construction=v_def.ef_construction,
            )
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["status"], rows=[{"status": f"Vector index {ast.index_name} created"}], total_count=1, execution_time_ms=elapsed_ms)

        # 4. DML: INSERT (supports multi-row + explicit txn + $params + FK + WAL-before-write)
        if ast.query_type == "INSERT":
            validate_ast(ast, self.catalog, params=params)
            t_name = ast.table_name
            store = self.relational_stores.get(t_name)
            if not store:
                raise ValueError(f"Table '{t_name}' does not exist.")

            rows_to_insert = ast.insert_rows if getattr(ast, "insert_rows", None) else [ast.insert_values]
            is_auto = sess["txn"] is None
            txn = self.txn_manager.begin() if is_auto else sess["txn"]

            # Pre-validate all rows (constraints + intra-batch PK/UNIQUE/Composite + vectors + FK)
            prepared_rows: list[tuple[dict[str, Any], dict[str, np.ndarray]]] = []
            batch_pks: set[Any] = set()
            batch_uniques: dict[str, set[Any]] = {c: set() for c in store._unique_sets}
            batch_comp_uniques: dict[tuple[str, ...], set[tuple[Any, ...]]] = {
                ct: set() for ct in store._composite_unique_sets
            }
            try:
                for raw_row in rows_to_insert:
                    row_vals = {k: self._resolve_param(v, params) for k, v in raw_row.items()}
                    vec_overrides: dict[str, np.ndarray] = {}
                    for v_name, v_def in store.table_def.vector_indexes.items():
                        vec_val = row_vals.pop(v_def.column_name, None)
                        if vec_val is None:
                            vec_val = params.get(v_def.column_name)
                        if vec_val is not None:
                            vec_arr = np.asarray(vec_val, dtype=np.float32)
                            tree = self.vector_trees.get(v_name)
                            if tree is not None:
                                tree.memtable.index._validate_vector(vec_arr)
                            vec_overrides[v_name] = vec_arr
                    store._validate_row(row_vals)
                    if store.table_def.primary_key:
                        pk_vals = tuple(row_vals.get(k) for k in store.table_def.primary_key)
                        if pk_vals in batch_pks:
                            raise IntegrityError(f"Duplicate PRIMARY KEY {pk_vals} in multi-row INSERT.")
                        batch_pks.add(pk_vals)
                    for u_col, u_seen in batch_uniques.items():
                        u_val = row_vals.get(u_col)
                        if u_val is not None:
                            if u_val in u_seen:
                                raise IntegrityError(
                                    f"UNIQUE constraint failed for column '{t_name}.{u_col}': duplicate value '{u_val}'"
                                )
                            u_seen.add(u_val)
                    for ct, ct_seen in batch_comp_uniques.items():
                        ct_vals = tuple(row_vals.get(c) for c in ct)
                        if all(v is not None for v in ct_vals):
                            if ct_vals in ct_seen:
                                raise IntegrityError(
                                    f"UNIQUE constraint failed for columns '{t_name}.{list(ct)}': duplicate values {ct_vals}"
                                )
                            ct_seen.add(ct_vals)
                    self._validate_fk_on_write(
                        t_name,
                        row_vals,
                        snapshot_ts=(INF_TS if is_auto else txn.snapshot_ts),
                        reader_txn_id=(0 if is_auto else txn.txn_id),
                        txn=txn,
                    )
                    if not is_auto:
                        sess["commit_checks"].append(("fk", t_name, dict(row_vals)))
                    prepared_rows.append((row_vals, vec_overrides))
            except Exception:
                if is_auto:
                    self.txn_manager.abort(txn)
                raise

            t_id = store.table_def.table_id
            with self._commit_lock:
                # Re-validate uniqueness & FKs under lock before offset allocation and publication
                if is_auto:
                    for row_vals, _ in prepared_rows:
                        store._validate_row(row_vals)
                        self._validate_fk_on_write(t_name, row_vals, snapshot_ts=INF_TS, reader_txn_id=0)
                    self.txn_manager.validate_commit(txn)
                    write_ts = self.txn_manager.get_timestamp()
                else:
                    write_ts = txn.snapshot_ts

                next_off = store.total_rows
                for idx_r, (row_vals, _) in enumerate(prepared_rows):
                    off_pred = next_off + idx_r
                    self.txn_manager.record_write(txn, self._stable_conflict_eid(store, off_pred, row_vals))

                wal_vecs: list[tuple[int, int, str, np.ndarray]] = []
                # WAL-before-write: log all records before mutating in-memory stores
                try:
                    for idx_r, (row_vals, vec_overrides) in enumerate(prepared_rows):
                        off_pred = next_off + idx_r
                        eid = pack_entity_id(t_id, off_pred)

                        for v_name, v_def in store.table_def.vector_indexes.items():
                            if self.vector_trees.get(v_name) is not None:
                                vec_arr = vec_overrides.get(v_name)
                                if vec_arr is None:
                                    vec_arr = np.random.default_rng(off_pred).normal(size=v_def.dim).astype(np.float32)
                                rec_v = self.wal_manager.append(
                                    txn_id=txn.txn_id,
                                    op_type="INSERT_VEC",
                                    entity_id=eid,
                                    store_tag="VEC",
                                    payload={"index_name": v_name, "vector": vec_arr.tolist()},
                                    commit_ts=write_ts,
                                )
                                wal_vecs.append((off_pred, rec_v.lsn, v_name, vec_arr))

                        self.wal_manager.append(
                            txn_id=txn.txn_id,
                            op_type="INSERT_REL",
                            entity_id=eid,
                            store_tag="REL",
                            payload={"table": t_name, "row": row_vals},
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
                except Exception:
                    if is_auto:
                        self.txn_manager.abort(txn)
                    raise

                # Now apply in-memory mutations (tagged with owner_txn_id if explicit txn)
                owner_tid = 0 if is_auto else txn.txn_id
                inserted_out = []
                vec_by_off: dict[int, list[tuple[int, str, np.ndarray]]] = {}
                for off_p, lsn_v, v_n, v_arr in wal_vecs:
                    vec_by_off.setdefault(off_p, []).append((lsn_v, v_n, v_arr))

                for idx_r, (row_vals, _) in enumerate(prepared_rows):
                    off = store.insert(row_vals, commit_ts=write_ts, owner_txn_id=owner_tid)
                    eid = pack_entity_id(t_id, off)
                    if not is_auto:
                        sess["undo"].append(("rel_delete", t_name, off, write_ts))
                    for lsn_v, v_name, vec_arr in vec_by_off.get(next_off + idx_r, []):
                        tree = self.vector_trees.get(v_name)
                        if tree is not None:
                            tree.insert(
                                vec_arr,
                                entity_offset=off,
                                lsn=lsn_v,
                                commit_ts=write_ts,
                                owner_txn_id=owner_tid,
                            )
                            if not is_auto:
                                sess["undo"].append(("vec_delete", v_name, off))
                    inserted_out.append({"entity_id": eid, "offset": off})

                if is_auto:
                    self.txn_manager.commit(txn, commit_ts=write_ts)

            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["entity_id", "offset"], rows=inserted_out, total_count=len(inserted_out), execution_time_ms=elapsed_ms)

        # 4.5 DML: UPDATE
        if ast.query_type == "UPDATE":
            validate_ast(ast, self.catalog, params=params)
            t_name = ast.table_name
            store = self.relational_stores.get(t_name)
            if not store:
                raise ValueError(f"Table '{t_name}' does not exist.")
            preds = self._resolve_predicates(ast.predicates, params)
            updates = {k: self._resolve_param(v, params) for k, v in ast.update_values.items()}

            is_auto = sess["txn"] is None
            txn = self.txn_manager.begin() if is_auto else sess["txn"]
            reader_tid = 0 if is_auto else txn.txn_id
            snap_ts = INF_TS if is_auto else txn.snapshot_ts
            has_complex = bool(getattr(ast, "has_complex_where", False))
            scan_preds = [] if has_complex else preds
            matching_offsets, _ = store.scan(predicates=scan_preds, snapshot_ts=snap_ts, reader_txn_id=reader_tid)

            # Pre-validate FK, CHECK, NOT NULL, and intra-batch PK/UNIQUE constraints before WAL/mutation
            staged_updates: list[tuple[int, dict[str, Any]]] = []
            batch_upd_pks: set[Any] = set()
            batch_upd_uniques: dict[str, set[Any]] = {c: set() for c in store._unique_sets}
            try:
                for off_np in matching_offsets:
                    off = int(off_np)
                    old_row = store.get_row_by_offset(off, snapshot_ts=snap_ts, reader_txn_id=reader_tid)
                    if old_row is None:
                        continue
                    old_py = _py_row(old_row)
                    if has_complex and getattr(ast, "where_expr", None) is not None:
                        if self._eval_bool_expr(ast.where_expr, {t_name: (t_name, off, old_py)}, t_name, params) is not True:
                            continue
                    new_row = dict(old_py)
                    new_row.update(updates)
                    store._release_keys(old_py)
                    try:
                        store._validate_row(new_row)
                    finally:
                        store._restore_keys(old_py)
                    if store.table_def.primary_key:
                        pk_vals = tuple(new_row.get(k) for k in store.table_def.primary_key)
                        if pk_vals in batch_upd_pks:
                            raise IntegrityError(f"Duplicate PRIMARY KEY {pk_vals} in multi-row UPDATE.")
                        batch_upd_pks.add(pk_vals)
                    for u_col, u_seen in batch_upd_uniques.items():
                        u_val = new_row.get(u_col)
                        if u_val is not None:
                            if u_val in u_seen:
                                raise IntegrityError(
                                    f"UNIQUE constraint failed for column '{t_name}.{u_col}': duplicate value '{u_val}'"
                                )
                            u_seen.add(u_val)
                    self._validate_fk_on_write(t_name, updates, snapshot_ts=snap_ts, reader_txn_id=reader_tid, txn=txn)
                    self._validate_fk_on_delete_or_pk_update(
                        t_name, old_py, is_delete=False, updates=updates, snapshot_ts=snap_ts, reader_txn_id=reader_tid
                    )
                    if not is_auto:
                        sess["commit_checks"].append(("fk", t_name, dict(new_row)))
                        sess["commit_checks"].append(("restrict", t_name, dict(old_py), False, dict(updates)))
                    staged_updates.append((off, old_py))
            except Exception:
                if is_auto:
                    self.txn_manager.abort(txn)
                raise

            with self._commit_lock:
                for off, old_py in staged_updates:
                    self.txn_manager.record_write(txn, self._stable_conflict_eid(store, off, old_py))

                if is_auto:
                    try:
                        for _, old_py in staged_updates:
                            self._validate_fk_on_write(t_name, updates, snapshot_ts=INF_TS, reader_txn_id=0)
                            self._validate_fk_on_delete_or_pk_update(
                                t_name, old_py, is_delete=False, updates=updates, snapshot_ts=INF_TS, reader_txn_id=0
                            )
                        self.txn_manager.validate_commit(txn)
                        write_ts = self.txn_manager.get_timestamp()
                    except Exception:
                        self.txn_manager.abort(txn)
                        raise
                else:
                    write_ts = txn.snapshot_ts

                # WAL-before-write
                wal_vec_updates: dict[int, list[tuple[str, np.ndarray, int]]] = {}
                try:
                    for off, old_py in staged_updates:
                        eid = pack_entity_id(store.table_def.table_id, off)
                        self.wal_manager.append(
                            txn_id=txn.txn_id,
                            op_type="UPDATE_REL",
                            entity_id=eid,
                            store_tag="REL",
                            payload={"table": t_name, "offset": off, "updates": updates},
                            commit_ts=write_ts,
                        )
                        for v_name in store.table_def.vector_indexes:
                            tree = self.vector_trees.get(v_name)
                            if tree is not None:
                                vec = self._find_vector_for_offset(tree, off)
                                if vec is not None:
                                    self.wal_manager.append(
                                        txn_id=txn.txn_id,
                                        op_type="DELETE_VEC",
                                        entity_id=eid,
                                        store_tag="VEC",
                                        payload={"index_name": v_name, "offset": off},
                                        commit_ts=write_ts,
                                    )
                                    rec_iv = self.wal_manager.append(
                                        txn_id=txn.txn_id,
                                        op_type="INSERT_VEC",
                                        entity_id=eid,
                                        store_tag="VEC",
                                        payload={"index_name": v_name, "vector": vec.tolist()},
                                        commit_ts=write_ts,
                                    )
                                    wal_vec_updates.setdefault(off, []).append((v_name, vec, rec_iv.lsn))

                    if is_auto and staged_updates:
                        self.wal_manager.append(
                            txn_id=txn.txn_id,
                            op_type="COMMIT",
                            entity_id=0,
                            store_tag="SYS",
                            payload={},
                            commit_ts=write_ts,
                        )
                except Exception:
                    if is_auto:
                        self.txn_manager.abort(txn)
                    raise

                updated_count = 0
                for off, old_py in staged_updates:
                    new_off = store.update_row(off, updates, commit_ts=write_ts, owner_txn_id=reader_tid)
                    if new_off is not None:
                        updated_count += 1
                        if not is_auto:
                            sess["undo"].append(("rel_restore", t_name, new_off, off, old_py, write_ts))
                        for v_name, vec, lsn_iv in wal_vec_updates.get(off, []):
                            tree = self.vector_trees.get(v_name)
                            if tree is not None:
                                tree.delete(off, tombstone_ts=write_ts, tombstone_txn_id=reader_tid)
                                tree.insert(
                                    vec,
                                    entity_offset=new_off,
                                    lsn=lsn_iv,
                                    commit_ts=write_ts,
                                    owner_txn_id=reader_tid,
                                )
                                if not is_auto:
                                    sess["undo"].append(("vec_restore_update", v_name, off, new_off, vec))

                if is_auto:
                    self.txn_manager.commit(txn, commit_ts=write_ts)

            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["updated_rows", "commit_ts"], rows=[{"updated_rows": updated_count, "commit_ts": write_ts}], total_count=1, execution_time_ms=elapsed_ms)

        # 4.6 DML: DELETE
        if ast.query_type == "DELETE":
            validate_ast(ast, self.catalog, params=params)
            t_name = ast.table_name
            store = self.relational_stores.get(t_name)
            if not store:
                raise ValueError(f"Table '{t_name}' does not exist.")
            preds = self._resolve_predicates(ast.predicates, params)
            is_auto = sess["txn"] is None
            txn = self.txn_manager.begin() if is_auto else sess["txn"]
            reader_tid = 0 if is_auto else txn.txn_id
            snap_ts = INF_TS if is_auto else txn.snapshot_ts
            has_complex = bool(getattr(ast, "has_complex_where", False))
            scan_preds = [] if has_complex else preds
            matching_offsets, _ = store.scan(predicates=scan_preds, snapshot_ts=snap_ts, reader_txn_id=reader_tid)

            staged_deletes: list[tuple[int, dict[str, Any]]] = []
            try:
                for off_np in matching_offsets:
                    off = int(off_np)
                    old_row = store.get_row_by_offset(off, snapshot_ts=snap_ts, reader_txn_id=reader_tid)
                    if old_row is None:
                        continue
                    old_py = _py_row(old_row)
                    if has_complex and getattr(ast, "where_expr", None) is not None:
                        if self._eval_bool_expr(ast.where_expr, {t_name: (t_name, off, old_py)}, t_name, params) is not True:
                            continue
                    self._validate_fk_on_delete_or_pk_update(
                        t_name, old_py, is_delete=True, snapshot_ts=snap_ts, reader_txn_id=reader_tid
                    )
                    if not is_auto:
                        sess["commit_checks"].append(("restrict", t_name, dict(old_py), True, None))
                    staged_deletes.append((off, old_py))
            except Exception:
                if is_auto:
                    self.txn_manager.abort(txn)
                raise

            with self._commit_lock:
                for off, old_py in staged_deletes:
                    self.txn_manager.record_write(txn, self._stable_conflict_eid(store, off, old_py))

                if is_auto:
                    try:
                        for _, old_py in staged_deletes:
                            self._validate_fk_on_delete_or_pk_update(
                                t_name, old_py, is_delete=True, snapshot_ts=INF_TS, reader_txn_id=0
                            )
                        self.txn_manager.validate_commit(txn)
                        write_ts = self.txn_manager.get_timestamp()
                    except Exception:
                        self.txn_manager.abort(txn)
                        raise
                else:
                    write_ts = txn.snapshot_ts

                # WAL-before-write
                vec_to_restore: dict[int, list[tuple[str, np.ndarray]]] = {}
                try:
                    for off, old_py in staged_deletes:
                        eid = pack_entity_id(store.table_def.table_id, off)
                        self.wal_manager.append(
                            txn_id=txn.txn_id,
                            op_type="DELETE_REL",
                            entity_id=eid,
                            store_tag="REL",
                            payload={"table": t_name, "offset": off},
                            commit_ts=write_ts,
                        )
                        for v_name in store.table_def.vector_indexes:
                            tree = self.vector_trees.get(v_name)
                            if tree is not None:
                                vec = self._find_vector_for_offset(tree, off)
                                if vec is not None:
                                    self.wal_manager.append(
                                        txn_id=txn.txn_id,
                                        op_type="DELETE_VEC",
                                        entity_id=eid,
                                        store_tag="VEC",
                                        payload={"index_name": v_name, "offset": off},
                                        commit_ts=write_ts,
                                    )
                                    vec_to_restore.setdefault(off, []).append((v_name, vec))

                    if is_auto and staged_deletes:
                        self.wal_manager.append(
                            txn_id=txn.txn_id,
                            op_type="COMMIT",
                            entity_id=0,
                            store_tag="SYS",
                            payload={},
                            commit_ts=write_ts,
                        )
                except Exception:
                    if is_auto:
                        self.txn_manager.abort(txn)
                    raise

                deleted_count = 0
                for off, _ in staged_deletes:
                    if store.delete_row(off, commit_ts=write_ts, tombstone_txn_id=reader_tid):
                        deleted_count += 1
                        if not is_auto:
                            sess["undo"].append(("rel_restore_deleted", t_name, off, write_ts))
                        for v_name, vec in vec_to_restore.get(off, []):
                            tree = self.vector_trees.get(v_name)
                            if tree is not None and tree.delete(off, tombstone_ts=write_ts, tombstone_txn_id=reader_tid):
                                if not is_auto:
                                    sess["undo"].append(("vec_restore", v_name, off, vec))

                if is_auto:
                    self.txn_manager.commit(txn, commit_ts=write_ts)

            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["deleted_rows", "commit_ts"], rows=[{"deleted_rows": deleted_count, "commit_ts": write_ts}], total_count=1, execution_time_ms=elapsed_ms)

        # 4.7 DML: INSERT EDGE
        if ast.query_type == "INSERT_EDGE":
            validate_ast(ast, self.catalog, params=params)
            rel_name = ast.table_name
            rel_def = self.catalog.get_table(rel_name)
            csr = self.graph_csrs.get(rel_name)
            delta = self.graph_deltas.get(rel_name)
            if csr is None or delta is None or rel_def is None:
                raise ValueError(f"Relationship table '{rel_name}' does not exist.")
            raw_src = self._resolve_param(ast.edge_src, params)
            raw_dst = self._resolve_param(ast.edge_dst, params)
            if raw_src is None or raw_dst is None:
                raise ValueError("Graph edge endpoints (src, dst) cannot be NULL.")
            src = int(raw_src)
            dst = int(raw_dst)
            props = {k: self._resolve_param(v, params) for k, v in ast.edge_props.items()}

            is_auto = sess["txn"] is None
            txn = self.txn_manager.begin() if is_auto else sess["txn"]
            owner_tid = 0 if is_auto else txn.txn_id
            snap_ts = INF_TS if is_auto else txn.snapshot_ts

            # Graph Referential Integrity: verify src and dst entities exist and are visible
            try:
                for role, node_val, tbl_name in (("src", src, rel_def.src_table), ("dst", dst, rel_def.dst_table)):
                    if tbl_name != "Node" and tbl_name in self.relational_stores:
                        n_store = self.relational_stores[tbl_name]
                        n_def = self.catalog.get_table(tbl_name)
                        pk_col = n_def.primary_key[0] if (n_def and n_def.primary_key) else "id"
                        if not n_store.has_active_key(pk_col, node_val, snapshot_ts=snap_ts, reader_txn_id=owner_tid):
                            raise ValueError(
                                f"Graph referential integrity violation on '{rel_name}': "
                                f"{role} entity {tbl_name}.{pk_col}={node_val} does not exist or is not visible."
                            )
                        self.txn_manager.record_ref(txn, self._stable_conflict_eid(n_store, 0, {pk_col: node_val}))
                        if not is_auto:
                            sess["commit_checks"].append(("edge_endpoint", rel_name, tbl_name, pk_col, node_val))
            except Exception:
                if is_auto:
                    self.txn_manager.abort(txn)
                raise

            with self._commit_lock:
                edge_id = len(csr.edge_ids) + len(delta.edges) + 1
                t_id = rel_def.table_id
                eid = pack_entity_id(t_id, edge_id)
                self.txn_manager.record_write(txn, eid)
                if is_auto:
                    try:
                        for role, node_val, tbl_name in (("src", src, rel_def.src_table), ("dst", dst, rel_def.dst_table)):
                            if tbl_name != "Node" and tbl_name in self.relational_stores:
                                n_store = self.relational_stores[tbl_name]
                                n_def = self.catalog.get_table(tbl_name)
                                pk_col = n_def.primary_key[0] if (n_def and n_def.primary_key) else "id"
                                if not n_store.has_active_key(pk_col, node_val, snapshot_ts=INF_TS, reader_txn_id=0):
                                    raise ValueError(
                                        f"Graph referential integrity violation on '{rel_name}': "
                                        f"{role} entity {tbl_name}.{pk_col}={node_val} does not exist or is not visible."
                                    )
                        self.txn_manager.validate_commit(txn)
                        write_ts = self.txn_manager.get_timestamp()
                    except Exception:
                        self.txn_manager.abort(txn)
                        raise
                else:
                    write_ts = txn.snapshot_ts

                try:
                    self.wal_manager.append(
                        txn_id=txn.txn_id,
                        op_type="INSERT_EDGE",
                        entity_id=eid,
                        store_tag="GRAPH",
                        payload={"rel_table": rel_name, "edge_id": edge_id, "src": src, "dst": dst, "props": props},
                        commit_ts=write_ts,
                    )
                    if is_auto:
                        self.wal_manager.append(txn_id=txn.txn_id, op_type="COMMIT", entity_id=0, store_tag="SYS", payload={}, commit_ts=write_ts)
                except Exception:
                    if is_auto:
                        self.txn_manager.abort(txn)
                    raise

                delta.insert_edge(edge_id=edge_id, src=src, dst=dst, props=props, commit_ts=write_ts, owner_txn_id=owner_tid)
                if not is_auto:
                    sess["undo"].append(("edge_delete", rel_name, edge_id, write_ts))
                if is_auto:
                    self.txn_manager.commit(txn, commit_ts=write_ts)
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["edge_id", "src", "dst"], rows=[{"edge_id": edge_id, "src": src, "dst": dst}], total_count=1, execution_time_ms=elapsed_ms)

        # 4.8 DML: DELETE EDGE
        if ast.query_type == "DELETE_EDGE":
            validate_ast(ast, self.catalog, params=params)
            rel_name = ast.table_name
            csr = self.graph_csrs.get(rel_name)
            delta = self.graph_deltas.get(rel_name)
            if delta is None:
                raise ValueError(f"Relationship table '{rel_name}' does not exist.")
            preds = self._resolve_predicates(ast.predicates, params)
            src_f = next((v for c, op, v, _ in preds if c == "src" and op == "="), None)
            dst_f = next((v for c, op, v, _ in preds if c == "dst" and op == "="), None)
            is_auto = sess["txn"] is None
            txn = self.txn_manager.begin() if is_auto else sess["txn"]
            owner_tid = 0 if is_auto else txn.txn_id
            snap_ts = INF_TS if is_auto else txn.snapshot_ts

            matching_targets: list[tuple[int, int, int, dict[str, Any]]] = []
            for e in delta.edges:
                if (
                    delta.is_edge_visible(e, snapshot_ts=snap_ts, reader_txn_id=owner_tid)
                    and (src_f is None or e.src == int(src_f))
                    and (dst_f is None or e.dst == int(dst_f))
                ):
                    matching_targets.append((e.edge_id, e.src, e.dst, e.props))
            if csr is not None:
                for u in range(csr.num_nodes):
                    if src_f is not None and u != int(src_f):
                        continue
                    s_ptr = csr.fwd_indptr[u]
                    e_ptr = csr.fwd_indptr[u + 1]
                    s_eids = csr.edge_ids[s_ptr:e_ptr] if len(csr.edge_ids) > 0 else np.arange(s_ptr, e_ptr)
                    for idx_c, v in enumerate(csr.fwd_indices[s_ptr:e_ptr]):
                        v_int = int(v)
                        if dst_f is not None and v_int != int(dst_f):
                            continue
                        eid_int = int(s_eids[idx_c])
                        if not delta._is_csr_edge_tombstoned(delta.csr_tombstones.get(eid_int), snap_ts, owner_tid):
                            matching_targets.append((eid_int, u, v_int, {}))

            t_id = self.catalog.get_table(rel_name).table_id
            with self._commit_lock:
                for eid_int, _, _, _ in matching_targets:
                    self.txn_manager.record_write(txn, pack_entity_id(t_id, eid_int))
                if is_auto:
                    self.txn_manager.validate_commit(txn)
                    write_ts = self.txn_manager.get_timestamp()
                else:
                    write_ts = txn.snapshot_ts
                try:
                    for eid_int, _, _, _ in matching_targets:
                        self.wal_manager.append(
                            txn_id=txn.txn_id,
                            op_type="DELETE_EDGE",
                            entity_id=pack_entity_id(t_id, eid_int),
                            store_tag="GRAPH",
                            payload={"rel_table": rel_name, "edge_id": eid_int},
                            commit_ts=write_ts,
                        )
                    if is_auto and matching_targets:
                        self.wal_manager.append(txn_id=txn.txn_id, op_type="COMMIT", entity_id=0, store_tag="SYS", payload={}, commit_ts=write_ts)
                except Exception:
                    if is_auto:
                        self.txn_manager.abort(txn)
                    raise
                for eid_int, u, v_int, props in matching_targets:
                    delta.tombstone_edge(eid_int, tombstone_ts=write_ts, tombstone_txn_id=owner_tid)
                    if not is_auto:
                        sess["undo"].append(("edge_restore", rel_name, eid_int, u, v_int, props, write_ts))
                if is_auto:
                    self.txn_manager.commit(txn, commit_ts=write_ts)
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["deleted_edges"], rows=[{"deleted_edges": len(matching_targets)}], total_count=1, execution_time_ms=elapsed_ms)

        # 4.9 Cypher Triangle MATCH via WCO Leapfrog Triejoin
        if ast.query_type == "MATCH_TRIANGLES":
            validate_ast(ast, self.catalog, params=params)
            rel_name = ast.triangle_rel or ast.table_name
            csr = self.graph_csrs.get(rel_name)
            delta = self.graph_deltas.get(rel_name)
            if csr is None:
                raise ValueError(f"Relationship table '{rel_name}' does not exist.")
            reader_tid = sess["txn"].txn_id if sess["txn"] is not None else 0
            snap_ts = sess["txn"].snapshot_ts if sess["txn"] is not None else INF_TS
            eff_csr = delta.snapshot_csr(csr, snapshot_ts=snap_ts, reader_txn_id=reader_tid) if delta is not None else csr
            wco_t0 = time.perf_counter()
            triangles: list[tuple[int, int, int]] = []
            adj_out = {u: np.sort(eff_csr.out_neighbors(u)) for u in range(eff_csr.num_nodes)}
            adj_in = {u: np.sort(eff_csr.in_neighbors(u)) for u in range(eff_csr.num_nodes)}
            for a in range(eff_csr.num_nodes):
                in_a = adj_in[a]
                if len(in_a) == 0:
                    continue
                for b in adj_out[a]:
                    b_int = int(b)
                    if b_int <= a:
                        continue
                    cs = leapfrog_intersect([LeapfrogArrayIterator(adj_out[b_int]), LeapfrogArrayIterator(in_a)])
                    for c in cs:
                        c_int = int(c)
                        if c_int > a:
                            triangles.append((a, b_int, c_int))
            wco_ms = (time.perf_counter() - wco_t0) * 1000.0
            total_ms = (time.perf_counter() - start_t) * 1000.0
            proj_str = ast.projections[0] if ast.projections else "count(*)"
            if "count" in proj_str.lower():
                cols = ["triangle_count"]
                rows = [{"triangle_count": len(triangles)}]
            else:
                cols = ["a", "b", "c"]
                rows = [{"a": a, "b": b, "c": c} for a, b, c in triangles]
            return QueryResult(
                columns=cols,
                rows=rows,
                total_count=len(rows),
                execution_time_ms=total_ms,
                metadata={
                    "telemetry": {
                        "query_id": self.telemetry_logger.next_query_id(),
                        "query_type": "WCO_TRIANGLES",
                        "chosen_strategy": "WCO_LEAPFROG",
                        "strategy_reason": "Cyclic triangle MATCH routed to Leapfrog Triejoin",
                        "planning_time_ms": round(max(0.0, total_ms - wco_ms), 4),
                        "execution_time_ms": round(wco_ms, 4),
                        "total_time_ms": round(total_ms, 4),
                        "result_count": len(rows),
                        "plan_stages": [
                            {"stage": 1, "operator": "WCO_LeapfrogTriejoin", "target": rel_name, "input_rows": eff_csr.num_nodes, "output_rows": len(triangles), "duration_ms": round(wco_ms, 4), "measured": True}
                        ],
                    }
                },
            )

        # 5. Hybrid SELECT Query
        if ast.query_type == "SELECT":
            validate_ast(ast, self.catalog, params=params)
            reader_tid = sess["txn"].txn_id if sess["txn"] is not None else 0
            sess_snap_ts = sess["txn"].snapshot_ts if sess["txn"] is not None else None
            return self._execute_select(ast, params, start_t, reader_txn_id=reader_tid, session_snapshot_ts=sess_snap_ts)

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

        preds_by_alias: dict[str, list[tuple[str, str, Any, Any | None]]] = {t: [] for t in self.relational_stores}
        q_preds = getattr(ast, "qualified_predicates", None)
        if q_preds:
            for item in q_preds:
                alias, col, op, val, high = item
                val = self._resolve_param(val, params)
                high = self._resolve_param(high, params)
                target_key = alias or (ast.alias or ast.table_name)
                preds_by_alias.setdefault(target_key, []).append((col, op, val, high))
        else:
            for col, op, val, high in ast.predicates:
                val = self._resolve_param(val, params)
                high = self._resolve_param(high, params)
                preds_by_alias.setdefault(ast.alias or ast.table_name, []).append((col, op, val, high))

        return alias_to_table, preds_by_alias

    def _scan_table_rows(
        self,
        table_name: str,
        predicates: list[tuple[str, str, Any, Any | None]],
        snapshot_ts: int,
        spatial_preds: list[dict[str, Any]] | None = None,
        reader_txn_id: int = 0,
        stats_out: dict[str, Any] | None = None,
    ) -> list[tuple[int, dict[str, Any]]]:
        store = self.relational_stores.get(table_name)
        if not store:
            raise ValueError(f"Table '{table_name}' does not exist.")
        offsets, _ = store.scan(predicates=predicates, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id)
        if stats_out is not None:
            stats_out["rows_scanned"] = stats_out.get("rows_scanned", 0) + int(store.stats.get("rows_scanned", 0))
            if store.stats.get("used_index"):
                stats_out["used_index"] = True
        results: list[tuple[int, dict[str, Any]]] = []
        for off_np in offsets:
            off = int(off_np)
            row = store.get_row_by_offset(off, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id)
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

    def _eval_bool_expr(self, expr: Any, ctx: dict[str, Any], default_alias: str, params: dict[str, Any]) -> bool | None:
        if expr is None:
            return True
        if isinstance(expr, BoolAnd):
            lv = self._eval_bool_expr(expr.left, ctx, default_alias, params)
            if lv is False:
                return False
            rv = self._eval_bool_expr(expr.right, ctx, default_alias, params)
            if rv is False:
                return False
            if lv is None or rv is None:
                return None
            return True
        if isinstance(expr, BoolOr):
            lv = self._eval_bool_expr(expr.left, ctx, default_alias, params)
            if lv is True:
                return True
            rv = self._eval_bool_expr(expr.right, ctx, default_alias, params)
            if rv is True:
                return True
            if lv is None or rv is None:
                return None
            return False
        if isinstance(expr, BoolNot):
            iv = self._eval_bool_expr(expr.expr, ctx, default_alias, params)
            if iv is None:
                return None
            return not iv
        if isinstance(expr, BoolPred):
            target_alias = expr.alias or default_alias
            entry = ctx.get(target_alias)
            row_val = entry[2].get(expr.col) if entry else None
            op = expr.op
            if op == "IS NULL":
                return row_val is None
            if op == "IS NOT NULL":
                return row_val is not None
            val = self._resolve_param(expr.val, params)
            high = self._resolve_param(expr.high, params)
            if op == "IN":
                items = list(val) if isinstance(val, (list, tuple, set)) else []
                if len(items) == 0:
                    return False
                if row_val is None:
                    return None
                has_null = False
                for item in items:
                    if item is None:
                        has_null = True
                    elif row_val == item:
                        return True
                return None if has_null else False
            if row_val is None:
                return None
            if op == "BETWEEN":
                lo_cmp = None if val is None else (row_val >= val)
                hi_cmp = None if high is None else (row_val <= high)
                if lo_cmp is False or hi_cmp is False:
                    return False
                if lo_cmp is None or hi_cmp is None:
                    return None
                return True
            if val is None:
                return None
            if op == "=":
                return row_val == val
            if op == "!=":
                return row_val != val
            if op == "<":
                return row_val < val
            if op == "<=":
                return row_val <= val
            if op == ">":
                return row_val > val
            if op == ">=":
                return row_val >= val
            if op == "LIKE_PREFIX":
                return str(row_val).startswith(str(val))
        return True

    def _execute_joins(
        self,
        ast: Any,
        params: dict[str, Any],
        primary_rows: list[tuple[int, dict[str, Any]]],
        preds_by_table: dict[str, list[tuple[str, str, Any, Any | None]]],
        snapshot_ts: int,
        reader_txn_id: int = 0,
        scan_stats_acc: dict[str, Any] | None = None,
        graph_stats_acc: dict[str, int] | None = None,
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

                dst_by_id: dict[Any, tuple[int, dict[str, Any]]] = {}
                if dst_table and dst_table in self.relational_stores:
                    dst_preds = [] if getattr(ast, "has_complex_where", False) else preds_by_table.get(dst_alias, preds_by_table.get(dst_table, []))
                    dst_rows = self._scan_table_rows(dst_table, dst_preds, snapshot_ts, reader_txn_id=reader_txn_id, stats_out=scan_stats_acc)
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

                    # Precomputed 1-hop bipartite reachability only for CAN_REACH; general multi-hop BFS for all other graphs
                    is_bipartite_rel = pat.rel_type == "CAN_REACH"
                    if is_bipartite_rel:
                        if delta is not None:
                            nbrs, props_list, _ = delta.out_neighbors(
                                csr, start_node, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id
                            )
                        else:
                            nbrs = csr.out_neighbors(start_node)
                            start_ptr = csr.fwd_indptr[start_node] if start_node < csr.num_nodes else 0
                            props_list = [{k: arr[start_ptr + i] for k, arr in csr.edge_properties.items()} for i in range(len(nbrs))]
                        if graph_stats_acc is not None:
                            graph_stats_acc["edges"] = graph_stats_acc.get("edges", 0) + len(nbrs)
                            graph_stats_acc["nodes"] = graph_stats_acc.get("nodes", 0) + 1 + len(nbrs)
                        reached: dict[int, int] = {}
                        for idx_n, nbr in enumerate(nbrs):
                            p = props_list[idx_n] if idx_n < len(props_list) else {}
                            h_val = int(_py_scalar(p.get("hops", 1)))
                            if pat.min_hops <= h_val <= pat.max_hops:
                                reached[int(nbr)] = h_val
                    else:
                        bfs_map = bfs_k_hop(
                            csr, delta, start_nodes=[start_node], max_hops=pat.max_hops,
                            snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id
                        )
                        if graph_stats_acc is not None:
                            graph_stats_acc["nodes"] = graph_stats_acc.get("nodes", 0) + len(bfs_map)
                            graph_stats_acc["edges"] = graph_stats_acc.get("edges", 0) + max(0, len(bfs_map) - 1)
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

            elif j_type in ("equi", "left"):
                j_tbl = j["table"]
                j_alias = j["alias"]
                l_alias, l_col = j["left_alias"], j["left_col"]
                r_alias, r_col = j["right_alias"], j["right_col"]

                j_preds = (
                    []
                    if (j_type == "left" or getattr(ast, "has_complex_where", False))
                    else preds_by_table.get(j_alias, preds_by_table.get(j_tbl, []))
                )
                j_rows = self._scan_table_rows(j_tbl, j_preds, snapshot_ts, reader_txn_id=reader_txn_id, stats_out=scan_stats_acc)
                # Build hash table indexed by join key on j_tbl
                key_on_j = l_col if l_alias in (j_alias, j_tbl) else r_col
                ctx_alias = r_alias if l_alias in (j_alias, j_tbl) else l_alias
                key_on_ctx = r_col if l_alias in (j_alias, j_tbl) else l_col

                ht: dict[Any, list[tuple[int, dict[str, Any]]]] = {}
                for j_off, j_r in j_rows:
                    ht.setdefault(j_r.get(key_on_j), []).append((j_off, j_r))

                null_j_row: dict[str, Any] = {}
                if j_type == "left" and j_tbl in self.relational_stores:
                    null_j_row = {col: None for col in self.relational_stores[j_tbl].table_def.columns}

                extra_on_expr = j.get("extra_on_expr")
                new_contexts = []
                for ctx in contexts:
                    src_entry = ctx.get(ctx_alias)
                    if not src_entry:
                        continue
                    val = src_entry[2].get(key_on_ctx)
                    matches = ht.get(val, []) if val is not None else []
                    matched_any = False
                    for j_off, j_r in matches:
                        n_ctx = dict(ctx)
                        n_ctx[j_alias] = (j_tbl, j_off, j_r)
                        n_ctx[j_tbl] = (j_tbl, j_off, j_r)
                        if extra_on_expr is not None:
                            if self._eval_bool_expr(extra_on_expr, n_ctx, j_alias, params) is not True:
                                continue
                        new_contexts.append(n_ctx)
                        matched_any = True
                    if not matched_any and j_type == "left":
                        n_ctx = dict(ctx)
                        n_ctx[j_alias] = (j_tbl, -1, dict(null_j_row))
                        n_ctx[j_tbl] = (j_tbl, -1, dict(null_j_row))
                        new_contexts.append(n_ctx)
                contexts = new_contexts

            elif j_type in ("cross", "left_cross"):
                j_tbl = j["table"]
                j_alias = j["alias"]
                j_preds = (
                    []
                    if (j_type == "left_cross" or getattr(ast, "has_complex_where", False))
                    else preds_by_table.get(j_alias, preds_by_table.get(j_tbl, []))
                )
                j_rows = self._scan_table_rows(j_tbl, j_preds, snapshot_ts, reader_txn_id=reader_txn_id, stats_out=scan_stats_acc)
                extra_on_expr = j.get("extra_on_expr")
                null_j_row: dict[str, Any] = {}
                if j_type == "left_cross" and j_tbl in self.relational_stores:
                    null_j_row = {col: None for col in self.relational_stores[j_tbl].table_def.columns}
                new_contexts = []
                for ctx in contexts:
                    matched_any = False
                    for j_off, j_r in j_rows:
                        n_ctx = dict(ctx)
                        n_ctx[j_alias] = (j_tbl, j_off, j_r)
                        n_ctx[j_tbl] = (j_tbl, j_off, j_r)
                        if extra_on_expr is not None:
                            if self._eval_bool_expr(extra_on_expr, n_ctx, j_alias, params) is not True:
                                continue
                        new_contexts.append(n_ctx)
                        matched_any = True
                    if not matched_any and j_type == "left_cross":
                        n_ctx = dict(ctx)
                        n_ctx[j_alias] = (j_tbl, -1, dict(null_j_row))
                        n_ctx[j_tbl] = (j_tbl, -1, dict(null_j_row))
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

    def _execute_select(
        self,
        ast: Any,
        params: dict[str, Any],
        start_t: float,
        reader_txn_id: int = 0,
        session_snapshot_ts: int | None = None,
    ) -> QueryResult:
        plan_t0 = time.perf_counter()
        snapshot_ts = (
            ast.snapshot_ts
            if getattr(ast, "snapshot_ts", None) is not None
            else (session_snapshot_ts if session_snapshot_ts is not None else INF_TS)
        )
        table_store = self.relational_stores.get(ast.table_name)
        if not table_store:
            raise ValueError(f"Table '{ast.table_name}' does not exist.")

        p_alias = ast.alias or ast.table_name
        alias_to_table, preds_by_table = self._build_alias_and_preds(ast, params)
        has_complex_where = bool(getattr(ast, "has_complex_where", False))
        primary_preds = [] if has_complex_where else preds_by_table.get(p_alias, preds_by_table.get(ast.table_name, []))

        scan_stats_acc: dict[str, Any] = {"rows_scanned": 0, "used_index": False}
        graph_stats_acc: dict[str, int] = {"nodes": 0, "edges": 0}

        # Primary relational + spatial scan
        scan_t0 = time.perf_counter()
        primary_rows = self._scan_table_rows(
            ast.table_name,
            primary_preds,
            snapshot_ts=snapshot_ts,
            spatial_preds=ast.spatial_predicates,
            reader_txn_id=reader_txn_id,
            stats_out=scan_stats_acc,
        )
        scan_ms = (time.perf_counter() - scan_t0) * 1000.0
        total_primary_rows = max(1, table_store.active_row_count(snapshot_ts, reader_txn_id=reader_txn_id))
        sigma_g = compute_global_selectivity(len(primary_rows), total_primary_rows)

        # Execute real graph + relational joins
        join_t0 = time.perf_counter()
        has_joins = bool(getattr(ast, "joins", [])) or ast.graph_pattern is not None
        contexts = self._execute_joins(
            ast,
            params,
            primary_rows,
            preds_by_table,
            snapshot_ts,
            reader_txn_id=reader_txn_id,
            scan_stats_acc=scan_stats_acc,
            graph_stats_acc=graph_stats_acc,
        )
        has_left_join = any(j.get("type") in ("left", "left_cross") for j in getattr(ast, "joins", []))
        if (has_complex_where or has_left_join) and getattr(ast, "where_expr", None) is not None:
            p_alias = ast.alias or ast.table_name
            contexts = [c for c in contexts if self._eval_bool_expr(ast.where_expr, c, p_alias, params) is True]
        join_ms = (time.perf_counter() - join_t0) * 1000.0

        # Detect whether vector ranking is actually requested
        has_vector_order = ast.order_by_vector_col is not None and (
            ast.order_by_param is not None or getattr(ast, "order_by_text", None) is not None
        )
        # Also detect SELECT distance(...) without ORDER BY (e.g. WHERE distance(...) or projection)
        dist_proj = next((p for p in ast.projections if "distance(" in p.lower() and "dijkstra_distance(" not in p.lower()), None)

        if not has_vector_order and dist_proj is None:
            # --- MODE 1: EXACT RELATIONAL / GRAPH / DIJKSTRA / AGGREGATION ---
            plan_ms = max(0.0, (time.perf_counter() - plan_t0) * 1000.0 - scan_ms - join_ms)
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

            mode1_stages = [
                {
                    "stage": 1,
                    "operator": "ColumnarScan",
                    "target": ast.table_name,
                    "input_rows": total_primary_rows,
                    "output_rows": len(primary_rows),
                    "duration_ms": round(scan_ms, 4),
                    "measured": True,
                }
            ]
            if has_joins:
                mode1_stages.append({
                    "stage": 2,
                    "operator": "GraphCSRTraverse" if ast.graph_pattern else "HashJoin",
                    "target": ast.graph_pattern.rel_type if ast.graph_pattern else "join",
                    "input_rows": len(primary_rows),
                    "output_rows": len(contexts),
                    "duration_ms": round(join_ms, 4),
                    "measured": True,
                })

            # Check GROUP BY or aggregates
            is_agg = bool(getattr(ast, "group_by", [])) or any(
                re.search(r"\b(COUNT|SUM|AVG|MIN|MAX)\s*\(", p, re.IGNORECASE) for p in ast.projections
            )
            if is_agg:
                agg_t0 = time.perf_counter()
                rows_out, col_names = self._execute_aggregates(ast, contexts)
                # Apply HAVING predicates if present (3-valued logic)
                if getattr(ast, "having_expr", None) is not None:
                    filtered_agg = []
                    for row_a in rows_out:
                        # Map case-insensitive keys so HAVING matches aggregate expressions cleanly
                        agg_row = dict(row_a)
                        for k_a, v_a in row_a.items():
                            agg_row.setdefault(k_a.lower(), v_a)
                        if self._eval_bool_expr(ast.having_expr, {"_agg": ("_agg", 0, agg_row)}, "_agg", params) is True:
                            filtered_agg.append(row_a)
                    rows_out = filtered_agg
                elif getattr(ast, "having_predicates", None):
                    filtered_agg = []
                    for row_a in rows_out:
                        ok_h = True
                        for h_expr, h_op, h_val in ast.having_predicates:
                            h_val_res = self._resolve_param(h_val, params)
                            cand_v = row_a.get(h_expr)
                            if cand_v is None:
                                for k_a, v_a in row_a.items():
                                    if k_a.lower() == h_expr.lower():
                                        cand_v = v_a
                                        break
                            if cand_v is None or h_val_res is None:
                                ok_h = False
                                break
                            if h_op == "=" and not (cand_v == h_val_res): ok_h = False
                            elif h_op == "!=" and not (cand_v != h_val_res): ok_h = False
                            elif h_op == "<" and not (cand_v < h_val_res): ok_h = False
                            elif h_op == "<=" and not (cand_v <= h_val_res): ok_h = False
                            elif h_op == ">" and not (cand_v > h_val_res): ok_h = False
                            elif h_op == ">=" and not (cand_v >= h_val_res): ok_h = False
                        if ok_h:
                            filtered_agg.append(row_a)
                    rows_out = filtered_agg
                if getattr(ast, "offset_k", 0) > 0:
                    rows_out = rows_out[ast.offset_k:]
                if ast.has_explicit_limit:
                    rows_out = rows_out[:ast.limit_k]
                agg_ms = (time.perf_counter() - agg_t0) * 1000.0
                total_exec_ms = (time.perf_counter() - start_t) * 1000.0
                plan_rec.actual_latency_ms = total_exec_ms
                plan_rec.distance_computations = 0
                plan_rec.nodes_visited = graph_stats_acc["nodes"]
                self.telemetry_logger.record_plan(plan_rec)
                explain_str = TelemetryLogger.format_explain(plan_rec, analyze=ast.is_explain_analyze) if ast.is_explain else None
                mode1_stages.append({
                    "stage": len(mode1_stages) + 1,
                    "operator": "HashAggregate",
                    "target": ",".join(getattr(ast, "group_by", []) or []) or "global",
                    "input_rows": len(contexts),
                    "output_rows": len(rows_out),
                    "duration_ms": round(agg_ms, 4),
                    "measured": True,
                })
                return QueryResult(
                    columns=col_names,
                    rows=rows_out,
                    total_count=len(rows_out),
                    execution_time_ms=total_exec_ms,
                    plan_record=plan_rec,
                    explain_output=explain_str,
                    metadata={
                        "telemetry": {
                            "query_id": qid,
                            "query_type": "AGGREGATE",
                            "chosen_strategy": "A",
                            "strategy_reason": "Exact relational/aggregate execution (no vector ranking)",
                            "sigma_g": round(sigma_g, 6),
                            "sigma_l_hat": None,
                            "gls": None,
                            "probe_sample_count": 0,
                            "probe_overhead_ms": 0.0,
                            "rows_scanned": scan_stats_acc["rows_scanned"],
                            "used_secondary_index": scan_stats_acc["used_index"],
                            "candidate_count": len(contexts),
                            "graph_nodes_visited": graph_stats_acc["nodes"],
                            "graph_edges_traversed": graph_stats_acc["edges"],
                            "hnsw_nodes_visited": 0,
                            "distance_computations": 0,
                            "buffer_hits": self.buffer_manager.stats["page_hits"],
                            "buffer_misses": self.buffer_manager.stats["page_misses"],
                            "buffer_hit_rate": round(self.buffer_manager.hit_rate, 4),
                            "target_recall": None,
                            "ef_search": None,
                            "planning_time_ms": round(plan_ms, 4),
                            "execution_time_ms": round(max(0.0, total_exec_ms - plan_ms), 4),
                            "total_time_ms": round(total_exec_ms, 4),
                            "result_count": len(rows_out),
                            "index_info": {"relational_table": ast.table_name},
                            "plan_stages": mode1_stages,
                        }
                    },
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
                                csr, delta, int(src_val), int(dst_val),
                                weight_prop=w_prop, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id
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
                hydrated_rows.append((self._project_context_row(ast, ctx, extra), ctx))

            # Optional DISTINCT
            just_rows = [r for r, _ in hydrated_rows]
            col_names = self._resolve_projection_col_names(ast, just_rows)
            if getattr(ast, "distinct", False) and hydrated_rows:
                seen_keys: set[tuple[Any, ...]] = set()
                deduped = []
                for r, c in hydrated_rows:
                    k_tup = tuple(r.get(cn) for cn in col_names)
                    if k_tup not in seen_keys:
                        seen_keys.add(k_tup)
                        deduped.append((r, c))
                hydrated_rows = deduped

            def _order_key_val(pair: tuple[dict[str, Any], dict[str, Any]], fk: str, oc: str, oa: str | None):
                r, c = pair
                if fk in r:
                    v = r[fk]
                elif oc in r:
                    v = r[oc]
                else:
                    v = self._resolve_field_from_ctx(f"{oa}.{oc}" if oa else oc, c, p_alias)
                return (v is not None, 0 if v is None else v)

            # Optional SQL multi-column ORDER BY
            if getattr(ast, "order_by_cols", None) and hydrated_rows:
                for o_alias, o_col, o_asc in reversed(ast.order_by_cols):
                    full_k = f"{o_alias}.{o_col}" if o_alias else o_col
                    hydrated_rows.sort(
                        key=lambda pair, fk=full_k, oc=o_col, oa=o_alias: _order_key_val(pair, fk, oc, oa),
                        reverse=not o_asc,
                    )
            elif ast.order_by_col and hydrated_rows:
                ocol = ast.order_by_col
                hydrated_rows.sort(
                    key=lambda pair: _order_key_val(pair, ocol, ocol, None),
                    reverse=not ast.order_by_asc,
                )

            hydrated_rows = [r for r, _ in hydrated_rows]

            if getattr(ast, "offset_k", 0) > 0:
                hydrated_rows = hydrated_rows[ast.offset_k:]
            if ast.has_explicit_limit:
                hydrated_rows = hydrated_rows[:ast.limit_k]

            col_names = self._resolve_projection_col_names(ast, hydrated_rows)
            total_exec_ms = (time.perf_counter() - start_t) * 1000.0
            plan_rec.actual_latency_ms = total_exec_ms
            plan_rec.distance_computations = 0
            plan_rec.nodes_visited = graph_stats_acc["nodes"]
            self.telemetry_logger.record_plan(plan_rec)
            explain_str = TelemetryLogger.format_explain(plan_rec, analyze=ast.is_explain_analyze) if ast.is_explain else None

            return QueryResult(
                columns=col_names,
                rows=hydrated_rows,
                total_count=len(hydrated_rows),
                execution_time_ms=total_exec_ms,
                plan_record=plan_rec,
                explain_output=explain_str,
                metadata={
                    "routes": dijk_meta if dijk_meta else [],
                    "telemetry": {
                        "query_id": qid,
                        "query_type": "GRAPH_DIJKSTRA" if dijk_meta else ("GRAPH" if ast.graph_pattern else "RELATIONAL"),
                        "chosen_strategy": "A",
                        "strategy_reason": "Exact relational/graph execution (no vector ranking)",
                        "sigma_g": round(sigma_g, 6),
                        "sigma_l_hat": None,
                        "gls": None,
                        "probe_sample_count": 0,
                        "probe_overhead_ms": 0.0,
                        "rows_scanned": scan_stats_acc["rows_scanned"],
                        "used_secondary_index": scan_stats_acc["used_index"],
                        "candidate_count": len(contexts),
                        "graph_nodes_visited": graph_stats_acc["nodes"],
                        "graph_edges_traversed": graph_stats_acc["edges"],
                        "hnsw_nodes_visited": 0,
                        "distance_computations": 0,
                        "buffer_hits": self.buffer_manager.stats["page_hits"],
                        "buffer_misses": self.buffer_manager.stats["page_misses"],
                        "buffer_hit_rate": round(self.buffer_manager.hit_rate, 4),
                        "target_recall": None,
                        "ef_search": None,
                        "planning_time_ms": round(plan_ms, 4),
                        "execution_time_ms": round(max(0.0, total_exec_ms - plan_ms), 4),
                        "total_time_ms": round(total_exec_ms, 4),
                        "result_count": len(hydrated_rows),
                        "index_info": {"relational_table": ast.table_name, "graph_rel": ast.graph_pattern.rel_type if ast.graph_pattern else None},
                        "plan_stages": mode1_stages,
                    },
                },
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
        target_total_rows = max(1, target_store.active_row_count(snapshot_ts, reader_txn_id=reader_txn_id))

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

        # Declarative Recall beam width + Sideways Information Passing (SIP)
        ef_search = self.recall_predictor.predict_initial_ef(ast.target_recall, k=ast.limit_k, dim=dim)
        hops = ast.graph_pattern.max_hops if ast.graph_pattern else 0
        target_store_preds = preds_by_table.get(vec_key_alias, preds_by_table.get(vec_table_name, []))
        hw_snap = BufferManager.calibrate_hardware_state()

        v2_dec = None
        if self.planner_mode == "alqp_v2":
            v2_dec = self.alqp_v2.plan(
                vector_tree=target_vec_tree,
                table_store=target_store,
                query_vector=query_vec,
                predicates=target_store_preds,
                total_objects=target_total_rows,
                candidate_count=len(valid_vec_offsets),
                dim=dim,
                M=target_vdef.M if target_vdef else 16,
                ef_search=ef_search,
                k=ast.limit_k,
                target_recall=ast.target_recall,
                snapshot_ts=snapshot_ts,
                reader_txn_id=reader_txn_id,
                db_id=str(self.data_dir),
                table_name=vec_table_name,
                index_name=target_vdef.name if target_vdef else "default",
                generation=self._data_generation,
            )
            chosen_strategy = v2_dec.chosen_strategy
            sigma_l_hat = v2_dec.sigma_l_hat
            ci_w = v2_dec.ci_width
            probe_ms = v2_dec.probe_duration_ms
            gls = v2_dec.gls
            router_conf = v2_dec.confidence
            fb_used = v2_dec.fallback_used
            cost_dict_out = {k_s: c_v.total_cost_ms for k_s, c_v in v2_dec.costs.items()}
            sampled_cnt = v2_dec.probe_sampled_count
        else:
            if target_vec_tree is not None and (len(target_vec_tree.memtable) > 0 or len(target_vec_tree.segments) > 0):
                probe_res: ProbeResult = self.ecqo_prober.probe(
                    vector_tree=target_vec_tree,
                    table_store=target_store,
                    query_vector=query_vec,
                    predicates=target_store_preds,
                    snapshot_ts=snapshot_ts,
                    reader_txn_id=reader_txn_id,
                )
                sigma_l_hat = probe_res.sigma_l_hat if target_store_preds else joined_sigma_g
                ci_w = probe_res.confidence_width
                probe_ms = probe_res.overhead_ms
                sampled_cnt = probe_res.sampled_nodes
            else:
                sigma_l_hat = joined_sigma_g
                ci_w = 0.05
                probe_ms = 0.0
                sampled_cnt = 0

            gls = compute_gls(sigma_l_hat, joined_sigma_g)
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
            router_conf = routing_dec.confidence
            fb_used = routing_dec.fallback_to_cost_model
            _, cost_estimates = self.cost_model.choose_best_strategy(
                total_objects=target_total_rows,
                num_predicate_cols=max(1, len(ast.predicates)),
                sigma_g=joined_sigma_g,
                sigma_l_hat=sigma_l_hat,
                gls=gls,
                k=ast.limit_k,
            )
            cost_dict_out = {k_s: c_v.total_cost for k_s, c_v in cost_estimates.items()}

        plan_ms = max(0.0, (time.perf_counter() - plan_t0) * 1000.0 - scan_ms - join_ms)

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
            router_confidence=router_conf,
            fallback_used=fb_used,
            planning_time_ms=plan_ms,
            probe_overhead_ms=probe_ms,
            cost_estimates=cost_dict_out,
            hardware_snapshot=hw_snap,
        )

        pre_valid = valid_vec_offsets if (has_joins or has_complex_where or ast.spatial_predicates or snapshot_ts != INF_TS) else None
        sip_ctx = SIPContext.from_array(np.array(sorted(valid_vec_offsets), dtype=np.int64)) if pre_valid is not None else None
        effective_k = ast.limit_k + getattr(ast, "offset_k", 0)

        strat_res: StrategyResult
        has_vectors = target_vec_tree is not None and (len(target_vec_tree.memtable) > 0 or len(target_vec_tree.segments) > 0)
        if has_vectors and valid_vec_offsets:
            if chosen_strategy == "A":
                strat_res = run_strategy_a_simd_prefilter(
                    table_store=target_store,
                    vector_tree=target_vec_tree,
                    query_vector=query_vec,
                    predicates=target_store_preds,
                    k=effective_k,
                    metric=target_vdef.metric if target_vdef else "cosine",
                    snapshot_ts=snapshot_ts,
                    precomputed_valid_offsets=pre_valid,
                    sip_context=sip_ctx,
                    reader_txn_id=reader_txn_id,
                )
            elif chosen_strategy == "C":
                strat_res = run_strategy_c_adaptive_navigation(
                    table_store=target_store,
                    vector_tree=target_vec_tree,
                    query_vector=query_vec,
                    predicates=target_store_preds,
                    k=effective_k,
                    ef_search=ef_search,
                    snapshot_ts=snapshot_ts,
                    precomputed_valid_offsets=pre_valid,
                    recall_predictor=(self.recall_predictor if self.planner_mode == "alqp_v2" else None),
                    target_recall=ast.target_recall,
                    sip_context=sip_ctx,
                    reader_txn_id=reader_txn_id,
                )
            else:
                strat_res = run_strategy_b_factorized_join(
                    table_store=target_store,
                    vector_tree=target_vec_tree,
                    query_vector=query_vec,
                    predicates=target_store_preds,
                    k=effective_k,
                    ef_search=ef_search,
                    snapshot_ts=snapshot_ts,
                    precomputed_valid_offsets=pre_valid,
                    recall_predictor=self.recall_predictor,
                    target_recall=ast.target_recall,
                    sip_context=sip_ctx,
                    reader_txn_id=reader_txn_id,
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
        if v2_dec is not None and has_vectors and valid_vec_offsets:
            self.alqp_v2.record_execution_feedback(
                chosen_strategy,
                cost_dict_out.get(chosen_strategy, 1.0),
                strat_res.latency_ms,
            )
        plan_rec.actual_latency_ms = total_exec_ms
        plan_rec.distance_computations = strat_res.distance_computations
        plan_rec.nodes_visited = strat_res.nodes_visited
        self.telemetry_logger.record_plan(plan_rec)

        rows: list[dict[str, Any]] = []
        route_meta: list[dict[str, Any]] = []
        for dist, off in strat_res.results:
            ctx = context_by_vec_off.get(int(off))
            if ctx is None:
                row_d = _py_row(target_store.get_row_by_offset(int(off), snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id) or {"id": int(off)})
                ctx = {vec_key_alias: (vec_table_name, int(off), row_d)}
            extra = {"_distance": round(float(dist), 4)}
            rows.append(self._project_context_row(ast, ctx, extra))

        if getattr(ast, "offset_k", 0) > 0:
            rows = rows[ast.offset_k:]
        if ast.has_explicit_limit:
            rows = rows[:ast.limit_k]

        col_names = self._resolve_projection_col_names(ast, rows)
        explain_str = TelemetryLogger.format_explain(plan_rec, analyze=ast.is_explain_analyze) if ast.is_explain else None

        hybrid_stages = [
            {
                "stage": 1,
                "operator": "ColumnarScan",
                "target": ast.table_name,
                "input_rows": total_primary_rows,
                "output_rows": len(primary_rows),
                "duration_ms": round(scan_ms, 4),
                "measured": True,
            },
        ]
        if has_joins:
            hybrid_stages.append({
                "stage": len(hybrid_stages) + 1,
                "operator": "GraphCSRTraverse" if ast.graph_pattern else "HashJoin",
                "target": ast.graph_pattern.rel_type if ast.graph_pattern else "join",
                "input_rows": len(primary_rows),
                "output_rows": len(contexts),
                "duration_ms": round(join_ms, 4),
                "measured": True,
            })
        hybrid_stages.append({
            "stage": len(hybrid_stages) + 1,
            "operator": "ECQOMicroProbe",
            "target": target_vdef.name if target_vdef else "vector_index",
            "input_rows": target_total_rows,
            "output_rows": len(valid_vec_offsets),
            "duration_ms": round(probe_ms, 4),
            "measured": True,
        })
        hybrid_stages.append({
            "stage": len(hybrid_stages) + 1,
            "operator": f"VectorStrategy_{chosen_strategy}",
            "target": target_vdef.name if target_vdef else "vector_index",
            "input_rows": len(valid_vec_offsets),
            "output_rows": len(rows),
            "duration_ms": round(strat_res.latency_ms, 4),
            "measured": True,
        })

        return QueryResult(
            columns=col_names,
            rows=rows,
            total_count=len(rows),
            execution_time_ms=total_exec_ms,
            plan_record=plan_rec,
            explain_output=explain_str,
            metadata={
                "ef_search": ef_search,
                "strategy": chosen_strategy,
                "routes": route_meta,
                "telemetry": {
                    "query_id": qid,
                    "query_type": "HYBRID_3_MODEL" if ast.graph_pattern else ("HYBRID_REL_VEC" if target_store_preds or has_joins else "VECTOR_ANN"),
                    "planner_version": v2_dec.planner_version if v2_dec is not None else "alqp_v1",
                    "chosen_strategy": chosen_strategy,
                    "strategy_reason": (
                        v2_dec.human_explanation
                        if v2_dec is not None
                        else (
                            f"{'Cost-model fallback' if fb_used else 'Learned router'} "
                            f"(conf={router_conf:.2f}, gls={gls:.2f})"
                        )
                    ),
                    "probe_performed": v2_dec.probe_performed if v2_dec is not None else (sampled_cnt > 0),
                    "probe_reason": v2_dec.probe_reason if v2_dec is not None else "ecqo_v1_unconditional",
                    "cache_status": v2_dec.cache_status if v2_dec is not None else "UNAVAILABLE",
                    "confidence": round(router_conf, 4),
                    "fallback_used": fb_used,
                    "fallback_reason": v2_dec.fallback_reason if v2_dec is not None else ("cost_model_fallback" if fb_used else "learned_router"),
                    "cost_estimates": {k_s: round(v_s, 4) for k_s, v_s in cost_dict_out.items()},
                    "sigma_g": round(joined_sigma_g, 6),
                    "sigma_l_hat": round(sigma_l_hat, 6),
                    "gls": round(gls, 4),
                    "probe_sample_count": sampled_cnt,
                    "probe_overhead_ms": round(probe_ms, 4),
                    "rows_scanned": scan_stats_acc["rows_scanned"],
                    "used_secondary_index": scan_stats_acc["used_index"],
                    "candidate_count": len(valid_vec_offsets),
                    "graph_nodes_visited": graph_stats_acc["nodes"],
                    "graph_edges_traversed": graph_stats_acc["edges"],
                    "hnsw_nodes_visited": strat_res.nodes_visited,
                    "distance_computations": strat_res.distance_computations,
                    "buffer_hits": self.buffer_manager.stats["page_hits"],
                    "buffer_misses": self.buffer_manager.stats["page_misses"],
                    "buffer_hit_rate": round(self.buffer_manager.hit_rate, 4),
                    "target_recall": ast.target_recall,
                    "ef_search": ef_search,
                    "planning_time_ms": round(plan_ms, 4),
                    "execution_time_ms": round(max(0.0, total_exec_ms - plan_ms), 4),
                    "total_time_ms": round(total_exec_ms, 4),
                    "result_count": len(rows),
                    "index_info": {
                        "vector_index": target_vdef.name if target_vdef else None,
                        "dim": dim,
                        "metric": target_vdef.metric if target_vdef else None,
                        "M": target_vdef.M if target_vdef else None,
                        "ef_construction": target_vdef.ef_construction if target_vdef else None,
                    },
                    "plan_stages": hybrid_stages,
                },
            },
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
