# Akasic-Hybrid Demo & Backend Recon (Step 0.1 & 0.2)

This document inventories the runtime environment, existing API routes, datagen presets, baseline simulation code, and Step 0.2 bug-hunt findings verified directly against brute-force Python ground truth.

---

## 1. Python Environment & Packages

Checked inside `.venv` (`CPython 3.12.6`, Windows 11 AMD64):

| Component | Status | Version / Details | Notes |
|---|---|---|---|
| `fastapi` | Installed | `0.164.0` | Serves REST + web console |
| `uvicorn` | Installed | `0.54.0` | ASGI server on `127.0.0.1:8000` |
| `numpy` | Installed | `2.0.2` | Columnar arrays, zero-copy views |
| `scipy` | Installed | `1.18.1` | — |
| `scikit-learn` | Installed | `1.9.1` | `DecisionTreeClassifier` GBDT router |
| `numba` | Installed | `0.68.1` | Vectorized JIT relational kernels |
| `sqlite3` | Built-in | `3.45.3` | Used by local conventional simulation |
| `hnswlib` | Not installed | — | No MSVC compiler (`cl.exe: None`); check win_amd64 wheel in Part 2 (`conn-0`); local simulation in Part 1 falls back cleanly to standalone worker `HNSWIndex` if absent |
| `psycopg` / `psycopg2` | Not installed | — | Scheduled for Part 2 (`conn-0` / `conn-1`) |
| `neo4j` | Not installed | — | Scheduled for Part 2 (`conn-0` / `conn-1`) |
| `pymilvus` / `qdrant_client` / `chromadb` | Not installed | — | Scheduled for Part 2 (`conn-0` / `conn-1`) |
| `playwright` | Not installed | — | Chrome binary installed (`Program Files\Google\Chrome\...`); CDP WebSocket walker available |
| `docker` / `psql` / `neo4j` CLI | Not installed | — | `java` (`java8path`) and `winget` detected on host; detailed Part 2 recon deferred to Step 6 (`conn-0`) |

---

## 2. Existing Endpoint Inventory (`akasic/api/server/app.py`)

- `POST /query` & `POST /v1/query`: Executes hybrid SQL/Cypher queries via `Connection.execute`.
- `POST /explain`: Prepends `EXPLAIN ANALYZE` if missing and returns `explain_text` + `plan_record`.
- `GET /schema`: Returns `catalog.to_dict()`.
- `GET /stats`, `GET /api/stats/buffer`, `GET /api/stats/vector`, `GET /api/stats/graph`, `GET /health`: Live telemetry endpoints.
- `GET /telemetry`: Recent `PlanAuditRecord` and `sys_exec_telemetry` entries.
- `POST /compact`, `POST /checkpoint`: Compaction and WAL checkpoint triggers.
- `GET /api/scenarios/predictive_safety`: Imperative Python pipeline in `akasic/api/scenarios/predictive_safety.py`.
- `POST /api/planner/simulate`: Exposes `AnalyticalCostModel`, `GBDTStrategyRouter`, `DeclarativeRecallPredictor`, plus nearest cached row in `results/rq1_alqp_comparison.csv`.
- `POST /api/compare/run`, `POST /api/compare/crash`: Prototype comparison endpoints added prior to UI 2.0 (will be superseded by `/api/demo/run` and `/api/demo/crash` using real measured multi-store execution).

---

## 3. Baseline Code & Datagen Inventory

- **`benchmarks/rq4_decoupled.py`**: Contains `DecoupledSystemBaseline` (in-memory SQLite relational filter -> JSON serialize -> Python adjacency BFS -> JSON serialize -> `HNSWIndex` vector search -> JSON serialize).
  - *Observation*: In `rq4_decoupled.py`, `SQLite` runs `:memory:` and `BFS` runs in the same Python process. Step 1 (`akasic/demo/conventional.py`) upgrades this into a genuine file-backed SQLite DB, an isolated subprocess graph worker over local TCP/pipe with `pickle` serialization, and an isolated vector worker/boundary (`hnswlib` when available, standalone HNSW fallback logged honestly).
- **`akasic/datagen/ev_workload.py`**:
  - Presets: `'tiny'` (50 vehicles, 20 road nodes), `'demo'` (300 vehicles, 80 road nodes, 15 stations, 180 reports, 200 telemetry readings), `'bench'` (2000 vehicles).
  - Seed: `random_seed=42`.
  - Cold/warm load timing (`demo` preset): ~12s fresh generation; ~3.7s WAL replay reopen (well under the 10s Reset target using pristine file copy).

---

## 4. Step 0.2 Bug-Hunt Findings & Fixes Applied

Testing every planned Demo Catalog command directly against the engine revealed 7 concrete bugs:

1. **Missing CLI/Catalog Commands (`SHOW TABLES`, `DESCRIBE`, `STATS`, `UPDATE`, `DELETE`, `COMPACT`, `CHECKPOINT`, `SHOW WAL/SEGMENTS/BUFFER`, `BEGIN/COMMIT/ROLLBACK`)**:
   - *Cause*: `HybridParser.parse()` raised `Unsupported SQL/Cypher statement` and `EngineCoordinator.execute_ast()` lacked handlers.
   - *Fix*: Added parser rules and real execution handlers in `grammar.py`, `bridge.py`, `store.py`, and `recovery.py`.
2. **Non-Vector `SELECT` Running Random HNSW Search**:
   - *Cause*: `_execute_select` unconditionally selected a vector index even when `ORDER BY distance(...)` was absent, truncating pure SQL filters to `limit_k=10` random vector results and ignoring `GROUP BY`/`COUNT`/`AVG`/`ORDER BY col`.
   - *Fix*: Separated Mode 1 (Exact Relational / Graph / Dijkstra / Aggregate execution) from Mode 2 (ALQP Vector / Hybrid Top-K), and tracked `ast.has_explicit_limit` so `LIMIT` is applied only when specified.
3. **Fake Join Hydration & Ignored Graph Traversal (`CAN_REACH`)**:
   - *Cause*: `_execute_select` parsed `ast.graph_pattern` and `JOIN ... ON` equijoins, but never executed CSR traversal (`bfs_k_hop`) or equijoins, instead hydrating joined columns via `store.get_row_by_offset(off % store.total_rows)`—which returned `"South Tech Hub"` from `regions` instead of `"Indiranagar Hub #02"` from `charging_stations` and ignored `c.operational_status = 'AVAILABLE'`.
   - *Fix*: Implemented `_execute_joins` running actual CSR + `EdgeDeltaBuffer` traversals (`bfs_k_hop` / bipartite `CAN_REACH`) and hash-based equijoins, preserving `qualified_predicates` per table alias and passing `precomputed_valid_offsets` into Strategy A/B/C.
4. **Vector Index Mismatch & Missing Semantic Embeddings**:
   - *Cause*: Queries with `ORDER BY distance(i.embedding, ...)` on `JOIN incident_reports i` fell back to `vehicles`' `vehicle_embeddings`, and `ev_workload.py` never computed text embeddings (`embed_text_deterministic`) during report inserts.
   - *Fix*: Added `order_by_vector_alias` resolution in `grammar.py` + `bridge.py`, parameterized `$vec` inserts in `INSERT INTO`, and populated real deterministic semantic embeddings + correlated vehicle cluster embeddings in `ev_workload.py`.
5. **Declarative Recall `ef_search` Ignored**:
   - *Cause*: `bridge.py` called `strategy_runners` with default `ef_search=50` instead of `DeclarativeRecallPredictor.predict_initial_ef(ast.target_recall, k=ast.limit_k, dim=dim)`.
   - *Fix*: Wired `predict_initial_ef` dynamically so `WITH RECALL 0.80` vs `0.99` adjusts beam exploration.
6. **`telemetry_readings` Data Loss on Reopen + Missing Vehicle Spatial Columns**:
   - *Cause*: `ev_workload.py` bypassed WAL when populating `telemetry_readings` (`0` rows after reopen) and omitted `road_node_id`, `latitude`, `longitude` on `vehicles`.
   - *Fix*: WAL-logged telemetry batch inserts in `ev_workload.py` and added deterministic road node + coordinate attributes on `vehicles` and `charging_stations`.
7. **`BETWEEN` Predicate Split & Dangling `AND` After Graph Pattern Strip**:
   - *Cause*: `_split_and` in `grammar.py` split `col BETWEEN lo AND hi` in half on `AND`, and removing `WHERE ... AND (n)-[:REL]->(...)` left a trailing `AND` that corrupted the adjacent numeric predicate (`test_parser_hybrid_select`).
   - *Fix*: Masked `BETWEEN ... AND ...` before splitting top-level `AND`s and trimmed dangling leading/trailing `AND` tokens after pattern extraction.
