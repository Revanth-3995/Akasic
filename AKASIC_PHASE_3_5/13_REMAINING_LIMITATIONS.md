# 13 — Remaining Technical Limitations (Phase 3.5)

1. **Isolation Level:** Snapshot Isolation (SI) with first-committer-wins write-write conflict detection is enforced across relational, graph, and vector stores; full Serializable Snapshot Isolation (SSI) predicate read-set locking against write skew anomalies is not implemented.
2. **Physical Crash Durability:** Process termination (`os._exit`) WAL recovery is verified; true hardware power-loss durability depends on OS/storage write-cache barriers.
3. **Buffer Pool Scope:** Numeric `RAW` `ColumnChunk`s use 8 KB `BufferManager` frames; variable-length string chunks, CSR arrays, and HNSW structures remain in-memory.
4. **SQL Subset:** Correlated subqueries, CTEs (`WITH ... AS`), and window functions (`OVER (...)`) are outside the supported SQL subset.
5. **Single-Node Prototype:** Distributed consensus/sharding is intentionally out of scope.
