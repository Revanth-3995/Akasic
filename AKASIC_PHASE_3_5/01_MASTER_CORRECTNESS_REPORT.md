# 01 — Master Correctness Report (Phase 3.5)

**Branch:** `feat/akasic-phase-3-5-correctness`  
**Baseline Suite:** `84 passed, 1 skipped, 1 deselected in 37.54s` (`AKASIC_PHASE_3_5/baseline/pytest_baseline.txt`)  
**Final Suite:** `91 passed, 1 skipped, 1 deselected in 55.09s` (`AKASIC_PHASE_3_5/verification/pytest_final.txt`)  
**9-Gate Verification:** `9/9 gates PASSED` (`AKASIC_PHASE_3_5/verification/verify_final.txt`)

## Summary of Findings & Corrections

1. **Snapshot Isolation (Defect 1 — CRITICAL):** Propagated `session_snapshot_ts` and `reader_txn_id` across `_execute_select`, `UPDATE`, `DELETE`, `SecondaryHashIndex`, `strategy_runners.py`, and `ECQOMicroProber.probe`, and stopped `publish_txn()` from stripping old offsets from `SecondaryHashIndex` so historical snapshots can still locate older committed versions.
2. **Graph MVCC Visibility (Defect 2 — CRITICAL):** Added `owner_txn_id`, `tombstone_txn_id`, `csr_tombstones`, `publish_txn()`, `abort_txn()`, and non-destructive `snapshot_csr()` to `EdgeDeltaBuffer`, and propagated `reader_txn_id` through `traversal.py` and `bridge.py`.
3. **Graph Referential Integrity (Defect 3 — HIGH):** Parsed `FROM <src_table> TO <dst_table>` in `CREATE REL TABLE`, enforced MVCC-aware endpoint existence checks on `INSERT EDGE`, and enforced `RESTRICT` on node `DELETE` / PK `UPDATE` when incident edges exist.
4. **SQL NULL & Three-Valued Logic (Defect 4 — HIGH):** Implemented full 3VL (`True | False | None`) in `_eval_bool_expr`, `null_bitmap` masking in vectorized `RelationalTableStore.scan()`, `NOT IN`/`NOT BETWEEN`/`NOT LIKE`, 3VL `HAVING`, `LEFT JOIN` right-predicate pushdown suppression, and NULL-safe multi-column `ORDER BY`. Verified 100% agreement against `sqlite3` on both indexed and non-indexed paths.
5. **Numba Fallback Portability (Defect 5 — MEDIUM):** Fixed bare `@njit` fallback in `leapfrog.py`, `kernels.py`, and `distance.py`, verified in an isolated subprocess with `sys.modules["numba"] = None`.
6. **Vector Transaction Isolation (Additional Discovery — HIGH):** Added per-node MVCC metadata (`node_begin_ts`, `node_end_ts`, `node_owner_txn`, `node_tombstone_txn`), `publish_txn()`, `abort_txn()`, and snapshot-preserving compaction (`min_active_snapshot_ts`) across `HNSWIndex`, `HNSWLSMTree`, `VectorCompactor`, `strategy_runners.py`, and `bridge.py`.
