# 08 — Cross-Store Consistency Report (Phase 3.5)

## Unified Transaction Lifecycle Across All Three Stores

1. **Relational (`store.py`):** `owner_txn_id`, `tombstone_txn_id`, `publish_txn()`, `restore_deleted_row()`, `SecondaryHashIndex` snapshot filtering.
2. **Graph (`delta.py`, `traversal.py`):** `owner_txn_id`, `tombstone_txn_id`, `csr_tombstones`, `publish_txn()`, `abort_txn()`, `snapshot_csr()`, endpoint existence & `RESTRICT` referential integrity.
3. **Vector (`hnsw.py`, `lsm.py`, `compactor.py`):** Per-node `node_owner_txn`, `node_tombstone_txn`, `node_begin_ts`, `node_end_ts`, `publish_txn()`, `abort_txn()`, snapshot-aware `VectorCompactor.compact()`.

All three stores commit (`publish_txn`) and abort (`abort_txn`) atomically within `EngineCoordinator.execute_ast` (`bridge.py`), and `test_subprocess_wal_crash_recovery_cross_store` + `test_vector_transaction_isolation_and_compaction` + `test_graph_mvcc_and_referential_integrity` + `test_phase2_correctness.py` verify cross-store consistency across commits, rollbacks, and restarts.
