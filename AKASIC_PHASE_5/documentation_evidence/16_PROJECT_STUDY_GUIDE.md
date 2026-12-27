# 16 — Project Study Guide (Viva & Examination Preparation)

1. **Multi-Model Storage:** Relational (`ColumnChunk` RAW/RLE + `ZoneMap` + `SecondaryHashIndex` + 8 KB `BufferManager`), Graph (`CSRGraph` + `EdgeDeltaBuffer`), Vector (`HNSWIndex` + `HNSWLSMTree` + `VectorCompactor`).
2. **SQL 3-Valued Logic:** Why `NOT (bal = 999)` must exclude `bal IS NULL` (`UNKNOWN`, `not None -> None`), and why vectorized `ColumnChunk` scans must mask with `~chunk.null_bitmap`.
3. **Snapshot Isolation & Concurrency:** How `snapshot_ts`, `reader_txn_id`, `owner_txn_id`, `tombstone_txn_id`, `ref_set`, and `_commit_lock` prevent dirty reads, non-repeatable reads, and concurrent FK/graph validation-to-publication races.
4. **WAL & Recovery:** Write-ahead ordering (`validate -> reserve ts -> WAL append -> COMMIT record -> in-memory publish -> TxnState.COMMITTED`), `WALCorruptionError` on mid-log corruption vs safe EOF tail truncation.
5. **ALQP 1.0 vs 2.0:** Why unconditional probing + fixed `N=20000` synthetic training failed (`3.39x` regret), and how EVOI/margin gating, multi-segment progressive probing, query/generation caching, and empirical training fix it.
