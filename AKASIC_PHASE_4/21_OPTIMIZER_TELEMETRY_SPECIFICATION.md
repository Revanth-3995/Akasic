# 21 — Optimizer Telemetry Specification (Phase 4)

Every Mode 2 query in `bridge.py` emits:
- `planner_version`: `"alqp_v2"` or `"alqp_v1"`
- `chosen_strategy`: `"A" | "B" | "C"`
- `strategy_reason`: human-readable decision explanation (`ALQPv2Decision.human_explanation`)
- `probe_performed`: `bool`
- `probe_reason`: gating/cache/execution reason string
- `cache_status`: `"HIT" | "MISS" | "BYPASSED" | "UNAVAILABLE"`
- `confidence`: float margin `[0.0, 1.0]`
- `fallback_used` & `fallback_reason`
- `cost_estimates`: `{"A": ms, "B": ms, "C": ms}`
- `sigma_g`, `sigma_l_hat`, `gls`, `probe_sample_count`, `probe_overhead_ms`, `planning_time_ms`, `execution_time_ms`, `total_time_ms`.
- `ALQPv2Decision.metric_provenance` explicitly tags each field as `MEASURED`, `ESTIMATED`, or `DERIVED`.
