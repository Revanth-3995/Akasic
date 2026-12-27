# 23 — Technical Study Guide (Phase 4)

1. **Why Concurrent FK & Graph Endpoint Races Occurred:** Statement-time FK checks only verified parent existence at `T_insert`; a concurrent `DELETE` on the parent saw no committed child and succeeded, allowing the child/edge to commit later. `Transaction.ref_set` + `self._commit_lock` + commit-time revalidation prevents this race.
2. **Why `B7_alqp_v1` Lost to `CostModel v1`:** Unconditional 40-sample ECQO probing + hardcoded `M=16, ef=50, layers=4` + `1.15x` Strategy C penalty + circular synthetic training at `N=20000` caused `3.3933` mean regret.
3. **How ALQP 2.0 Fixes It:** EVOI/margin probe gating (`83.33%–95.83%` probe avoidance), progressive `8->16->32->64` multi-segment sampling, query/snapshot/generation LRU caching, `ScaleAwareCostModel`, and regret-weighted `DecisionTreeClassifier` (`1.2559` mean regret, `3.03x` faster total latency than `B7_alqp_v1`).
4. **Why `HistGradientBoostingClassifier` Was Rejected:** `~3.1 ms` single-row `predict_proba` dispatch overhead exceeded the entire query execution time on `N <= 5000`.
