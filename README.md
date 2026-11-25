# Akasic-Hybrid: A Native Spatial-Temporal Vector-Relational-Graph Engine with an Adaptive Learned Query Planner for Next-Generation RAG Workloads

[![Verification Status](https://img.shields.io/badge/Verification-ALL%20GATES%20PASSED-success.svg)](#verification)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## 1. Executive Summary & Problem Statement

Next-generation **Retrieval-Augmented Generation (RAG)**—specifically GraphRAG, Agentic RAG, and cyber-physical operations—requires evaluating three fundamentally distinct query constraints within a **single atomic transaction**:
1. **Semantic Similarity**: High-dimensional vector ANN search over unstructured incident narratives.
2. **Structural Topology**: Multi-hop path reachability and bounded traversals over road and power networks.
3. **Deterministic Predicates**: Columnar relational range, equality, and bitmask filters on operational telemetry.

### The Decoupled Multi-Engine Dilemma
Industry deployments today stitch together three separate engines (e.g., PostgreSQL for relational data, Neo4j for graphs, and Milvus/Pinecone for vectors). This multi-system fragmentation introduces severe system bottlenecks:
- **Massive Network Transfer**: Thousands of intermediate candidate 64-bit entity IDs shipped across socket boundaries per query.
- **Serialization Churn**: Repetitive serialization and deserialization at every system boundary.
- **Lack of Global Optimization**: No optimizer has visibility across models, forcing sub-optimal local plan choices.
- **The "Unhappy Middle" of Filtered Vector Search**: When global selectivity is permissive ($\sigma_g > 5\%$) but local selectivity near the query vector is sparse ($\sigma_l \approx 0\%$), static heuristics trigger catastrophic graph traversal stalls or costly brute-force scans.

### The Akasic-Hybrid Solution
Akasic-Hybrid eliminates multi-engine boundaries by unifying Relational, Graph, and Vector models from scratch under:
- **ONE 64-bit Global Entity ID Space** (`table_id:16 | offset:48`)
- **ONE Page Buffer Manager** (8 KB frames with zero-copy `np.frombuffer` views)
- **ONE Shared Write-Ahead Log (WAL)** with single LSN sequencing and idempotent CRC32 recovery
- **ONE MVCC Snapshot Isolation Domain** (first-committer-wins conflict detection)
- **An Adaptive Learned Query Planner (ALQP)** combining hardware-calibrated analytical cost models, online ECQO micro-probing, and sub-2ms GBDT routing.

---

## 2. Core Novelty & Contributions

1. **Tripartite LSM Storage Substrate**: 3NF columnar storage with zone-map pruning + Property Graph CSR (Forward/Backward adjacency arrays) + HNSW-LSM vector index with geometric leveling and background compaction.
2. **Factorized Traversal-Join Execution**: Worst-Case Optimal (WCO) Leapfrog Triejoin with Sideways Information Passing (SIP) of candidate bitmasks and zero-copy vector distance evaluation on pinned buffer frames.
3. **Adaptive Learned Query Planner (ALQP)**: Replaces fragile 5% static selectivity rules with an analytical cost model, online ECQO micro-prober, Global-Local Selectivity (GLS) divergence detection, and a 12-feature GBDT strategy router ($< 2$ ms inference).
4. **Declarative Recall Enforcement (`WITH RECALL r*`)**: Runtime recall predictor that dynamically manages candidate beam sizes and triggers early termination, eliminating manual `efSearch` tuning.
5. **Unified Hybrid Query Language**: Unified SQL/Cypher extension expressing relational predicates, bounded graph path traversals, and top-k vector distances in a single declarative query.

---

## 3. System Architecture

```
+-----------------------------------------------------------------------------------+
|                            CLIENT & APPLICATION LAYER                             |
|    Python DBAPI (akasic.connect)  |  CLI REPL  |  FastAPI  |  8-Tab Web Dashboard |
+-----------------------------------------+-----------------------------------------+
                                          |
+-----------------------------------------v-----------------------------------------+
|                               UNIFIED QUERY LAYER                                 |
|      SQL/Cypher Hybrid Parser   -->   Catalog & Binder   -->   Logical Plan       |
+-----------------------------------------+-----------------------------------------+
                                          |
+-----------------------------------------v-----------------------------------------+
|                        ADAPTIVE LEARNED QUERY PLANNER (ALQP)                      |
|  +--------------------------------+  +-----------------------------------------+  |
|  | Hardware Analytical Cost Model |  | ECQO Online Micro-Prober (Beta Prior)   |  |
|  +--------------------------------+  +-----------------------------------------+  |
|  +--------------------------------+  +-----------------------------------------+  |
|  | GBDT Strategy Router (< 2ms)   |  | Declarative Recall Predictor (WITH r*)  |  |
|  +--------------------------------+  +-----------------------------------------+  |
+-----------------------------------------+-----------------------------------------+
                                          | Physical Plan (Strategy A, B, or C)
+-----------------------------------------v-----------------------------------------+
|                             VECTORIZED EXECUTION ENGINE                           |
|   Scan | Filter | Expand | HashJoin | Leapfrog Triejoin (WCO) | VectorSearch | TopK |
|   - Sideways Information Passing (SIP) Candidate Bitsets                          |
|   - Factorized Intermediate Representations (Cartesian Product Elimination)       |
+-----------------------------------------+-----------------------------------------+
                                          | Zero-Copy Pointer Views
+-----------------------------------------v-----------------------------------------+
|                             UNIFIED STORAGE SUBSTRATE                             |
|  +-----------------------+  +-----------------------+  +-----------------------+  |
|  | Columnar Relational   |  | Graph Property CSR    |  | Vector HNSW-LSM       |  |
|  | Row Groups, Zone Maps |  | Fwd/Bwd, Delta Buffer |  | MemTable, Segments    |  |
|  +-----------------------+  +-----------------------+  +-----------------------+  |
+-----------------------------------------+-----------------------------------------+
                                          |
+-----------------------------------------v-----------------------------------------+
|                              UNIFIED KERNEL FOUNDATION                            |
|     Unified 8KB Page Buffer Pool   |   Shared CRC32 WAL   |   MVCC Snapshot Txn   |
+-----------------------------------------------------------------------------------+
```

---

## 4. Quickstart Guide

### 4.1 Prerequisites
- Python 3.10+ (tested on Python 3.12.6 64-bit AMD64)
- Git

### 4.2 Installation
Clone repository and initialize environment:
```powershell
git clone https://github.com/<your-org>/Akasic.git
cd Akasic

# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install package and dependencies
pip install -e .
```

### 4.3 Running the Unified Control Script (`run.py`)

```powershell
# 1. Verify all 9 engine subsystem gates
python run.py verify

# 2. Launch Interactive Web Console (Demo Mode + Workspace Mode)
python run.py demo

# 3. Manage optional local PostgreSQL 17.4 + Neo4j 5.26 + Qdrant 1.20 servers
python run.py real-stack start
python run.py real-stack status
python run.py real-stack seed

# 4. Execute Full Test Suite (73 unit & integration tests)
python run.py test

# 5. Run Benchmark Suite (RQ1 - RQ5 + Ablations)
python run.py bench --quick
```

---

## 5. Unified Query Language Example

Akasic-Hybrid natively executes multi-model queries in a single transaction:

```sql
SELECT v.id, v.model, c.station_name, distance(i.embedding, $fault_vector) AS sim
FROM vehicles v
JOIN charging_stations c ON (v)-[:CAN_REACH*1..3]->(c)
JOIN incident_reports i ON i.vehicle_id = v.id
WHERE v.battery_soc < 0.20 
  AND c.operational_status = 'AVAILABLE'
ORDER BY distance(i.embedding, $fault_vector)
LIMIT 10
WITH RECALL 0.95;
```

---

## 6. Web Console: Demo Mode & Workspace Mode

Akasic-Hybrid includes a 100% offline, zero-CDN web console served at `http://127.0.0.1:8000` with two cleanly separated modes:

- **Demo Mode (`Command Studio` + Interactive Labs)**:
  - **17 Verified Catalog Commands** covering schema explore, relational predicates, CSR graph reachability & Dijkstra, vector search, 3-model hybrid joins, Unhappy Middle Regimes (`A`, `B`, `C`), declarative recall (`WITH RECALL r*`), atomic rollback, MVCC `AS OF` time travel, HNSW-LSM compaction, and `EXPLAIN ANALYZE`.
  - **Three Baseline Modes**: compare Akasic-Hybrid against the local multi-process **Simulated Stack** (`SQLite + Graph TCP + Vector TCP`), the live **Real Stack** (`PostgreSQL 17.4 + Neo4j 5.26 + Qdrant 1.20`), or **3-Way Head-to-Head** simultaneously with Network RTT projections and exact result parity checks.
  - **Live OS Crash Durability Test (`os._exit(1)`)**: kills child writers mid-transaction against both Akasic WAL and decoupled stores to inspect cross-store orphans vs atomic WAL rollback.
  - **Visual Labs**: Overview & Architecture, Direct Query Console, ALQP 48-Regime Planner Lab, 8KB Buffer Pool & WAL Tail Storage Lab, Interactive EV Fleet Road Map, Empirical RQ1–RQ5 Dark SVG Charts, Verification Gates, and 3NF/BCNF Schema Catalog.
  - **Shortcuts**: `P` (Presentation Mode `>=18px`), `R` (Reset DB `<10s`), `N` (Presenter Notes), `Ctrl+K` (Quick Jump).

- **Workspace Mode (External Connectors & Import Wizard)**:
  - Manage custom PostgreSQL, Neo4j, and Qdrant connection profiles (stored in git-ignored `config/connections.local.json` with secret masking).
  - Run live **Test Connection** checks and **Schema Introspection** across remote tables, graph labels/relationships, and vector collections.
  - Run **Dry-Run Import Plans** and **Batched WAL-Logged Imports** into an isolated `data/workspace_db/` instance with post-import count verification and Workspace SQL/Cypher querying.

---

## 7. Verification & Test Summary

All architectural components pass strict automated regression testing:

```
=====================================================================================
AKASIC-HYBRID COMPREHENSIVE DEFINITION-OF-DONE VERIFICATION
-------------------------------------------------------------------------------------
Gate / Subsystem                                        | Status          | Duration  
-------------------------------------------------------------------------------------
Phase 1: Catalog & Relational Columnar Store            | PASSED          |  12.08s
Phase 2: HNSW-LSM Vector Storage & Compactor            | PASSED          |   7.87s
Phase 3: Graph CSR, Traversal, WAL & MVCC               | PASSED          |   8.30s
Phase 4: Execution Operators & WCO Leapfrog             | PASSED          |  12.44s
Phase 5: ALQP Optimizer, GBDT & Recall Predictor        | PASSED          |   9.87s
Phase 6: Unified Query Language & APIs                  | PASSED          |  11.71s
Phase 7: Schema Constraints & 3NF/BCNF Normalization    | PASSED          |  10.85s
Phase 8: Empirical Benchmarks & Publication Figures     | PASSED          |   0.00s
Phase 9: Interactive Web Dashboard (8 Tabs)             | PASSED          |   0.00s
-------------------------------------------------------------------------------------
[SUCCESS] ALL DEFINITION-OF-DONE GATES PASSED! SYSTEM IS 100% DEMO-READY.
```

---

## 8. Documentation Index

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): Deep-dive engine architecture, page formats, and MVCC algorithms.
- [docs/RESULTS.md](docs/RESULTS.md): Empirical benchmark results for RQ1–RQ5, hardware specs, and regret analysis.
- [docs/NORMALIZATION.md](docs/NORMALIZATION.md): Mathematical 3NF/BCNF audit across 23 database relations.
- [docs/SCHEMA.md](docs/SCHEMA.md): Complete data dictionary and physical schema specifications.
- [docs/QUERY_LANGUAGE.md](docs/QUERY_LANGUAGE.md): Grammar specification and 15+ example queries.
- [docs/DEMO.md](docs/DEMO.md): Live Demo & Workspace Console walkthrough script.
- [docs/DEMO_QA.md](docs/DEMO_QA.md): Honest technical Q&A backed by measured benchmarks.
- [docs/DEMO_RUNBOOK.md](docs/DEMO_RUNBOOK.md): Operator launch, real-stack management, and recovery checklist.
- [docs/CONNECTORS_SETUP.md](docs/CONNECTORS_SETUP.md): Local PostgreSQL + Neo4j + Qdrant connector setup & security guide.

