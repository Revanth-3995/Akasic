# Akasic-Hybrid: Requirement Traceability Matrix

This document maps all engineering requirements (R-001 through R-034) to their implementation modules, test verification suites, and status.

| Requirement ID | Priority | Description | Implementation File(s) | Verification Test File(s) | Status |
| :--- | :---: | :--- | :--- | :--- | :---: |
| **R-001** | P0 | Unified 64-bit Entity ID encoding | `akasic/catalog/entity_id.py` | `tests/test_catalog.py` | VERIFIED |
| **R-002** | P0 | Catalog of tables and vector indexes | `akasic/catalog/schema.py` | `tests/test_catalog.py` | VERIFIED |
| **R-003** | P0 | Columnar store with zone maps and encodings | `akasic/storage/relational/store.py` | `tests/test_relational.py` | VERIFIED |
| **R-004** | P0 | Vectorized scan and filter kernels | `akasic/storage/relational/kernels.py` | `tests/test_relational_kernels.py` | VERIFIED |
| **R-005** | P0 | CSR forward and backward adjacency structures | `akasic/storage/graph/csr.py` | `tests/test_graph_csr.py` | VERIFIED |
| **R-006** | P0 | Ingestion delta structure for graph edges | `akasic/storage/graph/delta.py` | `tests/test_graph_csr.py` | VERIFIED |
| **R-007** | P0 | Graph BFS with bitmask pushdown & Dijkstra | `akasic/storage/graph/traversal.py` | `tests/test_graph_traversal.py` | VERIFIED |
| **R-008** | P0 | Native HNSW vector index implementation | `akasic/storage/vector/hnsw.py` | `tests/test_vector_hnsw.py` | VERIFIED |
| **R-009** | P0 | HNSW-LSM architecture (MemTable + segments) | `akasic/storage/vector/lsm.py` | `tests/test_vector_lsm.py` | VERIFIED |
| **R-010** | P0 | Background vector compaction & repair | `akasic/storage/vector/compactor.py` | `tests/test_vector_compactor.py` | VERIFIED |
| **R-011** | P0 | Shared WAL with CRC32 & unified LSN | `akasic/storage/wal/wal.py` | `tests/test_wal_recovery.py` | VERIFIED |
| **R-012** | P0 | MVCC engine with snapshot isolation | `akasic/storage/txn/mvcc.py` | `tests/test_mvcc_txn.py` | VERIFIED |
| **R-013** | P0 | Idempotent crash recovery from WAL | `akasic/storage/wal/recovery.py` | `tests/test_wal_recovery.py` | VERIFIED |
| **R-014** | P0 | Unified 8KB page buffer manager | `akasic/storage/buffer_manager/pool.py` | `tests/test_buffer_manager.py` | VERIFIED |
| **R-015** | P0 | Zero-copy vector distance on pinned frames | `akasic/storage/buffer_manager/views.py` | `tests/test_buffer_manager.py` | VERIFIED |
| **R-016** | P0 | Vectorized execution engine pipelines | `akasic/execution/operators/engine.py` | `tests/test_execution_operators.py` | VERIFIED |
| **R-017** | P0 | Worst-Case-Optimal (WCO) Leapfrog Triejoin | `akasic/execution/wco_join/leapfrog.py` | `tests/test_wco_join.py` | VERIFIED |
| **R-018** | P0 | Factorized query intermediate trees | `akasic/execution/factorized/tree.py` | `tests/test_factorized.py` | VERIFIED |
| **R-019** | P0 | Sideways Information Passing (SIP) | `akasic/execution/operators/sip.py` | `tests/test_execution_strategies.py` | VERIFIED |
| **R-020** | P0 | Physical Strategies A, B, C | `akasic/execution/strategies/*.py` | `tests/test_execution_strategies.py` | VERIFIED |
| **R-021** | P0 | Hardware-calibrated analytical cost model | `akasic/planner/cost_model/model.py` | `tests/test_planner_cost.py` | VERIFIED |
| **R-022** | P0 | ECQO micro-prober with Beta prior | `akasic/planner/ecqo/prober.py` | `tests/test_planner_ecqo.py` | VERIFIED |
| **R-023** | P0 | Global-Local Selectivity (GLS) metric | `akasic/planner/cost_model/gls.py` | `tests/test_planner_ecqo.py` | VERIFIED |
| **R-024** | P0 | GBDT Strategy Router with cost fallback | `akasic/planner/gbdt/router.py` | `tests/test_planner_gbdt.py` | VERIFIED |
| **R-025** | P0 | Declarative recall predictor & early stop | `akasic/planner/recall/predictor.py` | `tests/test_planner_recall.py` | VERIFIED |
| **R-026** | P0 | Extended SQL/Cypher parser & binder | `akasic/api/parser/grammar.py` | `tests/test_parser_binder.py` | VERIFIED |
| **R-027** | P0 | EV Smart-Grid Physical Schema & Constraints | `sql/schema_ev.sql` | `tests/test_schema_constraints.py` | VERIFIED |
| **R-028** | P0 | Normal-form validation checker (3NF/BCNF) | `scripts/check_normal_forms.py` | `tests/test_normalization.py` | VERIFIED |
| **R-029** | P0 | Synthetic correlated workload generator | `akasic/datagen/generator.py` | `tests/test_datagen.py` | VERIFIED |
| **R-030** | P0 | Benchmark evaluation suite (RQ1 - RQ5) | `benchmarks/suite.py` | `tests/test_benchmarks_quick.py` | VERIFIED |
| **R-031** | P1 | 3D Spatial Encodings & zone-map pruning | `akasic/spatial/encoding.py` | `tests/test_spatial.py` | VERIFIED |
| **R-032** | P1 | Temporal sliding windows & MVCC time-travel | `akasic/temporal/patch.py` | `tests/test_temporal.py` | VERIFIED |
| **R-033** | P1 | End-to-end Predictive-Safety hybrid pipeline | `akasic/api/scenarios/predictive_safety.py` | `tests/test_end_to_end_scenario.py` | VERIFIED |
| **R-034** | P1 | Web dashboard & FastAPI server APIs | `akasic/api/server/app.py` | `tests/test_server_api.py` | VERIFIED |
