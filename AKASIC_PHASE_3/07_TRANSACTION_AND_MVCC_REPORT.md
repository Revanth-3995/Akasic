# 07 — Transaction Management and MVCC Report (Phase 3)

## 1. Explicit Transaction State Model (`akasic/storage/txn/mvcc.py`)

Phase 3 introduced an explicit state machine via `TxnState(str, Enum)`:
- States: `ACTIVE`, `VALIDATING`, `COMMITTING`, `COMMITTED`, `ABORTING`, `ABORTED`.
- Auditability: `state_history` records transitions, enforced via `transition()` and `validate_commit()`.

---

## 2. Autocommit Ordering Fix (`akasic/api/planner_bridge/bridge.py`)

Earlier Phase 2 ordering allowed `commit` timestamp assignment before write registration. Phase 3 enforces:
1. `record_write` (write-set registration & conflict check)
2. `commit` (transition through `VALIDATING` -> `COMMITTING` -> `COMMITTED`)
3. WAL durable append
4. In-memory / page visibility publication (`publish_txn`)

Failed validations or conflicts cannot leave committed metadata or published rows behind.

---

## 3. Dirty-Read Isolation & Undo Consistency (`akasic/storage/relational/store.py`)

- **Uncommitted Visibility Control:** Rows track `owner_txn_id`, `tombstone_txn_id`, and `reader_txn_id`. Uncommitted inserts, updates, and deletes are visible to the owning transaction (read-your-own-writes) and hidden from concurrent readers until `publish_txn()`.
- **Delete/Rollback Restoration:** `restore_deleted_row(..., expected_txn_id=0)` safely restores deleted rows on `ROLLBACK` without clobbering concurrent or subsequent transactions.

---

## 4. Verification Evidence

- `tests/test_mvcc_txn.py` passed.
- `tests/test_phase3_engine_completion.py` verified:
  - Explicit `TxnState` transitions (`ACTIVE -> VALIDATING -> COMMITTING -> COMMITTED` and `ABORTING -> ABORTED`).
  - Dirty-read prevention across concurrent sessions.
  - A 40-step seeded randomized transaction sequence (interleaved `INSERT`, `UPDATE`, `DELETE`, `COMMIT`, `ROLLBACK`) matching an independent oracle.
- **Documented Limitation:** Snapshot isolation with write-write conflict detection is implemented; full serializable (SSI) read-set predicate locking against write skew is not claimed.
