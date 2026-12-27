# 05 — Vector Transaction Integrity Report (Phase 3.5)

## 1. Per-Node Vector MVCC (`akasic/storage/vector/hnsw.py`, `lsm.py`)

- `HNSWIndex` now maintains parallel per-node arrays: `node_begin_ts`, `node_end_ts`, `node_owner_txn`, and `node_tombstone_txn`.
- `is_node_visible(node_id, snapshot_ts, reader_txn_id, effective_tombstones)` enforces that uncommitted inserts/deletes are visible only to `owner_txn_id`/`tombstone_txn_id` and historical committed versions remain visible to snapshots with `begin_ts <= snapshot_ts < end_ts`.
- `HNSWLSMTree.publish_txn()` and `abort_txn()` are invoked during `COMMIT` and `ROLLBACK` in `bridge.py`.

## 2. Snapshot-Safe Compaction & Strategy Integration (`compactor.py`, `strategy_runners.py`)

- `VectorCompactor.compact(..., min_active_snapshot_ts=...)` preserves committed tombstoned versions whose `end_ts > min_active_snapshot_ts` so ongoing transactions do not lose historical vectors during compaction.
- `run_strategy_a_simd_prefilter`, `run_strategy_b_factorized_join`, and `run_strategy_c_adaptive_navigation` all enforce `(snapshot_ts, reader_txn_id)` visibility.
- Verified by `test_vector_transaction_isolation_and_compaction`.
