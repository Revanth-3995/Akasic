# 03 — Database Engine Deep Audit

> **Evidence Artifacts:** `evidence/diagnostics/diag_storage.py`, `diag_storage_results.json`, `diag_txn_wal.py`, `diag_txn_wal_results.json`.

---

## 1. Relational Storage (`akasic/storage/relational/store.py`, `kernels.py`)

- **Physical Format & RowGroups**: `RelationalTableStore` (`store.py:221`) buffers inserts in `RelationalMemTable` (`list[dict]`, `L180-218`) and flushes `RowGroup`s at `row_group_size = 2048` (`L222, 309-310`).
- **Types & Nulls**: Supports `int32`, `int64`/`timestamp`, `float32`, `float64`, `bool`, and `string` (`object`/dictionary). Nulls tracked via `null_bitmap` (`np.bool_`) with sentinel defaults (`0`, `0.0`, `False`, `""`).
- **Encodings**: `RAW` and `DICTIONARY` (`len(unique) < 0.5*n and n > 16`, `L141`). `RLE` is decoded (`L109-111`) but **never encoded** in `from_array()`.
- **ZoneMaps**: Each `ColumnChunk` computes `min_val`, `max_val`, `has_nulls` (`L86-101`). `ZoneMap.can_prune()` (`L30-57`) handles `=`, `!=`, `<`, `<=`, `>`, `>=`, `BETWEEN`. Verified in `diag_storage.py`: `score >= 25.0` across 2 RowGroups checked 2 chunks, skipped 1, scanned 20/40 rows.
- **Constraints**: Enforces `NOT NULL`, single-column `PRIMARY KEY` (`_pk_set`), single-column `is_unique` (`_unique_sets`), and `CHECK` (`eval` with empty `__builtins__`, `L244-293`).
  - **Gaps**: `ColumnDef.references` (FK) and `TableDef.unique_constraints` (composite unique) are **never enforced**. Malformed `CHECK` expressions fail silently (`except Exception: pass`, `L291-292`).
- **MVCC & DML**: `update_row()` tombstones the old version (`end_ts = commit_ts`) and appends a new row at a new `offset` (`diag_storage.py`: 9 updates -> `total_rows_physical=10, active_row_count=1`).
- **Vectorized Kernels**: `kernels.py` uses Numba `@njit` for `BETWEEN`, `AND`, `OR`, `NOT` and NumPy for comparisons/`IN`/`LIKE_PREFIX`/`IS [NOT] NULL`. Genuinely used during `EngineCoordinator._scan_table_rows()` (`bridge.py:637-669`).
- **Persistence**: No direct relational disk files; relies on WAL replay (`recovery.py:76-99`).

---

## 2. Graph Storage (`akasic/storage/graph/csr.py`, `delta.py`, `traversal.py`)

- **CSR Representation**: Dual-direction `CSRGraph` (`fwd_indptr`/`fwd_indices` and `bwd_indptr`/`bwd_indices` in `np.int64`), `edge_ids`, and columnar `edge_properties`. $O(1)$ neighbor slice access.
- **Dynamic Updates & CRITICAL BUG (`delta.py:89`)**:
  - `EdgeDeltaBuffer` stores `DeltaEdge(commit_ts, tombstone_ts)`.
  - In `EdgeDeltaBuffer.out_neighbors()` (`delta.py:89`), visibility checks:
    ```python
    if e.commit_ts <= snapshot_ts < e.tombstone_ts:
    ```
  - When `snapshot_ts == INF_TS` (the default) and `e.tombstone_ts == INF_TS` (active edge), `INF_TS < INF_TS` evaluates to **`False`**, making **all active delta edges invisible** until `merge_into_csr()`!
  - **Empirical Proof (`diag_storage_results.json`)**: Adding bridge edge `(2 -> 3)` to `delta` yielded `is_connected_with_delta: false` and `dijkstra_with_delta: [Infinity, [], []]`; after `merge_into_csr()`, `dijkstra_after_merge: [40.0, [0, 1, 2, 3, 4], [101, 102, 106, 105]]`.
- **Traversals & Persistence**: `bfs_k_hop`, `dijkstra_shortest_path`, `is_connected` handle cycles and disconnected graphs cleanly. `CSRGraph` persists via `.npz` (`save_npz`/`load_npz`); `EdgeDeltaBuffer` persists via WAL.

---

## 3. Vector Storage (`akasic/storage/vector/hnsw.py`, `lsm.py`, `compactor.py`, `distance.py`)

- **Pure Internal HNSW**: No external ANN library. Supports `l2`, `sq_l2`, `ip`, `cosine` via Numba/NumPy (`distance.py`).
- **HNSW Search**: Greedy descent on upper layers + beam search on layer 0 with `standard`, `one_hop_s`, and `blind_two_hop` strategies (`hnsw.py:242-260`). Verified `Recall@10 = 1.0` (`dim=32, N=250, M=16, ef=50`).
- **LSM-Tree & Compaction**: `VectorMemTable` flushes to immutable `VectorSegment`s at `memtable_max_size=500`. `VectorCompactor` triggers at `>= 3` segments or `>= 20%` tombstones (`diag_storage_results.json`: 5 segments + 60/250 deletions compacted to 1 segment, 0 deleted vectors returned).
- **Bugs/Gaps**:
  1. **Duplicate `entity_offset` in `HNSWIndex`** (`hnsw.py:71-80`): Creates a second `node_id` and overwrites `offset_to_node[off]`. `delete(off)` only tombstones the latest `node_id`, leaving the older duplicate searchable.
  2. **Hardcoded HNSW params**: `lsm.py:51` and `compactor.py:95-96` hardcode `M=16, ef_construction=100`, ignoring `VectorIndexDef`.
  3. **No segment disk persistence**: Relies solely on WAL replay.

---

## 4. Unified Entity Representation (`akasic/catalog/entity_id.py`)

- **Bit Allocation**: `uint64` = `[table_id (16 bits) | row_offset (48 bits)]` (max 65,535 tables, $2^{48}-1$ rows/table).
- **Cross-Store Lifecycle Gaps**:
  - `INSERT` (`bridge.py:442-478`): Inserts into `RelationalTableStore` (`off`) + `HNSWLSMTree` (`off`) + WAL.
  - `UPDATE` (`bridge.py:507-532`): Relocates row to `new_off`, updates `vector_trees`, **does NOT log `DELETE_VEC`/`INSERT_VEC` to WAL**, and **does NOT update graph edges** referencing `off`.
  - `DELETE` (`bridge.py:558-581`): Tombstones relational + vector, **does NOT cascade/tombstone incident graph edges**.

---

## 5. Buffer Management (`akasic/storage/buffer_manager/pool.py`)

- **Design**: 8 KB frames (`PAGE_SIZE = 8192`), default 512 frames (4 MB), clock-sweep eviction, `np.frombuffer` zero-copy `float32` views, `psutil` hardware calibration.
- **CRITICAL FINDING**: **The BufferManager serves ZERO of the three stores in practice.** `pin_page()`, `unpin_page()`, and `get_float32_view()` are never called by `RelationalTableStore`, `CSRGraph`/`EdgeDeltaBuffer`, or `HNSWLSMTree`. `diag_txn_wal_results.json` confirmed `page_table` size = `0`, `page_hits = 0`, `page_misses = 0` after full DDL/DML/SELECT execution, while `hit_rate` misleadingly reports `1.0` when `hits + misses == 0`.

---

## 6. Transactions, MVCC, WAL & Crash Recovery

- **WAL (`wal.py`) & Recovery (`recovery.py`)**: `[4-byte len][JSON]` with CRC32 and `os.fsync` on `COMMIT`/`CHECKPOINT`. 2-pass recovery replays committed `REL`, `GRAPH`, and `VEC` records and safely stops at truncated tails (`diag_txn_wal_results.json`: verified across 2 restarts + 200-byte corruption).
- **ACID Audit**:
  - **Atomicity**: **PARTIAL** — Crash recovery is atomic across stores for committed vs uncommitted WAL txns; however, **explicit `ROLLBACK` fails for `DELETE`** (`bridge.py:546-593` records nothing in `_explicit_undo`; `diag_txn_wal_results.json`: `delete_rollback: passed=false`).
  - **Consistency**: **PARTIAL** — Single-col PK/UNIQUE/NOT NULL/CHECK enforced; Foreign Keys and cross-store graph cascades are NOT enforced.
  - **Isolation**: **BROKEN FOR CONCURRENT SQL WRITES** — `bridge.py` never calls `txn_manager.record_write()`, and auto-commit DML calls `txn_manager.commit()` *before* executing the write (`L431, 504, 555`). Unit `TransactionManager` catches `WriteConflictError`, but `EngineCoordinator` SQL path does not (`diag_txn_wal_results.json`: `coord_conflict_caught=false`).
  - **Durability**: **PARTIAL** — WAL-before-write ordering is inverted in `bridge.py:442-477` (in-memory stores mutate before `wal_manager.append`).

---

## 7. Database Schema & Normalization Audit

- **Four Divergent Schemas**:
  1. `sql/schema_ev.sql`: **27 `CREATE TABLE`** statements (24 core + 3 "B2 Additions": `drivers`, `driver_feedback`, `grid_substations`), **never executed** by Akasic.
  2. `docs/SCHEMA.md`: Heading claims **"23 Relations"**, body defines **11 tables** (introducing `dist_transformers`, `grid_feeders`, etc. absent from `schema_ev.sql`).
  3. `docs/NORMALIZATION.md`: Proves 1NF–BCNF for **15 relations**.
  4. `akasic/datagen/ev_workload.py`: Creates **11 runtime tables** (9 node + 2 rel) + **3 vector indexes** (`regions`, `road_nodes`, `road_edges`, `fleets`, `vehicles`, `charging_stations`, `weather_events`, `telemetry_readings`, `incident_reports`, `maintenance_reports`, `CAN_REACH`).
- **Actual Runtime ER Model** (created by `ev_workload.py`):

```mermaid
erDiagram
    regions ||--o{ road_nodes : "region_id"
    regions ||--o{ weather_events : "region_id"
    road_nodes ||--o{ road_edges : "src_node / dst_node (CSR)"
    road_nodes ||--o{ charging_stations : "nearest_node_id"
    fleets ||--o{ vehicles : "fleet_id"
    vehicles ||--o{ telemetry_readings : "vehicle_id"
    vehicles ||--o{ incident_reports : "vehicle_id"
    vehicles ||--o{ maintenance_reports : "vehicle_id"
    vehicles }o--o{ charging_stations : "CAN_REACH (CSR)"
```
*(Note: Foreign keys above are logical relationships in `ev_workload.py`; `RelationalTableStore` does not enforce `REFERENCES` at runtime.)*
