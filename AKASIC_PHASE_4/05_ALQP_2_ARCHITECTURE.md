# 05 — ALQP 2.0 Architecture

Package: `akasic/planner/alqp_v2/` (`__init__.py`, `cost_model_v2.py`, `prober_v2.py`, `router_v2.py`, `planner.py`), wired into `bridge.py` via `planner_mode="alqp_v2"` (preserving `"alqp_v1"`).

1. **`ScaleAwareCostModel` (`cost_model_v2.py`):** Models Strategy A, B, and C in consistent millisecond-proxy units using actual `N`, `candidate_count`, `dim`, `M`, `ef_search`, `layers`, `num_segments`, `num_pred_cols`, `sigma_g`, `sigma_l_hat`, and `gls`.
2. **`AdaptiveProberV2` (`prober_v2.py`):** Performs Expected-Value-of-Information + cost-margin probe gating, progressive sequential sampling (`8 -> 16 -> 32 -> 64`) with Wilson CI stopping, multi-segment proportional sampling across MemTable + immutable segments, and bounded LRU caching keyed by `(db_id, table, index, pred_fp, quantized_query_sig, snapshot_ts, generation)`.
3. **`CostSensitiveRouterV2` & `ExecutionFeedbackTracker` (`router_v2.py`):** Regret-weighted `DecisionTreeClassifier` over 15 scale/cost/selectivity features with OOD bounds, confidence-margin fallback to `ScaleAwareCostModel`, cost-guard override (`>2.5x`), and bounded EWMA residual multipliers (`[0.5, 2.0]`).
4. **`ALQPv2Planner` (`planner.py`):** Emits explainable telemetry distinguishing `MEASURED`, `ESTIMATED`, and `DERIVED` metrics.
