# 06 — Relational Storage and Schema Report (Phase 3)

## 1. Physical Storage & Compression (`akasic/storage/relational/store.py`)

- **Columnar Representation:** Tables store data in `ColumnChunk` objects inside row groups.
- **BufferManager Integration:** Numeric `RAW` `ColumnChunk`s are backed by 8 KB pages allocated via `BufferManager.allocate_page()`, accessed through `pin_page()`, `unpin_page()`, and zero-copy `np.frombuffer` views.
- **Run-Length Encoding (RLE):** `ColumnChunk._try_rle_encode()` compresses chunks when `len > 16` and run count `<= 0.4 * n`, storing `(values, lengths)` pairs and participating in live scans/materialization.
- **Secondary Hash Indexing:** `SecondaryHashIndex` + `RelationalTableStore.create_secondary_index()` accelerates equality predicates and populates `stats["rows_scanned"]` and `stats["used_index"]`.

---

## 2. Schema, Constraints & Integrity

- **Supported Constraints:** `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, `DEFAULT`, and `FOREIGN KEY` (`REFERENCES` with `RESTRICT` / `NO ACTION` default semantics).
- **Multi-Entry Validation:** All writes through `bridge.py` pass through the same relational constraint validation and MVCC transaction context.
- **Canonical Catalogue vs Domain Schemas:** The database engine catalogue is dynamically maintained per database instance, decoupled from the EV workload, University (128d) workload, and E-Commerce (32d) workload.

---

## 3. Verification Evidence

- `tests/test_relational.py` and `tests/test_phase3_engine_completion.py` verified RLE encoding/decoding, `SecondaryHashIndex` lookup (`used_secondary_index=True` and reduced `rows_scanned`), 4-frame `BufferManager` eviction correctness, and differential equivalence against SQLite (`84 passed, 1 skipped, 1 deselected` overall).
