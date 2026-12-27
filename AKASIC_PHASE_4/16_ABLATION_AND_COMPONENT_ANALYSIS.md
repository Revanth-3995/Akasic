# 16 — Ablation and Component Analysis (Phase 4)

Comparing `B7_alqp_v1`, `A4_alqp_v2_nogate`, `A2_cost_v2_gated`, and `B8_alqp_v2`:
1. **Scale-Aware Cost & Multi-Segment Probing (`B7_alqp_v1` -> `A4_alqp_v2_nogate`):** Even *without* gating, fixing the cost model and router cut mean regret from `3.3933` to `1.5034`, raised accuracy from `54.17%` to `83.33%`, and raised Recall@10 from `0.7708` to `0.9417`.
2. **Adaptive Probe Gating + Cache (`A4_alqp_v2_nogate` -> `B8_alqp_v2`):** Adding EVOI/cost-margin probe gating and query/generation-aware caching raised probe avoidance from `0.0%` to `83.33%`, cut planning time in half (`0.6473 ms -> 0.3235 ms`), and cut mean regret from `1.5034` to `1.2559`.
3. **Cost Model vs Learned Router (`A2_cost_v2_gated` vs `B8_alqp_v2`):** On `N=500..5000`, `A2_cost_v2_gated` (`1.1477` regret, `2.3775 ms` total, `95.83%` probe avoidance) slightly outperforms `B8_alqp_v2` (`1.2559` regret, `2.5490 ms` total) because analytical costs already capture small-to-medium CPU regimes accurately without tree-classification overhead.
4. **Rejected Component (`HistGradientBoostingClassifier`):** Rejected after initial benchmark showed `3.2896 ms` planning overhead (~`3.1 ms` single-row `predict_proba` dispatch), replaced by `DecisionTreeClassifier` (`0.3235 ms`).
