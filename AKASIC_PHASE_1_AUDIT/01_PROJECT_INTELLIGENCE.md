# 01 — Akasic-Hybrid Project Intelligence

> **Audit Date:** 2026-12-27 | **Phase:** 1 (Investigation & Planning Only)  
> **Repository:** `c:\Users\REVANTH VISHNU REDDY\Desktop\Akasic` | **Branch:** `main` (`51cebcd`, clean working tree prior to audit)

---

## 1. Executive Classification

**What Akasic-Hybrid actually is:**  
Akasic-Hybrid is a **single-node, in-memory-first Python/NumPy/Numba multi-model database prototype and research testbed** (with a WAL-backed persistence/recovery layer, FastAPI server, Typer CLI, and 3-surface web studio) designed to demonstrate **unified Relational + Property Graph + Vector ANN query execution** and **Adaptive Learned Query Planning (ALQP)** for filtered vector search.

It is **a combination of**:
1. **A genuine custom database engine prototype** (columnar RowGroups with ZoneMaps + dictionary encoding, dual-direction CSR graph + delta buffer + BFS/Dijkstra, native HNSW-LSM vector index + compactor, 64-bit unified entity IDs, CRC32 WAL + 2-pass recovery, MVCC timestamp manager).
2. **A research testbed** (`benchmarks/` + `results/`) evaluating ALQP, ECQO micro-probing, HNSW-LSM compaction, declarative recall, and decoupled vs. unified execution.
3. **A DBMS practical demonstration & comparison workbench** (`akasic/demo/`, `web/`) comparing Akasic against both a simulated SQLite+TCP stack and an optional local PostgreSQL 17.4 + Neo4j 5.26 + Qdrant 1.20 stack.

---

## 2. Environment, Stack & Entry Points

| Dimension | Verified State |
|---|---|
| **OS & Hardware** | Windows 11 AMD64, Intel Core (10 physical / 12 logical cores, 1.7 GHz base), 15.73 GB RAM |
| **Python / Node** | Python `3.12.6` (`.venv`), system Python `3.13.3`; Node `v22.14.0`, npm `10.9.2` |
| **Core Runtime Deps** | `numpy 2.0.2`, `numba 0.68.1`, `scipy 1.18.1`, `pandas 3.1.1`, `scikit-learn 1.9.1`, `fastapi 0.164.0`, `lark 1.3.1`, `pytest 9.2.0` |
| **Primary Entry Points** | `run.py` (`setup`, `demo`, `test`, `bench`, `verify`, `real-stack`), `akasic.connect()` (`akasic/api/client.py`), `akasic` CLI (`akasic/api/cli/repl.py`), `uvicorn akasic.api.server.app:app` |
| **Datasets** | `akasic/datagen/ev_workload.py` (EV smart-grid/fleet domain; `demo_pristine`: 300 vehicles, 180 incident reports, 15 charging stations, 80 road nodes, 1,566 edges); `akasic/datagen/generator.py` (correlated synthetic vectors for GLS benchmarks) |
| **Reference Docs** | `DBMS_paper_Revised_final (2).pdf` (7 pages) & `Akasic_Hybrid_Report (2).docx` (325 paragraphs, 39 tables) in `Downloads` |

---

## 3. Three-Level Explanations

### A. Beginner-Friendly Explanation
Imagine you run an electric vehicle (EV) fleet. To answer one question—*"Which low-battery vehicles near a storm can reach an available fast charger, and had incident reports similar to a battery fault?"*—you normally need **three separate databases**: a SQL database for vehicle battery levels, a graph database for road routes, and a vector AI database for searching incident text embeddings. Moving IDs back and forth between three databases is slow, and if your app crashes mid-update, one database might save a change while the other two don't.

**Akasic-Hybrid** puts all three data models—tables, road graphs, and AI vectors—inside **one single engine**. Every object shares one 64-bit ID, one transaction log (WAL) so crashes never leave half-finished data, and a smart "query planner" (ALQP) that peeks at a tiny sample of nearby vectors before deciding whether to filter the table first, walk the graph, or search the vector index first.

### B. Detailed Engineering Explanation
Akasic-Hybrid is structured as a layered Python engine (`akasic/`):
- **Storage Substrate**:
  - *Relational*: `RelationalTableStore` (`akasic/storage/relational/store.py`) buffers rows in `RelationalMemTable` and flushes 2,048-row `RowGroup`s with `ZoneMap` min/max pruning, `RAW`/`DICTIONARY` encoding, null bitmaps, and NumPy/Numba vectorized predicates (`kernels.py`).
  - *Graph*: `CSRGraph` (`akasic/storage/graph/csr.py`) maintains dual-direction (`fwd`/`bwd`) Compressed Sparse Row `np.int64` arrays paired with `EdgeDeltaBuffer` (`delta.py`) and BFS/Dijkstra traversals (`traversal.py`).
  - *Vector*: `HNSWLSMTree` (`akasic/storage/vector/lsm.py`) combines a mutable `VectorMemTable` with immutable `VectorSegment`s of pure-Python/Numba `HNSWIndex` (`hnsw.py`) and tombstone-triggered `VectorCompactor` (`compactor.py`).
- **Kernel Foundation**: `entity_id.py` packs `(table_id:16 | offset:48)` into `uint64`. `WALManager` (`wal.py`) appends CRC32-checksummed JSON records with `os.fsync` on `COMMIT`/`CHECKPOINT`, and `RecoveryManager` (`recovery.py`) performs 2-pass Analysis + Redo on startup. `TransactionManager` (`mvcc.py`) provides snapshot timestamps, and `BufferManager` (`pool.py`) implements an 8 KB clock-sweep pool (currently **unwired** from the 3 stores).
- **Query & Optimization Layer**: `HybridParser` (`grammar.py`) parses a regex-based SQL+Cypher+Vector subset; `EngineCoordinator` (`bridge.py`) coordinates execution. For vector/hybrid queries, `ECQOMicroProber` (`prober.py`) samples up to 40 layer-0 HNSW neighbors to estimate local selectivity $\hat{\sigma}_l$ and Global-Local Skew (GLS), `DecisionTreeClassifier` (`router.py`) selects Strategy A (pre-filter + exact scan), B (HNSW + inline filter), or C (2-hop adaptive HNSW), and `DeclarativeRecallPredictor` (`predictor.py`) maps `WITH RECALL r*` to `efSearch`.

### C. Research-Level Explanation
Akasic-Hybrid investigates **filtered approximate nearest-neighbor search (FANNS) across multi-model predicates** under **Global-Local Selectivity (GLS) skew** ($\text{GLS} = \log_2(\sigma_l / \sigma_g)$). When global selectivity $\sigma_g$ is permissive (e.g., $>5\%$) but local selectivity $\sigma_l$ around query $q$ is near zero (the "unhappy middle" / connectivity breakdown regime), static pre/post-filter heuristics incur either excessive exact-distance scans or HNSW graph trapping.

Akasic's core research mechanism pairs:
1. **ECQO Micro-Probing**: An $O(\text{ef}_{\text{probe}})$ layer-0 BFS probe yielding a Beta-smoothed local selectivity posterior $\hat{\sigma}_l$ with 95% confidence interval width and momentum-smoothed caching.
2. **Hardware-Calibrated Analytical Cost Model + Learned Router**: Combines $c_{\text{scan}}/c_{\text{dist}}$ microbenchmarks and `psutil`-derived L3/bandwidth proxies with a depth-5 `DecisionTreeClassifier` routing across Strategy A (SIMD pre-filter), B (inline filtered HNSW), and C (blind 2-hop HNSW navigation, conceptually related to ACORN-1).
3. **LSM-Vector Ingestion**: Separates mutable `VectorMemTable` from immutable `HNSW` segments with tombstone-ratio compaction.

**Audit caveat:** Several advanced components described in the architecture (8 KB `BufferManager` zero-copy frames, `LeapfrogTriejoin` WCO joins, `FactorizedNode` trees, `SIPContext`, and online recall early-termination) exist as isolated modules or benchmark-only code and are **not wired into live `EngineCoordinator` execution**.

---

## 4. Architecture & End-to-End Execution Diagrams

### 4.1 System Architecture (Actual Implementation Status)

```mermaid
flowchart TB
    subgraph Clients["Client & Interface Layer"]
        Web["Web Studio (web/index.html, app.js)<br/>Landing #/ | App #/app | Demo #/demo"]
        API["FastAPI Server (akasic/api/server/app.py)<br/>Global _demo_lock RLock"]
        CLI["Typer CLI / REPL (akasic/api/cli/repl.py)"]
        DBAPI["Python DBAPI (akasic/api/client.py)"]
    end

    subgraph QueryLayer["Query Processing Layer"]
        Parser["HybridParser (grammar.py)<br/>Regex/String Split (No Formal Lexer)"]
        Binder["Binder (binder/__init__.py)<br/>EMPTY (0 bytes)"]
        Coord["EngineCoordinator (bridge.py)"]
    end

    subgraph ALQP["Adaptive Learned Query Planner (ALQP)"]
        ECQO["ECQOMicroProber (prober.py)<br/>Probes segments[0] only"]
        Cost["AnalyticalCostModel (model.py)<br/>& GLS (gls.py)"]
        Router["GBDTStrategyRouter (router.py)<br/>DecisionTreeClassifier(max_depth=5)"]
        Recall["DeclarativeRecallPredictor (predictor.py)<br/>predict_initial_ef only"]
    end

    subgraph Execution["Execution Layer"]
        Strats["Strategy Runners (strategy_runners.py)<br/>A: Prefilter | B: Inline HNSW | C: 2-Hop HNSW"]
        DeadExec["Unwired Modules:<br/>operators/engine.py, sip.py,<br/>wco_join/leapfrog.py, factorized/tree.py"]
    end

    subgraph Storage["Unified In-Memory Storage Substrate"]
        Rel["RelationalTableStore (store.py)<br/>RowGroups, ZoneMaps, Numba Kernels"]
        Graph["CSRGraph + EdgeDeltaBuffer<br/>(csr.py, delta.py, traversal.py)"]
        Vec["HNSWLSMTree + VectorCompactor<br/>(hnsw.py, lsm.py, compactor.py)"]
    end

    subgraph Kernel["Kernel Foundation"]
        EID["64-bit Entity ID (entity_id.py)<br/>table_id:16 | offset:48"]
        WAL["WALManager + RecoveryManager<br/>(wal.py, recovery.py) - CRC32 + fsync"]
        MVCC["TransactionManager (mvcc.py)<br/>record_write() unused by SQL"]
        Pool["BufferManager (pool.py)<br/>8KB Clock-Sweep (UNWIRED from stores)"]
    end

    Web --> API
    API --> DBAPI
    CLI --> DBAPI
    DBAPI --> Coord
    Coord --> Parser
    Parser -.-> Binder
    Coord --> ECQO --> Cost --> Router --> Strats
    Coord --> Recall --> Strats
    Strats --> Rel
    Strats --> Graph
    Strats --> Vec
    Coord --> WAL
    Coord --> MVCC
    Coord -.->|"Stats/flush only"| Pool
    Rel -.->|"No page pinning"| Pool
    Graph -.->|"No page pinning"| Pool
    Vec -.->|"No page pinning"| Pool

    style Binder fill:#fdd,stroke:#c33
    style DeadExec fill:#eee,stroke:#999,stroke-dasharray: 5 5
    style Pool fill:#ffd,stroke:#c90
```

### 4.2 End-to-End Execution Sequence (Startup -> Query -> Result)

```mermaid
sequenceDiagram
    autonumber
    participant User as User / Browser / Client
    participant API as FastAPI (app.py)
    participant Coord as EngineCoordinator (bridge.py)
    participant WAL as WALManager & Recovery
    participant Parser as HybridParser (grammar.py)
    participant ALQP as ALQP (ECQO + Router + Recall)
    participant Store as Rel / Graph / Vector Stores

    Note over API,Store: Startup & Recovery
    API->>Coord: akasic.connect(data/demo_db)
    Coord->>WAL: RecoveryManager.recover()
    WAL-->>Store: 2-Pass Replay of COMMITted WAL records + load CSR .npz
    Coord->>API: Ready (BufferManager initialized but empty)

    Note over User,Store: Hybrid Query Execution
    User->>API: POST /query {sql: "SELECT ... ORDER BY distance(...) LIMIT 10 WITH RECALL 0.95"}
    API->>Coord: conn.execute(sql)
    Coord->>Parser: parse(sql) -> SelectAST
    Coord->>Store: _scan_table_rows() + _execute_joins() (ZoneMaps + CSR/Delta)
    Store-->>Coord: Candidate offsets & joined_sigma_g
    Coord->>ALQP: ECQOMicroProber.probe(segments[0]) -> sigma_l_hat, ci_width
    ALQP->>ALQP: compute_gls(sigma_l_hat, sigma_g)
    ALQP->>ALQP: GBDTStrategyRouter.route(12 features) -> Strategy A/B/C
    ALQP->>ALQP: DeclarativeRecallPredictor.predict_initial_ef(r*, k, d)
    ALQP-->>Coord: Strategy + ef_search
    Coord->>Store: run_strategy_{a|b|c}(...) on HNSWLSMTree
    Store-->>Coord: Top-K (distance, entity_offset)
    Coord->>Coord: Hydrate rows & log TelemetryLogger
    Coord-->>API: Result rows + execution_time_ms
    API-->>User: JSON response (Note: Ask UI ignores ALQP fields & renders hardcoded plan)
```

---

## 5. External Dependencies vs. Internal Implementation

- **Genuinely Implemented Internally**: `RelationalTableStore` (RowGroups, ZoneMaps, Dictionary encoding), `CSRGraph` + `EdgeDeltaBuffer` + `bfs_k_hop` + `dijkstra_shortest_path`, `HNSWIndex` + `HNSWLSMTree` + `VectorCompactor`, `WALManager` + `RecoveryManager`, `TransactionManager`, `BufferManager`, `HybridParser`, `ECQOMicroProber`, `AnalyticalCostModel`, `DeclarativeRecallPredictor`, `Spatial` & `TemporalPatchEngine`.
- **External Libraries Used**: `numpy` (array storage/ops), `numba` (JIT distance & range/bitmask kernels), `scikit-learn` (`DecisionTreeClassifier` in `router.py`), `scipy`/`pandas` (benchmarks/data), `fastapi`/`uvicorn`/`typer` (server/CLI), `psycopg`/`neo4j`/`qdrant-client` (optional external connectors).
- **Simulated / Hardcoded / Disconnected**:
  - `ConventionalStack` (`conventional.py`): SQLite + local TCP pickle workers simulating a decoupled stack.
  - `POST /api/compare/run` (`app.py:475-555`): Discards live query latency and returns arithmetic formulas labeled `"LIVE"`.
  - `web/app.js` Ask Console: Hardcodes `"STRATEGY B"` and `plan-tree-details` telemetry regardless of backend response.
  - `BufferManager`, `LeapfrogTriejoin`, `operators/engine.py`, `sip.py`, `FactorizedNode`: Disconnected from live `EngineCoordinator` execution.
