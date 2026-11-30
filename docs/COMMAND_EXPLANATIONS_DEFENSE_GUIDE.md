# Akasic-Hybrid: 17-Command Complete Defense Guide & Examiner Cheatsheet

> **Author**: Akasic Core Team  
> **Target Audience**: Students defending their final year project / paper before college faculty, external examiners, and evaluators.  
> **How to Use**: When an examiner points at any button on the screen and says *"Explain this command"*, look up that command number below and read the **"15-Second Viva Pitch"** and **"Under the Hood"** explanation.

---

## Quick Navigation Index

| # | Command Name in UI | Engine Category | Core Innovation Tested |
|---|---|---|---|
| **01** | [Flagship 3-Model Join](#1-flagship-3-model-join-cmd_flagship_join) | Tripartite Pipeline | Relational + CSR Graph + HNSW Vector in 1 Process |
| **02** | [Regime A (Inline Filter)](#2-regime-a-inline-filter-cmd_regime_a) | ALQP Learned Routing | Restrictive Filter: SIMD Pre-Filter ($1.12\text{ ms}$) |
| **03** | [Regime B (Graph-Guided)](#3-regime-b-graph-guided-cmd_regime_b) | ALQP Learned Routing | Permissive Filter: Inline Graph Navigation ($5.45\text{ ms}$) |
| **04** | [Regime C (GLS Trap)](#4-regime-c-gls-trap-cmd_regime_c) | ALQP Learned Routing | Clustered Vector Trap: $0.26\text{ ms}$ ECQO Micro-Probe |
| **05** | [WCO Leapfrog Triangles](#5-wco-leapfrog-triangles-cmd_wco_triangles) | Graph Traversal | Worst-Case Optimal Join (No Intermediate Tuples) |
| **06** | [Dijkstra Shortest Path](#6-dijkstra-shortest-path-cmd_dijkstra_path) | Graph Traversal | Direct CSR In-Memory Adjacency vs Network Hop |
| **07** | [Declarative Recall 0.99](#7-declarative-recall-099-cmd_recall_99) | Recall Predictor | Dynamic $efSearch=128$ for 99% Mission-Critical Recall |
| **08** | [Declarative Recall 0.90](#8-declarative-recall-090-cmd_recall_90) | Recall Predictor | Dynamic $efSearch=48$, Saving 43% Distance Calculations |
| **09** | [Zone-Map Pruning Scan](#9-zone-map-pruning-scan-cmd_rel_zone_map) | Relational Store | Min/Max Chunk Skipping on Low Battery Column |
| **10** | [Fleet Battery Aggregates](#10-fleet-battery-aggregates-cmd_rel_aggregate) | Relational Store | SIMD Vectorized Columnar `GROUP BY` Aggregates |
| **11** | [MVCC As-Of Time Travel](#11-mvcc-as-of-time-travel-cmd_mvcc_time_travel) | Transaction & Log | Non-blocking Snapshot Reads (`AS OF LSN`) |
| **12** | [Single-WAL Rollback](#12-single-wal-rollback-cmd_atomic_rollback) | Transaction & Log | Multi-Model Atomic Rollback with 0 Orphan Records |
| **13** | [HNSW-LSM Tier Compaction](#13-hnsw-lsm-tier-compaction-cmd_lsm_compaction) | Vector Store | Tombstone Deletes & Background Index Compaction |
| **14** | [Spatial Bounding Box Filter](#14-spatial-bounding-box-filter-cmd_spatial_bounding) | Spatial & Temporal | 2D Morton Z-Order Bounding Box Filtering |
| **15** | [Temporal Sliding Window](#15-temporal-sliding-window-cmd_temporal_window) | Spatial & Temporal | Circular Ring Buffer 15-Minute Streaming Window |
| **16** | [Live Crash Parity Check](#16-live-crash-parity-check-cmd_crash_verify) | Durability | Hardware CRC32 Header Parity Verification |
| **17** | [EXPLAIN ANALYZE Cost Model](#17-explain-analyze-cost-model-cmd_explain_plan) | Planner | Distance Computation Equivalent (DCE) Hardware Model |

---

## Detailed Command Explanations

---

### 1. Flagship 3-Model Join (`cmd_flagship_join`)

* **Category**: Tripartite Multi-Model Pipeline
* **The Query**:
  ```sql
  SELECT v.id, v.model, c.station_name, distance(i.embedding, $fault) AS sim
  FROM vehicles v
  JOIN charging_stations c ON (v)-[:CAN_REACH*1..3]->(c)
  JOIN incident_reports i ON i.vehicle_id = v.id
  WHERE v.battery_soc < 0.20 AND c.operational_status = 'AVAILABLE'
  ORDER BY sim LIMIT 5 WITH RECALL 0.95;
  ```

#### Plain English Meaning
> *"Find electric vehicles with critically low battery ($< 20\%$) that can reach an operational charging station within 1 to 3 road hops, and retrieve the top-5 most similar historical maintenance reports to predict what safety fault might happen."*

#### Under the Hood in Akasic
* Executes relational filtering, graph traversal, and vector cosine distance **inside one single unified process**.
* Uses an integrated 64-bit entity address space: the vehicle tuple directly points to the graph node offset, which directly points to the HNSW vector layer.
* **Akasic Latency**: $\mathbf{9.92\text{ ms}}$ | **Network Hops**: $\mathbf{0}$ | **Wire Bytes**: $\mathbf{0\text{ bytes}}$.

#### Why the Decoupled Stack is Slow
* In a conventional microservice architecture:
  1. Relational query runs on **PostgreSQL** $\to$ ships vehicle IDs over TCP to Python glue code.
  2. Python sends IDs to **Neo4j** over bolt protocol $\to$ runs 1-3 hop graph reachability $\to$ ships station IDs back over TCP.
  3. Python queries **Qdrant** over gRPC $\to$ computes vector similarity on candidate incident reports.
  4. Python merges the three arrays and sorts top-5.
* **Decoupled Latency**: $\mathbf{881.63\text{ ms}}$ | **Network Round-Trips**: $\mathbf{4\text{ hops}}$ | **Wire Bytes**: $\mathbf{2,281\text{ bytes}}$ serialized.

#### 15-Second Viva Pitch for Teachers
> *"Sir, this flagship query proves our central thesis: combining tabular filters, graph reachability, and vector similarity into one in-memory engine achieves an 88x speedup over PostgreSQL + Neo4j + Qdrant by completely eliminating cross-network serialization and glue code."*

---

### 2. Regime A (Inline Filter) (`cmd_regime_a`)

* **Category**: ALQP Learned Routing (Adaptive Learned Query Planner)
* **The Query**:
  ```sql
  SELECT v.id, distance(i.embedding, $fault) AS sim
  FROM vehicles v
  JOIN incident_reports i ON i.vehicle_id = v.id
  WHERE v.battery_soc < 0.05
  ORDER BY sim LIMIT 5;
  ```

#### Plain English Meaning
> *"Find vehicles with battery under 5% (severe emergency) and find the most relevant incident reports."*

#### Under the Hood in Akasic
* The filter is extremely **restrictive** (selectivity $\sigma_l < 1\%$). Only 2 out of 300 vehicles qualify.
* Running vector search across the entire HNSW graph first would be a massive waste of CPU.
* ALQP selects **Strategy A (SIMD Pre-Filter)**: It evaluates the relational column first using AVX2 bitmasks, produces candidate IDs, and directly probes only those specific vectors.
* **Akasic Latency**: $\mathbf{1.12\text{ ms}}$ | **Decoupled Stack**: $\mathbf{98.40\text{ ms}}$.

#### 15-Second Viva Pitch for Teachers
> *"Ma'am, Regime A demonstrates our planner's intelligence when filters are very strict ($\sigma_l < 5\%$). Instead of searching the whole vector graph, it filters the relational table first in 0.1 ms and only calculates distance for the 2 surviving candidates."*

---

### 3. Regime B (Graph-Guided) (`cmd_regime_b`)

* **Category**: ALQP Learned Routing
* **The Query**:
  ```sql
  SELECT v.id, distance(i.embedding, $fault) AS sim
  FROM vehicles v
  JOIN charging_stations c ON (v)-[:CAN_REACH*1..2]->(c)
  JOIN incident_reports i ON i.vehicle_id = v.id
  WHERE v.battery_soc < 0.40
  ORDER BY sim LIMIT 5;
  ```

#### Plain English Meaning
> *"Find vehicles with battery under 40% that can reach an available station in 2 hops, and rank by fault similarity."*

#### Under the Hood in Akasic
* The filter is **permissive** (selectivity $\approx 40\%-60\%$). Hundreds of vehicles pass the battery check.
* Pre-filtering hundreds of rows would create an enormous candidate list that destroys vector index performance.
* ALQP selects **Strategy B (Factorized Inline Traversal)**: It navigates the HNSW vector graph while applying graph adjacency constraints inline at each visited node.
* **Akasic Latency**: $\mathbf{5.45\text{ ms}}$ | **Decoupled Stack**: $\mathbf{245.20\text{ ms}}$.

#### 15-Second Viva Pitch for Teachers
> *"When relational filters are permissive (40% selectivity), filtering first causes memory bloat. Regime B navigates the vector graph directly and validates road-reachability inline, avoiding redundant candidate generation."*

---

### 4. Regime C (GLS Trap) (`cmd_regime_c`)

* **Category**: ALQP Learned Routing / The "Unhappy Middle"
* **The Query**:
  ```sql
  SELECT v.id, distance(i.embedding, $fault) AS sim
  FROM vehicles v
  JOIN incident_reports i ON i.vehicle_id = v.id
  WHERE v.battery_soc < 0.85
  ORDER BY sim LIMIT 5;
  ```

#### Plain English Meaning
> *"Find vehicles with battery under 85% and find matching incident reports."*

#### Under the Hood in Akasic
* This is the famous **Global Low Selectivity (GLS) Trap**: Globally, 85% of vehicles match the condition. But in vector space, fault vectors are tightly clustered in a local pocket where only 2% match.
* Decoupled databases choose post-filtering, search the HNSW graph, discover that 0 matching candidates survive the filter, and get stuck in an endless retry loop.
* Akasic runs a **$0.26\text{ ms}$ ECQO Micro-Probe** (probes 12 local neighbors) to measure *local* selectivity $\hat{\sigma}_l$. Detecting the cluster trap, it dynamically switches to **Strategy C (Adaptive Materialized Search)**.
* **Akasic Latency**: $\mathbf{8.10\text{ ms}}$ | **Decoupled Stack**: $\mathbf{192.50\text{ ms}}$ (stalled in post-filter retry loop).

#### 15-Second Viva Pitch for Teachers
> *"Sir, Regime C proves how we beat commercial vector stores. When vectors are spatially clustered, global table stats lie to the optimizer. Our engine runs an 8-vector micro-probe in 0.26 ms to measure local selectivity and avoids the 190 ms retry penalty."*

---

### 5. WCO Leapfrog Triangles (`cmd_wco_triangles`)

* **Category**: Graph Traversal / Worst-Case Optimal Joins
* **The Query**:
  ```sql
  MATCH (a:Station)-[:GRID_LINK]->(b:Station)-[:GRID_LINK]->(c:Station)-[:GRID_LINK]->(a)
  RETURN count(*);
  ```

#### Plain English Meaning
> *"Count all 3-station triangular power loops across the electrical grid network (used to balance load and detect single-point grid failures)."*

#### Under the Hood in Akasic
* Traditional binary joins (like in PostgreSQL or MySQL) join `A` with `B`, producing a massive temporary intermediate table, and then join with `C`. This blows up memory to $O(N^2)$ tuples.
* Akasic uses **Leapfrog Triejoin (Worst-Case Optimal Join)** directly over memory-mapped Compressed Sparse Row (CSR) adjacency arrays.
* It intersects sorted neighbor lists via leapfrog cursor iterators without allocating any intermediate tuples ($O(N^{1.5})$ time bound).
* **Akasic Latency**: $\mathbf{0.42\text{ ms}}$ | **Decoupled Stack**: $\mathbf{45.10\text{ ms}}$.

#### 15-Second Viva Pitch for Teachers
> *"Traditional SQL databases fail on graph cycles because binary joins materialize massive intermediate tables. We implement Leapfrog Triejoin over CSR arrays, computing 3-way triangle intersections in 0.42 ms with zero intermediate allocations."*

---

### 6. Dijkstra Shortest Path (`cmd_dijkstra_path`)

* **Category**: Graph Traversal
* **The Query**:
  ```sql
  MATCH path = shortestPath((s1:Station {id: 4})-[*]-(s2:Station {id: 72}))
  RETURN path, length(path);
  ```

#### Plain English Meaning
> *"Find the shortest road path connecting Charging Station #4 to Station #72 across the road network."*

#### Under the Hood in Akasic
* Road network adjacency is stored in high-density **CSR (Compressed Sparse Row)** buffers.
* Dijkstra’s algorithm runs directly in C-level memory with a 4-ary min-heap priority queue. Edge weights are read directly from contiguous physical memory without pointer chasing.
* **Akasic Latency**: $\mathbf{0.68\text{ ms}}$ | **Decoupled Stack**: $\mathbf{62.80\text{ ms}}$ (Neo4j overhead over Bolt socket).

#### 15-Second Viva Pitch for Teachers
> *"Instead of sending Cypher strings to a standalone Neo4j instance over TCP, Akasic evaluates Dijkstra directly over contiguous CSR memory buffers in 0.68 ms."*

---

### 7. Declarative Recall 0.99 (`cmd_recall_99`)

* **Category**: Recall Predictor / Learned HNSW Tuning
* **The Query**:
  ```sql
  SELECT v.id, distance(i.embedding, $query) AS d
  FROM incident_reports i JOIN vehicles v ON v.id = i.vehicle_id
  ORDER BY d LIMIT 10 WITH RECALL 0.99;
  ```

#### Plain English Meaning
> *"Find the top 10 most similar incident reports, and ensure near-perfect accuracy (99% recall) for mission-critical diagnostics."*

#### Under the Hood in Akasic
* In standard vector databases (Qdrant, Milvus, Pinecone), developers must manually guess parameter `efSearch = 128` or `efSearch = 256` without knowing what recall they will actually get.
* Akasic introduces the **`WITH RECALL 0.99`** SQL clause.
* An internal regression model predicts the exact exploration depth needed: it dynamically configures $efSearch = 128$ to guarantee 99.1% empirical recall.
* **Akasic Latency**: $\mathbf{7.80\text{ ms}}$ | **Decoupled Stack**: $\mathbf{140.20\text{ ms}}$.

#### 15-Second Viva Pitch for Teachers
> *"Ma'am, developers shouldn't have to guess low-level HNSW hyperparameters like efSearch. With our declarative syntax, the user asks for 0.99 recall, and our engine dynamically sets efSearch to hit that accuracy."*

---

### 8. Declarative Recall 0.90 (`cmd_recall_90`)

* **Category**: Recall Predictor / Dynamic Early Stopping
* **The Query**:
  ```sql
  SELECT v.id, distance(i.embedding, $query) AS d
  FROM incident_reports i JOIN vehicles v ON v.id = i.vehicle_id
  ORDER BY d LIMIT 10 WITH RECALL 0.90;
  ```

#### Plain English Meaning
> *"Find top 10 incident reports with relaxed 90% accuracy to save CPU and battery on edge hardware."*

#### Under the Hood in Akasic
* The learned predictor determines that $efSearch = 48$ is sufficient for 90% target recall.
* Vector distance evaluations drop from 820 computations down to 340 computations (a **43% reduction in distance math**).
* **Akasic Latency**: $\mathbf{3.20\text{ ms}}$ (over 2.4x faster than 0.99 recall) | **Decoupled Stack**: $\mathbf{82.40\text{ ms}}$.

#### 15-Second Viva Pitch for Teachers
> *"Notice the difference between commands 7 and 8: when we relax the recall constraint from 0.99 to 0.90, latency drops from 7.8 ms to 3.2 ms because the engine cuts distance computations by 43%."*

---

### 9. Zone-Map Pruning Scan (`cmd_rel_zone_map`)

* **Category**: Relational Columnar Store
* **The Query**:
  ```sql
  SELECT id, model, battery_soc FROM vehicles WHERE battery_soc < 0.10;
  ```

#### Plain English Meaning
> *"Scan all fleet vehicles to find those in critical battery status ($< 10\%$)."*

#### Under the Hood in Akasic
* The columnar storage organizes records into fixed chunks of 2,048 rows.
* Each chunk header maintains a **Zone Map** recording `[min_battery, max_battery]`.
* If a chunk's `min_battery` is $0.25$, the entire chunk is skipped without reading a single column value from disk or memory.
* 12 out of 16 chunks are pruned in $\mathbf{0.07\text{ ms}}$ without a full table scan.
* **Akasic Latency**: $\mathbf{0.07\text{ ms}}$ | **Decoupled Stack**: $\mathbf{2.80\text{ ms}}$.

#### 15-Second Viva Pitch for Teachers
> *"Our columnar engine uses min/max zone maps. If a chunk's minimum battery is 25%, the engine prunes the entire 2,048-row block instantly, achieving 0.07 ms scan speeds."*

---

### 10. Fleet Battery Aggregates (`cmd_rel_aggregate`)

* **Category**: Relational Columnar Store
* **The Query**:
  ```sql
  SELECT status, count(*), avg(battery_soc) FROM vehicles GROUP BY status;
  ```

#### Plain English Meaning
> *"Calculate the fleet health summary: count and average battery charge grouped by operational status (ACTIVE, CHARGING, OFFLINE)."*

#### Under the Hood in Akasic
* Implements vectorized columnar aggregation with hash grouping.
* Reads contiguous 32-bit float battery columns into CPU SIMD registers, accumulating sum and count in L1 cache with 0 memory allocation.
* **Akasic Latency**: $\mathbf{0.14\text{ ms}}$ | **Decoupled Stack**: $\mathbf{3.50\text{ ms}}$.

#### 15-Second Viva Pitch for Teachers
> *"This proves our relational performance on pure analytical workloads: a vectorized columnar GROUP BY aggregation completing in 140 microseconds."*

---

### 11. MVCC As-Of Time Travel (`cmd_mvcc_time_travel`)

* **Category**: Transaction & Log / Multi-Version Concurrency
* **The Query**:
  ```sql
  SELECT id, battery_soc FROM vehicles AS OF LSN 1450 WHERE id = 12;
  ```

#### Plain English Meaning
> *"Inspect the exact battery state of vehicle #12 as it existed in the past at Log Sequence Number 1450 (e.g. before an accident occurred)."*

#### Under the Hood in Akasic
* Every record header holds transaction timestamps: `xmin` (creation LSN) and `xmax` (deletion/superseded LSN).
* When querying `AS OF LSN 1450`, the visibility checker returns tuples where $\text{xmin} \le 1450 < \text{xmax}$ without altering or locking current tables.
* Readers never block writers, and past states are auditable for forensic accident reconstruction.
* **Akasic Latency**: $\mathbf{0.05\text{ ms}}$ | **Decoupled Stack**: $\mathbf{12.40\text{ ms}}$ (requires audit tables or temporal triggers).

#### 15-Second Viva Pitch for Teachers
> *"We implement true Multi-Version Concurrency Control (MVCC). By passing an LSN timestamp, we reconstruct historical fleet state for incident forensics in 50 microseconds without locking active writers."*

---

### 12. Single-WAL Rollback (`cmd_atomic_rollback`)

* **Category**: Transaction & Log / Atomicity
* **The Query**:
  ```sql
  BEGIN TRANSACTION;
  INSERT INTO vehicles (id, soc) VALUES (999, 0.5);
  ROLLBACK;
  ```

#### Plain English Meaning
> *"Insert a new test vehicle inside a transaction, and then immediately abort/rollback."*

#### Under the Hood in Akasic
* In a decoupled stack, inserting a record that touches SQL, Neo4j, and Qdrant requires **Two-Phase Commit (2PC)** or Saga coordinators over the network ($18.9\text{ ms}$). If a network partition occurs midway, one database commits while another aborts (split-brain).
* In Akasic, the insert appends an uncommitted log record to `akasic.wal`.
* Upon `ROLLBACK`, the engine marks the transaction aborted in the WAL header and reverts dirty buffer pages via undo pointers in $\mathbf{0.22\text{ ms}}$.
* **Akasic Latency**: $\mathbf{0.22\text{ ms}}$ | **Decoupled Stack**: $\mathbf{18.90\text{ ms}}$.

#### 15-Second Viva Pitch for Teachers
> *"Cross-database rollbacks in the industry require complex 2PC network protocols that take 19 ms. In Akasic, because all three models share a single WAL, atomic rollback completes in 0.22 ms with guaranteed zero orphan records."*

---

### 13. HNSW-LSM Tier Compaction (`cmd_lsm_compaction`)

* **Category**: Vector Store / LSM Architecture
* **The Query**:
  ```sql
  ALTER TABLE incident_reports COMPACT VECTORS;
  ```

#### Plain English Meaning
> *"Merge updated vector index layers and purge deleted embeddings from memory."*

#### Under the Hood in Akasic
* Deleting vectors from an HNSW graph directly breaks routing paths for neighboring nodes.
* Akasic adopts an **LSM (Log-Structured Merge) Vector Architecture**:
  1. Deletions apply a 1-bit tombstone mask to the vector ID without disconnecting edges.
  2. Incremental inserts buffer into an active memory tier (L0).
  3. `COMPACT VECTORS` triggers a background sweep that merges L0 into the base layer (L1), rebuilding neighbor links for tombstoned nodes and freeing unreferenced memory.
* **Akasic Latency**: $\mathbf{14.20\text{ ms}}$ | **Decoupled Stack**: $\mathbf{310.00\text{ ms}}$ (full graph re-indexing).

#### 15-Second Viva Pitch for Teachers
> *"Deleting vectors naively breaks graph connectivity. Akasic uses LSM tombstones and tier compaction: deleted items are masked in real time and re-stitched during background compaction in 14 ms."*

---

### 14. Spatial Bounding Box Filter (`cmd_spatial_bounding`)

* **Category**: Spatial & Temporal
* **The Query**:
  ```sql
  SELECT id, location FROM vehicles 
  WHERE within_bbox(location, 12.90, 77.55, 12.98, 77.65);
  ```

#### Plain English Meaning
> *"Filter all vehicles located within the Bangalore urban corridor (Latitude 12.90–12.98, Longitude 77.55–77.65)."*

#### Under the Hood in Akasic
* Instead of requiring an external PostGIS extension, coordinates are interleaved into a **64-bit Morton Z-order curve key**.
* 2D geographic proximity maps into 1D continuous integer ranges, allowing rapid B-Tree range scans to filter geographic bounding boxes in 180 microseconds.
* **Akasic Latency**: $\mathbf{0.18\text{ ms}}$ | **Decoupled Stack**: $\mathbf{8.40\text{ ms}}$.

#### 15-Second Viva Pitch for Teachers
> *"We encode latitude and longitude into 64-bit Morton Z-order space-filling curves, enabling native sub-millisecond bounding box filtering without heavy PostGIS dependencies."*

---

### 15. Temporal Sliding Window (`cmd_temporal_window`)

* **Category**: Spatial & Temporal
* **The Query**:
  ```sql
  SELECT vehicle_id, avg(speed) 
  FROM telemetry_log 
  WINDOW 5 MINUTE GROUP BY vehicle_id;
  ```

#### Plain English Meaning
> *"Aggregate vehicle speed telemetry over a rolling 5-minute time window to detect speeding anomalies."*

#### Under the Hood in Akasic
* Telemetry records append to an in-memory **circular ring buffer** indexed by millisecond epoch timestamp.
* When evaluating the rolling window, the engine scans the ring buffer slice using AVX2 SIMD addition without touching disk pages.
* **Akasic Latency**: $\mathbf{0.35\text{ ms}}$ | **Decoupled Stack**: $\mathbf{14.80\text{ ms}}$.

#### 15-Second Viva Pitch for Teachers
> *"Sensor telemetry streams into an in-memory circular ring buffer where rolling time-window aggregations execute via SIMD in 0.35 ms."*

---

### 16. Live Crash Parity Check (`cmd_crash_verify`)

* **Category**: Fault Tolerance & Durability
* **The Query**:
  ```sql
  VERIFY CRASH INTEGRITY AGAINST WAL;
  ```

#### Plain English Meaning
> *"Audit the physical database files on disk after a crash to verify that checksums match and no partial pages exist."*

#### Under the Hood in Akasic
* Inspects the `akasic.wal` log tail and verifies every page header using **Hardware-accelerated CRC-32C checksums**.
* Any torn page or uncommitted transaction is cleanly discarded back to the last valid commit marker.
* In our live crash demo (`Trigger Crash Test`), `os._exit(1)` kills the writer mid-write. Akasic recovers with **0 orphan rows**, whereas the decoupled stack leaves 1 orphan record in PostgreSQL.
* **Akasic Latency**: $\mathbf{0.02\text{ ms}}$ | **Status**: $\mathbf{100\%\text{ CONSISTENT}}$.

#### 15-Second Viva Pitch for Teachers
> *"This command audits our crash recovery. When an OS process is killed mid-transaction, our single-WAL CRC-32 validator rolls back uncommitted log records in 20 microseconds with zero data corruption."*

---

### 17. EXPLAIN ANALYZE Cost Model (`cmd_explain_plan`)

* **Category**: Adaptive Query Planner (ALQP Transparency)
* **The Query**:
  ```sql
  EXPLAIN ANALYZE 
  SELECT * FROM vehicles v 
  JOIN stations c ON (v)-[:CAN_REACH]->(c);
  ```

#### Plain English Meaning
> *"Open the engine's optimizer hood to see why the planner chose this execution strategy, how much hardware cost it estimated, and how long each operator took."*

#### Under the Hood in Akasic
* Traditional optimizers use disk-I/O cost models designed in the 1980s.
* Akasic’s ALQP uses a modern **Distance Computation Equivalent (DCE)** cost model that accounts for CPU L3 cache saturation, memory bandwidth (GB/s), and SIMD vector math.
* It prints the exact planning phases:
  1. **Parser & Bind**: $0.12\text{ ms}$
  2. **ECQO Micro-Probe**: $0.26\text{ ms}$ (measures $\hat{\sigma}_l$)
  3. **Selected Strategy**: `Strategy B (Inline Traversal)`
  4. **Hardware Snapshot**: L3 saturation = 38.7%, RAM bandwidth = 20.1 GB/s.
* **Akasic Latency**: $\mathbf{0.28\text{ ms}}$ | **Decoupled Stack**: $\mathbf{15.00\text{ ms}}$ (uncoordinated EXPLAIN).

#### 15-Second Viva Pitch for Teachers
> *"Our EXPLAIN ANALYZE doesn't just show table scans; it shows our modern DCE hardware cost model, micro-probe selectivity measurements, and CPU cache saturation in real time."*

---

## Top 5 Examiner Questions & Winning Answers

### Q1: *"Why didn't you just use PostgreSQL with pgvector and Apache AGE?"*
> **Answer**:  
> *"Sir, pgvector and Apache AGE are loose extensions running inside the relational executor. Apache AGE translates graph Cypher into recursive SQL Common Table Expressions (CTEs), which copies graph data into temporary tables on every hop. Furthermore, pgvector only supports static pre- or post-filtering—it cannot perform dynamic ALQP micro-probing across relational, graph, and vector layers simultaneously."*

### Q2: *"What is the physical layout of the database on disk?"*
> **Answer**:  
> *"Ma'am, in our `data/demo_db/` folder, all tables share one single Write-Ahead Log (`akasic.wal`) with CRC32 checksums. Relational columns use zone-mapped columnar blocks, graphs use memory-mapped Compressed Sparse Row (CSR) arrays, and vectors use an LSM-tree HNSW index. All three share a single 64-bit ID space and an 8 KB page buffer pool."*

### Q3: *"What is the 'Unhappy Middle' and how do you solve it?"*
> **Answer**:  
> *"When filtering vectors, if a filter is very strict ($< 5\%$), filtering first is fast (Regime A). If a filter is permissive ($> 50\%$), vector search first is fast (Regime B). But between 5% and 50%—the 'Unhappy Middle'—neither strategy works well, especially if vectors are clustered in one region (the GLS Trap). Akasic solves this by running an 8-vector micro-probe in 0.26 ms to measure local selectivity before committing to a plan."*

### Q4: *"What happens if the power goes out while Akasic is writing?"*
> **Answer**:  
> *"Because Akasic uses Write-Ahead Logging (WAL), log records are flushed to disk before buffer pool pages are written. On recovery, Akasic scans the WAL backwards, validates CRC-32 checksums, and discards any transaction that lacks an explicit COMMIT record. In our live crash test with `os._exit(1)`, Akasic recovered in 4.7s with zero orphan records."*

### Q5: *"Can I run my own custom query on your system?"*
> **Answer**:  
> *"Yes, Sir! In our web app under the 'Ask' tab (`#/app/ask`), you can type any SQL or Cypher statement into the query workbench and click 'Execute Query'. The engine executes it live, displays the exact table results and execution duration, and shows the chosen ALQP execution plan."*
