# Akasic-Hybrid: Phase 6 Verified Evidence Package (29 December 2026 Signature Set)

- **Approved Academic Title:** Akasic-Hybrid: A Multi-Model Database Engine with Adaptive Query Planning
- **Research Paper Title (Preserved):** Akasic-Hybrid: Adaptive Query Planning for Filtered Vector Search in a Multi-Model Database
- **Approved Guide Spelling:** `Dr. Pratiba D` (Report / Academic Front Matter) · `Pratiba D` (Research Paper)
- **Earlier Submission Baseline:** 20 December 2026 · **Signature Set Target:** 29 December 2026
- **Evidence Collection Date:** 2026-12-27
- **Repository Branch:** `feat/akasic-phase-5-final-engineering`
- **Repository HEAD:** `51cebcd01de229d3e878da4891d8156895ac87c1`
- **Working Tree State:** Dirty (`51` status lines preserved untouched; see [repo_state.json](AKASIC_PHASE_6/evidence/repo_state.json))
- **Primary Source of Truth:** Latest Phase 5 source snapshot, disposable DB runs, live UI captures, and Phase 5/historical result artifacts. Original submission `.docx`/`.pdf` files, `AI_content.pdf`, `plagiarism.pdf`, source code, UI, and `results/*` were **not** modified.

---

## 1. Source, Schema, Normalization & Diagram Evidence

### 1.1 Editable Source Search & Inventory
- Searched the entire workspace and extracted submission ZIP (`1RV24CS227,1RV24CS226,1RV24CS208-20261227T130414Z-1-001.zip`, 11 files inventoried in [submission_docx_summary.json](AKASIC_PHASE_6/evidence/submission_docx_summary.json)).
- **Original editable sources for `ER_Diagram.pdf`, `conceptual_ER_schema_chen.png`, `relational_ER_schema_physical.png`, embedded DFD drawings in `Akasic_Hybrid_DFD (1).docx`, and `DBMS_paper_Revised_final.pdf`:** **UNAVAILABLE** (no `.drawio`, `.puml`, `.mmd`, `.tex`, `.dot`, `.vsdx`, or `.pptx` sources exist in the ZIP or repository).
- **Available repository documentation sources:** `docs/PAPER_SOURCE.md` (161,707 bytes), `docs/NORMALIZATION.md`, `docs/SCHEMA.md`, `docs/ARCHITECTURE.md`, `sql/schema_ev.sql`, and rendered figures under `docs/figures/`.
- **Excluded detection reports (by instruction):** `AI_content.pdf` and `plagiarism.pdf` are **excluded** from `AKASIC_PHASE6_VERIFIED_EVIDENCE.zip`.

### 1.2 EV Demo Seed-42 Schema, Counts & Persistence Audit
Executed via disposable database script [audit_ev_demo_seed42.py](AKASIC_PHASE_6/tests/audit_ev_demo_seed42.py) (`generate_ev_workload("demo", tmp_dir, random_seed=42)`, closed and reopened; full catalog dump in [ev_demo_seed42_audit.json](AKASIC_PHASE_6/evidence/ev_demo_seed42_audit.json)):

- **Composition:** **9 node tables**, **2 relationship definitions** (`road_edges`, `CAN_REACH`), **3 vector indexes** (`vehicle_embeddings`, `incident_reports_embedding`, `report_embeddings`, all `DIM 64`, `METRIC cosine`).
- **Row / Edge Counts Before & After Reopen (Identical):**

| Object | Kind | Before Reopen | After Reopen | Source / Loading Path |
|---|---|---:|---:|---|
| `regions` | Node Table | 4 | 4 | Public SQL `INSERT` |
| `road_nodes` | Node Table | 80 | 80 | Public SQL `INSERT` |
| `fleets` | Node Table | 4 | 4 | Public SQL `INSERT` |
| `vehicles` | Node Table + HNSW | 300 | 300 | Public SQL `INSERT` + `$vec` |
| `charging_stations` | Node Table | 15 | 15 | Public SQL `INSERT` |
| `weather_events` | Node Table | 4 | 4 | Public SQL `INSERT` |
| `telemetry_readings` | Node Table | 200 | 200 | Direct `t_store.insert()` + batch WAL `INSERT_REL` + `COMMIT` |
| `incident_reports` | Node Table + HNSW | 180 | 180 | Public SQL `INSERT` + `$emb` |
| `maintenance_reports` | Node Table + HNSW | 180 | 180 | Public SQL `INSERT` + `$emb` |
| `road_edges` | Rel CSR (`road_nodes -> road_nodes`) | 366 | 366 | Direct `CSRGraph.from_edges()` (bypasses SQL/WAL) |
| `CAN_REACH` | Rel CSR (`vehicles -> charging_stations`) | 1,200 | 1,200 | Direct `CSRGraph.from_edges()` (bypasses SQL/WAL) |

- **Road Edges Verification:** `366` directed entries = `366` unique directed `(src, dst)` pairs = `183` unique undirected `{u, v}` pairs (`366 / 2 = 183`).
- **Referential Resolution:** All 11 scalar link columns resolve 100% (`true` in `ref_resolution`), **even though `schema_sql` in `akasic/datagen/ev_workload.py` declares zero `REFERENCES` clauses** (the 11 links are **logical associations** in the EV DDL, whereas Akasic's engine does enforce `REFERENCES` when declared in user schemas).
- **Schema Quirks Verified:**
  - `charging_stations.station_name == charging_stations.name`: `0/15` (`name` appends `" (EMERGENCY)"` / `" (STANDARD)"`; `station_name` is the base name).
  - `vehicles.(latitude, longitude) == road_nodes.(latitude, longitude)`: `0/300` (vehicle coordinates are perturbed by `uniform(-0.0012, 0.0012)` around `road_nodes`).
  - `telemetry_readings`: uses surrogate `id` (`0..199`) + `(ts, soc_pct, velocity_kmh, battery_temp_c, vehicle_id)`; populated directly via `RelationalTableStore.insert()` + WAL batch (`akasic/datagen/ev_workload.py:259-295`).
  - University & E-commerce workloads exist separately in fixture/test scripts and are not part of the EV schema (`ALSO_BOUGHT`, not `CO_PURCHASE`).

### 1.3 EV Schema Candidate Keys, Functional Dependencies, Anomalies & Normal Forms

| Relation | Candidate Keys | Supported / Inferred FDs | Unknown / Unverified FDs | Potential Anomalies (without FK/UNIQUE) | Normal Form Assessment |
|---|---|---|---|---|---|
| `regions` | `{id}` (PK) | `id -> name, boundary_geojson, zone_type` | `name -> id` (not enforced UNIQUE) | Duplicate region names; unreferenced orphan delete | **BCNF** (single key `{id}`, all non-key attrs depend solely on `id`) |
| `road_nodes` | `{id}` (PK) | `id -> latitude, longitude, pos_enc_3d, region_id`; `(latitude, longitude) -> pos_enc_3d` | `(lat, lon) -> id` | `pos_enc_3d` is deterministically derived from `(lat, lon)` -> transitive FD | **2NF / 3NF violation** if `(lat, lon) -> pos_enc_3d` is treated as FD; **BCNF** only if `pos_enc_3d` is treated as materialized projection |
| `fleets` | `{id}` (PK) | `id -> name, operator, region_id` | `name -> id, operator` | Duplicate fleet names; dangling `region_id` (no SQL FK) | **BCNF** w.r.t. `{id}` |
| `vehicles` | `{id}` (PK) | `id -> vin, model, status, battery_soc, battery_health_pct, fleet_id, road_node_id, latitude, longitude` | `vin -> id` (VIN not declared UNIQUE in DDL) | Duplicate VINs possible; dangling `fleet_id`/`road_node_id` | **3NF / BCNF** w.r.t. `{id}` (becomes BCNF with `vin` UNIQUE) |
| `charging_stations` | `{id}` (PK) | `id -> name, station_name, capacity_kw, operational_status, is_emergency_hub, node_id, latitude, longitude` | `name <-> (station_name, is_emergency_hub)` | Update anomaly between `name` suffix and `is_emergency_hub` / `station_name` | **2NF** (derived/redundant `name` vs `station_name + is_emergency_hub`) |
| `weather_events` | `{id}` (PK) | `id -> event_type, severity, start_ts, end_ts, region_id` | `(region_id, start_ts, event_type) -> id` | Overlapping events; dangling `region_id` | **BCNF** w.r.t. `{id}` |
| `telemetry_readings` | `{id}` (PK) | `id -> ts, soc_pct, velocity_kmh, battery_temp_c, vehicle_id` | `(vehicle_id, ts) -> id` | Duplicate `(vehicle_id, ts)` readings; dangling `vehicle_id` | **BCNF** w.r.t. `{id}` |
| `incident_reports` | `{id}` (PK) | `id -> vehicle_id, fault_code, narrative` | `narrative -> fault_code` | Dangling `vehicle_id`; duplicated narrative text across vehicles | **BCNF** w.r.t. `{id}` |
| `maintenance_reports` | `{id}` (PK) | `id -> report_text, vehicle_id, station_id, weather_event_id` | `(vehicle_id, station_id, report_text)` | Dangling `vehicle_id`, `station_id`, `weather_event_id` | **BCNF** w.r.t. `{id}` |
| `road_edges` (CSR) | `{id}` (PK), `(src, dst)` | `id -> src, dst, length_m, speed_limit_kmh`; `(src, dst) -> id` | Undirected symmetry (`length_m`, `speed_limit_kmh` duplicated on `(u,v)` & `(v,u)`) | Asymmetric edit of `(u,v)` vs `(v,u)` | **BCNF** as directed edge relation |
| `CAN_REACH` (CSR) | `{id}` (PK), `(src, dst)` | `id -> src, dst, hops, energy_cost`; `hops -> energy_cost` (`1.5 * hops` in generator) | General workloads need not tie `energy_cost` to `hops` | Stored `hops` property can diverge from actual multi-hop graph traversal depth | **3NF** if `energy_cost` is derived from `hops`, **BCNF** if independent |

### 1.4 Editable Diagrams, Flow Ledger & Cross-Level Balancing
All 8 editable Mermaid (`.mmd`) definitions and rendered PNGs were generated via [generate_diagrams.py](AKASIC_PHASE_6/diagrams/generate_diagrams.py):
- Conceptual ER (Chen): [01_conceptual_er_chen.mmd](AKASIC_PHASE_6/diagrams/01_conceptual_er_chen.mmd) · [PNG](AKASIC_PHASE_6/diagrams/01_conceptual_er_chen.png)
- Physical ER: [02_physical_er.mmd](AKASIC_PHASE_6/diagrams/02_physical_er.mmd) · [PNG](AKASIC_PHASE_6/diagrams/02_physical_er.png)
- DFD Level 0: [03_dfd_level0.mmd](AKASIC_PHASE_6/diagrams/03_dfd_level0.mmd) · [PNG](AKASIC_PHASE_6/diagrams/03_dfd_level0.png)
- DFD Level 1: [04_dfd_level1.mmd](AKASIC_PHASE_6/diagrams/04_dfd_level1.mmd) · [PNG](AKASIC_PHASE_6/diagrams/04_dfd_level1.png)
- DFD Level 2 (P2 — Adaptive Planning): [05_dfd_level2_p2.mmd](AKASIC_PHASE_6/diagrams/05_dfd_level2_p2.mmd) · [PNG](AKASIC_PHASE_6/diagrams/05_dfd_level2_p2.png)
- DFD Level 2 (P5 — WAL & Recovery): [06_dfd_level2_p5.mmd](AKASIC_PHASE_6/diagrams/06_dfd_level2_p5.mmd) · [PNG](AKASIC_PHASE_6/diagrams/06_dfd_level2_p5.png)
- System Architecture: [07_system_architecture.mmd](AKASIC_PHASE_6/diagrams/07_system_architecture.mmd) · [PNG](AKASIC_PHASE_6/diagrams/07_system_architecture.png)
- ALQP v1/v2 Flow: [08_alqp_flow.mmd](AKASIC_PHASE_6/diagrams/08_alqp_flow.mmd) · [PNG](AKASIC_PHASE_6/diagrams/08_alqp_flow.png)

**Balanced Flow Ledger (Level 0 <-> Level 1 <-> Level 2):**
- **Level 0 External Entities:** `Interactive User / API Client`, `Workload Importer / Seed Generator`, `Offline Benchmark / Trainer` (kept strictly separate from online query execution).
- **Level 0 <-> Level 1 Boundary Check:**
  - `Query, Params, Txn Cmd` (User -> P0) maps to User -> P1 (`SQL+Cypher+Vector Query`) and User -> P4 (`BEGIN/COMMIT/ROLLBACK/DML`).
  - `Rows, Plan Telemetry, Status` (P0 -> User) maps to P6 -> User (`JSON/UI Rows + EXPLAIN`).
  - `DDL, Batch Rows, CSR Edges` (Importer -> P0) maps to P1/P4 -> D1..D4.
  - `Training Config & Queries` / `Metrics & Model Artifacts` (Trainer <-> P0) remain isolated in the offline benchmark/training path (`benchmarks/`, `CostSensitiveRouterV2.fit_from_records`).
- **Level 1 <-> Level 2 Check (P2 & P5):**
  - P2 inputs (`Bound AST`, `D2`, `D4`) decompose cleanly into `2.1` (global selectivity), `2.2` (probe gate & LRU cache), `2.3` (ECQO / Wilson CI prober), `2.4` (cost model v1/v2), `2.5` (strategy router) -> output `Chosen Strategy + ef_search`.
  - P5 inputs (`WALRecord` from P4, `D5: akasic.wal`) decompose cleanly into `5.1` (LSN/CRC32 builder), `5.2` (appender & flush), `5.3` (redo replay on connect), `5.4` (checkpoint marker).

---

## 2. Genuine Live Visual & API Evidence

- **Server Command:** `.venv\Scripts\python.exe run.py demo` (`http://127.0.0.1:8000`, `1440x900` viewport, sample EV fleet dataset).
- **Captured Live Screenshots (`AKASIC_PHASE_6/screenshots/`):**
  - [ui_01_landing.png](AKASIC_PHASE_6/screenshots/ui_01_landing.png) — Landing page (`/`)
  - [ui_02_dashboard_home.png](AKASIC_PHASE_6/screenshots/ui_02_dashboard_home.png) — Home/Dashboard (`#/app/home`)
  - [ui_03_data_schema_top.png](AKASIC_PHASE_6/screenshots/ui_03_data_schema_top.png) & [ui_04_data_schema_bottom.png](AKASIC_PHASE_6/screenshots/ui_04_data_schema_bottom.png) — Data/Schema Browser (`#/app/data`)
  - [ui_05_ev_query_top.png](AKASIC_PHASE_6/screenshots/ui_05_ev_query_top.png) & [ui_06_ev_query_result_and_plan.png](AKASIC_PHASE_6/screenshots/ui_06_ev_query_result_and_plan.png) — Coherent EV Query & Result/ALQP Plan (`#/app/ask`)
  - [ui_07_explain_analyze_top.png](AKASIC_PHASE_6/screenshots/ui_07_explain_analyze_top.png) & [ui_08_explain_analyze_plan.png](AKASIC_PHASE_6/screenshots/ui_08_explain_analyze_plan.png) — `EXPLAIN ANALYZE` run (`#/app/ask`)
  - [ui_09_predictive_safety_top.png](AKASIC_PHASE_6/screenshots/ui_09_predictive_safety_top.png) & [ui_10_predictive_safety_result_and_plan.png](AKASIC_PHASE_6/screenshots/ui_10_predictive_safety_result_and_plan.png) — Predictive Safety Preset (`#/app/ask`)
  - [ui_11_demo_console.png](AKASIC_PHASE_6/screenshots/ui_11_demo_console.png) & [ui_12_demo_explain_http400.png](AKASIC_PHASE_6/screenshots/ui_12_demo_explain_http400.png) — Guided Presenter Console (`#/demo`)

### 2.1 Coherent EV Query Execution (UI vs Public Python API)
Query tested:
```sql
SELECT v.id, s.name, distance(v.embedding, $q) AS dist
FROM vehicles v JOIN charging_stations s
ON (v)-[:CAN_REACH*1..1]->(s:charging_stations)
WHERE v.battery_soc < 0.20
ORDER BY distance(v.embedding, $q) ASC WITH RECALL 0.95 LIMIT 5;
```
- **UI vs API Parameter Difference:** `#/app/ask` has no parameter input box for `$q`; submitting `$q` via `POST /query` uses the backend's implicit default vector (`$fault`), whereas Python API tests passed `params={"q": [0.125] * 64}` explicitly. Both returned the exact same 5 rows on the seed-42 demo:
  1. `v.id=161` | `s.name="GridHub Station #14 (STANDARD)"` | `dist=0.7783`
  2. `v.id=35` | `s.name="Silk Board Rapid Depot (STANDARD)"` | `dist=0.8214`
  3. `v.id=28` | `s.name="MG Road FastCharge Hub (STANDARD)"` | `dist=0.8311`
  4. `v.id=133` | `s.name="MG Road FastCharge Hub (STANDARD)"` | `dist=0.8570`
  5. `v.id=7` | `s.name="GridHub Station #9 (STANDARD)"` | `dist=0.8797`
- **What Is Ranked & Caveats:** Ranks `vehicles.embedding` (64-D cosine HNSW-LSM `vehicle_embeddings`) for vehicles with `battery_soc < 0.20` joined over 1-hop `CAN_REACH` CSR edges to `charging_stations`. **No `operational_status = 'AVAILABLE'` filter is applied** in this query.
- **Strategy & Timing:**
  - Strategy: `STRATEGY A (HYBRID_3_MODEL)` (`σ_g = 0.143333`, `σ̂_l = 0.119048`, `GLS = -0.2678`, `40` probe samples in `0.4345 ms`, `43` distance evals, `ef_search = 51`, `r* = 0.95`).
  - **UI Displayed Timing:** `10.43 ms` total (`3.77 ms` plan / `6.66 ms` exec).
  - **API JSON Timing (`POST /query`):** `total_time_ms = 10.4337 ms`, `planning_time_ms = 3.7745 ms`, `execution_time_ms = 6.6592 ms`. DCE estimates: `A = 43.03`, `B = 364.15`, `C = 409.207`.

### 2.2 Separate Predictive-Safety Query & Observed UI Limitations
- **Predictive-Safety Preset (`#/app/ask`):** `Flagship 3-Model Predictive Safety Join` (filters `v.battery_soc < 0.20 AND c.operational_status = 'AVAILABLE'`, joins `CAN_REACH*1..3` and `incident_reports`, ranks `distance(i.embedding, $fault)`). Returned 5 rows (`#161 Rivian R1T`, `#35 Tesla Model 3`, `#28 Hyundai Ioniq 5`, `#133 Hyundai Ioniq 5`, `#7 BYD Atto 3`), `Strategy A`, `26` evals, UI `13.33 ms` (`1.86 ms` plan / `11.47 ms` exec), API `13.3255 ms`.
- **Observed UI Limitations (Verified):**
  1. `#/app/data` cards display `0 active rows` and `Edges: live • Delta: 0` despite 300 vehicles and 1,200 `CAN_REACH` edges being live.
  2. Prefixing `EXPLAIN ANALYZE` in `#/app/ask` populates `explain_output` in `POST /query` JSON, but **the UI does not render `explain_output`**.
  3. `#/demo` `EXPLAIN ANALYZE Cost Model` (`CMD_EXPLAIN_PLAN`) returned `HTTP 400 Bad Request` on `POST /api/demo/run`.
  4. **Graph path visualization:** Not supported in the current UI (`0` `<canvas>` elements).

### 2.3 Matching Figure Captions (Report Figs 16–20 & Paper Figs 1, 2, 5)
- **Report Fig 16 / Paper Fig 1:** *Akasic-Hybrid Web Dashboard (`#/app/home`) and Unified Data Browser (`#/app/data`) showing the 9 EV node tables, 2 CSR edge sets, and WAL LSN telemetry (`2395`) on the seed-42 demo (`1440x900`).*
- **Report Fig 17 / Paper Fig 5:** *Coherent 3-model EV query (`battery_soc < 0.20`, 1-hop `CAN_REACH`, `WITH RECALL 0.95 LIMIT 5`) executed on `#/app/ask`, returning 5 ranked vehicles (`#161, #35, #28, #133, #7`) in `10.43 ms` (`3.77 ms` plan / `6.66 ms` exec) via Strategy A.*
- **Report Fig 18:** *ALQP execution plan breakdown (`HOW IT RAN`) for the exact EV query (`σ_g = 0.1433`, `σ̂_l = 0.1190`, `GLS = -0.2678`, `40` probe samples, `43` distance evals, `ef_search = 51`); note that raw `EXPLAIN ANALYZE` text is returned via API JSON (`explain_output`) rather than rendered in the card.*
- **Report Fig 19 / Paper Fig 2:** *EV Schema & Physical Graph Connectivity (`02_physical_er.png` — 80 `road_nodes`, `366` directed `road_edges` = `183` undirected links, `15` `charging_stations`, `1,200` `CAN_REACH` edges), replacing missing live UI graph-canvas rendering.*
- **Report Fig 20:** *Verified Phase 5/6 terminal regression & gate suite (`100 passed, 1 skipped, 1 deselected` in `pytest`, `9/9` gates passed in `run.py verify`).*

---

## 3. Transaction Visibility, Concurrency & Test Suite Results

### 3.1 Controlled Two-Row Autocommit Partial-Insert Visibility Test
Executed [test_partial_insert_visibility.py](AKASIC_PHASE_6/tests/test_partial_insert_visibility.py) without modifying source code (temporarily wrapping `RelationalTableStore.insert` with `threading.Event` and `finally` release; output in [partial_insert_visibility.json](AKASIC_PHASE_6/evidence/partial_insert_visibility.json)):
- **Observed Result:** While the writer paused immediately after inserting row 1 `(1, 100)` of `INSERT INTO t_vis (id, val) VALUES (1, 100), (2, 200);`, the concurrent reader `SELECT id, val FROM t_vis ORDER BY id ASC;` completed without blocking (`reader_timed_out: false`) and observed **1 row** (`[{"id": 1, "val": 100}]`). After writer release and commit, both `conn` and a freshly reopened connection observed **2 rows**.
- **Classification:** **Partial publication observed (`observed_during_count = 1`); no fix exists in `feat/akasic-phase-5-final-engineering`.** Statement-level atomicity and cross-store snapshot claims in academic documents **must be qualified** accordingly.

### 3.2 Executed Test Suites & Verification Gates

| Command | Scope | Result | Exit Code | Log |
|---|---|---|---:|---|
| `.venv\Scripts\python.exe AKASIC_PHASE_6\tests\test_partial_insert_visibility.py` | Disposable 2-session partial insert visibility | `observed_during_count=1` (partial visibility confirmed) | `0` | [partial_insert_visibility.json](AKASIC_PHASE_6/evidence/partial_insert_visibility.json) |
| `.venv\Scripts\python.exe -m pytest tests/test_phase5_concurrency_and_empirical.py tests/test_phase4_correctness_and_alqp2.py -v` | Phase 4 & Phase 5 FK/graph race, atomicity, ALQP v2 tests | `9 passed in 9.37s` | `0` | [pytest_phase4_5.log](AKASIC_PHASE_6/evidence/pytest_phase4_5.log) |
| `.venv\Scripts\python.exe -m pytest tests -v -m "not slow"` | Full non-slow test suite (`102` collected) | `100 passed, 1 skipped, 1 deselected in 100.87s` (`test_real_connectors_import_and_three_way` skipped; 1 `slow` test deselected) | `0` | [pytest_non_slow.log](AKASIC_PHASE_6/evidence/pytest_non_slow.log) |
| `.venv\Scripts\python.exe run.py verify` | 9 Definition-of-Done verification gates | `9/9 PASSED` | `0` | [run_verify.log](AKASIC_PHASE_6/evidence/run_verify.log) |

---

## 4. Scientific, Algorithmic & Claim-by-Claim Evidence

### 4.1 Planner v1 (Default) vs v2 (Selectable): Exact Code Paths, Formulas & Defaults
Extracted in [planner_internals_audit.json](AKASIC_PHASE_6/evidence/planner_internals_audit.json):
- **Live Default vs Selectable:** `EngineCoordinator.__init__` sets `self.planner_mode: str = "alqp_v1"` (`akasic/api/planner_bridge/bridge.py:95`). `alqp_v2` (`ALQPv2Planner(ALQPv2Config())`, `bridge.py:100`) is selectable (`bridge.py:2179`). `DeclarativeRecallPredictor` early stopping is active only when `self.planner_mode == "alqp_v2"` (`bridge.py:2310`).
- **Selectivity & GLS (`akasic/planner/cost_model/gls.py:17-55`):**
  - $\sigma_g = \mathrm{clip}(\text{valid} / \text{total}, 10^{-6}, 1.0)$
  - $\text{GLS} = \log_2(\max(\sigma_l, 10^{-6}) / \max(\sigma_g, 10^{-6}))$
- **ALQP v1 Cost Model (`akasic/planner/cost_model/model.py:38-175`):** Distance Computation Equivalent (DCE) units, calibrated via 5,000 cosine distance calls and 100x10,000 float scans (`c_scan` clipped `[0.0001, 0.05]`, `c_pred = clip(3*c_scan, 0.0005, 0.10)`, `c_dist = 1.0`).
- **ALQP v2 Scale-Aware Cost Model (`akasic/planner/alqp_v2/cost_model_v2.py:32-153`):** Millisecond-proxy units (`us_per_dist_32=1.2`, `us_per_scan_row=0.04`, `us_per_offset_lookup=0.65`, `us_per_hnsw_hop=0.35`), scaled by `ExecutionFeedbackTracker` multipliers (`{"A":1.0,"B":1.0,"C":1.0}`).
- **ALQP v2 Probing & Cache (`akasic/planner/alqp_v2/prober_v2.py:44-420`):**
  - Progressive budget schedule `(8, 16, 32, 64)`, Wilson CI stopping threshold `ci_stop_width = 0.14`, EVOI/margin skip `margin_skip_ratio = 0.30`.
  - Bounded LRU `OrderedDict` (`max_cache_entries = 512`), keyed by `(db_id, table, index, pred_fp, query_sig, snapshot_ts, generation)`.
- **ALQP v2 Router (`akasic/planner/alqp_v2/router_v2.py:81-218`):**
  - `DecisionTreeClassifier(max_depth=5, min_samples_leaf=8, random_state=42)` (NOT a GBDT).
  - OOD fallback (`route` lines 197–201) -> `ood_fallback_to_cost_model`; margin fallback (`margin < 0.15`, line 211) -> `cost_best`; cost guard (`costs[learned] > 2.5 * costs[cost_best]`, line 215) -> `cost_guard_override`.
- **Recall Predictor (`akasic/planner/recall/predictor.py:27-83`):**
  - Initial `ef`: `max(k, 10)` if `r <= 0.5`; else `max(k, min(128, int(k + 11.0 * sqrt(dim/32.0) * (-ln(max(1.0 - r, 0.002))))))`. Worked examples: `(k=10, d=32, r=0.95) -> 42`; `(k=10, d=64, r=0.95) -> 56`.
  - Adaptive interval: `dt = max(dt_min, int(dt0_interval * max(0, r* - r_hat) / r*))` (`dt0=20`, `dt_min=5`).

### 4.2 Recomputed Phase 5 Track A & Track B Results
Recomputed directly from [phase5_track_a_raw.csv](AKASIC_PHASE_6/results/phase5_track_a_raw.csv) (300 rows = 10 policies x 30 configs up to N=25,000, k=10, target recall 0.95) and [phase5_track_b_e2e.json](AKASIC_PHASE_6/results/phase5_track_b_e2e.json) (see [section4_science_audit.json](AKASIC_PHASE_6/evidence/section4_science_audit.json)):

| Policy | n | Chosen (A/B/C) | Probed | Met Target | Mean Plan (ms) | Mean Exec (ms) | Mean Total (ms) | Mean Recall@10 | All-Query Sum Ratio vs Q-Oracle | Succ-Only Sum Ratio vs Q-Oracle |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `B1_static_5pct` | 30 | 8 / 22 / 0 | 0 | 14/30 (46.7%) | 0.0007 | 13.4235 | 13.4242 | 0.7867 | 0.9846 | 1.0606 |
| `B2_always_A` | 30 | 30 / 0 / 0 | 0 | 30/30 (100%) | 0.0000 | 13.7274 | 13.7274 | 1.0000 | 1.0069 | 1.0069 |
| `B3_always_B` | 30 | 0 / 30 / 0 | 0 | 6/30 (20.0%) | 0.0000 | 17.0971 | 17.0971 | 0.6956 | 1.2540 | 1.0797 |
| `B4_always_C` | 30 | 0 / 0 / 30 | 0 | 6/30 (20.0%) | 0.0000 | 166.5799 | 166.5799 | 0.6889 | 12.2180 | 1.9018 |
| `B5_cost_v1` | 30 | 23 / 7 / 0 | 0 | 25/30 (83.3%) | 0.0371 | 11.5323 | 11.5694 | 0.9300 | 0.8486 | 1.0130 |
| `B6_alqp_v1` | 30 | 12 / 17 / 1 | 30 | 18/30 (60.0%) | 0.7338 | 18.2784 | 19.0122 | 0.8300 | 1.3945 | 1.1824 |
| `B7_alqp_v2_synth` | 30 | 22 / 8 / 0 | 11 | 25/30 (83.3%) | 0.9641 | 11.6100 | 12.5741 | 0.9333 | 0.9223 | 1.1191 |
| `B8_cost_v2_gated` | 30 | 21 / 9 / 0 | 11 | 24/30 (80.0%) | 0.5683 | 10.1095 | 10.6778 | 0.9433 | 0.7832 | 1.0620 |
| `B9_empirical_tree` | 30 | 30 / 0 / 0 | 11 | 30/30 (100%) | 0.7613 | 13.7274 | 14.4887 | 1.0000 | 1.0627 | 1.0627 |
| `B10_residual_cost` | 30 | 19 / 11 / 0 | 11 | 23/30 (76.7%) | 0.9722 | 10.5317 | 11.5039 | 0.9300 | 0.8438 | 1.1354 |

- **Critical Qualifications:**
  - `B8_cost_v2_gated` has the lowest all-query mean total (`10.6778 ms`, ratio `0.7832`) **only because it misses the 0.95 recall target on 6/30 queries**; on successful-only queries its ratio is `1.0620`.
  - `B9_empirical_tree` chose `A` in **30/30** cases (`q_oracle` was `A: 28, B: 2`), making it strictly slower (`14.4887 ms`) than `B2_always_A` (`13.7274 ms`) by `0.7613 ms` planning overhead, and it reuses gated feature acquisition rather than timing full end-to-end feature extraction.
- **Track B (`phase5_track_b_e2e.json`, N=1000, dim=32, 5 API calls after warmup):**
  - `e2e_1pct`: v1 `5.2044 ms` -> v2 `4.3383 ms` (both Strategy A; v1 probed, v2 skipped; 10 rows).
  - `e2e_20pct`: v1 `4.9888 ms` -> v2 `5.3056 ms` (**v2 regression**, both Strategy A; 10 rows).
  - `e2e_60pct`: v1 `9.4297 ms` -> v2 `8.3033 ms` (both Strategy B; 10 rows).
  - Raw individual trial timings and recall IDs are **not** retained in `phase5_track_b_e2e.json` (summary medians/means + `result_count=10` only).

### 4.3 Historical `results/*` Inventory (Pre-Phase 5)
All files preserved untouched in `results/` and copied to `AKASIC_PHASE_6/results/`:
- `rq1_alqp_comparison.{csv,json}` (48 cases) — **Historical**
- `rq2_ecqo_microprobe.{csv,json}` (60 rows) — **Historical**
- `rq3_hnsw_lsm_streaming.{csv,json}` (7 rows) — **Historical**
- `rq4_unified_vs_decoupled.{csv,json}` (4 sizes, SQLite simulation, `speedup_factor: 0.87–0.88`) & `rq4_real_stack.{csv,json}` (5 rows) — **Historical**
- `rq5_declarative_recall.{csv,json}` (5 targets, `0.7 -> 0.944`, `ef=23`) — **Historical**
- `ablation_zerocopy.{csv,json}` (15,000 iters, `86.0 vs 91.65 ms`, `1.07x`) — **Historical microbenchmark**
- `ablation_wco_triangles.{csv,json}` (5 sizes; pure-Python WCO `speedup_factor: 0.05` vs naive — **retire any unqualified WCO speedup claim**)
- `gap_predictive_safety_breakdown.{csv,json}` (10 reps, imperative Python pipeline `0.735 ms` mean, 6 stages) — **Historical imperative pipeline (not SQL)**

### 4.4 Claim-by-Claim Verification Matrix (SRS, Report, Paper)

#### SRS Functional & Non-Functional Requirements (`Akasic_SRS (1).docx`)
- **Implemented & Verified:** `FR3` (batch load), `FR4` (WAL append), `FR6` (tombstone delete), `FR7` (MemTable flush), `FR12` (vector index DDL), `FR14` (hybrid SQL+Cypher+Vector), `FR15` (WITH RECALL in v2), `FR16` (`sigma_g`), `FR17` (ECQO / Wilson prober), `FR18` (GLS), `FR19` (DCE / ms cost models), `FR20` (A/B/C routing — without 2 ms universal guarantee), `FR22` (A/B/C execution), `FR23` (ranked results), `FR24` (CSR graph traversal), `FR25` (SQL subset), `FR26` (telemetry).
- **Partial / Scope-Qualified:** `FR1` (typed tables + packed entity IDs, no mandatory `entities` table), `FR2` (streaming via API/Python, not Kafka/stream broker), `FR5` (autocommit partial-insert visibility observed in §3.1), `FR8` (compaction exists via explicit call, not background daemon), `FR11` (8 KB buffer covers numeric RAW chunks only), `FR21` (in-memory telemetry/diagnostic log, not relational `query_plans` table), `FR27` (offline fit script/bootstrap, not GBDT persistence pipeline).
- **Planned / Unsupported (Retire or Mark Planned):** `FR9` (async HNSW edge repair), `FR10` (CSR pointer rewrite during vector compaction), `FR13` (automatic built-in text encoder on SQL `INSERT` — fixture uses `embed_text_deterministic` offline).
- **NFR1–NFR7:** `NFR1` (partial: no universal <2 ms or 10x QPS claim), `NFR2` (Python, not Rust/C++; WAL CRC32 verified), `NFR3` (single-node redo recovery verified; partial-insert visibility caveat), `NFR4` (no SIFT10M/YFCC runs), `NFR5` (verified on SQL subset), `NFR6–NFR7` (maintainability/portability via pytest & Numba fallback).

#### Report Tables 1–22 & Figures 1–20 (`Akasic_Hybrid_Report.docx`)
- **Tables 1–2:** Reconcile to verified FR1–27 & Phase 5/6 test layers (`100 passed, 1 skipped, 1 deselected`, `9/9` gates).
- **Tables 3–9:** Replace 23-entity / supertype / M:N / blanket-BCNF claims with §1.2–§1.3 verified 9-node EV schema and normal-form table.
- **Tables 10–13:** Align A/B/C execution, Python stack, Phase 5 Track A/B configs, and current test counts (retire 69-test / 85% coverage / 39.26 s gate claims).
- **Tables 14–20:** Use Phase 5 Track A/B (§4.2) as current; mark `rq1`–`rq5` and `gap_predictive_safety_breakdown` as Historical (§4.3).
- **Tables 21–22:** Re-evaluate H1–H5 honestly (H2/H3 partial, B9 30/30 Strategy A caveat).
- **Figures 1–8:** Replace with editable diagrams in `AKASIC_PHASE_6/diagrams/` (`01`–`08`).
- **Figures 9–15:** Use Phase 5 charts in `AKASIC_PHASE_6/results/01..04*.png` with recall-target qualifications, or explicitly label Historical `results/*`. Retire unqualified WCO triangle speedup (`ablation_wco_triangles`).
- **Figures 16–20:** Replace with live UI captures (`ui_01`–`ui_10`), `02_physical_er.png` (for missing graph canvas), and terminal test logs (§3.2).

#### Paper Tables I–IX, Figures 1–5, Equations 1–5 & Algorithm 1 (`DBMS_paper_Revised_final.pdf`)
- **Tables I–II:** Align presets (`tiny` 50, `demo` 300, `bench` 2000) and Track A (up to 25k) / Track B (1k).
- **Tables III–IV:** Replace or mark Historical; use §4.2 Phase 5 Track A table.
- **Tables V–VIII:** Mark `rq2`, `rq3`, `rq5`, `rq4` SQLite sim as Historical; **Table IX** (`gap_predictive_safety_breakdown`) must be labeled imperative Python pipeline, not SQL.
- **Figs 1, 2, 5:** Use captions & screenshots from §2.3; **Figs 3–4:** Use Phase 5 charts with target-miss qualifications.
- **Eqs 1–3 (`σ_g`, `σ̂_l`, `GLS`):** Match `gls.py:17-55` (§4.1). **Eq 4 (Regret / Cost):** `(plan_ms + exec_ms) / q_oracle_ms`. **Eq 5 (q-error):** Historical `rq2` only. **Algorithm 1:** Update unconditional 32-node probe to versioned `alqp_v1` vs `alqp_v2` (EVOI gate + Wilson 8->16->32->64 + fallback).
- **Bibliography Verification:** External bibliographic identifiers (DOIs/years/venues) were **not** verified against external bibliographic databases in this offline workspace; flag all paper citations for manual DOI/year verification before submission.

---

## 5. Limitations & Unresolved Human Decisions

1. **Autocommit Partial-Insert Visibility:** Confirmed 1-row partial read during a 2-row `INSERT` (§3.1). Requires either qualifying statement atomicity/isolation claims in academic docs or fixing writer publication visibility before claiming full statement atomicity.
2. **B9 Empirical Router:** Chose Strategy A on 30/30 Track A queries; slower than `Always-A` by `0.7613 ms`. Do not claim superior learned routing on Track A.
3. **Live UI Gaps:** `#/app/data` shows `0 active rows`, `#/app/ask` omits `$q` parameter box and raw `explain_output` text, `#/demo` `CMD_EXPLAIN_PLAN` returns HTTP 400, and no graph-path `<canvas>` exists.
4. **Human Decisions Needed Before 29 December 2026 Print:**
   - Decide whether to keep historical `rq1`–`rq5` / `ablation_*` results with explicit **Historical** labels or retire them (especially `ablation_wco_triangles` where `speedup_factor = 0.05`).
   - Verify all bibliography DOIs/years externally.
   - Decide whether to fix the 2-row `INSERT` partial visibility in code after Phase 6 or document the qualification in the report/paper.

---

## 6. Deliverables
1. **Verified Evidence Report:** `AKASIC_PHASE6_VERIFIED_EVIDENCE.md`
2. **Self-Contained Evidence Archive:** `AKASIC_PHASE6_VERIFIED_EVIDENCE.zip` (excludes `submission_extracted/`, `AI_content.pdf`, and `plagiarism.pdf`; all relative links verified).
