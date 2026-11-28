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

## 6. Editorial Paper Web Interface: Landing Page, Product App & Presenter Demo (v2.2)

Akasic-Hybrid includes a 100% offline, zero-CDN, editorial paper-aesthetic console served at `http://127.0.0.1:8000` with three cohesive surfaces based on Reference A (LiveEver warm beige paper `#ecebe2`, elevated `#f5f3ea`, dark ink `#17191d`, green brand `#2f6f4f`) and Reference B (Namma Mentors tension structure):

- **Technical Landing Page (`#/`)**:
  - **LiveEver Hero Layout**: Left huge serif display H1 (*"Your data is connected. Your databases aren't."*), calm two-sentence tension subhead; Right LiveEver-style "Akasic Control Center" card with live query execution widget and rotating 260px Borromean brand mark.
  - **Namma Mentors Questions Band**: 5 conversational speech bubbles popping in around central Borromean mark addressing architectural tradeoffs.
  - **Stakes Problem Section**: "Three islands" technical illustration paired with a red-cross problem list detailing serialization penalties and network round-trip costs.
  - **"One Engine" Morphing Section**: Segmented interactive toggle (`[The usual way | With Akasic]`) with 3 tagged feature cards.
  - **The Loop 4-Step Stepper**: Auto-advancing stepper ("Step 01 of 04") illustrating query, plan, execute, and crash-safe commit.
  - **Honest Proof & Marquee**: Paper SVG grouped bar chart, 4 verification count-up metric tiles, technology strip, FAQ accordion, and deep ink `#17191d` closing band.

- **Product Workspace App (`#/app`)**:
  - **LiveEver Single-Row Nav Shell**: Sticky top navigation with line icons (Home, Connect, Import, Data, Ask, Compare, History, Help, About) and live status chips (`ENGINE LIVE`, `SETUP REQUIRED`).
  - **Home Control Center**: Hero block (*"Connect once. Ask anything."*) with 3-step control center card featuring rounded-square line icons and progress checkmarks.
  - **Connect Deck**: Refined paper cards for PostgreSQL, Neo4j, Qdrant, and auxiliary files (CSV, SQLite 3NF, NumPy) with "Use sample data" shortcut.
  - **Import Wizard**: Introspected schema tree with dry-run planning and WAL-logged batch import progress animation.
  - **Ask Query Console**: Syntax-highlighted SQL/Cypher editor, plain-English presets, results table, Export CSV, and "How it ran" ALQP operator execution tree.
  - **Compare & Sensitivity Slider**: Head-to-head comparison cards and interactive Network RTT slider (0–50 ms) showing projected multi-store latency degradation.

- **Presenter Demo Studio (`#/demo` or Hotkey `D`)**:
  - **17-Command Catalog**: Verified catalog across 6 categories with 3-stopwatch latency comparison and provenance tags (`LIVE`, `CACHED`, `DESIGN`, `PROJECTION`).
  - **Automated Guided Tours**: 2-minute quick walkthrough and 8-minute comprehensive presentation.
  - **Live OS Crash Recovery (`os._exit(1)`)**: Mid-transaction writer kill demonstrating zero-orphan atomic single-WAL rollback.
  - **Presenter Hotkeys**: Toggle Presentation Mode (`P` for 120% scale on projectors), Talking Notes drawer (`N`), DB Reset in $<10\text{s}$ (`R`), and exit (`Esc`).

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

