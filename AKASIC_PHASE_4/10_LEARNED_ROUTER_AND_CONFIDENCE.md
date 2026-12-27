# 10 — Learned Router and Confidence Calibration

- **Model Selection (Investigated & Rejected vs Retained):**
  - *Rejected:* `HistGradientBoostingClassifier` (`max_depth=4, max_iter=60`) added `~3.1 ms` per-query single-row `predict_proba` overhead (`3.2896 ms` mean planning time), hurting total latency on fast CPU queries.
  - *Retained:* Regret-weighted `DecisionTreeClassifier(max_depth=5, min_samples_leaf=8)` trained on 900 multi-scale (`N=250..50000`), multi-dimension (`dim=16..256`) configurations, yielding `0.3235 ms` mean planning time.
- **Confidence & OOD Fallback:** Falls back to `ScaleAwareCostModel` whenever `top1_prob - top2_prob < 0.15`, input `(N, dim)` is outside `train_bounds`, or the learned strategy's estimated cost exceeds `2.5x` the cost-model optimum.
