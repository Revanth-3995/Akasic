"""
Disposable diagnostic script for Phase 1 Query & ALQP Audit.
Traces 10 workflows against a temporary tiny EV workload DB and saves
structured traces to AKASIC_PHASE_1_AUDIT/evidence/query_traces/traces.json.
"""

from __future__ import annotations

import json
import sys
import tempfile
import traceback
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np

from akasic.api.parser.grammar import HybridParser
from akasic.api.scenarios.predictive_safety import execute_predictive_safety_pipeline
from akasic.datagen.ev_workload import generate_ev_workload


def safe_serialize(obj):
    if hasattr(obj, "item"):
        return obj.item()
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, Path):
        return str(obj)
    return str(obj)


def run_query_trace(conn, parser: HybridParser, name: str, sql: str, params: dict | None = None) -> dict:
    entry: dict = {"workflow": name, "sql": sql, "params": {k: (f"<vec dim={len(v)}>" if isinstance(v, (list, np.ndarray)) else v) for k, v in (params or {}).items()}}
    try:
        ast = parser.parse(sql)
        entry["parsed_ast"] = {
            "query_type": ast.query_type,
            "is_explain": ast.is_explain,
            "is_explain_analyze": ast.is_explain_analyze,
            "table_name": ast.table_name,
            "alias": ast.alias,
            "projections": ast.projections,
            "predicates": ast.predicates,
            "qualified_predicates": ast.qualified_predicates,
            "spatial_predicates": ast.spatial_predicates,
            "graph_pattern": asdict(ast.graph_pattern) if ast.graph_pattern else None,
            "joins": [
                {k: (asdict(v) if hasattr(v, "__dataclass_fields__") else v) for k, v in j.items()}
                for j in ast.joins
            ],
            "group_by": ast.group_by,
            "order_by_vector_col": ast.order_by_vector_col,
            "order_by_param": ast.order_by_param,
            "order_by_text": ast.order_by_text,
            "order_by_col": ast.order_by_col,
            "limit_k": ast.limit_k,
            "has_explicit_limit": ast.has_explicit_limit,
            "target_recall": ast.target_recall,
            "snapshot_ts": ast.snapshot_ts,
        }
        res = conn.execute(sql, params=params)
        entry["status"] = "ok"
        entry["columns"] = res.columns
        entry["total_count"] = res.total_count
        entry["execution_time_ms"] = round(res.execution_time_ms, 4)
        entry["sample_rows"] = res.rows[:3]
        entry["metadata"] = res.metadata
        if res.plan_record:
            pr = res.plan_record
            entry["plan_record"] = {
                "query_id": pr.query_id,
                "target_recall": pr.target_recall,
                "sigma_g": pr.sigma_g,
                "sigma_l_hat": pr.sigma_l_hat,
                "confidence_width": pr.confidence_width,
                "gls": pr.gls,
                "chosen_strategy": pr.chosen_strategy,
                "router_confidence": pr.router_confidence,
                "fallback_used": pr.fallback_used,
                "planning_time_ms": round(pr.planning_time_ms, 4),
                "probe_overhead_ms": round(pr.probe_overhead_ms, 4),
                "cost_estimates": {k: round(v, 3) for k, v in pr.cost_estimates.items()},
                "actual_latency_ms": round(pr.actual_latency_ms, 4) if pr.actual_latency_ms is not None else None,
                "distance_computations": pr.distance_computations,
                "nodes_visited": pr.nodes_visited,
            }
        entry["explain_output"] = res.explain_output
    except Exception as exc:
        entry["status"] = "error"
        entry["error_type"] = type(exc).__name__
        entry["error_message"] = str(exc)
        entry["traceback"] = traceback.format_exc().splitlines()[-3:]
    return entry


def main():
    parser = HybridParser()
    q_vec = (np.ones(64, dtype=np.float32) / np.sqrt(64.0)).tolist()
    traces = []

    with tempfile.TemporaryDirectory() as tmpdir:
        conn = generate_ev_workload(preset="tiny", output_dir=tmpdir, random_seed=42)

        # 1. Pure Relational
        traces.append(run_query_trace(
            conn, parser, "1_pure_relational",
            "EXPLAIN ANALYZE SELECT v.id, v.model, v.battery_health_pct FROM vehicles v WHERE v.battery_health_pct > 50 AND v.status = 'AVAILABLE' ORDER BY v.battery_health_pct DESC LIMIT 5;"
        ))

        # 2. Pure Graph
        traces.append(run_query_trace(
            conn, parser, "2_pure_graph",
            "EXPLAIN ANALYZE SELECT v.id, cs.name, cs.capacity_kw FROM vehicles v MATCH (v)-[:CAN_REACH*1..2]->(cs:charging_stations) LIMIT 5;"
        ))

        # 3. Pure Vector
        traces.append(run_query_trace(
            conn, parser, "3_pure_vector",
            "EXPLAIN ANALYZE SELECT v.id, v.model, distance(v.embedding, $q) AS dist FROM vehicles v ORDER BY distance(v.embedding, $q) LIMIT 5;",
            params={"q": q_vec},
        ))

        # 4. Relational + Vector
        traces.append(run_query_trace(
            conn, parser, "4_relational_plus_vector",
            "EXPLAIN ANALYZE SELECT v.id, v.status, v.battery_health_pct, distance(v.embedding, $q) AS dist FROM vehicles v WHERE v.battery_health_pct > 40 ORDER BY distance(v.embedding, $q) LIMIT 5;",
            params={"q": q_vec},
        ))

        # 5. Graph + Vector
        traces.append(run_query_trace(
            conn, parser, "5_graph_plus_vector",
            "EXPLAIN ANALYZE SELECT v.id, cs.name, distance(v.embedding, $q) AS dist FROM vehicles v MATCH (v)-[:CAN_REACH*1..2]->(cs:charging_stations) ORDER BY distance(v.embedding, $q) LIMIT 5;",
            params={"q": q_vec},
        ))

        # 6. 3-Model Hybrid (Relational + Spatial + Graph + Vector)
        traces.append(run_query_trace(
            conn, parser, "6_three_model_hybrid",
            "EXPLAIN ANALYZE SELECT v.id, v.model, cs.name, distance(v.embedding, $q) AS dist FROM vehicles v MATCH (v)-[:CAN_REACH*1..2]->(cs:charging_stations) WHERE v.battery_health_pct > 30 AND WITHIN_RADIUS(12.9716, 77.5946, 50000) ORDER BY distance(v.embedding, $q) LIMIT 5 WITH RECALL 0.95;",
            params={"q": q_vec},
        ))

        # 7. Predictive Safety
        try:
            ps_res = execute_predictive_safety_pipeline(conn)
            traces.append({
                "workflow": "7_predictive_safety",
                "status": "ok",
                "scenario": ps_res.get("scenario"),
                "recommendations_count": len(ps_res.get("recommendations", [])),
                "sample_recommendation": ps_res.get("recommendations", [None])[0],
            })
        except Exception as exc:
            traces.append({
                "workflow": "7_predictive_safety",
                "status": "error",
                "error_type": type(exc).__name__,
                "error_message": str(exc),
            })

        # 8. Declarative Recall (compare WITH RECALL 0.80 vs 0.99)
        t8a = run_query_trace(
            conn, parser, "8a_declarative_recall_0.80",
            "EXPLAIN ANALYZE SELECT v.id, distance(v.embedding, $q) AS dist FROM vehicles v WHERE v.battery_health_pct > 20 ORDER BY distance(v.embedding, $q) LIMIT 5 WITH RECALL 0.80;",
            params={"q": q_vec},
        )
        t8b = run_query_trace(
            conn, parser, "8b_declarative_recall_0.99",
            "EXPLAIN ANALYZE SELECT v.id, distance(v.embedding, $q) AS dist FROM vehicles v WHERE v.battery_health_pct > 20 ORDER BY distance(v.embedding, $q) LIMIT 5 WITH RECALL 0.99;",
            params={"q": q_vec},
        )
        traces.extend([t8a, t8b])

        # 9. Invalid Query (syntax error + missing table + unsupported OR)
        traces.append(run_query_trace(
            conn, parser, "9a_invalid_syntax",
            "FOOBAR SELECT * FROM vehicles;"
        ))
        traces.append(run_query_trace(
            conn, parser, "9b_missing_table",
            "SELECT id FROM nonexistent_table WHERE id = 1;"
        ))

        # 10. Zero-Result Query
        traces.append(run_query_trace(
            conn, parser, "10_zero_result",
            "EXPLAIN ANALYZE SELECT v.id, distance(v.embedding, $q) AS dist FROM vehicles v WHERE v.battery_health_pct > 9999 ORDER BY distance(v.embedding, $q) LIMIT 5;",
            params={"q": q_vec},
        ))

        conn.close()

    out_path = ROOT / "AKASIC_PHASE_1_AUDIT" / "evidence" / "query_traces" / "traces.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(traces, f, indent=2, default=safe_serialize)
    print(f"Wrote {len(traces)} traces to {out_path}")


if __name__ == "__main__":
    main()
