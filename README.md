# Akasic-Hybrid

**A Multi-Model Database Engine with Adaptive Query Planning**

[![Python 3.11–3.12](https://img.shields.io/badge/python-3.11--3.12-blue.svg)](https://www.python.org/downloads/)
[![CI](https://github.com/Revanth-3995/Akasic/actions/workflows/ci.yml/badge.svg)](https://github.com/Revanth-3995/Akasic/actions/workflows/ci.yml)

Akasic-Hybrid is a single-node multi-model database engine written from scratch in Python (NumPy with optional Numba kernels). It unifies **columnar relational tables**, **compressed sparse row (CSR) property graphs**, and **HNSW-LSM vector indexes** behind a single SQL/Cypher hybrid query language, a shared write-ahead log (WAL), and multi-version concurrency control (MVCC). Its **Adaptive Learned Query Planner (ALQP)** samples the local vector neighborhood of each query to detect correlation skew between attributes and embeddings, routing queries across exact pre-filtering, filtered HNSW search, and graph navigation.

---

## Table of Contents

- [Performance Highlights](#performance-highlights)
- [Overview & Problem Statement](#overview--problem-statement)
- [Key Features](#key-features)
- [Why Akasic?](#why-akasic)
- [System Architecture](#system-architecture)
- [Supported Data Models & Storage Engine](#supported-data-models--storage-engine)
- [Query Language & Execution Pipeline](#query-language--execution-pipeline)
- [Adaptive Learned Query Planning](#adaptive-learned-query-planning)
- [Execution Strategies](#execution-strategies)
- [Transaction Management](#transaction-management)
- [Web Application](#web-application)
- [Installation and Quick Start](#installation-and-quick-start)
- [Offline Execution](#offline-execution)
- [Interactive Demonstrations](#interactive-demonstrations)
- [Query Examples](#query-examples)
- [Benchmark Results](#benchmark-results)
- [Testing and Verification](#testing-and-verification)
- [Project Structure](#project-structure)
- [Technology Stack](#technology-stack)
- [Limitations](#limitations)
- [Future Scope](#future-scope)
- [References and Acknowledgements](#references-and-acknowledgements)

---

## Performance Highlights

Measured on 30 held-out synthetic workloads across 10 optimization policies (300 policy-workload evaluations, $N \in [500, 25{,}000]$, $d \in [32, 128]$, $k = 10$, target recall $= 0.95$; see [Benchmark Results](#benchmark-results) and [docs/benchmarks.md](docs/benchmarks.md)):

- **43.8% lower mean total latency** for **Gated Cost v2** (`10.68 ms`) compared with **ALQP v1** (`19.01 ms`).
- **62.5% lower mean regret** using rounded report values (`1.08` vs `2.88`; **62.7%** from unrounded `1.0765` vs `2.8848`).
- **Recall@10 improved from 83.0% to 94.3%** (ALQP v1 `0.830` $\to$ Gated Cost v2 `0.943`; ALQP v2 `0.933`).
- **100% recall target attainment** (`30/30` workloads) for **Always A** and the experimental **Empirical Tree** (note: Empirical Tree selected Strategy A on all 30 workloads).
- **51.0% p50 and 51.4% p95 latency reduction** after LSM compaction in a historical streaming ingestion experiment (Recall@10 maintained at `0.995`).

---

## Overview & Problem Statement

Retrieval-Augmented Generation (RAG) and cyber-physical analytics frequently combine three constraints in a single query:
1. **Semantic similarity** over high-dimensional vector embeddings,
2. **Structural topology** across multi-hop entity relationships, and
3. **Deterministic predicates** on relational attributes.

Stitching together three separate databases (relational, graph, and vector) forces intermediate entity IDs across network boundaries, duplicates serialization, fragments transactions, and leaves each engine's optimizer blind to the rest of the query. Furthermore, inside filtered vector search, static heuristics such as *"pre-filter if global selectivity $\sigma_g < 5\%$*" fail in the **"unhappy middle"**: when attributes correlate with embeddings, a predicate satisfied by $5\%$ of the table globally may keep almost $0\%$ of vectors near a specific query vector.

---

## Key Features

- **Unified 64-Bit Entity ID Space**: Single `(table_id:16 | row_offset:48)` identifier shared across relational rows, graph vertices, and vector embeddings.
- **Tripartite Storage Substrate**: Columnar chunks with zone maps and RLE, forward/backward CSR graphs with delta buffers, and HNSW-LSM vector segments with tombstones and compaction.
- **Adaptive Learned Query Planner (ALQP)**: Estimates local selectivity $\sigma_l$ via micro-probing, computes Global-Local Selectivity ($\mathrm{GLS}$), and routes queries across Strategies A, B, and C.
- **Declarative Recall (`WITH RECALL r*`)**: Dynamically scales `efSearch` from target recall without manual index tuning.
- **Shared WAL & MVCC**: Append-only CRC32 write-ahead log with redo recovery, snapshot reads, and first-committer-wins conflict detection.
- **100% Offline Runtime**: Bundled local `.woff2` fonts, local static assets, and deterministic seed-42 EV fleet dataset generation.

---

## Why Akasic?

| Dimension | Decoupled Stack | Akasic-Hybrid (Prototype) |
|---|---|---|
| **Data Models** | Separate stores per model | Unified Relational + Graph + Vector |
| **Query Interface** | Multiple languages / glue code | Single SQL/Cypher hybrid language |
| **Filtering & Planning** | Static global heuristics | Global + Local Selectivity (`GLS`) & micro-probing |
| **Vector Updates** | In-place or per-service | HNSW-LSM MemTable + immutable segments + compaction |
| **Recall Control** | Manual `efSearch` tuning | Declarative `WITH RECALL r*` (best-effort) |

*Note: Table reflects architectural design differences; no external database systems were benchmarked live against Akasic-Hybrid.*

---

## System Architecture

```mermaid
flowchart TB
    subgraph Client["Client Layer"]
        WEB["FastAPI + 8-Tab Web Dashboard"]
        CLI["Typer CLI / REPL"]
        API["Python DBAPI (akasic.connect)"]
    end

    subgraph Query["Query & Optimization Tier"]
        PARSER["Lark SQL/Cypher Parser"]
        BINDER["Catalog Binder & Validator"]
        PLANNER["ALQP v1 (Default) / ALQP v2 (Selectable)"]
        EXEC["Vectorized Execution + SIP Bitmasks"]
    end

    subgraph Storage["Tripartite Storage (64-bit Entity ID)"]
        REL["Columnar Store\n(Zone Maps, RLE, 8 KB Buffer Pool)"]
        GRAPH["Graph Store\n(Fwd/Bwd CSR + Delta Buffer)"]
        VEC["Vector Store\n(HNSW-LSM MemTable + Segments)"]
    end

    subgraph Durability["Shared Services"]
        WAL["CRC32 Write-Ahead Log"]
        MVCC["MVCC Snapshot & Writer Lock"]
    end

    Client --> PARSER --> BINDER --> PLANNER --> EXEC
    EXEC --> REL & GRAPH & VEC
    REL & GRAPH & VEC --> WAL & MVCC
```

See [docs/architecture.md](docs/architecture.md) for module-level details.

---

## Supported Data Models & Storage Engine

1. **Columnar Relational (`akasic/storage/relational/`)**: Fixed-size column chunks with `min`/`max` zone maps, run-length encoding (when $>16$ values and runs $\le 40\%$), secondary hash indexes, and an 8 KB clock-sweep buffer pool (`akasic/storage/buffer_manager/pool.py`) exposing numeric chunks as zero-copy NumPy views.
2. **Property Graph (`akasic/storage/graph/`)**: Forward and backward CSR adjacency arrays, edge-property columns, MVCC edge delta buffer, bounded k-hop BFS, Dijkstra shortest path, and Worst-Case Optimal Leapfrog Triejoin (`akasic/execution/wco_join/leapfrog.py`).
3. **HNSW-LSM Vector (`akasic/storage/vector/`)**: Writes enter a `VectorMemTable` (default capacity 1,000), flush to immutable `VectorSegment` HNSW graphs, support MVCC tombstones, and merge via `VectorCompactor`.

---

## Query Language & Execution Pipeline

```mermaid
flowchart LR
    SQL["Hybrid SQL/Cypher + WITH RECALL"] --> AST["Lark AST"]
    AST --> BIND["Binder & Constraint Check"]
    BIND --> PLAN["ALQP Planner (v1 / v2)"]
    PLAN -->|"Strategy A"| SA["Exact Pre-Filter & Score"]
    PLAN -->|"Strategy B"| SB["Filtered HNSW Traversal"]
    PLAN -->|"Strategy C"| SC["Graph Navigation / Post-Filter"]
    SA & SB & SC --> TOPK["Top-K + EXPLAIN Telemetry"]
```

See [docs/query-language.md](docs/query-language.md) for full grammar support and limitations.

---

## Adaptive Learned Query Planning

```mermaid
flowchart TD
    Q["Parsed Hybrid Query (predicate, k, recall r*)"] --> SG["Compute Global Selectivity (sigma_g)"]
    SG --> GATE{"ALQP v2: Probe Skipped or Cached?"}
    GATE -->|"Yes"| COST["Cost Model + Router"]
    GATE -->|"No"| PROBE["ECQO Micro-Probe (v1: 32 samples; v2: 8/16/32/64 Wilson)"]
    PROBE --> GLS["Compute sigma_l & GLS = log2(sigma_l / sigma_g)"]
    GLS --> COST
    COST --> GUARD{"v2 Fallback: OOD, margin < 0.15, or cost > 2.5x min?"}
    GUARD -->|"Yes"| MINC["Select Minimum-Cost Strategy"]
    GUARD -->|"No"| CHOSEN["Execute Router Choice (A, B, or C)"]
```

- **Default Planner**: **ALQP v1** (`akasic/planner/`) — distance-computation-equivalent cost model, 32-sample ECQO micro-prober, and decision-tree router.
- **Selectable Planner**: **ALQP v2** (`akasic/planner/alqp_v2/planner.py`) — scale-aware millisecond proxy cost model, probe gating (cost margin $> 0.30$), 512-entry probe cache, Wilson-score progressive probing ($z = 1.96$, width $< 0.14$), safety fallbacks, and execution feedback scaling.
- **Benchmark / Experimental**: **Gated Cost v2** (cost-model-only v2), **Empirical Tree** (`empirical_model.pkl`), and **Residual Cost** (`akasic/planner/alqp_v2/empirical.py`).

$$\sigma_l = \frac{v + 1}{n + 2}, \qquad \mathrm{GLS} = \log_2\left(\frac{\sigma_l}{\sigma_g}\right)$$

See [docs/optimizer.md](docs/optimizer.md) for cost equations and `WITH RECALL` formulas.

---

## Execution Strategies

| Strategy | Name | Best Regime | Mechanism |
|---|---|---|---|
| **A** | Exact Pre-Filter | Restrictive predicates / small candidate sets | Evaluates relational/graph bitmask first, then scores surviving vectors exactly. |
| **B** | Filtered HNSW | Permissive predicates / dense local neighborhoods | Searches HNSW-LSM segments with inline bitmask filtering (`ef` capped at 512). |
| **C** | Graph Navigation | Sparse local neighborhoods (negative GLS) | Navigates proximity graph to locate valid neighbors when inline filtering stalls. |

---

## Transaction Management

- **MVCC (`akasic/storage/txn/mvcc.py`)**: Snapshot reads and first-committer-wins conflict detection serialized under a writer lock.
- **WAL & Recovery (`akasic/storage/wal/`)**: Append-only `akasic.wal` with LSN sequencing and CRC32 checksums; idempotent redo replay on `connect()`.
- **Constraints (`akasic/catalog/schema.py`)**: Enforces `PRIMARY KEY`, `UNIQUE` (including composite), `NOT NULL`, `CHECK`, `DEFAULT`, `REFERENCES`, graph endpoints, and vector dimensions.

---

## Web Application

Akasic-Hybrid includes a FastAPI + static HTML/JS/CSS console (`web/`) with landing page, workspace onboarding (Home, Connect, Import, Data Explorer, Ask Console), SQL/Cypher editor, preset selector, execution plan visualizer, strategy badges, CSV export, and Presenter Studio (`Demo`).

![Akasic-Hybrid Landing Page](docs/assets/screenshots/landing.png)
![Akasic-Hybrid Ask Console Flagship Query](docs/assets/screenshots/ask_flagship_strategy_a.png)

---

## Installation and Quick Start

### Windows (PowerShell, Python 3.11 or 3.12)
```powershell
git clone https://github.com/Revanth-3995/Akasic.git
cd Akasic
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py demo
```

### Linux / macOS
```bash
git clone https://github.com/Revanth-3995/Akasic.git
cd Akasic
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py demo
```

Open **http://127.0.0.1:8000** in your browser. On first launch, `run.py demo` automatically generates the deterministic seed-42 EV fleet database in `data/demo_db/` and `data/demo_pristine/`.

*Optional development dependencies (`pytest`, `hypothesis`, `ruff`):*
```bash
pip install -e ".[dev]"
```

---

## Offline Execution

Once dependencies are installed, **Akasic-Hybrid runs 100% offline**:
- All UI fonts (`web/fonts/*.woff2`), styles, and scripts are bundled locally with zero CDN or Google Fonts requests.
- The EV fleet dataset and HNSW-LSM indexes are generated locally with seed `42`.
- External connectors (PostgreSQL, Neo4j, Qdrant) are strictly optional; the core engine, CLI, and web dashboard require no external databases or API keys.

### Air-Gapped Machine Installation (Optional Wheelhouse)
On a machine **with** internet access:
```bash
python scripts/build_offline_bundle.py --include-dev
```
Copy the repository and `offline_bundle/` directory to the air-gapped machine, then install:
```bash
pip install --no-index --find-links=offline_bundle -r requirements.txt
pip install --no-index --find-links=offline_bundle -e . --no-build-isolation --no-deps
```

---

## Interactive Demonstrations

The Ask console includes four verified demonstration presets over the seed-42 EV fleet dataset:

1. **Flagship 3-Model Predictive Safety Join**: Combines relational filtering (`battery_soc < 0.20`, `operational_status = 'AVAILABLE'`), 1–3 hop `CAN_REACH` CSR traversal, and `incident_reports_embedding` similarity search. Returns 5 rows with natural Strategy A selection.
2. **Regime A — Selective Pre-Filtering**: $\sigma_g \approx 0.0167$, $\hat{\sigma}_l \approx 0.0238$, positive GLS $\to$ **Strategy A**, 5 rows.
3. **Regime B — Filtered HNSW Traversal**: $\sigma_g = 0.6000$, $\hat{\sigma}_l \approx 0.9762$, positive GLS $\to$ **Strategy B**, 5 rows.
4. **Regime C — Vector-First Post-Filtering (GLS Trap)**: $\sigma_g \approx 0.1067$, $\hat{\sigma}_l \approx 0.0238$, negative GLS $\approx -2.16$ $\to$ **Strategy C**, 5 rows.

---

## Query Examples

```sql
-- 1. Flagship 3-Model Predictive Safety Join
SELECT v.id, v.model, c.station_name, distance(i.embedding, $fault) AS sim
FROM vehicles v
JOIN charging_stations c ON (v)-[:CAN_REACH*1..3]->(c)
JOIN incident_reports i ON i.vehicle_id = v.id
WHERE v.battery_soc < 0.20 AND c.operational_status = 'AVAILABLE'
ORDER BY distance(i.embedding, $fault) ASC WITH RECALL 0.95 LIMIT 5;

-- 2. Regime B: Filtered HNSW Traversal
SELECT v.id, v.model, v.battery_soc, distance(v.embedding, $q) AS dist
FROM vehicles v
WHERE v.status = 'available'
ORDER BY distance(v.embedding, $q) ASC WITH RECALL 0.95 LIMIT 5;

-- 3. Regime C: GLS Trap (Vector-First Post-Filtering)
SELECT v.id, v.model, v.battery_soc, distance(v.embedding, $q) AS dist
FROM vehicles v
WHERE v.battery_soc < 0.20 AND v.fleet_id = 2
ORDER BY distance(v.embedding, $q) ASC WITH RECALL 0.95 LIMIT 5;
```

---

## Benchmark Results

### Policy Comparison Over 30 Held-Out Workloads
Source: `results/optimizer_policy_summary.json` ($k = 10$, target recall $= 0.95$, $N \in [500, 25{,}000]$, $d \in [32, 128]$):

| Policy | Mean Total (ms) | Mean Planning (ms) | Mean Regret | Recall@10 | Target Met |
|---|---:|---:|---:|---:|---:|
| Static 5% Rule | 13.42 | 0.00 | 1.45 | 0.787 | 14/30 |
| Always A | 13.73 | 0.00 | 1.01 | 1.000 | 30/30 |
| Always B | 17.10 | 0.00 | 2.70 | 0.696 | 6/30 |
| Always C | 166.58 | 0.00 | 26.82 | 0.689 | 6/30 |
| Cost Model v1 | 11.57 | 0.04 | 1.01 | 0.930 | 25/30 |
| ALQP v1 (Default) | 19.01 | 0.73 | 2.88 | 0.830 | 18/30 |
| ALQP v2 | 12.57 | 0.96 | 1.28 | 0.933 | 25/30 |
| Gated Cost v2 | 10.68 | 0.57 | 1.08 | 0.943 | 24/30 |
| Empirical Tree | 14.49 | 0.76 | 1.20 | 1.000 | 30/30 |
| Residual Cost | 11.50 | 0.97 | 1.37 | 0.930 | 23/30 |

- **Gated Cost v2** has the lowest mean latency (`10.68 ms`), **Always A** and **Empirical Tree** achieve the highest recall (`1.000`, with Empirical Tree selecting Strategy A on all 30 workloads), and **Cost Model v1** / **Always A** have the lowest mean regret (`1.01`).
- **ALQP v1** remains the default path; it probed every query (`0%` probe avoidance) and chose Strategy B 17 times where B met the recall target in only 6/30 cases.
- At $N \le 25{,}000$ in Python, exact scoring (Strategy A) remains competitive; this does not imply exact scoring remains faster at larger scales.

![Policy Latency Comparison](docs/assets/benchmarks/policy_latency_comparison.svg)
![Policy Recall and Regret](docs/assets/benchmarks/policy_recall_and_regret.svg)

### End-to-End API Comparison
Measured through `akasic.connect().execute()` ($N = 1{,}000$, $d = 32$, 5 measured calls after warm-up; `results/optimizer_e2e_api.json`):

| Nominal Selectivity | ALQP v1 | ALQP v2 |
|---|---:|---:|
| 1% | 5.20 ms | 4.34 ms |
| 20% | 4.99 ms | 5.31 ms |
| 60% | 9.43 ms | 8.30 ms |

ALQP v2 is faster at 1% and 60% selectivity, while showing a regression at 20% (`5.31 ms` vs `4.99 ms`) due to planning overhead.

See [docs/benchmarks.md](docs/benchmarks.md) for historical subsystem experiments (RQ2–RQ5, compaction, ablations) and reproduction commands.

---

## Testing and Verification

```bash
# Run unit, integration, property, and crash-recovery tests
python run.py test

# Run all 9 subsystem verification gates
python run.py verify

# Run quick benchmark suite
python run.py bench --quick

# Run full 10-policy optimizer & end-to-end benchmark
python benchmarks/run_optimizer_benchmarks.py
```

---

## Project Structure

```
Akasic/
├── akasic/                  # Core database engine package
│   ├── api/                 # Lark parser, binder, CLI REPL, FastAPI server
│   ├── catalog/             # Schema, constraints, 64-bit entity IDs
│   ├── connectors/          # Optional PostgreSQL, Neo4j, Qdrant importers
│   ├── datagen/             # Seed-42 EV fleet & correlated workload generator
│   ├── demo/                # Demo catalog, conventional stack adapter
│   ├── execution/           # Vectorized operators, SIP, WCO Leapfrog, strategies
│   ├── planner/             # ALQP v1 (default), ALQP v2, ECQO, GBDT, recall
│   ├── spatial/             # Morton 3D encoding & Haversine distance
│   ├── storage/             # Columnar, CSR graph, HNSW-LSM, buffer pool, WAL, MVCC
│   └── temporal/            # Temporal patch & sliding window
├── benchmarks/              # RQ1-RQ5, optimizer comparison, SVG chart generator
├── docs/                    # Architecture, query language, optimizer, benchmarks, assets
├── results/                 # Retained benchmark JSON/CSV evidence
├── scripts/                 # Demo init, verify_all, offline bundle, router training
├── sql/                     # EV workload DDL schema
├── tests/                   # Unit, integration, concurrency, and recovery tests
├── web/                     # Local static dashboard (HTML, CSS, JS, .woff2 fonts)
├── pyproject.toml           # Package metadata & dev extras
├── requirements.txt         # Runtime dependencies
└── run.py                   # Unified CLI entry point
```

---

## Technology Stack

- **Core Engine**: Python 3.11+, NumPy, SciPy, Numba (optional JIT with automatic NumPy fallback)
- **Parsing & CLI**: Lark, Typer, Rich
- **Query Planning**: scikit-learn (decision tree / Ridge regression)
- **API & UI**: FastAPI, Uvicorn, Pydantic, Vanilla JS/CSS with local `.woff2` fonts
- **Testing**: pytest, Hypothesis

---

## Limitations

- **Concurrency**: Multi-row inserts are not atomically visible to concurrent readers during publication (a concurrent reader can observe a partially published multi-row insert). Full serializable isolation is not claimed.
- **Declarative Recall**: `WITH RECALL r*` guides `efSearch` and early termination; it is not a mathematical recall guarantee.
- **Buffer Pool & Compaction**: The 8 KB buffer pool manages numeric column chunks only; HNSW-LSM compaction is invoked explicitly rather than in a background thread.
- **Single-Node & Scale**: Single-node CPython prototype evaluated on synthetic workloads up to $N = 25{,}000$; large-scale public benchmarks (e.g., SIFT10M) were not run.
- **SQL Subset**: CTEs, window functions, correlated subqueries, `UNION`, and `RIGHT`/`FULL OUTER` joins are not supported.

---

## Future Scope

- Atomic batch publication across relational, graph, and vector stores
- Background HNSW-LSM compaction with automatic edge repair
- Regret-aware router training on larger measured workloads
- Compiled C++/Rust execution kernels and large-scale public benchmark evaluation

---

## References and Acknowledgements

Built with Python, NumPy, Numba, scikit-learn, FastAPI, Lark, and pytest. Design informed by foundational literature on HNSW graphs (Malkov & Yashunin, 2020), LSM-trees (O'Neil et al., 1996), Worst-Case Optimal Joins (Ngo et al., 2018; Veldhuizen, 2014), factorized graph processing (Kùzu), and filtered/declarative vector search (Exqutor, VADER, DARTH).
