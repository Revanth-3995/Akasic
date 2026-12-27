# 06 — Complete Algorithms Reference

1. **Columnar Storage, RLE & Zone Maps (`akasic/storage/relational/store.py`):**
   - `ColumnChunk._try_rle_encode()`: Run-length encodes chunks when `len > 16` and run count `<= 0.4 * n`. Scan complexity: `O(N)` vectorized NumPy with `O(1)` per-chunk `ZoneMap` min/max pruning.
2. **Secondary Hash Indexing (`SecondaryHashIndex`, `store.py`):**
   - `dict[Any, set[int]]` mapping column values to physical row offsets, filtered at read time via `get_row_by_offset(off, snapshot_ts, reader_txn_id)` for MVCC isolation. Lookup: `O(1)` expected + `O(matches)`.
3. **Buffer Manager Clock-Sweep (`akasic/storage/buffer_manager/pool.py`):**
   - Fixed 8 KB frames with `allocate_page()`, `pin_page()`, `unpin_page()`, dirty tracking, and clock-hand second-chance eviction. Complexity: `O(1)` hit, `O(F)` amortized eviction (`F` = pool frames).
4. **CSR + Dynamic Delta Graph (`csr.py`, `delta.py`, `traversal.py`):**
   - Static `fwd_indptr` / `fwd_indices` + dynamic `EdgeDeltaBuffer` (`owner_txn_id`, `tombstone_txn_id`, `csr_tombstones`).
   - `bfs_k_hop`: `O(V + E)` bounded to `max_hops`; `dijkstra_shortest_path`: `O((V + E) log V)` via binary min-heap.
5. **WCO Leapfrog Triangle Join (`akasic/execution/wco_join/leapfrog.py`):**
   - Numba `@njit` `_intersect_two_sorted_njit` two-pointer intersection over sorted `adj_out[b]` and `adj_in[a]`. Complexity: `O(E^{3/2})` worst-case optimal for triangles.
6. **HNSW-LSM & Compaction (`hnsw.py`, `lsm.py`, `compactor.py`):**
   - Hierarchical small-world graph (`O(log N)` expected search) across mutable `VectorMemTable` + immutable `VectorSegment`s, with `VectorCompactor` pruning expired tombstones while preserving active snapshots (`min_active_snapshot_ts`).
7. **MVCC Snapshot Isolation & WAL Recovery (`mvcc.py`, `wal.py`, `recovery.py`):**
   - `TxnState` state machine (`ACTIVE -> VALIDATING -> COMMITTING -> COMMITTED` / `ABORTING -> ABORTED`), `ref_set` + `_commit_lock`, CRC32-verified WAL with `WALCorruptionError` on mid-log corruption.
8. **ALQP 2.0 (`akasic/planner/alqp_v2/`):**
   - Cost-margin / EVOI probe gating, progressive `8->16->32->64` Wilson-CI multi-segment probing, bounded query/snapshot/generation LRU cache, `ScaleAwareCostModel`, and regret-weighted `DecisionTreeClassifier` / `EmpiricalDecisionRouter`.
