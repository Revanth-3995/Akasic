# 04 — Transaction Management and Recovery

## 1. Lifecycle, Ordering & Rollback (`akasic/api/planner_bridge/bridge.py`, `client.py`, `store.py`)
- **WAL-Before-Write:** `INSERT`, `UPDATE`, and `DELETE` validate constraints/FKs first, append `INSERT_VEC`/`INSERT_REL`/`UPDATE_REL`/`DELETE_REL`/`DELETE_VEC` (and `COMMIT` for auto-commit) to `WALManager` **before** mutating in-memory `RelationalTableStore` and `HNSWLSMTree`.
- **Full `ROLLBACK`:** `_rollback_session` undoes `INSERT` (`rel_delete` + `vec_delete`), `UPDATE` (`rel_restore` + `vec_restore_update`), and `DELETE` (`store.restore_deleted_row()` + `vec_restore`), appends `ABORT` to WAL, and calls `txn_manager.abort(txn)`.
- **MVCC Write-Write Conflict Detection:** `EngineCoordinator` invokes `txn_manager.record_write(txn, _stable_conflict_eid(store, off, row))` using PK-stable entity IDs. Independent `Session` instances (`conn.session("s1")`, `conn.session("s2")`) updating the same row trigger `WriteConflictError` on the second `COMMIT`, which automatically rolls back the losing session's uncommitted changes.

## 2. Guarantees & Remaining Limitations
- **Supported:** First-Committer-Wins write-write conflict detection across `Session`s, atomic cross-store `ROLLBACK` for `INSERT`/`UPDATE`/`DELETE`, CRC32-verified WAL with `os.fsync` on `COMMIT`/`CHECKPOINT`, and idempotent 2-pass crash recovery.
- **Limitations:** Snapshot isolation is not full serializability (write skew across disjoint rows is possible); explicit uncommitted mutations are applied in-memory with undo logs rather than private transaction workspaces; `EdgeDeltaBuffer` graph mutations are not exposed as SQL `INSERT EDGE` DML yet.
