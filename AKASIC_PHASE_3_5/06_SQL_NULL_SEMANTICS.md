# 06 — SQL NULL Semantics & Differential Testing Report (Phase 3.5)

## 1. Three-Valued Logic Implementation

- **`_eval_bool_expr` (`bridge.py`):** Returns `True | False | None` (where `None` = `UNKNOWN`) with full Kleene 3VL truth tables for `AND`, `OR`, `NOT`, comparisons (`=`, `!=`, `<`, `<=`, `>`, `>=`), `BETWEEN`, `IN` (including `NULL` list elements), `LIKE_PREFIX`, `IS NULL`, and `IS NOT NULL`.
- **Parser (`grammar.py`):** Added `NOT IN`, `NOT BETWEEN`, `NOT LIKE`, `NULL`/`$param` operands in `BETWEEN`/`LIKE`, `having_expr` 3VL AST, aggregate expressions inside `HAVING` (`COUNT(bal) >= 1`), and `extra_on_expr` on `JOIN ON` instead of leaking into `WHERE`.
- **Vectorized Scan (`store.py`):** Masked all non-`IS [NOT] NULL` vectorized predicates with `~chunk.null_bitmap` (guarded when `null_bitmap is not None`) and handled `val is None` / `None in IN` cleanly.
- **Joins & Sorting (`bridge.py`):** Suppressed right-table `WHERE` pushdown on `LEFT JOIN` / `left_cross` so unmatched NULL-padded rows are filtered post-join, and made `ORDER BY` NULL-safe (`(v is not None, 0 if v is None else v)`).

## 2. Differential Results vs `sqlite3`

`test_sql_null_three_valued_logic_and_sqlite_differential` ran 18 SQL queries (including `NOT (bal = 999)`, `NOT (bal != 999)`, `bal = 0`, `bal != NULL`, `bal < NULL`, `IN (200, NULL)`, `NOT IN (200, NULL)`, `BETWEEN 0 AND NULL`, `LEFT JOIN ... WHERE d.id IS NULL`, `GROUP BY ... HAVING`, `ORDER BY bal ASC, id ASC`) against `sqlite3` across **both** non-indexed and `SecondaryHashIndex` paths with **100% row-count and value match**.
