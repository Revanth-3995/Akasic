# 16 — Phase 3 Recommendations

1. **Synthesize Production UI (Concept A + B + C):** Keep Concept A's editorial paper palette (`#ecebe2`, `#2f6f4f`), adopt Concept B's collapsible Schema Explorer sidebar & tabbed query workspace, and integrate Concept C's interactive ALQP/GLS provenance drawer. Also fix mobile `390x844` header wrapping.
2. **ALQP Optimizer Redesign:** Add selective ECQO probe gating ($\sigma_g < 0.02$ or $N < 1500$), remove the hardcoded `sg >= 0.20 -> B` override in `router.py`, probe all active LSM segments, and wire `DeclarativeRecallPredictor.should_terminate()` into `HNSWIndex._search_layer()`.
3. **Wire `BufferManager` & `LeapfrogTriejoin`:** Back `ColumnChunk` arrays with `BufferManager` 8 KB frames and Numba-accelerate `leapfrog_intersect` before routing cyclic `MATCH` queries to it.
4. **Reconcile Paper & Report:** After final Phase 3 code freeze, update `DBMS_paper_Revised_final (2).pdf` and `Akasic_Hybrid_Report (2).docx` using Phase 1's discrepancy register.
