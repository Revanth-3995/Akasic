# Akasic-Hybrid Paper Harvest & Evidence Synthesis

This document synthesizes all harvested code statistics, hardware profiles, empirical benchmarks, and architectural invariants from the repository for drafting `docs/PAPER_SOURCE.md`.

---

## 1. Codebase LOC Breakdown

Measured on commit `4a0aec0` (`v1.1-verified`) using Python AST line counter (excluding blanks and comments):

| Subsystem / Module | Path | Files | Lines of Code (LOC) | Primary Components |
|:---|:---|:---:|:---:|:---|
| **Catalog** | `akasic/catalog/` | 3 | 276 | Schema catalog, table metadata, column descriptors |
| **Buffer Manager** | `akasic/storage/buffer_manager/` | 2 | 213 | 256-frame Clock-Pro page buffer, zero-copy pins |
| **Relational Store** | `akasic/storage/relational/` | 3 | 664 | Columnar blocks, Zone Maps (min/max), SIMD predicates |
| **Graph Store** | `akasic/storage/graph/` | 4 | 460 | Static CSR graph, forward/reverse index, BFS/Dijkstra |
| **Vector Store** | `akasic/storage/vector/` | 5 | 694 | Numba SIMD distance kernels, HNSW index, LSM tree |
| **WAL & Storage** | `akasic/storage/wal/` | 3 | 250 | ARIES-style WAL, LSN sequencing, checkpointing, recovery |
| **Transactions & MVCC**| `akasic/storage/txn/` | 2 | 121 | Snapshot isolation, transaction coordinator, active txns |
| **Execution Engine** | `akasic/execution/` | 10 | 1,002 | WCO Leapfrog Triejoin, factorized traversal-join, SIMD scan |
| **Learned Planner** | `akasic/planner/` | 12 | 862 | Cost model, ECQO micro-prober, GBDT router, recall model |
| **Spatial Engine** | `akasic/spatial/` | 2 | 170 | Morton 3D Z-order curve, Haversine distance, bounding box |
| **Temporal Engine** | `akasic/temporal/` | 2 | 111 | Sliding-window telemetry, delta-patch engine |
| **API & Scenarios** | `akasic/api/` | 12 | 1,456 | FastAPI HTTP routes, predictive-safety emergency pipeline |
| **Synthetic Datagen** | `akasic/datagen/` | 3 | 352 | EV fleet & smart grid 23-relation synthetic workload |
| **Core Engine Subtotal** | `akasic/` | **67** | **6,640** | **Complete Native Engine Substrate** |
| Benchmarks | `benchmarks/` | 10 | 1,858 | RQ1–RQ5, ablations, microbenchmarks, gap suite |
| Verification Scripts | `scripts/` | 5 | 933 | Phase 0–9 verification harness, demo runner |
| Test Suite | `tests/` | 29 | 2,161 | 69 unit/integration/stress tests |
| Web Dashboard | `web/` | 3 | 1,425 | HTML/JS interactive dashboard, Canvas graph visualizer |
| Schema Definition | `sql/` | 1 | 249 | 23-relation DDL schema reference |
| **Entire Repository Total** | **Project Root** | **115** | **13,266** | **Full Engineering Artifacts** |

---

## 2. Test Suite & Verification Status

- **Verification Harness (`docs/evidence/final_verify.log`)**:
  - Phase 1 (Core Unit & Architecture): PASSED (7.03s)
  - Phase 2 (Buffer Pool & Zero-Copy Pinning): PASSED (6.46s)
  - Phase 3 (Storage Subsystems: Relational, Graph CSR, HNSW-LSM): PASSED (5.47s)
  - Phase 4 (Transaction Coordinator, WAL & Recovery): PASSED (6.96s)
  - Phase 5 (Learned Query Planner: ECQO, Cost Model, GBDT): PASSED (6.19s)
  - Phase 6 (Execution Engine: SIMD Scan, Traversal-Join, WCO Triejoin): PASSED (7.29s)
  - Phase 7 (Unified Query Compiler & SQL/Cypher Parser): PASSED (6.83s)
  - Phase 8 (Web Dashboard Assets): PASSED (0.00s)
  - Phase 9 (End-to-End Predictive-Safety Workflow): PASSED (0.00s)
  - **All 9 Gates Green**.
- **Pytest Suite**: 69 tests collected, 68 non-slow passed in 15.91s, 1 slow passed (`test_benchmarks_quick.py`).
- **Test Line Coverage**: 85% (`coverage.xml`).
- **Linter**: 0 errors across 115 files via `ruff check .`.
- **API Smoke Test (`docs/evidence/api_smoke.log`)**: All 19 HTTP routes return HTTP 200.

---

## 3. Physical Hardware Profile

Extracted from `results/system_hardware.json`:
- **Processor**: Intel Core 12th Gen (10 physical cores / 12 logical execution threads, base frequency 1.45–1.70 GHz, turbo up to 4.70 GHz).
- **Host Memory**: 15.73 GB physical DDR4 RAM (6.34 GB free, 59.7% utilization).
- **Operating System**: Windows 11 Enterprise AMD64 (Build 10.0.26200).
- **Runtime Environment**: CPython 3.12.6 (64-bit), NumPy 2.0.2, Numba 0.68.1 JIT (Dispatcher enabled), scikit-learn 1.9.1, SciPy 1.15.2, psutil 5.9.8.

---

## 4. Hyperparameters & Architectural Invariants

| Component | Parameter | Default Value | Description |
|:---|:---|:---:|:---|
| **Entity ID Space** | Composite 64-bit | `table_id:16 \| offset:48` | Single unified address space for all tables |
| **Vector Index** | Dimension $d$ | 64 | Embedding vector dimensionality |
| | Metric | Cosine distance | $1.0 - \frac{u \cdot v}{\|u\|_2 \|v\|_2}$ |
| | Graph degree $M$ | 16 | Number of bidirectional links per HNSW node |
| | $ef_{construction}$ | 100 | Dynamic candidate list size during graph build |
| | $ef_{search}$ | 50 | Dynamic candidate list size during query traversal |
| | Max Layers $L_{max}$ | 4 | Maximum HNSW hierarchy levels |
| **LSM Storage** | MemTable Capacity $L_0$ | 1,000 entries | Maximum uncompacted entries before disk flush |
| | Compaction Threshold $T$| 4 | Size-ratio threshold triggering segment consolidation |
| **Buffer Manager** | Frame Pool Size | 256 frames | In-memory page slots (4 KB per frame, 1 MB pool) |
| | Eviction Policy | Clock-Pro | Approximates LIRS with cold/hot page tracking |
| | Zero-copy pinning | Reference counted | In-memory pointer pinning preventing data copies |
| **ECQO Micro-Prober** | Sample size $m$ | 32 nodes | Fast reservoir probe sample size |
| | Timeout $\tau$ | 1.0 ms | Strict probe cutoff budget |
| | Probing Strategy | BFS 2-hop radius | Neighborhood extraction around entry point |
| **GBDT Strategy Router** | Model | Decision Tree / GBDT | 12 input features, depth 5, 16 leaves, 31 nodes |
| | Output Classes | {A, B, C} | Strategy A (SIMD Pre-filter), B (Traversal-Join), C (Adaptive) |
| | Top Features | $\hat{\sigma}_l$ (40.3%), $\sigma_g$ (31.9%), GLS (26.8%) | Explains 99.0% of routing decisions |
| **Declarative Recall** | Model | Monotonic Exponential | $ef(r^*) = \lceil -M \cdot \ln(1 - r^*) \rceil$ |
| | Target bounds | $r^* \in [0.50, 0.999]$ | Supported recall constraints |
| **Spatial-Temporal** | Morton Encoding | 3D Z-order curve | 21 bits latitude, 21 bits longitude, 22 bits timestamp |
| | Search Radius | 5.0 km | Default spatial reachability bound |
| | Telemetry Window | 15 minutes (900s) | Sliding temporal window for transformer load patches |

---

## 5. Summary of Empirical Results

| Research Question | Benchmark / Comparison | Physical Evidence & Verified Numbers | Source Reference |
|:---|:---|:---|:---|
| **RQ1: ALQP Strategy Selection** | Unhappy Middle ($\sigma_g \approx 0.05$) vs Static 5% Rule | ALQP chooses optimal strategy; achieves $3.5–5.2\text{ ms}$ latency vs Static $7.9–11.7\text{ ms}$ ($2.3\text{x}–3.1\text{x}$ speedup). Across full 48-cell grid: median regret $1.34\text{x}$ (ALQP) vs $1.79\text{x}$ (Static); p95 regret $2.54\text{x}$ (ALQP) vs $3.60\text{x}$ (Static). | `results/rq1_alqp_comparison.csv`, `results/gap_alqp_ablation.json` |
| **RQ2: ECQO Micro-Prober Accuracy** | Probe sample size Pareto frontier ($m \in \{8, 16, 32, 64, 128\}$) | $m=32$ delivers Pareto-optimal trade-off: mean $q$-error $3.02$, probe latency $0.260\text{ ms}$ ($3.8\%$ of query budget). $m=128$ reduces $q$-error to $2.26$ but incurs $0.941\text{ ms}$ latency ($13.8\%$ overhead). | `results/rq2_ecqo_accuracy.csv` |
| **RQ3: LSM Vector Compaction** | 8 fragmented segments + 370 tombstones compacted to 1 segment | Compaction pruned 370 tombstones; consolidated 8 segments $\to$ 1 segment; p50 query latency dropped from $10.84\text{ ms} \to 5.31\text{ ms}$ ($51.0\%$ reduction, $2.04\text{x}$ speedup); recall remained $0.995$. | `results/rq3_lsm_ingestion.json` |
| **RQ4: Unified Substrate vs Decoupled Stack** | Unified Akasic vs In-process SQLite + Network serialization simulation | At $N=3,000$, Unified latency $25.50\text{ ms}$ vs Decoupled $26.81\text{ ms}$ ($1.05\text{x}$ speedup); eliminated $7,631\text{ Bytes}$ of candidate ID serialization per query. | `results/rq4_unified_vs_decoupled.csv` |
| **RQ5: Declarative Recall Calibration** | Monotonic $ef(r^*)$ tuning vs Fixed $ef=50$ | $r^*=0.70$: $ef=20$, $61.6\%$ distance computations saved, $3.15\text{x}$ speedup (measured recall $0.999 \ge 0.70$). $r^*=0.95$: $ef=48$, $43.7\%$ distance computations saved, $2.01\text{x}$ speedup (measured recall $1.000 \ge 0.95$). Target recall satisfied in 100% of trials. | `results/rq5_declarative_recall.csv` |
| **Ablation: Zero-Copy Pinning** | 15,000 vector accesses via Buffer Manager | Zero-copy pinning mode: $86.00\text{ ms}$; Copy-out mode: $91.65\text{ ms}$ ($1.07\text{x}$ speedup, $6.6\%$ copy overhead). | `results/ablation_zero_copy.csv` |
| **Ablation: WCO Leapfrog Triejoin** | Triangle count $|V| \in \{40, 80, 140, 220, 300\}$ | Mathematical equivalence confirmed (exact same triangles enumerated). Python iterator dispatch overhead on small graphs ($|V| \le 300$) leads to $0.46\text{x}–0.93\text{x}$ throughput vs flat nested loops. | `results/ablation_wco_triangles.csv` |
| **Gap: GBDT Router Quality** | 840 total samples (672 train / 168 test) | Train accuracy: $99.26\%$, Test accuracy: $97.02\%$. Inference latency: mean $0.117\text{ ms}$, p50 $0.099\text{ ms}$, p95 $0.204\text{ ms}$. Top features: $\hat{\sigma}_l$ (40.3%), $\sigma_g$ (31.9%), GLS (26.8%). | `results/gap_router_evaluation.json` |
| **Gap: Cost Model Goodness of Fit** | Analytical cost formulas vs measured execution times (48 cells) | Strategy B: Pearson $r=0.3192$, Spearman $\rho=0.3777$, MAPE $30.39\%$. Strategy A: Spearman $\rho=0.4990$, MAPE $62.52\%$. Strategy C: MAPE $320.17\%$ (diverging voids). Proves why GBDT router is necessary. | `results/gap_cost_model_fit.json` |
| **Gap: Predictive Safety Pipeline** | End-to-end 6-stage workflow across 10 repetitions | Mean total latency: $0.735\text{ ms}$ (p50: $0.695\text{ ms}$, p95: $0.953\text{ ms}$). Breakdown: vehicle lookup $0.001\text{ ms}$ (0.1%), graph traversal $0.057\text{ ms}$ (7.8%), relational/spatial $0.069\text{ ms}$ (9.4%), temporal telemetry $0.390\text{ ms}$ (53.1%), vector search $0.189\text{ ms}$ (25.7%), ranking $0.022\text{ ms}$ (3.0%). | `results/gap_predictive_safety_breakdown.json` |

---

## 6. Proposed vs. Implemented Deviations

| Feature / Architecture Aspect | Original Course Proposal | Final Implemented Artifact | Engineering Rationale |
|:---|:---|:---|:---|
| **Core Programming Language** | Native compiled C++ / Rust | CPython 3.12 + NumPy 2.0 + Numba 0.68 JIT kernels | Rapid development, clean modular architecture, zero-copy buffer interoperability with NumPy ndarrays, portability across platforms. |
| **Vector SIMD Kernels** | Dynamic AVX-512 / GPU CUDA kernels | Numba `@njit(fastmath=True)` CPU vector kernels | Eliminates GPU driver dependencies, maintains deterministic sub-millisecond distance evaluations on standard laptop CPUs. |
| **Distributed Consensus & 2PC** | Distributed multi-node Raft consensus | Single-node unified WAL with ARIES-style redo logging, CLRs, and fuzzy checkpointing | Focused scope on single-node unified storage substrate and optimizer eliminating cross-system boundaries before scaling out. |
| **Full Cypher Parser** | Full openCypher language specification | Hybrid SQL/Cypher grammar (`MATCH (v)-[:EDGE]->(u) WHERE ... SIMILARITY(...) >= ... WITH RECALL r*`) | Specifically targets hybrid RAG workloads combining relational, structural, and semantic constraints without extraneous graph-DDL bloat. |
| **Storage Engine Scale** | Terabyte-scale persistent disk pages | In-memory 256-frame Clock-Pro page buffer with disk flush & WAL recovery | Laptop-scale academic research prototype; evaluates algorithmic speedup and query optimizer efficiency without requiring enterprise SSD arrays. |
