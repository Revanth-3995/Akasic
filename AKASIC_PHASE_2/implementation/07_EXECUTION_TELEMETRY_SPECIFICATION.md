# 07 — Execution Telemetry Specification

`QueryResult.metadata["telemetry"]` (returned by `EngineCoordinator` and exposed in `POST /query` and `POST /v1/query`) provides genuine measured telemetry without fabricated values (`None` when not applicable):

```json
{
  "query_id": "Q-00042",
  "query_type": "HYBRID_3_MODEL",
  "chosen_strategy": "B",
  "strategy_reason": "Learned router (conf=1.00, gls=-0.19)",
  "sigma_g": 0.4,
  "sigma_l_hat": 0.35,
  "gls": -0.1926,
  "probe_sample_count": 32,
  "probe_overhead_ms": 0.29,
  "rows_scanned": 300,
  "candidate_count": 48,
  "graph_nodes_visited": 112,
  "graph_edges_traversed": null,
  "distance_computations": 84,
  "target_recall": 0.95,
  "ef_search": 42,
  "planning_time_ms": 0.35,
  "execution_time_ms": 0.92,
  "total_time_ms": 1.27,
  "result_count": 5,
  "index_info": {"vector_index": "incident_reports_embedding", "dim": 64, "metric": "cosine", "M": 16, "ef_construction": 100},
  "plan_stages": [
    {"stage": 1, "operator": "ColumnarScan", "target": "vehicles", "input_rows": 300, "output_rows": 45, "duration_ms": 0.08, "measured": true},
    {"stage": 2, "operator": "GraphCSRTraverse", "target": "CAN_REACH", "input_rows": 45, "output_rows": 48, "duration_ms": 0.14, "measured": true},
    {"stage": 3, "operator": "ECQOMicroProbe", "target": "incident_reports_embedding", "input_rows": 180, "output_rows": 48, "duration_ms": 0.29, "measured": true},
    {"stage": 4, "operator": "VectorStrategy_B", "target": "incident_reports_embedding", "input_rows": 48, "output_rows": 5, "duration_ms": 0.41, "measured": true}
  ]
}
```
*(Planning time in both Mode 1 and Mode 2 now excludes `scan_ms` and `join_ms`.)*
