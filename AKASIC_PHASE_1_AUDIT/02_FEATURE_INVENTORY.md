# 02 — Complete Feature Inventory

> Machine-readable inventory also saved to `evidence/diagnostics/feature_inventory.json`.  
> Status taxonomy: `VERIFIED WORKING` | `PARTIALLY WORKING` | `IMPLEMENTED BUT UNVERIFIED` | `BROKEN` | `MOCKED OR SIMULATED` | `HARDCODED` | `UNUSED OR DISCONNECTED` | `DOCUMENTED ONLY` | `MISSING` | `BLOCKED FROM VERIFICATION`

---

## 1. Storage & Kernel Features

| Feature | Source & Entry Point | UI Access | Status | Supporting Evidence & Limitations |
|---|---|---|---|---|
| Columnar Relational RowGroups & ZoneMaps | `akasic/storage/relational/store.py` (`RelationalTableStore`, `ZoneMap`) | Indirect (`/query`, `/app/ask`) | **VERIFIED WORKING** | `diag_storage_results.json`: `score >= 25.0` skipped 1/2 RowGroups; 72 tests pass. |
| Dictionary Encoding | `store.py:140-144` (`ColumnChunk.from_array`) | None | **VERIFIED WORKING** | Triggered when `unique < n * 0.5 and n > 16`. |
| Run-Length Encoding (RLE) | `store.py:109-111` (`get_decompressed_data`) | None | **UNUSED OR DISCONNECTED** | Decoder exists, but `from_array()` never emits `RLE`. |
| Numba/NumPy Vectorized Kernels | `akasic/storage/relational/kernels.py` | Indirect | **VERIFIED WORKING** | Used by `store.scan()`. Cold JIT causes ~700 ms first-call spike. |
| PK / NOT NULL / UNIQUE / CHECK Constraints | `store.py:244-293` | Indirect (DDL/DML) | **PARTIALLY WORKING** | Single-col PK/UNIQUE/NOT NULL/CHECK work; composite `unique_constraints` ignored; malformed CHECK silently passes (`L291-292`). |
| Foreign Key Referential Integrity | `akasic/catalog/schema.py:27` (`ColumnDef.references`) | None | **DOCUMENTED ONLY** | Metadata field exists; never validated on INSERT/UPDATE/DELETE. |
| Dual-Direction CSR Graph & BFS/Dijkstra | `akasic/storage/graph/csr.py`, `traversal.py` | Indirect (`/query`, `/demo`) | **VERIFIED WORKING** | `diag_storage_results.json`: cycle termination, disconnected inf, Dijkstra shortest path verified. |
| Dynamic Graph EdgeDeltaBuffer | `akasic/storage/graph/delta.py:89` (`out_neighbors`) | Indirect | **BROKEN** | `commit_ts <= snapshot_ts < tombstone_ts` fails (`INF_TS < INF_TS` is `False`) whenever `snapshot_ts == INF_TS`, hiding active delta edges until `merge_into_csr()`. |
| Native HNSW Vector Index | `akasic/storage/vector/hnsw.py` | Indirect (`/query`) | **PARTIALLY WORKING** | Recall@10 = 1.0 verified; **bug**: duplicate `entity_offset` creates orphan searchable node on `delete()`. |
| HNSW-LSM Tree & Compactor | `akasic/storage/vector/lsm.py`, `compactor.py` | `POST /compact`, `COMPACT` | **PARTIALLY WORKING** | Compaction & tombstone pruning verified (`diag_storage_results.json`), but `M=16, ef_construction=100` are hardcoded (`lsm.py:51`, `compactor.py:95`), ignoring `VectorIndexDef`, and segments have no disk persistence. |
| 64-bit Unified Entity ID | `akasic/catalog/entity_id.py` | None | **VERIFIED WORKING** | `table_id:16 \| offset:48` pack/unpack verified at max bounds. Cross-store cascade on graph edges missing on UPDATE/DELETE. |
| 8 KB Clock-Sweep BufferManager | `akasic/storage/buffer_manager/pool.py` | `/api/stats/buffer`, `SHOW BUFFER` | **UNUSED OR DISCONNECTED** | Unit tests & zero-copy ablation pass, but `pin_page`/`unpin_page`/`get_float32_view` are **never called** by any of the 3 stores. `hit_rate` defaults to `1.0` on 0 accesses. |
| Shared CRC32 WAL & 2-Pass Recovery | `akasic/storage/wal/wal.py`, `recovery.py` | `POST /checkpoint`, `SHOW WAL`, `/api/demo/crash` | **PARTIALLY WORKING** | Truncated tail + cross-store crash recovery verified (`diag_txn_wal_results.json`, `test_crash_process.py`). **Bug**: `bridge.py:442-477` mutates memory *before* `wal_manager.append`. |
| MVCC Snapshot Isolation & Conflict Detection | `akasic/storage/txn/mvcc.py` | `BEGIN`/`COMMIT`/`ROLLBACK`/`AS OF SNAPSHOT` | **PARTIALLY WORKING** | `TransactionManager` unit tests pass, **but** `bridge.py` never calls `record_write()`, calls `commit()` before DML execution, and `ROLLBACK` fails to undo `DELETE` (`diag_txn_wal_results.json`). |
| Spatial Encoding (Haversine, 3D, BBox, Morton) | `akasic/spatial/encoding.py` | `WITHIN_RADIUS(...)` | **VERIFIED WORKING** | Verified in `diag_storage.py` and trace `6_three_model_hybrid`. |
| Temporal Patch Engine | `akasic/temporal/patch.py` | `/api/scenarios/predictive_safety` | **VERIFIED WORKING** | `get_as_of`, sliding window, and slope aggregates verified. Assumes sorted append order. |
| Vector Quantization Extension | `akasic/extensions/quantization/__init__.py` | None | **MISSING** | Empty 0-byte file. |

---

## 2. Query Language, Execution & ALQP Features

| Feature | Source & Entry Point | UI Access | Status | Supporting Evidence & Limitations |
|---|---|---|---|---|
| Hybrid SQL/Cypher/Vector Parser | `akasic/api/parser/grammar.py` | `/query`, `/app/ask`, `/demo`, CLI | **PARTIALLY WORKING** | Regex/string-split parser. Supports `SELECT`, `JOIN`, `WHERE` (`AND` only), `GROUP BY`, `ORDER BY`, `LIMIT`, `WITH RECALL`. **Bug (`L461`)**: `(alias:Label)` Cypher syntax silently fails to match. No `OR`, subqueries, `EXPLAIN VERBOSE`, or `DROP`/`ALTER`. |
| Semantic Binder | `akasic/api/binder/__init__.py` | None | **MISSING** | Empty 0-byte file. Missing columns silently return `None`. |
| Relational/Graph Execution & Joins | `akasic/api/planner_bridge/bridge.py` | `/query`, `/app/ask` | **PARTIALLY WORKING** | Works for single-table scans, `JOIN`, `CAN_REACH` CSR join, `GROUP BY`, `dijkstra_distance`. No join reordering; `planning_time_ms` in Mode 1 includes scan/join time (`683.9 ms` in trace 1). |
| Vectorized Operator Pipeline & SIP | `akasic/execution/operators/engine.py`, `sip.py` | None | **UNUSED OR DISCONNECTED** | Never imported or called by `EngineCoordinator`. |
| WCO Leapfrog Triejoin | `akasic/execution/wco_join/leapfrog.py` | None (Demo `WCO` uses SQL/Cypher) | **UNUSED OR DISCONNECTED** | Only called in `benchmarks/ablations.py` (where it is ~20x slower than Naive). Never wired into `bridge.py`; Demo `2-Min Tour` WCO Cypher query returns HTTP 400. |
| Factorized Execution Trees | `akasic/execution/factorized/tree.py` | None | **UNUSED OR DISCONNECTED** | Only imported as a type hint in `strategy_runners.py:19,34`; never instantiated. |
| ECQO Online Micro-Prober | `akasic/planner/ecqo/prober.py` | `/api/planner/simulate` | **PARTIALLY WORKING** | Layer-0 BFS + Beta prior + momentum cache work, but only probes `segments[0]` (`L83-86`), and cache key omits query vector/cluster. |
| Hardware-Calibrated Analytical Cost Model | `akasic/planner/cost_model/model.py`, `gls.py` | `/api/planner/simulate` | **PARTIALLY WORKING** | Live calibration works; `rq1_planner.py:182` inverts `compute_gls(sg, sl)` args; `gap_cost_model_fit` shows poor correlation (`r=-0.12` for A due to cold-start). |
| GBDT Strategy Router | `akasic/planner/gbdt/router.py` | Live `/query` & `/api/planner/simulate` | **PARTIALLY WORKING** | Actually a `DecisionTreeClassifier(max_depth=5)` trained at `N=20,000` with hardcoded `sg >= 0.20 -> B` override. Causes scale-mismatch regret at `N=800`. |
| Strategy A / B / C Execution | `akasic/execution/strategies/strategy_runners.py` | Live `/query` | **VERIFIED WORKING** | Genuinely distinct algorithms: A (pre-filter + exact), B (inline HNSW), C (blind 2-hop HNSW). |
| Declarative Recall (`WITH RECALL r*`) | `akasic/planner/recall/predictor.py` | `/query`, `/app/ask`, `/demo` | **PARTIALLY WORKING** | `predict_initial_ef` runs live; `estimate_recall` and `should_terminate` early-stopping are **never called**. |
| Predictive Safety Pipeline | `akasic/api/scenarios/predictive_safety.py` | `GET /api/scenarios/predictive_safety` | **VERIFIED WORKING** | Runs live 6-step Python pipeline (`3.5 ms` in trace 7), though imperative rather than parsed SQL. |
| Query Cancellation | `client.py`, `bridge.py`, `app.py` | None | **MISSING** | No cancellation mechanism exists. |

---

## 3. API, CLI, Connectors, Benchmarks & Web UI Features

| Feature | Source & Entry Point | UI Access | Status | Supporting Evidence & Limitations |
|---|---|---|---|---|
| FastAPI Query & Admin Endpoints | `akasic/api/server/app.py` | Web UI & HTTP | **VERIFIED WORKING** | `/query`, `/v1/query`, `/explain`, `/schema`, `/stats`, `/compact`, `/checkpoint`, `/telemetry` all run live. (`/health` is static). |
| Typer CLI & Interactive REPL | `akasic/api/cli/repl.py` | Terminal (`akasic`) | **PARTIALLY WORKING** | `repl`, `load`, `bench`, `verify` work; `serve --db` silently ignores `--db` (`L99-106`). |
| External Connectors (PG, Neo4j, Qdrant) | `akasic/connectors/*.py`, `importer.py` | `#/app/connect`, `#/app/import` | **PARTIALLY WORKING** | Backend connectors are real, but SQL/Cypher identifier interpolation lacks escaping, Neo4j edge imports aren't WAL-logged, and UI `Test`/`Import` buttons hit 404/422 while showing fake success toasts. |
| Compare Latency Endpoint (`/api/compare/run`) | `app.py:475-555` | `#/app/compare` | **MOCKED OR SIMULATED** | Executes a query, **discards `live_ms`**, and returns arithmetic formulas of `N` mislabeled `"provenance": "LIVE"`. `/api/compare/crash` is hardcoded `"DESIGN"`. |
| Ask Console ALQP Plan Panel | `web/app.js:816, 854-862` | `#/app/ask` | **HARDCODED** | Always displays `STRATEGY B`, `σ̂_l = 0.060`, `12 vectors`, `0.07 ms` regardless of query. `Export CSV` exports stale preset columns after custom SQL. |
| Unified Data Browser | `web/app.js`, `web/index.html` | `#/app/data` | **HARDCODED** | 3 static summary cards; no interactive row/graph/vector browsing. |
| Presenter Demo Studio & 17-Cmd Catalog | `akasic/demo/catalog.py`, `#/demo` | `#/demo` | **PARTIALLY WORKING** | 16/17 commands execute live; `2-Min Tour` fails with HTTP 400 on `WCO Leapfrog Triangles`. Only 2 stopwatch cards shown (not 3). |
| Live OS Crash Recovery Test (`os._exit(1)`) | `akasic/demo/crash_worker.py`, `POST /api/demo/crash` | `#/demo` | **VERIFIED WORKING** | Spawns real subprocess, `os._exit(1)` mid-txn, verifies 0 orphans in Akasic vs 1 orphan in SQLite/Real Stack. |
| Benchmark Suite (`RQ1`–`RQ5`, `Ablations`, `Gap`) | `benchmarks/*.py` | `#/` chart (`CACHED`) | **PARTIALLY WORKING** | Runs real engine components, but bypasses `EngineCoordinator`/SQL/WAL, lacks JIT warmup in RQ1/RQ4, and has asymmetric connection setup in `real_stack_adapter.py`. |
