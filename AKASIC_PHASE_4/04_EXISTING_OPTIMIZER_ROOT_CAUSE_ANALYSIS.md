# 04 — Existing Optimizer Root-Cause Analysis (ALQP 1.0)

Audit of `akasic/planner/{cost_model/model.py, cost_model/gls.py, gbdt/router.py, ecqo/prober.py, recall/predictor.py}` and `bridge.py` revealed why `B7_alqp_v1` suffered `3.3933` mean regret:
1. **Unconditional Probing:** Every query paid full 40-sample HNSW descent + 40 row lookups even when `N` or `candidate_count` was small.
2. **Flawed Cost Model (`model.py`):** `choose_best_strategy()` hardcoded `M=16, ef=50, layers=4`, ignored `dim` and `k` in Strategy A, and penalized Strategy C by `1.15x` whenever `gls >= -0.5` (`320%` MAPE in `results/gap_cost_model_fit.json`).
3. **Circular Router Training (`router.py`):** Trained a depth-5 `DecisionTreeClassifier` on 500 synthetic points at fixed `N=20000` labeled by the uncalibrated cost model, leaving 8 of 12 features at `0.0` split importance.
4. **First-Segment-Only & Predicate-Only Cache (`prober.py`):** `ECQOMicroProber` probed only `segments[0]`, keyed its cache only on predicate strings (smearing different query regions), and still ran full probes on cache hits.
5. **Strategy C Missing Recall Control (`bridge.py`):** `run_strategy_c_adaptive_navigation` was invoked without `recall_predictor` or `target_recall`.
