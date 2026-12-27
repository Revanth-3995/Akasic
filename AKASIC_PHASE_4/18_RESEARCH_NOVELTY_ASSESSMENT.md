# 18 — Research Novelty Assessment

Defensible technical contributions of Akasic-Hybrid (honestly distinguishing engineering combinations from established algorithms):
1. **Joint Multi-Model Execution & MVCC Visibility (Engineering + Architecture):** Unified Snapshot Isolation (`ref_set`, `commit_checks`, `_commit_lock`) across columnar relational tables, CSR+delta graphs, and HNSW-LSM vector segments.
2. **Cost-Margin / EVOI Probe Gating for Filtered ANN (Adapted + Combined):** Avoids `83.33%–95.83%` of micro-probes when exact pre-filtering or HNSW is already separated by cost margin, eliminating the `3.39x` probing regret of unconditional ECQO.
3. **Progressive Multi-Segment Sampling with Query/Snapshot/Generation Caching (Engineering):** Proportional sampling across MemTable + immutable segments with Wilson CI stopping and transaction-safe cache invalidation.
4. **Confidence- & OOD-Guarded Learned Routing (Adapted from Bao/Lero):** Regret-weighted tree routing with explicit OOD bounds and `2.5x` cost-guard fallback to `ScaleAwareCostModel`.
