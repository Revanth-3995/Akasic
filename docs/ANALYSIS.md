# Akasic-Hybrid: System Architecture Analysis and Requirement Inventory

**Project Title**: Akasic-Hybrid: A Native Spatial-Temporal Vector-Relational-Graph Engine with an Adaptive Learned Query Planner for Next-Generation RAG Workloads  
**Course**: Database Management Systems (CD252IA), RV College of Engineering, Bengaluru, Dept. of CSE  
**Team**:
- Revanth Vishnu Reddy C B (1RV24CS227)
- Punith A M (1RV24CS208)
- Revanasiddha Bagali (1RV24CS226)

---

## 1. Executive Summary and Problem Formulation

Retrieval-Augmented Generation (RAG), especially multi-hop GraphRAG and agentic fleet dispatch, necessitates evaluating three fundamentally orthogonal constraint spaces within a single atomic query pipeline:
1. **Semantic Vector Proximity**: Dense embedding distance calculations (e.g., matching fault narratives, weather anomalies, or multimodal features).
2. **Structural Topology**: Graph reachability, bounded $k$-hop traversals, and shortest path calculations over physical networks (road segments, charging topology).
3. **Deterministic Relational Filtering**: Predicates over tabular attributes, temporal ranges, and geospatial coordinates (e.g., vehicle state of charge, battery health $> 85\%$, spatial bounding boxes).

Existing industrial architectures decouple these workloads into distinct engines (e.g., PostgreSQL for relational, Neo4j for graph, Milvus/FAISS for vector search). This segregated approach suffers from severe fundamental bottlenecks:
- **Massive Network & Inter-Process Transfer**: Tens to hundreds of thousands of intermediate candidate entity IDs cross boundaries.
- **Serialization / Deserialization Tax**: Repeated translation between JSON/Protobuf/Arrow and internal engine representations.
- **Distributed Consistency Failures**: Multi-system ACID requires distributed two-phase commit (2PC) or accepts eventual consistency, introducing stale reads and fragile updates.
- **Isolated, Myopic Query Optimizers**: Each engine optimizes its plan in a vacuum with zero visibility into cross-modal predicate selectivity.

### The "Unhappy Middle" of Filtered Vector Search (FVS)
Global predicate selectivity is defined as:
$$\sigma_g(P) = \frac{|\{e \in E : P(e)\}|}{|E|}$$
- **Pre-filtering**: Filters relational attributes first, then performs exact/brute-force distance checks over surviving candidates. Optimal when $\sigma_g$ is very restrictive ($\sigma_g \ll 0.05$), but degenerates into a linear memory scan over high-dimensional vectors when permissive.
- **Post-filtering**: Traverses the vector index (e.g., HNSW) ignoring predicates, then discards candidates failing $P$. Fails catastrophically when $\sigma_g$ is restrictive (search exhausts beams without accumulating $k$ valid candidates).
- **Inline filtering**: Evaluates $P$ during HNSW neighbor expansion. While robust when valid vertices are dense, it stalls when valid candidates are topologically sparse in the query vector's metric neighborhood (graph disconnectivity leads to early termination in local minima).

Crucially, **static threshold switching** (e.g., switching at global $\sigma_g = 5\%$) fails because global selectivity does not predict **local selectivity** $\sigma_l(P, q)$ around query vector $q$. When embeddings and attributes are correlated, a query entering a sparse attribute pocket will experience severe search stall even if $\sigma_g = 20\%$.

Akasic-Hybrid resolves this through:
1. **Tripartite Unified Storage Substrate**: Columnar Relational, Compressed Sparse Row (CSR) Graph, and LSM-backed HNSW Vector stores unified under a single 64-bit entity ID space, single Write-Ahead Log (WAL), single MVCC timestamp domain, and single buffer manager.
2. **Adaptive Learned Query Planner (ALQP)**: Combining hardware-calibrated analytical cost modeling, Empirical Cardinality & Query Optimization (ECQO) micro-probing for real-time $\sigma_l$ estimation, and a GBDT router to choose among Strategy A (SIMD Pre-filter), Strategy B (Factorized Native Traversal-Join), and Strategy C (Adaptive Local Navigation).
3. **Declarative Recall Guarantee**: Queries specify target recall (`WITH RECALL 0.95`); an in-flight learned recall predictor terminates traversal dynamically when the target is achieved.

---

## 2. Requirement Inventory (R-001 through R-030)

| Req ID | Priority | Description | Target Module | Verification Test |
| :--- | :---: | :--- | :--- | :--- |
| **R-001** | P0 | Unified 64-bit Entity ID encoding (`table_id:16 \| offset:48`) | `akasic.catalog.entity_id` | `tests.test_catalog` |
| **R-002** | P0 | Catalog of node tables, rel tables, vector indexes with serialization | `akasic.catalog.schema` | `tests.test_catalog` |
| **R-003** | P0 | Columnar relational store with zone maps (min/max), dictionary, RLE | `akasic.storage.relational` | `tests.test_relational` |
| **R-004** | P0 | Vectorized scan kernels (=, !=, <, <=, >, >=, BETWEEN, IN, LIKE, IS NULL, AND/OR/NOT) | `akasic.storage.relational.kernels` | `tests.test_relational_kernels` |
| **R-005** | P0 | CSR forward and backward adjacency representations for graph store | `akasic.storage.graph.csr` | `tests.test_graph_csr` |
| **R-006** | P0 | Ingestion delta structure for graph edges merged during compaction | `akasic.storage.graph.delta` | `tests.test_graph_csr` |
| **R-007** | P0 | Graph BFS with bitmask predicate pushdown and Dijkstra shortest path | `akasic.storage.graph.traversal` | `tests.test_graph_traversal` |
| **R-008** | P0 | Self-contained HNSW implementation (L2, Inner Product, Cosine metrics) | `akasic.storage.vector.hnsw` | `tests.test_vector_hnsw` |
| **R-009** | P0 | HNSW-LSM architecture (MemTable + immutable segments + tombstone bitmaps) | `akasic.storage.vector.lsm` | `tests.test_vector_lsm` |
| **R-010** | P0 | Background vector compaction (segment merge, edge repair, tombstone pruning) | `akasic.storage.vector.compactor` | `tests.test_vector_compactor` |
| **R-011** | P0 | Shared WAL with CRC32, single LSN sequence covering relational/graph/vector | `akasic.storage.wal` | `tests.test_wal_recovery` |
| **R-012** | P0 | MVCC engine with snapshot isolation, monotonic timestamp oracle, conflict detection | `akasic.storage.txn` | `tests.test_mvcc_txn` |
| **R-013** | P0 | Crash recovery replaying WAL from checkpoint LSN into fresh MemTables | `akasic.storage.wal.recovery` | `tests.test_wal_recovery` |
| **R-014** | P0 | Unified 8KB page buffer manager with clock-sweep eviction and pin tracking | `akasic.storage.buffer_manager` | `tests.test_buffer_manager` |
| **R-015** | P0 | Zero-copy vector distance calculation on pinned buffer frames | `akasic.storage.buffer_manager` | `tests.test_buffer_manager` |
| **R-016** | P0 | Vectorized execution engine with batch tuple pipelines and selection bitmasks | `akasic.execution.operators` | `tests.test_execution_operators` |
| **R-017** | P0 | Worst-Case-Optimal (WCO) join (leapfrog triejoin) over graph adjacencies | `akasic.execution.wco_join` | `tests.test_wco_join` |
| **R-018** | P0 | Factorized query intermediate representations preventing Cartesian explosion | `akasic.execution.factorized` | `tests.test_factorized` |
| **R-019** | P0 | Sideways Information Passing (SIP) of valid-ID bitsets between operators | `akasic.execution.operators` | `tests.test_execution_strategies` |
| **R-020** | P0 | Physical Strategies: A (SIMD Pre-filter), B (Traversal-Join), C (Adaptive Local) | `akasic.execution.strategies` | `tests.test_execution_strategies` |
| **R-021** | P0 | Hardware-calibrated analytical cost model ($c_{scan}, c_{pred}, c_{dist}$) | `akasic.planner.cost_model` | `tests.test_planner_cost` |
| **R-022** | P0 | ECQO micro-prober with Beta prior, confidence width, momentum update | `akasic.planner.ecqo` | `tests.test_planner_ecqo` |
| **R-023** | P0 | Global-Local Selectivity divergence metric (GLS) calculation | `akasic.planner.cost_model` | `tests.test_planner_ecqo` |
| **R-024** | P0 | GBDT Strategy Router with sub-2ms inference and cost model fallback | `akasic.planner.gbdt` | `tests.test_planner_gbdt` |
| **R-025** | P0 | Declarative recall predictor (`WITH RECALL r*`) and early stopping | `akasic.planner.recall` | `tests.test_planner_recall` |
| **R-026** | P0 | Unified SQL/Cypher extended hybrid parser, binder, and physical planner | `akasic.api.parser` | `tests.test_parser_binder` |
| **R-027** | P0 | EV Smart-Grid Physical Schema (23 physical tables + B2 conceptual mappings) | `akasic.catalog.schema_ev` | `tests.test_schema_constraints` |
| **R-028** | P0 | Normalization verification script (1NF, 2NF, 3NF, BCNF closure testing) | `scripts.check_normal_forms` | `tests.test_normalization` |
| **R-029** | P0 | Synthetic Correlated Workload Generator with independent $\sigma_g$ and GLS | `akasic.datagen.generator` | `tests.test_datagen` |
| **R-030** | P0 | Benchmark suite evaluating RQ1-RQ5 with raw telemetry outputs | `benchmarks.suite` | `tests.test_benchmarks_quick` |
| **R-031** | P1 | 3D Spatial Positional Encodings + Haversine + Spatial zone-map pruning | `akasic.spatial` | `tests.test_spatial` |
| **R-032** | P1 | Sliding-window temporal patches and MVCC time-travel (`AS OF`) | `akasic.temporal` | `tests.test_temporal` |
| **R-033** | P1 | End-to-end Predictive-Safety Multi-Modal Hybrid Query Scenario | `akasic.api.scenarios` | `tests.test_end_to_end_scenario` |
| **R-034** | P1 | Full interactive single-page dashboard with 8 tabs and live server APIs | `akasic.api.server` / `web/` | `tests.test_server_api` |

---

## 3. Entity-to-Implementation Map (27 Conceptual Entities & 23 Physical Tables)

| # | Conceptual Entity | Physical Storage / Implementation | Schema / Table Name | Primary / Foreign Keys |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **REGION / ZONE** | Relational Column Chunk + GeoJSON | `regions` | PK `id`, `zone_type` |
| 2 | **ENTITY** | Shared Global Identity Substrate | `entities` | PK `id`, `entity_type` |
| 3 | **VECTOR_INDEX** | Vector Store Catalog Entry | `vector_indexes` | PK `id`, UK `name` |
| 4 | **ROAD_NODE** | Relational Columnar + 3D Coordinates | `road_nodes` | PK `id`, FK UK `entity_id`, FK `region_id` |
| 5 | **FLEET** | Relational Columnar | `fleets` | PK `id`, FK `region_id` |
| 6 | **ROAD_EDGE** | Forward/Backward CSR + Properties | `road_edges` | PK `id`, FK `src_node_id`, FK `dst_node_id` |
| 7 | **WEATHER_EVENT** | Relational Columnar + Time Intervals | `weather_events` | PK `id`, FK `region_id` |
| 8 | **VEHICLE** | Relational Columnar Subtype Table | `vehicles` | PK `id`, FK UK `entity_id`, FK `fleet_id`, UK `vin` |
| 9 | **CHARGING_STATION** | Relational Columnar Subtype Table | `charging_stations` | PK `id`, FK UK `entity_id`, FK `node_id` |
| 10 | **LSM_SEGMENT** | Vector Index Segment Manifest | `lsm_segments` | PK `id`, FK `index_id` |
| 11 | **VECTOR_EMBEDDING** | HNSW Graph Node + Dense Float Array | `embeddings` | PK `id`, FK `index_id`, FK `entity_id`, FK `segment_id` |
| 12 | **WAL_RECORD** | Write-Ahead Log Durable Record | `wal_records` | PK `id`, FK `segment_id`, FK `entity_id` |
| 13 | **QUERY** | Execution Log Table | `queries` | PK `id` |
| 14 | **GBDT_MODEL** | Trained Tree Ensemble Store | `gbdt_models` | PK `id` |
| 15 | **STRATEGY** | Static Enumeration (A, B, C) | `strategies` | PK `id`, UK `code` |
| 16 | **TELEMETRY_READING** | High-volume Relational Time Series | `telemetry_readings` | PK `id`, FK `vehicle_id` |
| 17 | **TEMPORAL_PATCH** | Windowed Patch linked to Embedding | `temporal_patches` | PK `id`, FK `vehicle_id`, FK `embedding_id` |
| 18 | **ROUTE** | Path Root Linked to Vehicle & Query | `routes` | PK `id`, FK `query_id`, FK `vehicle_id` |
| 19 | **MAINTENANCE_REPORT**| Unstructured Text + Vector Embedding | `maintenance_reports` | PK `id`, FK `vehicle_id`, FK `station_id`, FK `weather_event_id`, FK `embedding_id` |
| 20 | **MICRO_PROBE** | ECQO Probe Log | `micro_probes` | PK `id`, FK `query_id`, FK `index_id` |
| 21 | **QUERY_PLAN** | Physical Plan Decision Record | `query_plans` | PK `id`, FK UK `query_id`, FK `strategy_id`, FK `model_id` |
| 22 | **ROUTE_EDGE** | Ordered Composite Junction Table | `route_edges` | Composite PK (`route_id`, `edge_id`), `seq` |
| 23 | **REPORT_SIMILARITY**| Query-Report Match Junction | `report_similarity` | Composite PK (`query_id`, `report_id`) |
| 24 | **HARDWARE_SNAPSHOT**| Resource Utilization Telemetry | `hardware_snapshots` | PK `id`, FK `plan_id` |
| 25 | **DRIVER** (B2) | Subtype of Entity | `drivers` | PK `id`, FK UK `entity_id` |
| 26 | **DRIVER_FEEDBACK** (B2)| Feedback text with Embedding | `driver_feedback` | PK `id`, FK `driver_id`, FK `embedding_id` |
| 27 | **GRID_SUBSTATION** (B2)| Infrastructure Power Grid Hub | `grid_substations` | PK `id`, FK `node_id` |

*System internal views & auxiliary tables*:
- `sys_predicates`: Registered catalog of relational and spatial predicates.
- `sys_probe_results`: Detailed per-step probe observations ($n_s, v, \text{CI}$).
- `sys_exec_telemetry`: Post-execution performance measurements for periodic router retraining.
- `sys_hnsw_links`: Virtual view exposing physical HNSW adjacency lists.
- `sys_compaction_jobs` & `sys_compaction_inputs`: Compaction run tracking.
- `sys_buffer_frames`: Dynamic inspectable buffer frame pool.
- `sys_transactions`: Active transaction coordinator table.

---

## 4. Key Architectural Decisions (Part B3 Summary)

1. **Schema Domain**: EV Smart-Grid Profile is the primary native schema. Generic RAG profile (nodes, edges, items, embeddings) is supported via standard DDL.
2. **Strategy Selection Invariants**:
   - Strategy A (SIMD Pre-filter): Dominates when $\sigma_g \ll 0.05$ or valid candidate set is under vector index beam threshold.
   - Strategy B (Factorized Native Traversal-Join): Dominates when $\sigma_g$ is permissive ($\sigma_g > 0.3$) and $\text{GLS} \approx 0$.
   - Strategy C (Adaptive Local Navigation): Dominates when $\text{GLS} \ll -1.0$ (strong negative correlation, sparse local clusters).
3. **Integrity & Cascades**:
   - Relational foreign keys default to `RESTRICT`.
   - Junction tables (`route_edges`, `report_similarity`) enforce `ON DELETE CASCADE`.
   - Composite keys enforce explicit uniqueness (`UNIQUE(route_id, seq)`).
   - Domain CHECK constraints enforce physical ranges (`soc_pct` in $[0, 100]$, `latitude` in $[-90, 90]$, `longitude` in $[-180, 180]$).
4. **Relational Normalization Guarantee**: Schema is strictly validated to 3NF / BCNF via candidate-key closure scripts.

---

## 5. Technical Risk Analysis & Mitigation Strategies

| Risk | Impact | Likelihood | Mitigation Strategy |
| :--- | :---: | :---: | :--- |
| **Numba JIT Compilation Latency on First Query** | High | High | Warmup JIT kernels during engine bootstrap via explicit mock calls. |
| **Windows File Locking on Memory-Mapped Pages** | High | Medium | Explicit page unpinning and handle closure routines; fall back to buffered IO if mmap lock conflicts occur during compaction. |
| **HNSW Search Stall in Sparse Metric Neighborhoods** | Critical | High | Implement adaptive heuristic fallbacks (blind 2-hop jump) in Strategy C with maximum step bounds. |
| **GBDT Overfitting on Synthetic Workloads** | Medium | Medium | Use small max-depth (3-4) decision trees, L2 regularization, and enforce cost-model fallback when prediction margin $< 0.15$. |
| **Compaction Blocking Concurrent Query Execution** | High | Low | Implement Copy-On-Write (COW) segment list snapshots: queries pin immutable segment lists; compaction atomically swaps segment list pointers upon completion. |

