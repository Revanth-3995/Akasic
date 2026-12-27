# 09 — Query Language Reference

- **Supported DDL:** `CREATE [NODE] TABLE` (with `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, `DEFAULT`, `REFERENCES`), `CREATE REL TABLE <name> (FROM <src> TO <dst>, ...)`, `CREATE VECTOR INDEX <name> ON <table>(<col>) METRIC <cosine|l2|ip> DIM <d> M <m> EF_CONSTRUCTION <ef>`.
- **Supported DML:** `INSERT INTO ... VALUES ...` (single & multi-row), `UPDATE ... SET ... WHERE ...`, `DELETE FROM ... WHERE ...`, `INSERT EDGE INTO ... (src, dst, ...) VALUES ...`, `DELETE EDGE FROM ... WHERE ...`.
- **Supported TCL & Diagnostics:** `BEGIN`, `COMMIT`, `ROLLBACK`, `EXPLAIN`, `EXPLAIN ANALYZE`, `SHOW TABLES`, `DESCRIBE <table>`.
- **Supported `SELECT` Clauses:** `SELECT [DISTINCT]`, `COUNT/SUM/AVG/MIN/MAX`, `INNER JOIN`, `LEFT [OUTER] JOIN`, Cypher `MATCH (x)-[:REL*min..max]->(y:lbl)`, `MATCH_TRIANGLES`, recursive-descent 3-valued `WHERE` (`AND`, `OR`, `NOT`, `(...)`, `=`, `!=`, `<>`, `<`, `<=`, `>`, `>=`, `BETWEEN`, `NOT BETWEEN`, `IN`, `NOT IN`, `LIKE`, `NOT LIKE`, `IS NULL`, `IS NOT NULL`), `GROUP BY`, `HAVING`, multi-column `ORDER BY`, `ORDER BY distance(...)`, `WITH RECALL <r>`, `LIMIT`, `OFFSET`.
- **Explicitly Unsupported:** Correlated subqueries, CTEs (`WITH ... AS`), window functions (`OVER (...)`), `RIGHT`/`FULL OUTER JOIN`, `UNION`.
