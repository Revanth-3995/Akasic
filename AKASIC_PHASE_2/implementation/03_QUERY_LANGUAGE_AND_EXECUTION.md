# 03 — Query Language and Execution

## 1. Supported Grammar Subset (`akasic/api/parser/grammar.py`)
- **Supported:** `SELECT` (projections, aliases, `COUNT/SUM/AVG/MIN/MAX`, `distance()`, `dijkstra_distance()`), `FROM [alias] [AS OF [SNAPSHOT] ts]`, `JOIN ... ON`, `CROSS JOIN`, `MATCH` (supporting `(v)`, `(:Label)`, `(v:Label)`, `[r:REL*min..max]`, `*k`, `->`/`<-`/`→`, `{prop: val}`), `WHERE` (`AND` conjunctions, `=`, `!=`, `<>`, `<`, `<=`, `>`, `>=`, `BETWEEN`, `LIKE`, `IS [NOT] NULL`, `IN`, `WITHIN_RADIUS`), `GROUP BY`, `ORDER BY`, `LIMIT`, `WITH RECALL r*` (`0 < r* <= 1`), `EXPLAIN [ANALYZE]`, DDL (`CREATE [NODE|REL] TABLE`, `CREATE VECTOR INDEX`), DML (`INSERT`, `UPDATE`, `DELETE`), TCL (`BEGIN`, `COMMIT`, `ROLLBACK`).
- **Explicitly Rejected (`ValueError`):** `OR`, `HAVING`, `UNION`/`INTERSECT`/`EXCEPT`, `LEFT`/`RIGHT`/`FULL`/`OUTER`/`NATURAL JOIN`, subqueries `(SELECT ...)`, `OFFSET`, `OVER (...)`, `EXISTS (...)`, `DROP`, `ALTER`.

## 2. Semantic Validation (`akasic/api/binder/validator.py`)
`SemanticBinder.validate(ast, catalog, params)` validates: table existence, column existence, alias resolution, ambiguous unqualified columns across joins, duplicate aliases, relationship table existence, graph node label existence, hop bounds (`min >= 1`, `max >= min`), missing `$param` parameters, `GROUP BY` / aggregate rules, `JOIN ON` references, and vector dimension mismatches.

## 3. Genuine 3-Model Hybrid Execution
Verified in `tests/test_phase2_correctness.py::test_three_model_hybrid_against_bruteforce_reference`: relational filtering (`battery_soc < 0.20`), CSR graph traversal (`CAN_REACH*1..2` to `AVAILABLE` hubs), and cosine HNSW ranking (`ORDER BY distance(...) WITH RECALL 0.99`) exclude trap vectors that pass vector similarity but fail hub status, relational filter, or are deleted, matching an independent brute-force reference.
