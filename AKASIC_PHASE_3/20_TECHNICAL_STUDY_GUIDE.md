# 20 — Technical Study Guide (Phase 3)

## Key Viva & Practical Exam Talking Points

1. **Multi-Model Unification:** How Akasic combines columnar relational tables (`ColumnChunk` + RLE + `SecondaryHashIndex`), CSR + `EdgeDeltaBuffer` graphs, and HNSW + LSM vector indexes under one MVCC + WAL engine.
2. **Parser & Binder Architecture:** Why regex-only SQL parsing fails on nested Boolean logic and string literals, and how Phase 3's `_search_unquoted` + recursive-descent `BoolAnd`/`BoolOr`/`BoolNot`/`BoolPred` AST + semantic binder prevent silent clause dropping.
3. **MVCC & Autocommit Ordering:** Why `record_write -> commit -> WAL -> apply` with `owner_txn_id` / `publish_txn` is critical to prevent dirty reads and metadata/data divergence on failed commits.
4. **WAL Mid-Log vs Tail Corruption:** Why truncated records at EOF represent an interrupted crash write (safely stopped) whereas checksum errors mid-log indicate storage corruption (`WALCorruptionError`).
5. **Buffer Manager Clock-Sweep:** How fixed 8 KB frames with `pin_page`/`unpin_page` and `np.frombuffer` provide zero-copy views while enforcing eviction under constrained memory (4-frame test).
6. **WCO Join & Numba JIT:** Why worst-case optimal `leapfrog_intersect` (`21.472 ms` vs `49.929 ms` naive at `|V|=300`) outperforms binary joins on cyclic triangle queries once JIT warmup is amortized.
