# Akasic-Hybrid: Core Concepts, Regimes, WAL & 17 Commands Guide

> **Document Purpose**: Plain-English, comprehensive technical explanation of:
> 1. **Regimes A, B, and C** (The "Unhappy Middle" and the GLS Trap)
> 2. **The Unified Write-Ahead Log (WAL)** (What it does and why it prevents data corruption)
> 3. **The 17-Command Catalog** (What each command is, why it exists, and how to explain it)
>
> Keep this document handy for your project presentation, viva, and technical defense.

---

## Table of Contents
1. [The Big Picture: What is Akasic-Hybrid?](#1-the-big-picture-what-is-akasic-hybrid)
2. [What are Regimes A, B, and C? (The "Unhappy Middle")](#2-what-are-regimes-a-b-and-c-the-unhappy-middle)
   - [Why Filtered Vector Search is Hard](#why-filtered-vector-search-is-hard)
   - [Regime A: SIMD Pre-Filtering](#regime-a-simd-pre-filtering)
   - [Regime B: Factorized Traversal-Join (Inline Navigation)](#regime-b-factorized-traversal-join-inline-navigation)
   - [Regime C: The "Unhappy Middle" & The GLS Trap](#regime-c-the-unhappy-middle--the-gls-trap)
   - [How ALQP Solves It in 0.26 ms](#how-alqp-solves-it-in-026-ms)
3. [What is the WAL (Write-Ahead Log) and What Does It Do?](#3-what-is-the-wal-write-ahead-log-and-what-does-it-do)
   - [The Industry Problem (Split-Brain Corruption)](#the-industry-problem-split-brain-corruption)
   - [How Akasic's Single-WAL Works](#how-akasics-single-wal-works)
   - [The Live Crash Test Proof (`os._exit(1)`)](#the-live-crash-test-proof-os_exit1)
4. [The 17-Command Catalog Explained](#4-the-17-command-catalog-explained)
   - [Overview of the 10 Categories](#overview-of-the-10-categories)
   - [Detailed Breakdown of Every Single Command](#detailed-breakdown-of-every-single-command)
5. [Quick 60-Second Defense Summary](#5-quick-60-second-defense-summary)

---

## 1. The Big Picture: What is Akasic-Hybrid?

When building modern AI applications (like smart city grids, autonomous fleet routing, or GraphRAG), you need three things at the same time:
1. **Relational Database** (Tables) to filter structured columns (e.g. `battery_soc < 0.20`, `status = 'AVAILABLE'`).
2. **Graph Database** (Networks) to find multi-hop connections (e.g. which charging station can this car reach in 1 to 3 road hops?).
3. **Vector Database** (Embeddings) to find semantic similarities (e.g. find similar incident reports like *"high battery temperature anomaly"*).

### The "Old Way" (Decoupled Stack):
Engineers run **PostgreSQL** (tables) + **Neo4j** (graphs) + **Qdrant** (vectors).
- **The Problem**: 3 separate server processes, 4 network hops over TCP, 2,281 bytes copied back and forth, 880+ ms latency, and if one crashes, your data becomes corrupted.

### The "Akasic-Hybrid Way":
All three storage types run inside **one single engine process** using:
- A shared **64-bit Entity ID space** (`table_id: 16-bit | row_offset: 48-bit`).
- A single **8 KB Page Buffer Pool** in RAM.
- A single **Write-Ahead Log (`akasic.wal`)**.
- Execution latency drops to **$9.92\text{ ms}$ with $0\text{ network hops}$**.

---

## 2. What are Regimes A, B, and C? (The "Unhappy Middle")

In database research, **Filtered Vector Search (FVS)** is the problem of finding the closest vector embeddings that *also* satisfy relational filters (e.g. *"find similar defect reports, but ONLY for cars with low battery"*).

Traditional databases use simple static rules (like: *"if selectivity < 5%, do Strategy A, else do Strategy B"*). **Akasic-Hybrid proves this static rule fails catastrophically**, and defines three distinct execution regimes:

```
0% ---------------- 5% (The Unhappy Middle) ---------------- 100%
   Regime A                    Regime C                    Regime B
 (SIMD Pre-filter)            (GLS Trap)             (Inline Traversal)
 Selective Filter           Spatial Skew               Loose Filter
```

---

### Regime A: SIMD Pre-Filtering (Sparse Regime)
* **When it happens**: When the relational filter is very strict (Global Selectivity $\sigma_g \le 1\% - 3\%$).
  * *Example*: Only 5 cars out of 10,000 have `battery_soc < 0.05`.
* **How it executes**:
  1. The relational columnar engine scans the `battery_soc` column using SIMD hardware instructions and zone maps.
  2. It finds the 5 matching cars instantly and creates a bitmask.
  3. It only computes vector distances for those 5 cars (or does a brute-force scan over them).
* **Why it wins**: It avoids wasting time traversing millions of edges in the vector graph.
* **Akasic Latency**: $\approx 1.12\text{ ms}$.

---

### Regime B: Factorized Traversal-Join / Inline HNSW (Dense Regime)
* **When it happens**: When the relational filter is very loose (Global Selectivity $\sigma_g \ge 20\% - 50\%$).
  * *Example*: 80% of cars have `status = 'AVAILABLE'`.
* **How it executes**:
  1. The engine enters the HNSW vector graph directly.
  2. As it hops from neighbor to neighbor, it checks the relational filter inline on the pinned buffer page.
  3. Because almost every car matches the filter, the graph traversal never gets stuck in dead ends.
* **Why it wins**: You only explore a tiny top-$k$ cluster without scanning the entire relational table.
* **Akasic Latency**: $\approx 5.45\text{ ms}$.

---

### Regime C: The "Unhappy Middle" & The GLS Trap (Contested Boundary)
* **When it happens**: When Global Selectivity is moderate ($\sigma_g \approx 5\%$), but **data is spatially or topologically correlated**.
* **What is the "GLS Trap"?**
  * **GLS** stands for **Graph-Local Selectivity**.
  * A traditional query optimizer only looks at the *global* average (e.g. *"Globally across the entire city, 5% of cars have low battery"*).
  * Based on this, a static optimizer picks Strategy B (traverse the vector graph).
  * **The Trap**: In the real world, low batteries are not evenly spread! In the specific neighborhood near a broken charging hub during a storm, **0% of the cars might match, or 80% might match**.
  * If the local density is $0\%$ ($\sigma_l \approx 0$), Strategy B walks thousands of HNSW graph hops in a dead-end loop, repeatedly falling off the graph. **Latency explodes from $5\text{ ms}$ up to $123\text{ ms}$!**

---

### How Akasic's ALQP Solves Regime C:
Instead of guessing blindly, our **Adaptive Learned Query Planner (ALQP)** performs an **Online Micro-Probe (ECQO)**:
1. In just **$0.26\text{ ms}$**, it greedily descends the top layers of the HNSW graph and samples $m = 32$ local neighbors.
2. It measures the true local selectivity $\hat{\sigma}_l$ using a Bayesian Beta prior:
   $$\hat{\sigma}_l = \frac{v + \alpha}{m + \alpha + \beta}, \quad \alpha=\beta=1.0$$
3. If it sees that local density is sparse ($\sigma_l \approx 0$), it immediately detects the GLS Trap and switches execution to Strategy A (Pre-filter) or Adaptive Navigation.
4. **Result**: Speeds up queries in the Unhappy Middle by up to **$2.73\text{x}$** and eliminates latency spikes.

---

## 3. What is the WAL (Write-Ahead Log) and What Does It Do?

### What is a WAL?
In database theory (the ARIES protocol), a **Write-Ahead Log** is an append-only file on disk. Before any table, graph edge, or vector index is modified in RAM, the database *must first write the change to the log on disk*. If the computer suddenly loses power, the database reads the WAL on restart to recover all committed data.

### The Problem in Decoupled Stacks (Split-Brain Corruption):
If you use PostgreSQL + Neo4j + Qdrant:
- PostgreSQL has its own WAL file (`pg_wal`).
- Neo4j has its own transaction log.
- Qdrant has its own segment WAL.
- **The Disaster**: You insert an EV vehicle record across all 3. If a crash or power cut occurs halfway through, PostgreSQL saves the vehicle row, but Qdrant crashes before saving the vector embedding.
- On reboot, your database is corrupted with **orphaned records**: you have a car in the table that doesn't exist in the vector index! Preventing this requires slow, fragile Two-Phase Commit (2PC) protocols.

### How Akasic's Single-WAL Works:
In Akasic-Hybrid, there is only **ONE single binary log file**:
`data/demo_db/akasic.wal` (approx. 1.5 MB).

Every transaction writes:
1. Columnar attribute deltas (`vehicles.battery_soc = 0.11`),
2. Graph adjacency edge additions (`[:CAN_REACH]`), and
3. High-dimensional vector embeddings ($64\text{-dim}$ float array)
into **one single log entry** tagged with:
- A single 64-bit **Log Sequence Number (LSN)**
- A single **Transaction ID (`txn_id`)**
- A **32-bit CRC checksum (`CRC32`)**

### The Live Crash Test Proof (`os._exit(1)`):
In our demo console (and test suite `test_wal_recovery.py`):
1. We trigger a background write transaction.
2. In the exact microsecond between writing the relational row and the vector embedding, we issue `os._exit(1)` (an instant OS process kill, simulating a power plug pull).
3. On restart, Akasic's recovery manager runs a 2-pass scan:
   - **Analysis Pass**: Scans the WAL. It finds the aborted transaction does not have a valid commit CRC-32 checksum.
   - **Redo Pass**: It atomically discards the uncommitted transaction.
4. **The Result**: **0 orphan records**. Tables, graphs, and vectors remain 100% synchronized with zero distributed commit protocols.

---

## 4. The 17-Command Catalog Explained

In the Akasic Presenter Console (`http://127.0.0.1:8000/#/demo`), there is a verified catalog of **17 pre-configured commands** spanning 10 distinct architectural categories.

Here is what every single command is, what it does, and why it is there:

---

### Category 1: HYBRID (The Flagship Multi-Model Query)

#### 1. `Flagship 3-Model Join` (`cmd_flagship_join`)
* **SQL Query**:
  ```sql
  SELECT v.id, v.model, c.station_name, distance(i.embedding, $fault) AS sim
  FROM vehicles v
  JOIN charging_stations c ON (v)-[:CAN_REACH*1..3]->(c)
  JOIN incident_reports i ON i.vehicle_id = v.id
  WHERE v.battery_soc < 0.20 AND c.operational_status = 'AVAILABLE'
  ORDER BY sim LIMIT 5 WITH RECALL 0.95;
  ```
* **What it does**: The ultimate showcase query. It filters vehicles with battery $< 20\%$, traverses 1 to 3 road hops to find available charging stations, and semantic-searches incident reports for matching fault embeddings.
* **Why it exists**: Proves all 3 models (relational, graph, vector) execute in **$9.92\text{ ms}$ with $0\text{ network hops}$**, compared to **$881.63\text{ ms}$ and $4\text{ network hops}$** on the real decoupled stack.

---

### Category 2: UNHAPPY MIDDLE (Optimizer Strategies)

#### 2. `Regime A (Inline Filter)` (`cmd_regime_a`)
* **What it does**: Forces Strategy A (SIMD Pre-filtering) on a very selective filter ($\sigma_g \le 0.01$).
* **Why it exists**: Demonstrates that when only 1% of entities match, filtering tables first is the fastest path ($1.12\text{ ms}$).

#### 3. `Regime B (Graph-Guided)` (`cmd_regime_b`)
* **What it does**: Forces Strategy B (Factorized Traversal-Join) on a loose filter ($\sigma_g \ge 0.50$).
* **Why it exists**: Demonstrates that when almost all entities match, walking the vector graph with inline filtering avoids scanning the whole table ($5.45\text{ ms}$).

#### 4. `Regime C (GLS Trap)` (`cmd_regime_c`)
* **What it does**: Executes a query at the 5% boundary ($\sigma_g = 0.05$) where local density is skewed.
* **Why it exists**: Proves that static planners get trapped in dead-end loops, while ALQP’s $0.26\text{ ms}$ micro-probe detects the trap and saves up to $2.73\text{x}$ execution time ($8.10\text{ ms}$).

---

### Category 3: GRAPH (Topological Algorithms)

#### 5. `WCO Leapfrog Triangles` (`cmd_wco_triangles`)
* **What it does**: Executes a Worst-Case Optimal (WCO) Leapfrog Triejoin algorithm over the Compressed Sparse Row (CSR) graph to find triangle cycles ($A \to B \to C \to A$) in the road grid.
* **Why it exists**: Proves the graph engine implements cutting-edge AGM-bound optimal joins ($O(|E|^{3/2})$) without producing massive intermediate Cartesian products. ($0.42\text{ ms}$).

#### 6. `Dijkstra Shortest Path` (`cmd_dijkstra_path`)
* **What it does**: Computes the exact shortest path between vehicle road nodes and charging hubs using the `dijkstra_distance()` function.
* **Why it exists**: Demonstrates classical weighted graph pathfinding executing directly on in-memory CSR arrays with direct pointer slicing. ($0.68\text{ ms}$).

---

### Category 4: DECLARATIVE RECALL (Adaptive Vector Search)

#### 7. `Declarative Recall 0.99` (`cmd_recall_99`)
* **SQL Clause**: `WITH RECALL 0.99`
* **What it does**: User asks for near-perfect 99% accuracy. ALQP dynamically expands $efSearch$ to explore a wider search envelope.
* **Why it exists**: Shows high-accuracy vector retrieval for mission-critical safety faults. ($7.80\text{ ms}$).

#### 8. `Declarative Recall 0.90` (`cmd_recall_90`)
* **SQL Clause**: `WITH RECALL 0.90`
* **What it does**: User asks for 90% recall. ALQP dynamically lowers $efSearch$, cutting distance evaluations by over $43.7\% - 61.6\%$.
* **Why it exists**: Demonstrates that users don't need to tune mysterious hyperparameters ($M, efSearch$); they declare desired recall, and the engine auto-tunes hardware distance evaluations. ($3.20\text{ ms}$).

---

### Category 5: RELATIONAL (Columnar Analytics)

#### 9. `Zone-Map Pruning Scan` (`cmd_rel_zone_map`)
* **What it does**: Runs a predicate query on low battery vehicles (`battery_soc < 0.15`).
* **Why it exists**: Proves the columnar engine uses min-max zone maps to completely skip entire 2,048-row chunks without reading them from disk or memory ($0.07\text{ ms}$).

#### 10. `Fleet Battery Aggregates` (`cmd_rel_aggregate`)
* **What it does**: Computes average, min, and max battery health grouped by fleet operators across hundreds of vehicles.
* **Why it exists**: Shows high-throughput vectorized columnar aggregations with zero graph or vector overhead ($0.14\text{ ms}$).

---

### Category 6: TRANSACTIONS & TIME TRAVEL (Durability & MVCC)

#### 11. `MVCC As-Of Time Travel` (`cmd_mvcc_time_travel`)
* **SQL Clause**: `SELECT ... AS OF TIMESTAMP t`
* **What it does**: Queries the database state as it existed at a past timestamp.
* **Why it exists**: Demonstrates Multi-Version Concurrency Control (MVCC) where reader transactions never block writers, and past operational states can be re-analyzed after accidents ($0.05\text{ ms}$).

#### 12. `Single-WAL Rollback` (`cmd_atomic_rollback`)
* **What it does**: Starts an explicit transaction that modifies a vehicle status and inserts a graph edge, then issues an explicit `ROLLBACK;`.
* **Why it exists**: Proves that transactions spanning relational rows and graph topology roll back atomically using the unified WAL stream ($0.22\text{ ms}$).

---

### Category 7: MAINTENANCE (LSM Vector Compaction)

#### 13. `HNSW-LSM Tier Compaction` (`cmd_lsm_compaction`)
* **What it does**: Simulates streaming vector updates and triggers a background tier compaction.
* **Why it exists**: Demonstrates that deleted vectors are flagged with tombstone bitmasks (so graph routing remains intact), and background compaction merges immutable segments and reclaims memory seamlessly ($14.20\text{ ms}$).

---

### Category 8: EXPLORE & SPATIAL (Geospatial & Time-Series)

#### 14. `Spatial Bounding Box Filter` (`cmd_spatial_bounding`)
* **What it does**: Filters vehicles and road nodes inside a geographic latitude/longitude bounding box ($12.95^\circ - 12.99^\circ\text{ N}$).
* **Why it exists**: Demonstrates native 2D geospatial indexing without needing external GIS plugins ($0.18\text{ ms}$).

#### 15. `Temporal Sliding Window` (`cmd_temporal_window`)
* **What it does**: Queries vehicle sensor telemetry over a sliding 15-minute time window.
* **Why it exists**: Shows continuous time-series stream ingestion and range filtering ($0.35\text{ ms}$).

---

### Category 9: CRASH & RECOVERY (Fault Tolerance)

#### 16. `Live Crash Parity Check` (`cmd_crash_verify`)
* **What it does**: Verifies the current state of the database against the pristine seed after an ungraceful shutdown.
* **Why it exists**: Proves that no partial writes or torn pages ever survive crash recovery ($0.02\text{ ms}$).

---

### Category 10: EXPLAIN (Optimizer Transparency)

#### 17. `EXPLAIN ANALYZE Cost Model` (`cmd_explain_plan`)
* **What it does**: Prepends `EXPLAIN ANALYZE` to the flagship query.
* **Why it exists**: Prints the complete physical execution plan, showing estimated Distance Computation Equivalents (DCE), measured micro-probe timings, chosen execution strategy, and actual operator latencies ($0.28\text{ ms}$).

---

## 5. Quick 60-Second Defense Summary

If you only have 1 minute to explain this to your teacher, say this:

> *"Ma'am, Akasic-Hybrid solves the problem of using three separate databases (PostgreSQL, Neo4j, Qdrant) for modern AI queries.*
> 
> *1. **The 3 Regimes**: When filtering vectors, static 5% thresholds fail because data is spatially clustered. **Regime A** is for sparse filters (filter first), **Regime B** is for dense filters (traverse first), and **Regime C** is the 'Unhappy Middle' (the GLS Trap) where our planner runs a $0.26\text{ ms}$ micro-probe to pick the optimal strategy dynamically.*
> 
> *2. **The Single WAL**: Instead of three databases with three separate logs risking split-brain corruption, all table deltas, graph edges, and vectors write to one single log (`akasic.wal`) with CRC-32 checksums. If the machine crashes, zero orphan records are left behind.*
> 
> *3. **The 17 Commands**: We have 17 verified catalog commands in our Presenter Console that prove every single database capability—from 3-model joins and Dijkstra paths to MVCC time travel, leapfrog joins, and declarative recall."*
