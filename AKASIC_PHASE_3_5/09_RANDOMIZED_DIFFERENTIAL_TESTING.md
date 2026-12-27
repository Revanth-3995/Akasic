# 09 — Randomized & Differential Testing Report (Phase 3.5)

## 1. Differential SQL Testing (`tests/test_phase3_5_correctness.py::test_sql_null_three_valued_logic_and_sqlite_differential`)

- **Reference:** `sqlite3` in-memory SQLite engine.
- **Coverage:** 18 queries × 2 execution modes (non-indexed columnar scan and `SecondaryHashIndex` fast path) = **36 differential comparisons** covering `NOT`, `OR`, `AND`, `NULL` comparisons (`!= NULL`, `< NULL`), `IN`/`NOT IN` with `NULL`, `BETWEEN ... AND NULL`, `IS [NOT] NULL`, empty strings, negative integers, `LEFT JOIN ... WHERE d.id IS NULL`, `GROUP BY ... HAVING`, and `ORDER BY` with multiple `NULL`s.
- **Result:** 36/36 exact matches.

## 2. Seeded Randomized Transaction Schedule (`test_statement_atomicity_and_randomized_schedule`)

- **Seed:** `random.Random(3501)`.
- **Workload:** 120 interleaved steps of `INSERT`, `UPDATE`, `DELETE` (70% `COMMIT`, 30% `ROLLBACK`) by writer session `w` concurrent with an active `BEGIN` snapshot in reader session `r`.
- **Oracle Check:** At every step, `r`'s `SELECT id, val FROM t` matched the pre-step committed oracle `r_snap` despite `w`'s concurrent commits and rollbacks.
