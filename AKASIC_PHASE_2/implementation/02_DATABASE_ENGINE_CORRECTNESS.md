# 02 — Database Engine Correctness

1. **Graph `EdgeDeltaBuffer` (`akasic/storage/graph/delta.py:88-108`):** Fixed `INF_TS < INF_TS` boundary condition so active delta edges (`tombstone_ts == INF_TS`) are visible at `snapshot_ts == INF_TS`, and added `tombstone_edge(edge_id, tombstone_ts)`.
2. **Vector `HNSWIndex` & `HNSWLSMTree` (`hnsw.py`, `lsm.py`, `compactor.py`):** Inserting an existing `entity_offset` now tombstones the superseded `node_id` and tracks all `node_id`s in `offset_to_nodes`, so `delete(off)` tombstones every version and search never returns duplicate or deleted entities. `M` and `ef_construction` from `VectorIndexDef` now propagate through `HNSWLSMTree`, `VectorMemTable`, `VectorCompactor`, and `EngineCoordinator`.
3. **Relational Integrity (`store.py`, `grammar.py`, `bridge.py`):**
   - `grammar.py:340-368` now parses `REFERENCES`, `UNIQUE`, and `CHECK (...)` in `CREATE TABLE`.
   - `store.py` enforces composite `unique_constraints`, raises `ValueError` on malformed `CHECK` expressions, and provides `has_active_key()` and `restore_deleted_row()`.
   - `bridge.py` enforces Foreign Keys (`RESTRICT`/`NO ACTION` default) on `INSERT`, `UPDATE`, and `DELETE`, allowing nullable FKs and transaction-local parent+child inserts.
4. **Buffer Manager Reporting (`pool.py:66-73`):** `hit_rate` returns `0.0` (instead of `1.0`) when `total_accesses == 0`.
5. **Custom DB Isolation (`repl.py`, `app.py`):** `akasic serve --db <path>` sets `AKASIC_DB_PATH` and calls `set_db_dir()`, and `_ensure_demo_db_present()` never overwrites non-default user DB directories.
