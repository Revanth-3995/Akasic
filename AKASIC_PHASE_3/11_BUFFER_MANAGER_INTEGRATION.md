# 11 — Buffer Manager Integration Report (Phase 3)

## 1. Architecture (`akasic/storage/buffer_manager/pool.py`, `akasic/storage/relational/store.py`)

- **Frame Pool:** `BufferManager` manages fixed 8 KB frames using clock-sweep eviction.
- **Page Allocation:** Phase 3 added `BufferManager.allocate_page() -> int` so storage structures can allocate new managed page IDs directly.
- **Columnar Integration:** Numeric `RAW` `ColumnChunk`s in `RelationalTableStore` allocate 8 KB pages via `BufferManager.allocate_page()`, read/write through `pin_page()` / `unpin_page()`, and expose zero-copy `np.frombuffer` views.
- **Execution Wiring:** `bridge.py` passes the engine's `BufferManager` instance into `RelationalTableStore` during database initialization/open.

---

## 2. Eviction & Telemetry Verification

- **Genuine Accounting:** `buffer_hits` and `buffer_misses` are recorded from actual `pin_page()` accesses—not synthesized.
- **Forced Eviction Test (`tests/test_phase3_engine_completion.py`):** Verified with a 4-frame `BufferManager` pool that scanning/accessing more than 4 pages triggers genuine clock-sweep evictions, reloads pages accurately without data loss, and reports non-zero `buffer_hits` and `buffer_misses` in query telemetry.
- **Scope Note:** Numeric `RAW` `ColumnChunk`s are buffer-managed; variable-length string chunks and graph/HNSW in-memory structures remain outside the 8 KB `BufferManager` frame pool.
