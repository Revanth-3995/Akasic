# 02 — Implementation Changelog (Phase 3)

All changes were implemented on branch `feat/akasic-phase-3-engine-completion` while preserving UI compatibility and leaving academic documents and `results/` unmodified.

| Module | File | Summary of Phase 3 Changes |
|---|---|---|
| **Parser** | `akasic/api/parser/grammar.py` | SQL comment stripping; string-literal-safe clause extraction (`_search_unquoted`); recursive-descent Boolean AST (`BoolAnd`, `BoolOr`, `BoolNot`, `BoolPred`); `DISTINCT`, `OFFSET`, `HAVING`, `LEFT [OUTER] JOIN`, `INNER JOIN`, multi-column `ORDER BY`, `INSERT EDGE`, `DELETE EDGE`, `MATCH_TRIANGLES`. |
| **Semantic Binder** | `akasic/api/binder/validator.py` | Extended binding/validation for `OR`/`NOT`/grouped `WHERE`, `HAVING`, `LEFT JOIN`/`INNER JOIN`, `DISTINCT`, `OFFSET`, multi-column `ORDER BY`, `INSERT EDGE`, `DELETE EDGE`, `MATCH_TRIANGLES`, and table/column/alias resolution. |
| **MVCC & Txn** | `akasic/storage/txn/mvcc.py` | Added `TxnState(str, Enum)` (`ACTIVE`, `VALIDATING`, `COMMITTING`, `COMMITTED`, `ABORTING`, `ABORTED`), `state_history`, `transition()`, and `validate_commit()`. |
| **Buffer Pool** | `akasic/storage/buffer_manager/pool.py` | Added `BufferManager.allocate_page() -> int` for page allocation into managed 8 KB frames. |
| **Relational Store** | `akasic/storage/relational/store.py` | Added `ColumnChunk._try_rle_encode()` (`len > 16`, runs `<= 0.4 * n`); 8 KB `BufferManager` page backing for numeric `RAW` `ColumnChunk`s (`pin_page`/`unpin_page`/`np.frombuffer`); `SecondaryHashIndex` + `create_secondary_index()`; dirty-read isolation (`owner_txn_id`, `tombstone_txn_id`, `reader_txn_id`, `publish_txn`); `restore_deleted_row(..., expected_txn_id=0)`; `stats["rows_scanned"]` and `stats["used_index"]`. |
| **WAL** | `akasic/storage/wal/wal.py` | Raised `WALCorruptionError` on mid-log corruption (preserving EOF truncated-tail handling); closed file handle in `__init__` when corruption/init error occurs. |
| **Recovery** | `akasic/storage/wal/recovery.py` | Added `DELETE_EDGE` replay in WAL crash recovery. |
| **Vector HNSW** | `akasic/storage/vector/hnsw.py` | Added `_validate_vector()` (dimension and finite-value checks), verified zero-vector cosine handling, and integrated `recall_predictor` early-stopping in `HNSWIndex.search()`. |
| **Vector LSM** | `akasic/storage/vector/lsm.py` | Integrated `recall_predictor` early-stopping into `HNSWLSMTree.search()`. |
| **WCO Join** | `akasic/execution/wco_join/leapfrog.py` | Optimized `leapfrog_intersect` and `find_triangles_wco` using Numba `@njit` `_intersect_two_sorted_njit`. |
| **SIP Operator** | `akasic/execution/operators/sip.py` | Enhanced `SIPContext` with bitmask and offset intersection support. |
| **Strategies** | `akasic/execution/strategies/strategy_runners.py` | Integrated `SIPContext` filtering and Strategy B `recall_predictor` early-stopping. |
| **Execution Bridge** | `akasic/api/planner_bridge/bridge.py` | Wired `BufferManager` into `RelationalTableStore`; fixed autocommit ordering (`record_write -> commit -> WAL -> apply`); wired dirty-read isolation (`owner_txn_id` + `publish_txn`); added `INSERT EDGE`, `DELETE EDGE`, `MATCH_TRIANGLES`, `LEFT JOIN`, `HAVING`, `DISTINCT`, multi-col `ORDER BY`, `OFFSET`; generalized graph joins via `preds_by_alias`; populated genuine telemetry (`rows_scanned`, `used_secondary_index`, `graph_nodes_visited`, `graph_edges_traversed`, `hnsw_nodes_visited`, `buffer_hits`, `buffer_misses`). |
| **Tests** | `tests/test_phase2_correctness.py` | Updated `bad_sql` negative test cases to remove `OR`, `HAVING`, and `LEFT JOIN` (now supported in Phase 3). |
| **Tests** | `tests/test_phase3_engine_completion.py` | Added 6 comprehensive Phase 3 suites: University 128d + E-Commerce 32d isolation, differential testing vs SQLite, dirty-read prevention & `TxnState`, 40-step seeded randomized transaction sequence, 4-frame `BufferManager` eviction + `SecondaryHashIndex` + telemetry, and `WALCorruptionError` + vector validation. |
