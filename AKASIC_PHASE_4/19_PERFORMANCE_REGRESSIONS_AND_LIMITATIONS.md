# 19 — Performance Regressions and Limitations

1. **Small-Scale Regime (`N <= 5000`):** Exact NumPy scoring (`B2_always_A`, `2.2827 ms`; `B5_cost_v1`, `2.2285 ms`) remains marginally faster than `B8_alqp_v2` (`2.5490 ms`) and `A2_cost_v2_gated` (`2.3775 ms`) because `N <= 5000` fits comfortably in L2/L3 cache; HNSW (`B`/`C`) and ALQP 2.0's adaptive switching matter most at larger `N` or selective filters.
2. **Default Compatibility:** `EngineCoordinator.planner_mode` defaults to `"alqp_v1"` to preserve 100% compatibility with the existing EV demo catalog (`test_demo_catalog_full.py::unhappy_regime_b`), with `"alqp_v2"` selectable via `conn.coordinator.planner_mode = "alqp_v2"`.
3. **External DBs:** No live pgvector/Qdrant comparison was run in this environment.
4. **SSI Write Skew:** Snapshot Isolation + `ref_set` FK/graph protection is enforced; full SSI predicate locking against general write skew is not implemented.
