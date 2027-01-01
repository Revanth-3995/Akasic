# Unified Query Language

Akasic-Hybrid parses a unified SQL/Cypher hybrid language using Lark (`akasic/api/parser/grammar.py`) and binds it against the multi-model catalog (`akasic/api/binder/validator.py`).

## Supported Syntax

- **DDL**: `CREATE NODE TABLE`, `CREATE REL TABLE`, `CREATE VECTOR INDEX ... USING HNSW (dim=..., metric=...)`, `SHOW TABLES`, `DESCRIBE <table>`
- **DML**: `INSERT INTO ... VALUES ...`, `UPDATE ... SET ... WHERE ...`, `DELETE FROM ... WHERE ...`
- **Transactions**: `BEGIN`, `COMMIT`, `ROLLBACK`
- **Hybrid Queries**:
  - Relational predicates (`=`, `!=`, `<`, `<=`, `>`, `>=`, `BETWEEN`, `IN`, `LIKE`, `IS NULL`, `AND`, `OR`, `NOT` with three-valued logic)
  - Cypher-style graph joins: `JOIN <target> <alias> ON (<src>)-[:<REL_TYPE>*<min>..<max>]->(<dst>)`
  - Vector distance: `distance(<col>, $param)` in `SELECT` and `ORDER BY`
  - Declarative recall: `WITH RECALL <r*>` (e.g., `WITH RECALL 0.95`)
  - Diagnostics: `EXPLAIN` and `EXPLAIN ANALYZE`

### Unsupported SQL Features
The current SQL subset does **not** support Common Table Expressions (CTEs / `WITH`), window functions, correlated subqueries, `UNION`, or `RIGHT` / `FULL OUTER` joins.

## The Four EV Fleet Demonstration Queries

All four presets run against the deterministic seed-42 Bengaluru EV fleet workload (300 vehicles, 80 road nodes, 15 charging stations, 1,200 `CAN_REACH` edges, 366 `road_edges`, and 64-dimensional cosine embeddings).

### 1. Flagship 3-Model Predictive Safety Join
```sql
SELECT v.id, v.model, c.station_name, distance(i.embedding, $fault) AS sim
FROM vehicles v
JOIN charging_stations c ON (v)-[:CAN_REACH*1..3]->(c)
JOIN incident_reports i ON i.vehicle_id = v.id
WHERE v.battery_soc < 0.20 AND c.operational_status = 'AVAILABLE'
ORDER BY distance(i.embedding, $fault) ASC WITH RECALL 0.95 LIMIT 5;
```
- Combines relational filtering, 1–3 hop CSR graph traversal, and `incident_reports_embedding` similarity search. Returns 5 rows with natural Strategy A selection.

### 2. Regime A — Selective Pre-Filtering
```sql
SELECT v.id, v.model, v.battery_soc, distance(v.embedding, $q) AS dist
FROM vehicles v
WHERE v.battery_soc < 0.20 AND v.id < 35
ORDER BY distance(v.embedding, $q) ASC WITH RECALL 0.95 LIMIT 5;
```
- Restrictive predicate ($\sigma_g \approx 0.0167$, $\hat{\sigma}_l \approx 0.0238$, positive GLS). Naturally routes to **Strategy A**.

### 3. Regime B — Filtered HNSW Traversal
```sql
SELECT v.id, v.model, v.battery_soc, distance(v.embedding, $q) AS dist
FROM vehicles v
WHERE v.status = 'available'
ORDER BY distance(v.embedding, $q) ASC WITH RECALL 0.95 LIMIT 5;
```
- Permissive predicate with dense valid neighborhood ($\sigma_g = 0.6$, $\hat{\sigma}_l \approx 0.9762$, positive GLS). Naturally routes to **Strategy B**.

### 4. Regime C — Vector-First Post-Filtering (GLS Trap)
```sql
SELECT v.id, v.model, v.battery_soc, distance(v.embedding, $q) AS dist
FROM vehicles v
WHERE v.battery_soc < 0.20 AND v.fleet_id = 2
ORDER BY distance(v.embedding, $q) ASC WITH RECALL 0.95 LIMIT 5;
```
- Sparse local neighborhood despite moderate global selectivity ($\sigma_g \approx 0.1067$, $\hat{\sigma}_l \approx 0.0238$, negative GLS $\approx -2.16$). Naturally routes to **Strategy C**.
