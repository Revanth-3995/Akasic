# 07 — WAL Recovery & Atomicity Report (Phase 3.5)

## 1. Statement Atomicity

- Multi-row `INSERT` in `bridge.py` pre-validates all constraints (`_validate_row`, intra-batch PK uniqueness, `_validate_fk_on_write`) across the entire batch before recording writes, appending WAL records, or mutating `RelationalTableStore`.
- Verified in `test_statement_atomicity_and_randomized_schedule`: batch `INSERT` failing on middle-row duplicate PK or final-row `CHECK` violation leaves zero partial rows.

## 2. Subprocess Crash Recovery & Cross-Store Consistency

- `test_subprocess_wal_crash_recovery_cross_store` spawned an isolated child process that committed 3 relational rows + 1 graph edge, began an uncommitted transaction inserting row 4 and edge `2->3`, flushed the WAL, and terminated immediately via `os._exit(0)`.
- Reopening the database recovered all committed relational and graph state while excluding the uncommitted row 4 and uncommitted edge `2->3`, and remained idempotent on a third open.
- **Durability Scope:** Process-crash WAL replay is verified; OS/hardware power-loss `fsync` guarantees depend on underlying filesystem flushing.
