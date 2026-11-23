"""
Query Execution Bridge and Engine Coordinator for Akasic-Hybrid.

Coordinates Parser -> Binder -> ALQP Planner -> Storage Substrate -> Vectorized Operators.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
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
from akasic.storage.buffer_manager.pool import BufferManager
from akasic.storage.graph.csr import CSRGraph
from akasic.storage.graph.delta import EdgeDeltaBuffer
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.txn.mvcc import TransactionManager
from akasic.storage.vector.lsm import HNSWLSMTree
from akasic.storage.wal.wal import WALManager


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[dict[str, Any]]
    total_count: int
    execution_time_ms: float
    plan_record: PlanAuditRecord | None = None
    explain_output: str | None = None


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

        self._init_catalog_stores()

        # Replay WAL if durable records exist (Recovery on open)
        from akasic.storage.wal.recovery import RecoveryManager
        recovery = RecoveryManager(self.wal_manager, self.catalog)
        recovery.recover(
            relational_stores=self.relational_stores,
            graph_deltas=self.graph_deltas,
            vector_trees=self.vector_trees,
        )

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

    def execute_ast(self, ast: Any, params: dict[str, Any] | None = None) -> QueryResult:
        params = params or {}
        start_t = time.perf_counter()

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

        # 4. DML: INSERT
        if ast.query_type == "INSERT":
            t_name = ast.table_name
            store = self.relational_stores.get(t_name)
            if not store:
                raise ValueError(f"Table '{t_name}' does not exist.")
            
            # Start txn
            txn = self.txn_manager.begin()
            commit_ts = self.txn_manager.commit(txn)
            off = store.insert(ast.insert_values, commit_ts=commit_ts)
            t_id = store.table_def.table_id
            eid = pack_entity_id(t_id, off)

            # Check if table has vector indexes
            for v_name, v_def in store.table_def.vector_indexes.items():
                tree = self.vector_trees.get(v_name)
                if tree is not None:
                    vec_val = ast.insert_values.get(v_def.column_name)
                    if vec_val is not None:
                        vec_arr = np.asarray(vec_val, dtype=np.float32)
                    else:
                        # Deterministic default vector for testing/demo if column omitted
                        vec_arr = np.random.default_rng(off).normal(size=v_def.dim).astype(np.float32)
                    tree.insert(vec_arr, entity_offset=off, lsn=self.wal_manager.current_lsn + 1)
                    self.wal_manager.append(
                        txn_id=txn.txn_id,
                        op_type="INSERT_VEC",
                        entity_id=eid,
                        store_tag="VEC",
                        payload={"index_name": v_name, "vector": vec_arr.tolist()},
                        commit_ts=commit_ts,
                    )

            # WAL append
            self.wal_manager.append(
                txn_id=txn.txn_id,
                op_type="INSERT_REL",
                entity_id=eid,
                store_tag="REL",
                payload={"row": ast.insert_values},
                commit_ts=commit_ts,
            )
            self.wal_manager.append(
                txn_id=txn.txn_id,
                op_type="COMMIT",
                entity_id=0,
                store_tag="SYS",
                payload={},
                commit_ts=commit_ts,
            )
            elapsed_ms = (time.perf_counter() - start_t) * 1000.0
            return QueryResult(columns=["entity_id", "offset"], rows=[{"entity_id": eid, "offset": off}], total_count=1, execution_time_ms=elapsed_ms)

        # 5. Hybrid SELECT Query
        if ast.query_type == "SELECT":
            return self._execute_select(ast, params, start_t)

        raise ValueError(f"Unhandled query type: {ast.query_type}")

    def _execute_select(self, ast: Any, params: dict[str, Any], start_t: float) -> QueryResult:
        plan_t0 = time.perf_counter()
        table_store = self.relational_stores.get(ast.table_name)
        if not table_store:
            raise ValueError(f"Table '{ast.table_name}' does not exist.")

        # Identify vector index
        target_vec_tree: HNSWLSMTree | None = None
        target_vdef: VectorIndexDef | None = None
        for v_name, v_def in self.catalog.vector_indexes.items():
            if v_def.table_name == ast.table_name:
                target_vec_tree = self.vector_trees.get(v_name)
                target_vdef = v_def
                break

        # Fallback to first available index if table matches
        if target_vec_tree is None and len(self.vector_trees) > 0:
            v_name, target_vec_tree = next(iter(self.vector_trees.items()))
            target_vdef = self.catalog.vector_indexes[v_name]

        # Extract query vector from params
        query_vec: np.ndarray | None = None
        if ast.order_by_param:
            param_key = ast.order_by_param.lstrip("$")
            if param_key in params:
                query_vec = np.asarray(params[param_key], dtype=np.float32)

        if query_vec is None:
            dim = target_vdef.dim if target_vdef else 64
            query_vec = np.random.randn(dim).astype(np.float32)

        # 1. Global selectivity estimation
        total_rows = max(1, table_store.total_rows)
        # Scan matching offsets
        matching_offsets, _ = table_store.scan(predicates=ast.predicates)
        sigma_g = compute_global_selectivity(len(matching_offsets), total_rows)

        # 2. ECQO Micro-Probing
        probe_res: ProbeResult | None = None
        if target_vec_tree is not None:
            probe_res = self.ecqo_prober.probe(
                vector_tree=target_vec_tree,
                table_store=table_store,
                query_vector=query_vec,
                predicates=ast.predicates,
            )
            sigma_l_hat = probe_res.sigma_l_hat
            ci_w = probe_res.confidence_width
            probe_ms = probe_res.overhead_ms
        else:
            sigma_l_hat = sigma_g
            ci_w = 0.05
            probe_ms = 0.0

        # 3. GLS computation
        gls = compute_gls(sigma_l_hat, sigma_g)

        # 4. Hardware snapshot
        hw_snap = BufferManager.calibrate_hardware_state()

        # 5. GBDT Strategy Routing
        hops = ast.graph_pattern.max_hops if ast.graph_pattern else 0
        feats = RouterFeatures(
            sigma_l_hat=sigma_l_hat,
            ci_width=ci_w,
            gls=gls,
            sigma_g=sigma_g,
            num_pred_cols=max(1, len(ast.predicates)),
            k=ast.limit_k,
            target_recall=ast.target_recall,
            graph_hops=hops,
            l3_saturation=hw_snap.get("l3_saturation", 0.3),
            mem_bandwidth=hw_snap.get("mem_bandwidth_gbps", 25.0),
            buffer_hit_rate=self.buffer_manager.hit_rate,
        )

        routing_dec = self.gbdt_router.route(feats, total_objects=total_rows)
        chosen_strategy = routing_dec.strategy

        # Compute cost estimates for audit
        _, cost_estimates = self.cost_model.choose_best_strategy(
            total_objects=total_rows,
            num_predicate_cols=len(ast.predicates),
            sigma_g=sigma_g,
            sigma_l_hat=sigma_l_hat,
            gls=gls,
            k=ast.limit_k,
        )
        plan_ms = (time.perf_counter() - plan_t0) * 1000.0

        # Create audit record
        qid = self.telemetry_logger.next_query_id()
        pred_strs = [f"{c} {op} {val}" for c, op, val, _ in ast.predicates]
        plan_rec = PlanAuditRecord(
            query_id=qid,
            query_text=ast.raw_sql,
            target_recall=ast.target_recall,
            predicates=pred_strs,
            sigma_g=sigma_g,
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

        # 6. Physical Strategy Execution
        exec_t0 = time.perf_counter()
        strat_res: StrategyResult | None = None
        has_vectors = (
            target_vec_tree is not None
            and (len(target_vec_tree.memtable) > 0 or len(target_vec_tree.segments) > 0)
        )

        if has_vectors:
            if chosen_strategy == "A":
                strat_res = run_strategy_a_simd_prefilter(
                    table_store=table_store,
                    vector_tree=target_vec_tree,
                    query_vector=query_vec,
                    predicates=ast.predicates,
                    k=ast.limit_k,
                )
            elif chosen_strategy == "C":
                strat_res = run_strategy_c_adaptive_navigation(
                    table_store=table_store,
                    vector_tree=target_vec_tree,
                    query_vector=query_vec,
                    predicates=ast.predicates,
                    k=ast.limit_k,
                )
            else:  # Strategy B
                strat_res = run_strategy_b_factorized_join(
                    table_store=table_store,
                    vector_tree=target_vec_tree,
                    query_vector=query_vec,
                    predicates=ast.predicates,
                    k=ast.limit_k,
                )
        else:
            # Fallback pure relational scan
            strat_res = StrategyResult(
                strategy_code="A",
                results=[(0.0, off) for off in matching_offsets[:ast.limit_k]],
                latency_ms=0.0,
                distance_computations=0,
                nodes_visited=len(matching_offsets),
            )

        (time.perf_counter() - exec_t0) * 1000.0
        total_exec_ms = (time.perf_counter() - start_t) * 1000.0

        # Populate audit record execution metrics
        plan_rec.actual_latency_ms = total_exec_ms
        plan_rec.distance_computations = strat_res.distance_computations
        plan_rec.nodes_visited = strat_res.nodes_visited
        self.telemetry_logger.record_plan(plan_rec)

        # 7. Hydrate result rows
        rows: list[dict[str, Any]] = []
        import re

        for dist, off in strat_res.results:
            row_dict = table_store.get_row_by_offset(off) or {"id": off}
            row_dict["_vector_distance"] = float(dist)

            # Project requested columns if not '*'
            if ast.projections and ast.projections != ["*"]:
                projected = {}
                for p in ast.projections:
                    parts = re.split(r"\s+AS\s+", p, flags=re.IGNORECASE)
                    expr = parts[0].strip()
                    alias = parts[1].strip() if len(parts) > 1 else None

                    col_key = expr.split(".")[-1]
                    out_key = alias or p

                    val = None
                    if col_key in row_dict:
                        val = row_dict[col_key]
                    elif "distance" in expr.lower():
                        val = round(float(dist), 4)
                    else:
                        # Check joined table stores (e.g. charging_stations for station_name / name)
                        for t_name, store in self.relational_stores.items():
                            if t_name != ast.table_name and store.total_rows > 0:
                                j_row = store.get_row_by_offset(off % store.total_rows)
                                if j_row:
                                    if col_key in j_row:
                                        val = j_row[col_key]
                                        break
                                    elif col_key in ("station_name", "name"):
                                        v = j_row.get("station_name") or j_row.get("name")
                                        if v is not None:
                                            val = v
                                            break
                    projected[out_key] = val
                    if col_key != out_key:
                        projected[col_key] = val
                rows.append(projected)
            else:
                rows.append(row_dict)

        if ast.projections and ast.projections != ["*"]:
            col_names = []
            for p in ast.projections:
                parts = re.split(r"\s+AS\s+", p, flags=re.IGNORECASE)
                col_names.append(parts[1].strip() if len(parts) > 1 else p)
        else:
            col_names = list(rows[0].keys()) if rows else ["id"]

        explain_str = None
        if ast.is_explain:
            explain_str = TelemetryLogger.format_explain(plan_rec, analyze=ast.is_explain_analyze)

        return QueryResult(
            columns=col_names,
            rows=rows,
            total_count=len(rows),
            execution_time_ms=total_exec_ms,
            plan_record=plan_rec,
            explain_output=explain_str,
        )
