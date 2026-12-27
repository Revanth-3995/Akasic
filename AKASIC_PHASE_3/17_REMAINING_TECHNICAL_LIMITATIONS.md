# 17 — Remaining Technical Limitations (Phase 3)

1. **Isolation Model:** Snapshot isolation with write-write conflict detection and dirty-read prevention is enforced; full serializability (SSI / predicate read-set locking against write skew) is not implemented.
2. **Buffer Pool Coverage:** Numeric `RAW` `ColumnChunk`s use 8 KB `BufferManager` frames; variable-length string chunks, CSR base arrays, and HNSW graphs remain managed in Python/NumPy memory outside the 8 KB frame pool.
3. **SQL Subquery & Window Coverage:** Correlated subqueries, CTEs (`WITH ... AS`), and window functions (`OVER (...)`) are outside the verified SQL subset.
4. **Single-Node Architecture:** Akasic-Hybrid is a single-node prototype; distributed consensus, replication, and sharding are intentionally out of scope.
5. **UI Modernization:** Frontend visual redesign was explicitly postponed in Phase 3; existing API contracts were preserved.
6. **Abstract Base Marker:** `engine.py:44` retains an intentional abstract `NotImplementedError`, and minor EV-themed docstring/UI defaults remain in `bridge.py:945,955,961`, `app.py`, and `client.py` (`gap_scan.txt`).
