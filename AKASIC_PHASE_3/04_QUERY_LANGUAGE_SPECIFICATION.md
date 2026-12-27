# 04 — Supported Query Language Specification (Phase 3)

This specification reflects the **verified** subset supported by `akasic/api/parser/grammar.py`, `akasic/api/binder/validator.py`, and `akasic/api/planner_bridge/bridge.py`.

---

## 1. Lexical & Structural Rules

- **Comments:** SQL `--` single-line comments and `/* ... */` block comments are stripped before clause parsing.
- **String Literals:** Single-quoted `'...'` literals are preserved; clause extraction uses `_search_unquoted` so keywords inside string literals (e.g., `'SELECT ... WHERE'`) are never misparsed as SQL clauses.
- **Transaction Control (TCL):** `BEGIN`, `COMMIT`, `ROLLBACK`.
- **Diagnostics:** `EXPLAIN <query>`, `EXPLAIN ANALYZE <query>`.

---

## 2. DDL & Index Statements

- `CREATE TABLE <name> (<col_def>, ...)` with column types, `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, `DEFAULT`, and `REFERENCES <parent_table>(<parent_col>)`.
- `CREATE VECTOR INDEX <name> ON <table>(<col>) ...`
- Secondary relational hash index creation via `RelationalTableStore.create_secondary_index(<col>)`.

---

## 3. DML & Graph Mutations

- `INSERT INTO <table> (<cols>) VALUES (<vals>)`
- `UPDATE <table> SET <col>=<val>, ... [WHERE <bool_expr>]`
- `DELETE FROM <table> [WHERE <bool_expr>]`
- `INSERT EDGE <rel_type> FROM <src_id> TO <dst_id> [PROPERTIES ...]`
- `DELETE EDGE <rel_type> FROM <src_id> TO <dst_id>`

---

## 4. Query (`SELECT`) & Hybrid Clauses

- **Projection:** `SELECT [DISTINCT] <expr_or_agg>, ...` including `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, qualified `alias.col`, and vector distance expressions.
- **From & Joins:**
  - `FROM <table> [AS <alias>]`
  - `INNER JOIN <table> [AS <alias>] ON <cond>`
  - `LEFT [OUTER] JOIN <table> [AS <alias>] ON <cond>`
- **Graph Pattern Clauses:**
  - `MATCH (<src>)-[:<REL_TYPE>*<min>..<max>]->(<dst>)` (exact or bounded hops, optional node labels/aliases)
  - `MATCH_TRIANGLES` (worst-case optimal triangle enumeration via `leapfrog_intersect`)
- **Boolean `WHERE` Expressions (Recursive-Descent AST):**
  - `BoolAnd`, `BoolOr`, `BoolNot`, `BoolPred` supporting arbitrary parenthesized `(...)`, `AND`, `OR`, `NOT`, comparisons (`=`, `!=`, `<`, `<=`, `>`, `>=`), `BETWEEN`, `IN`, `LIKE`, `IS NULL`, `IS NOT NULL`.
- **Grouping & Filtering:** `GROUP BY <cols>` and `HAVING <bool_expr>`.
- **Ordering & Pagination:** `ORDER BY <col1> [ASC|DESC], <col2> [ASC|DESC], ...`, `LIMIT <n>`, `OFFSET <m>`.
- **Vector Recall Control:** `WITH RECALL <target>` (e.g., `WITH RECALL 0.95`).

---

## 5. Semantic Validation & Failure Guarantees

- Invalid tables, columns, aliases, ambiguous references, invalid hop bounds, invalid recall targets, mismatched vector dimensions, non-finite vectors, or unsupported clauses fail explicitly with descriptive binder/validation errors instead of silently dropping clauses.
