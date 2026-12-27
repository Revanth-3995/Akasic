# 11 — Recall Optimization Report (Phase 4)

- **Strategy C Recall Wiring (`bridge.py`):** Fixed the Phase 3/4 gap where `run_strategy_c_adaptive_navigation` was called without `recall_predictor` and `target_recall`; both Strategy B and Strategy C now use `DeclarativeRecallPredictor` early-stopping.
- **Measured Recall@10 (`alqp2_summary.json`, target `0.95`):**
  - `B7_alqp_v1`: `0.7708` mean Recall@10 (frequent post-filter starvation when B/C was mis-selected under low local selectivity).
  - `B8_alqp_v2`: **`0.9417`** mean Recall@10.
  - `A2_cost_v2_gated`: **`0.9708`** mean Recall@10.
- **Honest Note:** Declarative recall is a heuristic beam-width + early-stopping estimator (`predict_initial_ef` + `estimate_recall`), not a hard mathematical recall guarantee on arbitrary clustered or highly filtered distributions.
