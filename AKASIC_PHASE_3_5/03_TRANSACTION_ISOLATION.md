# 03 — Transaction Isolation Report (Phase 3.5)

## 1. Snapshot Assignment & Propagation

- `execute_ast()` (`akasic/api/planner_bridge/bridge.py`) extracts `sess_snap_ts = sess["txn"].snapshot_ts` for active explicit transactions and passes it to `_execute_select(..., session_snapshot_ts=sess_snap_ts)`.
- `UPDATE` and `DELETE` pass `snap_ts = INF_TS if is_auto else txn.snapshot_ts` and `reader_tid = 0 if is_auto else txn.txn_id` to `store.scan()`, `store.get_row_by_offset()`, `_validate_fk_on_write()`, and `_validate_fk_on_delete_or_pk_update()`.
- `strategy_runners.py` (`Strategy A/B/C`) and `ECQOMicroProber.probe()` (`prober.py`) now accept and forward `(snapshot_ts, reader_txn_id)`.

## 2. SecondaryHashIndex & Version Retention

- `RelationalTableStore.publish_txn()` no longer removes tombstoned offsets from `SecondaryHashIndex`; instead, `scan()` filters candidate offsets returned by `SecondaryHashIndex.lookup()` through `get_row_by_offset(off, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id)` so older active snapshots still resolve historical versions via indexed queries.

## 3. Verified Guarantees & Boundaries

- **Verified:** Non-repeatable reads prevented, dirty reads prevented across relational/graph/vector stores, read-your-own-writes preserved, fresh reads observe committed writes, reversed commit order isolated, first-committer-wins write-write conflict detection active (`test_snapshot_isolation_comprehensive`, 120-step randomized schedule).
- **Boundary:** Snapshot Isolation (SI) with write-write conflict detection is implemented; full Serializable Snapshot Isolation (SSI) predicate read-set locking against write skew is not claimed.
