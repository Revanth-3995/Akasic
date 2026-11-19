# Akasic-Hybrid: Comprehensive Spec-Compliance Audit (Step 1)

**Date**: November 19, 2026  
**Auditor**: Autonomous Verification Agent (DeepMind Antigravity)  
**Host Architecture**: Windows 11 Enterprise AMD64, Intel 12th/13th Gen (10C/12T), CPython 3.12.6, Numba 0.68.1, NumPy 2.0.2  
**Baseline Git Tag**: `fix-0`  
**Target Git Tag**: `fix-1`

---

## 1. Executive Summary

An exhaustive line-by-line codebase audit was performed against every functional and performance requirement in the original project specification.
While the system has substantial working architecture (53 passing tests, 83% line coverage, Numba JIT active, 9 passing verify gates), several architectural gaps, missing test suites, and unverified assumptions were uncovered.

### Summary Status Counts:
- **DONE**: 30 items
- **PARTIAL**: 11 items
- **MISSING**: 5 items

### Critical Findings Requiring Fixes in Step 2:
1. **Missing Test Suites**: `tests/test_spatial.py`, `tests/test_temporal.py`, `tests/test_end_to_end_scenario.py`, and `tests/test_benchmarks_quick.py` (referenced in `docs/TRACEABILITY.md`) do not exist. As a consequence, `akasic/spatial/encoding.py` and `akasic/temporal/patch.py` have 0% test coverage.
2. **Missing Process-Kill Crash Test**: WAL recovery is tested in-process via memory resets; no test performs an actual process termination (`os._exit(1)`) or tests torn-page / corrupted CRC tail handling under process crash.
3. **Execution Operators Missing**: While the module docstring in `akasic/execution/operators/engine.py` advertises `FilterOperator`, `ProjectOperator`, `AntiJoinOperator`, `IntersectOperator`, and `AggregateOperator`, only `ScanOperator`, `VectorSearchOperator`, `ExpandOperator`, `HashJoinOperator`, and `TopKOperator` are defined.
4. **Insert-Time Constraint Enforcement**: `RelationalTableStore.insert()` appends directly to the MemTable without verifying `NOT NULL`, `CHECK`, `UNIQUE`, or `FOREIGN KEY` constraints.
5. **Heuristic-Trained Router**: `GBDTStrategyRouter._train_default_model()` generates synthetic training points labeled via hard-coded heuristic thresholds rather than measured empirical execution timings.
6. **Spatial Space-Filling Curves**: 3D Cartesian coordinates and Haversine distance are implemented, but Morton / Z-order space-filling curve encoding is absent.
7. **Python DBAPI Compliance**: `akasic.connect()` provides direct `conn.execute()`, but lacks standard PEP 249 `Cursor` abstraction with `fetchall()` and `fetchone()`.
8. **Server Endpoints**: FastAPI server lacks dedicated `GET /health` and separate `GET /stats/buffer`, `GET /stats/vector`, `GET /stats/graph` endpoints.
9. **Traceability Status**: All 34 requirements in `docs/TRACEABILITY.md` remain marked `PENDING`.

---

## 2. Section 1.1: Storage Substrate Audit

| Subsystem / Item | Status | Evidence (File + Line + Class/Function) | Defect / Gap / Analysis |
|---|:---:|---|---|
| **64-bit Entity ID** | **DONE** | `akasic/catalog/entity_id.py`: Lines 15-63 (`pack_entity_id`, `unpack_entity_id`, `pack_entity_ids_vectorized`, `unpack_entity_ids_vectorized`) | Correct `table_id:16 \| offset:48` layout. Full scalar and vectorized NumPy SIMD packing supported. Boundary checks enforced. |
| **Columnar Relational Store** | **DONE** | `akasic/storage/relational/store.py`: Lines 25-53 (`ZoneMap`), Lines 55-150 (`ColumnChunk`), Lines 151-174 (`RowGroup`), Lines 216-250 (`RelationalTableStore`) | Uniform row chunking (default 2048 rows), zone maps (min/max/nulls), decompressed array slicing, MemTable flushing to immutable row groups. |
| **Column Chunk Encodings** | **PARTIAL** | `akasic/storage/relational/store.py`: Lines 62, 98-107, 133-148 | `RAW`, `DICTIONARY`, and `RLE` encodings are implemented and verified. Bit-packing encoding is not implemented. |
| **Vectorized Predicate Kernels** | **DONE** | `akasic/storage/relational/kernels.py`: Lines 32-68, 70-186 (`_between_numeric_numba`, `_bit_and_numba`, `_bit_or_numba`, `_bit_not_numba`, `eval_comparison`) | Numba JIT acceleration compiled with active signatures; automatic fallback to NumPy when needed. Evaluates comparisons, ranges, IN, LIKE prefix, null checks. |
| **MVCC Snapshot Isolation** | **DONE** | `akasic/storage/txn/mvcc.py`: Lines 21-30 (`Transaction`), Lines 32-120 (`TransactionManager`); `store.py`: Lines 168-173 (`RowGroup.is_visible`) | Monotonic timestamp oracle, begin/end timestamp intervals, snapshot isolation visibility mask, first-committer-wins write-conflict detection (`WriteConflictError`). |
| **Graph Dual CSR** | **DONE** | `akasic/storage/graph/csr.py`: Lines 18-95 (`CSRGraph`) | Forward and backward indptr/indices arrays, edge properties mapped to positions, $O(1)$ neighbor slicing, save/load npz. |
| **Graph Delta Buffer & Merge** | **DONE** | `akasic/storage/graph/delta.py`: Lines 28-122 (`EdgeDeltaBuffer`) | Dynamic buffer for uncompacted edge inserts and tombstones with snapshot visibility; merges with static CSR into a new `CSRGraph`. |
| **Graph Traversals** | **DONE** | `akasic/storage/graph/traversal.py`: Lines 20-95 (`bfs_k_hop`), Lines 97-151 (`dijkstra_shortest_path`) | Bounded $k$-hop BFS with valid-offsets pushdown and edge property filtering; Dijkstra shortest paths with weighted edge lengths. |
| **HNSW Native Vector Index** | **DONE** | `akasic/storage/vector/hnsw.py`: Lines 24-140 (`HNSWIndex`), Lines 184-277 (`search`) | Hierarchical greedy descent, bottom-layer beam search with dynamic candidate queue, inline bitmask filtering, tombstone exclusion, Strategy C local navigation heuristics. |
| **HNSW-LSM Storage Tree** | **DONE** | `akasic/storage/vector/lsm.py`: Lines 21-45 (`VectorSegment`), Lines 46-70 (`VectorMemTable`), Lines 71-170 (`HNSWLSMTree`) | Geometric leveling (growth factor $T=4$), MemTable flush to Level 1, multi-segment top-k search with global deduplication. |
| **Vector Compactor & Edge Repair** | **DONE** | `akasic/storage/vector/compactor.py`: Lines 33-129 (`VectorCompactor`) | Background compaction pass, tombstone ratio triggering (threshold 0.20), dead node pruning, graph neighbor edge repair, copy-on-write atomic pointer swap. |
| **Unified WAL & LSN** | **DONE** | `akasic/storage/wal/wal.py`: Lines 21-39 (`WALRecord`), Lines 40-130 (`WALManager`) | Single append-only log covering REL, GRAPH, VEC; sequential LSN numbering; CRC32 checksum generation and verification; fsync support. |
| **Crash Recovery Replay** | **PARTIAL** | `akasic/storage/wal/recovery.py`: Lines 33-109 (`RecoveryManager`) | Committed transaction identification pass, idempotent replay into fresh MemTables, handling of truncated tails. **Gap**: Only tested in-process; needs out-of-process crash test with `os._exit(1)`. |
| **Unified 8KB Buffer Manager** | **DONE** | `akasic/storage/buffer_manager/pool.py`: Lines 23-35 (`BufferFrame`), Lines 37-162 (`BufferManager`) | Fixed 8,192 byte uniform frames, clock-sweep (second-chance) eviction, pin count tracking, dirty frame flushing, system frame telemetry. |
| **Zero-Copy Distance Views** | **DONE** | `akasic/storage/buffer_manager/pool.py`: Lines 163-176 (`get_float32_view`) | Direct `np.frombuffer(frame.data, dtype=np.float32)` without memory copying; toggleable `copy_mode` flag for ablation benchmarking. |

---

## 3. Section 1.2: Vectorized Execution & Joins Audit

| Subsystem / Item | Status | Evidence (File + Line + Class/Function) | Defect / Gap / Analysis |
|---|:---:|---|---|
| **Pipeline Operators** | **PARTIAL** | `akasic/execution/operators/engine.py`: Lines 49-83 (`ScanOperator`), Lines 85-130 (`VectorSearchOperator`), Lines 132-184 (`ExpandOperator`), Lines 186-241 (`HashJoinOperator`), Lines 243-285 (`TopKOperator`) | `ScanOperator`, `VectorSearchOperator`, `ExpandOperator`, `HashJoinOperator`, and `TopKOperator` exist. However, `FilterOperator`, `ProjectOperator`, `AntiJoinOperator`, and `IntersectOperator` are missing from the class definitions. |
| **Worst-Case-Optimal (WCO) Join** | **DONE** | `akasic/execution/wco_join/leapfrog.py`: Lines 14-38 (`LeapfrogArrayIterator`), Lines 40-72 (`leapfrog_intersect`), Lines 75-99 (`find_triangles_wco`) | Leapfrog Triejoin with fast binary search seek; AGM bound $O(\|E\|^{3/2})$ for cycle queries; verified against naive nested loop join. |
| **Factorized Representation Tree** | **DONE** | `akasic/execution/factorized/tree.py`: Lines 18-82 (`FactorizedNode`) | Prevents Cartesian product explosion on 1:N branches (`count_nodes` vs `count_flat_tuples`); lossless unrolling via `unroll_tuples`. |
| **Sideways Information Passing (SIP)** | **DONE** | `akasic/execution/operators/sip.py`: Lines 16-40 (`SIPContext`) | Passes candidate bitmasks bidirectionally between relational scan, graph reachability, and HNSW beam search. |
| **Physical Strategies A, B, C** | **DONE** | `akasic/execution/strategies/strategy_runners.py`: Lines 63-124 (`run_strategy_a_simd_prefilter`), Lines 126-170 (`run_strategy_b_factorized_join`), Lines 172-204 (`run_strategy_c_adaptive_navigation`) | All three strategies implemented end-to-end; verified against `run_exact_ground_truth`. |

---

## 4. Section 1.3: Adaptive Learned Query Planner (ALQP) Audit

| Subsystem / Item | Status | Evidence (File + Line + Class/Function) | Defect / Gap / Analysis |
|---|:---:|---|---|
| **Analytical Cost Model** | **DONE** | `akasic/planner/cost_model/model.py`: Lines 20-25 (`HardwareCoefficients`), Lines 38-172 (`AnalyticalCostModel`) | Hardware microbenchmark calibration (`c_scan`, `c_pred`, `c_dist`); Cost formulas for Strategies A, B, and C in Distance Computation Equivalents (DCE). |
| **ECQO Micro-Prober** | **DONE** | `akasic/planner/ecqo/prober.py`: Lines 26-37 (`ProbeResult`), Lines 39-213 (`ECQOMicroProber`) | Low-depth HNSW greedy descent; Beta prior $\hat{\sigma}_l = \frac{v + \alpha}{n_s + \alpha + \beta}$; confidence intervals; momentum smoothing ($\mu=0.8$); decaying learning rate ($\gamma=0.95$). |
| **GLS Divergence Metric** | **DONE** | `akasic/planner/cost_model/gls.py`: Lines 17-56 (`compute_global_selectivity`, `compute_local_selectivity_exact`, `compute_gls`) | Formally calculates $\text{GLS} = \log_2(\sigma_l / \sigma_g)$; flags attribute-embedding spatial correlation. |
| **GBDT Strategy Router** | **PARTIAL** | `akasic/planner/gbdt/router.py`: Lines 28-58 (`RouterFeatures`), Lines 73-200 (`GBDTStrategyRouter`) | 12 features extracted; sub-2ms inference; fallback to analytical cost model when confidence margin $< 0.15$. **Gap**: `_train_default_model` is trained on synthetic samples labeled with heuristic thresholds rather than empirical execution measurements. |
| **Declarative Recall (`WITH RECALL`)**| **DONE** | `akasic/planner/recall/predictor.py`: Lines 26-82 (`DeclarativeRecallPredictor`) | Predicts initial beam width `efSearch`; monitors search progress trajectory; dynamic interrogation intervals; triggers early termination when $\hat{r} \ge r^*$. |
| **EXPLAIN / EXPLAIN ANALYZE** | **DONE** | `akasic/planner/telemetry/logger.py`: Lines 20-43 (`PlanAuditRecord`), Lines 44-108 (`TelemetryLogger`) | Formats tree structure, estimated vs actual costs, GLS divergence factor, selected strategy, and operator execution latency. |

---

## 5. Section 1.4: Language & APIs Audit

| Subsystem / Item | Status | Evidence (File + Line + Class/Function) | Defect / Gap / Analysis |
|---|:---:|---|---|
| **SQL/Cypher Hybrid Grammar & Binder** | **DONE** | `akasic/api/parser/grammar.py`: Lines 25-50 (`ParsedQuery`), Lines 52-250 (`HybridParser`); `akasic/api/planner_bridge/bridge.py`: Lines 48-407 (`EngineCoordinator`) | Parses multi-model DDL/DML, graph path expressions `(v)-[:CAN_REACH*1..3]->(c)`, `distance(i.embedding, $q)`, and `WITH RECALL r*`. |
| **Python DBAPI Interface** | **PARTIAL** | `akasic/api/client.py`: Lines 31-62 (`Connection`, `connect`) | `akasic.connect()` and `conn.execute()` work. **Gap**: Standard PEP 249 `Cursor` interface with `cursor.fetchall()`, `cursor.fetchone()` is not implemented. |
| **Interactive CLI REPL** | **PARTIAL** | `akasic/api/cli/repl.py`: Lines 19-62 (`repl`), Lines 63-70 (`load`) | Rich colored formatting, multi-line buffer with semicolon termination, table display, EXPLAIN output. **Gap**: Has 0% test coverage; no autocomplete or history file persistence. |
| **FastAPI HTTP Server** | **PARTIAL** | `akasic/api/server/app.py`: Lines 34-198 | Endpoints `/query`, `/explain`, `/schema`, `/stats`, `/telemetry`, `/compact`, `/checkpoint`, `/api/scenarios/predictive_safety`, `/`, `/static`. **Gap**: Lacks explicit `GET /health` and dedicated `/api/stats/buffer`, `/api/stats/vector`, `/api/stats/graph` sub-endpoints. |

---

## 6. Section 1.5: Schema & Data Audit (EV Fleet & Smart Grid)

| Subsystem / Item | Status | Evidence (File + Line + Class/Function) | Defect / Gap / Analysis |
|---|:---:|---|---|
| **23 Physical Relations + B2 Extensions** | **DONE** | `sql/schema_ev.sql`: Lines 8-249 (27 total `CREATE TABLE` statements) | Covers regions, road_nodes, fleets, road_edges, weather, vehicles, charging_stations, lsm_segments, embeddings, wal_records, queries, telemetry, patches, etc. |
| **Domain & Foreign Key Constraints Enforcement** | **PARTIAL** | `akasic/storage/relational/store.py`: Lines 235-241 (`RelationalTableStore.insert`) | Constraints are defined in DDL and validated in unit tests via helper functions, but `RelationalTableStore.insert()` does not actively validate NOT NULL, CHECK, or FK constraints on write. |
| **Formal 3NF / BCNF Normalization Script** | **DONE** | `scripts/check_normal_forms.py`: Lines 16-257 (`RelationNFChecker`); `tests/test_normalization.py` | Validates attribute closures, candidate keys, and functional dependencies across all relations; produces `docs/NORMALIZATION.md`. |
| **Synthetic Correlated Data Generator** | **DONE** | `akasic/datagen/ev_workload.py`: Lines 20-148 (`generate_ev_workload`); `akasic/datagen/generator.py`: Lines 15-55 (`SyntheticCorrelatedGenerator`) | Seeded generator; correlated attribute-vector pairs; presets for `tiny`, `demo`, `bench`. |

---

## 7. Section 1.6: Spatial & Temporal Audit

| Subsystem / Item | Status | Evidence (File + Line + Class/Function) | Defect / Gap / Analysis |
|---|:---:|---|---|
| **3D Cartesian Positional Encoding** | **DONE** | `akasic/spatial/encoding.py`: Lines 42-64 (`lat_lon_to_cartesian_3d`) | Converts (lat, lon, alt) to normalized 3D coordinates on unit sphere. |
| **Haversine Distance & Bounding Box** | **DONE** | `akasic/spatial/encoding.py`: Lines 19-40 (`haversine_distance`), Lines 66-101 (`BoundingBox`) | Vectorized Haversine distance in km; conservative bounding box intersection and radius expansion. |
| **Morton / Z-Order Space-Filling Curve** | **MISSING** | `akasic/spatial/encoding.py` | Morton / Z-order curve bit-interleaving over quantized coordinates is not implemented. |
| **Temporal Sliding-Window Patch Retrieval** | **DONE** | `akasic/temporal/patch.py`: Lines 23-110 (`TemporalPatchEngine`) | Sliding window telemetry buffers; AS-OF snapshot travel; summary stats (mean, std, min, max, linear slope trend). |
| **Predictive-Safety Scenario Pipeline** | **DONE** | `akasic/api/scenarios/predictive_safety.py`: Lines 45-179 (`PredictiveSafetyPipeline`) | Executes the complete 6-stage multi-modal query uniting relational filters, road graph BFS, transformer load margins, and vector search with recall bounds. |
| **Unit Tests for Spatial & Temporal Modules** | **MISSING** | `tests/test_spatial.py`, `tests/test_temporal.py`, `tests/test_end_to_end_scenario.py` | Files are listed in `docs/TRACEABILITY.md` but were never created in `tests/`, resulting in 0% test coverage for both modules. |

---

## 8. Section 1.7: Interactive Web Dashboard Audit

| Subsystem / Item | Status | Evidence (File + Line + Class/Function) | Defect / Gap / Analysis |
|---|:---:|---|---|
| **8 Functional Dashboard Tabs** | **DONE** | `web/index.html`: Lines 29-60 (tab buttons), Lines 67-320 (panes: overview, query-console, planner-lab, storage-lab, buffer-manager, fleet-map, benchmarks, schema) | All 8 required tabs are present in HTML structure. |
| **Zero-CDN Offline Capability** | **DONE** | `web/index.html`: Verified 0 external `http://` or `https://` script/style links | All CSS and JS are loaded locally via relative paths (`styles.css`, `app.js`). |
| **Interactive UI Elements** | **DONE** | `web/app.js`: Lines 1-350 | Implements tab switching, query execution, interactive slider responses for GLS/selectivity simulator, compaction trigger, crash simulation, canvas/SVG rendering. |
| **Live End-to-End Server Smoke Test** | **PARTIAL** | Not yet executed in current session | While UI files exist, the dashboard has not been exercised through live HTTP server requests with logged output. |

---

## 9. Section 1.8: Traceability & Documentation Audit

| Subsystem / Item | Status | Evidence (File + Line + Class/Function) | Defect / Gap / Analysis |
|---|:---:|---|---|
| **Traceability Matrix Tracking** | **PARTIAL** | `docs/TRACEABILITY.md`: Lines 7-40 | All 34 requirements (R-001 through R-034) are documented, but every item is still marked `PENDING` instead of `VERIFIED`. |
| **Core Architecture & Schema Docs** | **DONE** | `docs/ARCHITECTURE.md`, `docs/SCHEMA.md`, `docs/QUERY_LANGUAGE.md`, `docs/NORMALIZATION.md` | Comprehensive and aligned with actual implementation details. |
| **Viva Presentation & QA Docs** | **DONE** | `docs/DEMO.md`, `docs/VIVA_QA.md`, `docs/REPORT_DRAFT.md`, `docs/SLIDES_OUTLINE.md` | 10-minute viva script, 40+ Q&A items, full report draft, 15-slide deck outline. |
| **Publication Figures** | **DONE** | `docs/figures/` (9 PNG files, 85KB to 473KB) | All required figures exist and are non-empty. |

---

## 10. Prioritized Action Plan for Step 2

Based on this audit, the following tasks are scheduled for execution in **Step 2 (P0 & P1 Fixes)**:

1. **P0: Implement Missing Tests**:
   - Create `tests/test_spatial.py` covering Haversine distance, 3D Cartesian coordinates, and Morton encoding.
   - Create `tests/test_temporal.py` covering sliding window aggregations, AS-OF lookups, and trend slopes.
   - Create `tests/test_end_to_end_scenario.py` verifying `PredictiveSafetyPipeline` end-to-end execution.
   - Add `@pytest.mark.slow` annotations to heavier tests and create `tests/test_benchmarks_quick.py`.
2. **P0: Real Process-Kill Crash Test**:
   - Create `tests/test_crash_process.py` using `subprocess` and `os._exit(1)` mid-write to verify WAL durability and CRC32 recovery against real OS process termination.
3. **P0: Implement Missing Execution Operators**:
   - Define `FilterOperator`, `ProjectOperator`, `AntiJoinOperator`, and `IntersectOperator` in `akasic/execution/operators/engine.py`.
4. **P0: Enforce Constraints on Insert**:
   - Add validation of NOT NULL, CHECK, and type invariants in `RelationalTableStore.insert()` with clear error messages.
5. **P1: Implement Morton / Z-Order Space-Filling Curve**:
   - Implement `morton_encode_3d(lat, lon, alt)` in `akasic/spatial/encoding.py`.
6. **P1: Train Router on Measured Execution Timings**:
   - Update `router.py` training logic to generate labels based on empirical strategy execution latencies rather than heuristic rule thresholds.
7. **P1: Python DBAPI Cursor Interface**:
   - Add `Cursor` class to `akasic/api/client.py` supporting `cursor.execute()`, `cursor.fetchall()`, and `cursor.fetchone()`.
8. **P1: Add Missing Server Endpoints**:
   - Add `GET /health` and sub-stats endpoints to `akasic/api/server/app.py`.
9. **P1: Fix Ruff Lint Violations**:
   - Run `ruff check --fix` and resolve remaining lint errors across the codebase.
10. **P1: Update Traceability Matrix**:
    - Update all verified requirements in `docs/TRACEABILITY.md` to `VERIFIED` with exact test references.
