# Akasic-Hybrid: A Native Spatial-Temporal Vector-Relational-Graph Engine with an Adaptive Learned Query Planner for Next-Generation RAG Workloads

[![Verification Status](https://img.shields.io/badge/Verification-ALL%20GATES%20PASSED-success.svg)](#verification)
[![Course](https://img.shields.io/badge/Course-CD252IA%20DBMS-blue.svg)](#academic-context)
[![Institution](https://img.shields.io/badge/Institution-RV%20College%20of%20Engineering-red.svg)](#academic-context)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## Academic Context

- **Institution**: RV College of Engineering (RVCE), Bengaluru – 560059
- **Department**: Department of Computer Science and Engineering
- **Course**: Database Management Systems (CD252IA), B.Tech Major Project
- **Student Team**:
  - **Revanth Vishnu Reddy C B** (USN: `1RV24CS227`)
  - **Punith A M** (USN: `1RV24CS208`)
  - **Revanasiddha Bagali** (USN: `1RV24CS226`)
- **Faculty Guide / Evaluator**: Dept. of CSE, RV College of Engineering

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
# Clone repository
git clone https://github.com/revanth-reddy/Akasic.git
cd Akasic

# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install package in editable development mode
pip install -e .
```

### 4.3 Running the Unified Control Script (`run.py`)

Akasic-Hybrid provides a single root CLI for all operations:

```powershell
# 1. Run Comprehensive Verification Suite (All Definition-of-Done Gates)
python run.py verify

# 2. Launch Interactive Web Console & Live Demo Studio
python run.py demo

# 3. Execute Complete Test Suite (53+ Unit & Integration Tests)
python run.py test

# 4. Run Benchmark Suite (RQ1 - RQ5 + Ablations)
python run.py bench --quick
```

---

## 5. Unified Query Language Example

Akasic-Hybrid natively executes multi-model queries. Below is the **Predictive-Safety & Emergency-Reroute Query**:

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

## 6. Web Management Console & Live Demo Studio

Akasic-Hybrid includes an offline-first, dependency-free database management console and presentation studio designed for university faculty evaluations and live production telemetry.

### Key Console Capabilities:
- **Linear/Grafana Aesthetic**: Dark technical engineering theme (`#0B0F14` base, `#11161D` surfaces, `#171E27` borders), system typography (`Inter`, `Segoe UI Variable`, `ui-monospace`), and tabular numbers.
- **Left Navigation Rail**: 4 grouped workflows:
  1. **PRESENT**: 1. Demo Studio (`#/demo`), 2. Overview & Architecture (`#/overview`)
  2. **EXPLORE**: 3. Query Console (`#/query`), 4. Planner Lab (`#/planner`), 5. Storage & Buffer Lab (`#/storage`), 6. EV Fleet Map (`#/fleet`)
  3. **EVIDENCE**: 7. Empirical Benchmarks (`#/benchmarks`), 8. Verification Gates (`#/verification`)
  4. **REFERENCE**: 9. Schema & 3NF Proofs (`#/schema`)
- **Persistent Top Status Bar**: Real-time WAL LSN (`LSN 1482`), 8KB page buffer pool hit rate (`95.6% HIT`), active ALQP physical strategy pill (`ALQP: STRATEGY B`), and database health status dot.
- **9 Live Demo Scenes**:
  - *Scene 1: One Engine, 3 Models* (interactive operator pipeline DAG with live execution).
  - *Scene 2: Unified vs. Decoupled Race* (empirical benchmark RQ4 with candidate size selector and cross-store atomic rollback simulation).
  - *Scene 3: The Unhappy Middle* (&sigma;_g &times; GLS regret curves and empirical CSV heatmap).
  - *Scene 4: Declarative Recall* (interactive `WITH RECALL r*` slider with distance computation savings).
  - *Scene 5: Ingestion & Compaction* (streaming insert simulator and geometric tombstone reclamation).
  - *Scene 6: Crash & Recovery* (SIGKILL simulation with step-by-step CRC32 WAL replay).
  - *Scene 7: Predictive Safety Mission* (Bengaluru operational map with 0.74 ms latency waterfall).
  - *Scene 8: Why It Is Correct* (live soundness proofs for WCO join, MVCC snapshot isolation, and BCNF).
  - *Scene 9: Free Command Bench* (interactive CLI emulator with presets).
- **Keyboard Shortcuts**: `1` through `9` (direct tab switch), `P` (Presentation Mode full screen), `N` (Presenter Notes & Viva Q&A Drawer), `Ctrl+K` (Command Palette), `←` / `→` (Next/Prev Demo Scene).
- **100% Offline & Zero-CDN**: Pure vanilla JS, CSS custom properties, and native SVG/Canvas charting with zero external font or script requests.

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
- [docs/DEMO.md](docs/DEMO.md): 10-minute viva presentation script and faculty walkthrough cue track.
- [docs/VIVA_QA.md](docs/VIVA_QA.md): 40+ rigorous viva technical questions and answers.
- [docs/REPORT_DRAFT.md](docs/REPORT_DRAFT.md): Full BTech major project academic report draft.
- [docs/SLIDES_OUTLINE.md](docs/SLIDES_OUTLINE.md): 15-slide deck outline.

