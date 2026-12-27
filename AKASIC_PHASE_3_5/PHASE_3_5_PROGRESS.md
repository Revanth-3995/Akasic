# Phase 3.5 Progress & Continuity Log

- **Current Branch:** `feat/akasic-phase-3-5-correctness`
- **Baseline Test Suite:** `84 passed, 1 skipped, 1 deselected in 37.54s` (`AKASIC_PHASE_3_5/baseline/pytest_baseline.txt`)
- **Final Test Suite:** `91 passed, 1 skipped, 1 deselected in 55.09s` (`AKASIC_PHASE_3_5/verification/pytest_final.txt`)
- **9-Gate Verification (`run.py verify`):** `9/9 gates PASSED` (`AKASIC_PHASE_3_5/verification/verify_final.txt`)

## Defects Reproduced & Resolved
1. **Defect 1 — Broken Snapshot Isolation:** Reproduced (`first=[{'bal': 100}]`, `second=[{'bal': 999}]`). Fixed by propagating `session_snapshot_ts` and `reader_txn_id` through `_execute_select`, `UPDATE`, `DELETE`, `SecondaryHashIndex`, `strategy_runners.py`, and `ECQOMicroProber.probe`, and keeping old versions in `SecondaryHashIndex` for older snapshots. Verified fixed (`first=[{'bal': 100}]`, `second=[{'bal': 100}]`).
2. **Defect 2 — Uncommitted Graph Edges Visible:** Reproduced (`during=[{'y.id': 1, 'id': 1}]`). Fixed with `owner_txn_id`, `tombstone_txn_id`, `csr_tombstones`, `publish_txn()`, `abort_txn()`, and `snapshot_csr()` on `EdgeDeltaBuffer` + `traversal.py` + `bridge.py`. Verified fixed (`during=[]`).
3. **Defect 3 — Missing Graph Referential Integrity:** Reproduced (`edge_id: 1, src: 3, dst: 99`). Fixed by parsing `FROM <src_table> TO <dst_table>` on `CREATE REL TABLE`, validating endpoint existence/visibility in `INSERT_EDGE`, and enforcing `RESTRICT` on node `DELETE` / PK `UPDATE`. Verified fixed (`ValueError` raised on `dst=99`).
4. **Defect 4 — SQL NULL & Three-Valued Logic:** Reproduced (`ids=[2, 3, 5]`). Fixed with 3-valued `_eval_bool_expr` (`True | False | None`), `null_bitmap` masking in vectorized `scan()`, `NOT IN`/`NOT BETWEEN`/`NOT LIKE`, `HAVING` 3VL, `LEFT JOIN` predicate pushdown suppression, and `ORDER BY` NULL sorting. Verified fixed (`ids=[2, 3]` and full SQLite differential match).
5. **Defect 5 — Numba Fallback Portability:** Reproduced (`TypeError: njit.<locals>.dec() takes 1 positional argument but 2 were given`). Fixed `@njit` / `@njit(...)` fallback in `leapfrog.py`, `kernels.py`, and `distance.py`. Verified fixed in isolated `sys.modules["numba"] = None` subprocess (`[2, 3]`).
6. **Additional Vector MVCC Isolation:** Added per-node `node_begin_ts`, `node_end_ts`, `node_owner_txn`, `node_tombstone_txn`, `publish_txn()`, `abort_txn()`, and `is_node_visible()` across `HNSWIndex`, `HNSWLSMTree`, `VectorCompactor`, and `strategy_runners.py`.
