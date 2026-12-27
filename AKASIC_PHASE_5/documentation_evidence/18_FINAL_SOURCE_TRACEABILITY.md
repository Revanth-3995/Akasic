# 18 — Final Source Traceability

| Claim / Subsystem | Source File | Symbol / Class / Function | Verification Test |
|---|---|---|---|
| Parser & 3VL AST | `akasic/api/parser/grammar.py` | `HybridParser`, `BoolAnd`, `BoolOr`, `BoolNot`, `BoolPred` | `test_phase3_5_correctness.py` |
| Semantic Binder | `akasic/api/binder/validator.py` | `SemanticBinder.validate` | `test_phase2_correctness.py` |
| Execution & Commit Lock | `akasic/api/planner_bridge/bridge.py` | `EngineCoordinator.execute_ast`, `_commit_lock` | `test_phase5_concurrency_and_empirical.py` |
| MVCC & `ref_set` | `akasic/storage/txn/mvcc.py` | `TransactionManager`, `TxnState`, `record_ref` | `test_phase4_correctness_and_alqp2.py` |
| Relational Store & RLE | `akasic/storage/relational/store.py` | `RelationalTableStore`, `ColumnChunk._try_rle_encode`, `SecondaryHashIndex` | `test_phase3_engine_completion.py` |
| Buffer Manager | `akasic/storage/buffer_manager/pool.py` | `BufferManager.allocate_page`, `pin_page` | `test_phase3_engine_completion.py` |
| Graph MVCC & Integrity | `akasic/storage/graph/delta.py`, `traversal.py` | `EdgeDeltaBuffer`, `snapshot_csr`, `has_outgoing_edges` | `test_phase3_5_correctness.py` |
| Vector MVCC & Compaction | `akasic/storage/vector/hnsw.py`, `lsm.py`, `compactor.py` | `HNSWIndex.is_node_visible`, `VectorCompactor.compact` | `test_phase3_5_correctness.py` |
| WAL & Crash Recovery | `akasic/storage/wal/wal.py`, `recovery.py` | `WALCorruptionError`, `RecoveryManager.recover` | `test_phase3_engine_completion.py`, `test_phase3_5_correctness.py` |
| Consistency Checker | `akasic/catalog/consistency.py` | `check_database_consistency` | `test_phase5_concurrency_and_empirical.py` |
| ALQP 2.0 & Empirical | `akasic/planner/alqp_v2/` | `ALQPv2Planner`, `AdaptiveProberV2`, `EmpiricalDecisionRouter` | `test_phase4_correctness_and_alqp2.py`, `run_phase5_benchmarks.py` |
