# 02 — Phase 4A Integrity Corrections

Evidence: [reproduce_phase4a_before.json](file:///c:/Users/REVANTH%20VISHNU%20REDDY/Desktop/Akasic/AKASIC_PHASE_4/baseline/reproduce_phase4a_before.json) vs [reproduce_phase4a_after.json](file:///c:/Users/REVANTH%20VISHNU%20REDDY/Desktop/Akasic/AKASIC_PHASE_4/evidence/reproduce_phase4a_after.json), and `tests/test_phase4_correctness_and_alqp2.py`.

1. **Defect 1 — Concurrent Foreign-Key Violation:**
   - **Before:** `child(10, ref=1)` and `DELETE FROM acct WHERE id = 1` both committed.
   - **Fix:** `Transaction.ref_set` (`mvcc.py`) tracks referenced parent keys; `bridge.py` enforces `self._commit_lock` and re-validates `commit_checks` (`fk`, `restrict`) at `COMMIT` and autocommit boundaries.
   - **After:** Rejected with `ValueError` / `WriteConflictError`; `child` remains empty and parent deletion is consistent.
2. **Defect 2 — Concurrent Graph Endpoint Violation & Resurrection:**
   - **Before:** `INSERT EDGE (3, 1)` + `DELETE acct(1)` both committed; reinserting `acct(1, 777)` resurrected the edge.
   - **Fix:** `INSERT_EDGE` records `ref_set` for both `src` and `dst` and re-validates `edge_endpoint` at `COMMIT` under `self._commit_lock`.
   - **After:** `COMMIT` fails with `WriteConflictError`; reinserting `acct(1, 777)` leaves `[]` incident edges.
3. **Defect 3 — Failed Multi-Row INSERT Leaves Partial Data:**
   - **Before:** `INSERT INTO codes (id, code) VALUES (1, 10), (2, 10)` raised `IntegrityError` but left `(1, 10)` in table & WAL.
   - **Fix:** Pre-validates intra-batch PK, single-column `UNIQUE`, composite `UNIQUE`, and vector dimensions/finiteness before `record_write` / `WAL` / `store.insert` (and cleans up autocommit `txn` on error).
   - **After:** Zero rows survive in memory or across WAL reopen.
