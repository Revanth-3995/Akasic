# Akasic-Hybrid: Engine Architecture & Technical Specification

**Course**: Database Management Systems (CD252IA), RV College of Engineering, Bengaluru  
**Team**: Revanth Vishnu Reddy C B (1RV24CS227), Punith A M (1RV24CS208), Revanasiddha Bagali (1RV24CS226)  

---

## 1. System Architectural Overview

Akasic-Hybrid is a ground-up database execution engine engineered to unify **relational columnar**, **graph property**, and **high-dimensional vector** workloads within a single unified memory and storage substrate.

```mermaid
flowchart TD
    subgraph ClientLayer ["Client & Application Layer"]
        CLI["CLI REPL"]
        API["Python DBAPI (akasic.connect)"]
        HTTP["FastAPI HTTP Server (/v1/query)"]
        UI["8-Tab Web Dashboard (Zero CDN)"]
    end

    subgraph QueryLayer ["Unified Query Layer"]
        Parser["SQL/Cypher Hybrid Parser"]
        Catalog["Schema Catalog & Binder"]
        LPlan["Logical Plan Generator"]
    end

    subgraph ALQP ["Adaptive Learned Query Planner (ALQP)"]
        CostModel["Hardware Analytical Cost Model"]
        ECQO["ECQO Online Micro-Prober (Beta Prior)"]
        GBDT["GBDT Strategy Router (< 2ms)"]
        RecallPred["Declarative Recall Predictor (WITH r*)"]
        Telemetry["Telemetry & EXPLAIN Logger"]
    end

    subgraph ExecEngine ["Vectorized Execution Engine"]
        Ops["Vectorized Operators (Scan, Filter, HashJoin)"]
        WCO["Worst-Case Optimal Join (Leapfrog Triejoin)"]
        SIP["Sideways Information Passing (SIP Bitsets)"]
        Factorized["Factorized Intermediate Tree"]
    end

    subgraph StorageSubstrate ["Tripartite Storage Substrate"]
        RelStore["Columnar Relational Store (Zone Maps, RLE)"]
        GraphStore["Graph CSR Store (Forward/Backward + Delta)"]
        VecStore["Vector Store (HNSW-LSM + Compactor)"]
    end

    subgraph KernelSubstrate ["Unified Kernel Foundation"]
        BufferPool["Unified 8KB Page Buffer Pool (Clock-Sweep)"]
        WAL["Shared WAL (Single LSN Stream & CRC32)"]
        MVCC["MVCC Transaction Manager (Snapshot Isolation)"]
    end

    ClientLayer --> QueryLayer
    QueryLayer --> ALQP
    ALQP --> ExecEngine
    ExecEngine --> StorageSubstrate
    StorageSubstrate --> KernelSubstrate
```

---

## 2. Unified 64-Bit Entity Identification

Every entity across all three data models shares a single **64-bit Global Entity ID**:
```
+-----------------------------------+-----------------------------------------------+
|       Table ID (16 bits)          |             Row Offset (48 bits)              |
|          0 .. 65,535              |              0 .. 281,474,976,710,655         |
+-----------------------------------+-----------------------------------------------+
```
- **Bit 63..48**: `table_id` identifying the relation in the catalog.
- **Bit 47..00**: `offset` addressing the physical row offset, CSR vertex index, and vector node mapping.
- **Zero-Hash Invariant**: Mapping between relational rows, graph vertices, and vector embeddings requires zero hash-table lookups: `offset` directly addresses the dense vector index array and columnar chunk slice.

---

## 3. Tripartite Storage Substrate

### 3.1 Relational Columnar Store
- **Row Groups**: Partitions of up to 2,048 rows (configurable to 64K–128K in production).
- **Column Chunks**: Typed 1D contiguous arrays (`int32`, `int64`, `float32`, `float64`, `string`, `bool`).
- **Zone Maps**: Min/Max statistics tracked per chunk. Predicates evaluate zone maps prior to scanning; row groups outside predicate ranges are skipped with zero memory reads.
- **Compression Encodings**:
  - *Dictionary Encoding*: Low-cardinality string columns (e.g. status codes) mapped to compact integers.
  - *Run-Length Encoding (RLE)*: Sorted or repeated values stored as `(value, count)` pairs.
- **SIMD Vectorized Kernels**: Predicates evaluate in fixed batches of 2,048 values, producing bitwise selection bitmasks (`np.ndarray` of dtype `bool_`).

### 3.2 Graph Property Store (Forward & Backward CSR)
- **Compressed Sparse Row (CSR)**:
  - `fwd_indptr` and `fwd_indices`: Contiguous out-edge adjacency lists allowing $O(1)$ neighbor array slicing:
    $$\text{Neighbors}(u) = \text{fwd\_indices}[\text{fwd\_indptr}[u] : \text{fwd\_indptr}[u+1]]$$
  - `bwd_indptr` and `bwd_indices`: Incoming edge adjacency lists for reverse multi-hop path traversals.
- **Edge Properties**: Stored column-wise aligned with `fwd_indices` (e.g. `length_km`, `speed_limit_kmh`).
- **Dynamic Edge Delta Buffer**: New edge insertions are buffered in an in-memory delta structure and merged into the immutable CSR during background compaction.
- **Bounded $k$-Hop BFS**: Vectorized breadth-first search supporting inline predicate pushdown on edge properties and candidate vertex bitmasks.

### 3.3 Vector Storage Engine (HNSW-LSM)
- **Level 0 (MemTable)**: Small mutable HNSW index or flat buffer absorbing streaming writes.
- **Levels 1..L (Immutable Segments)**: Geometrically growing immutable HNSW segments ($M=16, efConstruction=100$).
- **Multi-Segment Search**: Queries search the MemTable and every active segment concurrently, merging top-$k$ results with deduplication.
- **Tombstone Bitmaps**: Vector updates and deletions set a bit in a per-segment tombstone bitmap. Tombstoned vertices remain traversable during graph exploration to preserve routing connectivity, but are strictly excluded from final query top-$k$ results.
- **Background Compactor**: Merges segments exceeding capacity, prunes dead vectors, repairs graph edges around deleted vertices, and replaces segment pointers atomically via Copy-On-Write.

---

## 4. Unified Kernel Foundation

### 4.1 Unified 8KB Page Buffer Pool
- **Page Size**: 8,192 bytes (8 KB uniform database page).
- **Unified Allocation**: A single page pool serves Column Chunks, Graph CSR pages, and HNSW node pages.
- **Colocated Node Pages**: A vector embedding and its HNSW neighbor list reside on the same physical page, guaranteeing exactly one page pin per graph expansion step.
- **Clock-Sweep (Second-Chance) Eviction**: Frame metadata tracks `pin_count`, `ref_bit`, and `is_dirty`. Pinned frames (`pin_count > 0`) are exempt from eviction.
- **Zero-Copy Memory Views**: Operators acquire zero-copy NumPy array views over pinned byte buffers via `np.frombuffer`. Distance calculations run directly on pinned frame memory (NaviX-style zero-copy).

### 4.2 Shared Write-Ahead Log (WAL) & Crash Recovery
- **Single LSN Sequence**: A single 64-bit Log Sequence Number (LSN) covers all mutations across relational, graph, and vector stores.
- **Record Framing**:
  ```
  +--------------+--------------+--------------+------------------+--------------+
  |  CRC32 (4B)  |  Length (4B) |   LSN (8B)   | Record Type (2B) | Payload (NB) |
  +--------------+--------------+--------------+------------------+--------------+
  ```
- **Record Types**: `BEGIN`, `COMMIT`, `ABORT`, `INSERT_REL`, `DELETE_REL`, `INSERT_GRAPH`, `INSERT_VEC`, `DELETE_VEC`, `CHECKPOINT`.
- **Idempotent Recovery**: On startup, `RecoveryManager` reads durable WAL records from the last valid checkpoint LSN, verifies CRC32 integrity, and replays committed transactions into fresh MemTables. Partial or corrupted WAL tails are safely truncated.

### 4.3 MVCC Transaction Manager
- **Snapshot Isolation**: Every transaction is assigned a snapshot read timestamp $T_{read}$.
- **Row Versioning**: Relational rows and graph edges maintain `begin_ts` and `end_ts`:
  - Active rows: `end_ts = INF_TS` ($2^{63}-1$).
  - Visibility condition: $(begin\_ts \le T_{read} < end\_ts)$.
- **Write Conflict Resolution**: First-committer-wins. Concurrent transactions attempting to modify the same entity offset trigger an immediate `WriteConflictError`.

---

## 5. Adaptive Learned Query Planner (ALQP)

### 5.1 The "Unhappy Middle" Problem
Global Selectivity $\sigma_g = |\{e \in E : P(e)\}| / |E|$ fails to predict local selectivity $\sigma_l$ near the query vector:
$$\sigma_l(P, q, m) = \frac{|\{e \in N_m(q) : P(e)\}|}{m}$$
Because attributes and high-dimensional embeddings are correlated in real workloads, a predicate with $\sigma_g = 5\%$ can have $\sigma_l \approx 0\%$ (sparse void) or $\sigma_l \approx 80\%$ (dense cluster).

### 5.2 Analytical Hardware-Calibrated Cost Model
Cost formulas calibrated to host hardware memory bandwidth and cache latency:
- **Strategy A (SIMD Pre-filtering)**:
  $$\text{Cost}_A = N \cdot c_{scan} + \sigma_g N \cdot c_{dist}$$
- **Strategy B (Factorized Traversal-Join / Inline HNSW)**:
  $$\text{Cost}_B = ef \cdot c_{dist} \cdot \left(\frac{1}{\sigma_l}\right)$$
- **Strategy C (Adaptive Local Navigation / Blind 2-Hop)**:
  $$\text{Cost}_C = ef_{jump} \cdot c_{dist} \cdot \left(\frac{1}{\sqrt{\sigma_l}}\right)$$

### 5.3 ECQO Online Micro-Prober
- Performs a low-depth greedy descent down upper HNSW layers to reach the query neighborhood.
- Samples $m=32$ vertices around the entry region and evaluates relational predicates via columnar point lookups.
- Estimates local selectivity using a Beta prior:
  $$\hat{\sigma}_l = \frac{v + \alpha}{m + \alpha + \beta}, \quad \alpha=\beta=1.0$$
- Computes credible interval width:
  $$CI = 2 \cdot \sqrt{\frac{\hat{\sigma}_l(1 - \hat{\sigma}_l)}{m + \alpha + \beta + 1}}$$
- Refines estimate across query sequences via momentum update:
  $$\hat{\sigma}_l^{(t)} = \mu \hat{\sigma}_l^{(t-1)} + (1 - \mu) \sigma_{probe}$$

### 5.4 Global-Local Selectivity (GLS) Divergence Metric
$$\text{GLS}(P, q) = \log_2\left(\frac{\max(\hat{\sigma}_l, \epsilon)}{\max(\sigma_g, \epsilon)}\right)$$
- $\text{GLS} \approx 0$: Independent (local selectivity equals global selectivity).
- $\text{GLS} > 0$: Valid entities concentrated near query vector.
- $\text{GLS} < 0$: Query vector lands in a candidate void (triggers Strategy A or Strategy C).

### 5.5 GBDT Strategy Router
- Extracts a 12-dimensional feature vector:
  $$[\hat{\sigma}_l, CI, \text{GLS}, \sigma_g, |P_{cols}|, k, r^*, \text{hops}, \text{fanout}, L_3, BW, \text{hit\_rate}]$$
- Evaluates tree ensemble in $< 2.0$ ms.
- If margin between top-2 strategies is below confidence threshold ($< 0.15$), falls back safely to the analytical cost model.

### 5.6 Declarative Recall Predictor (`WITH RECALL r*`)
- Predicts initial beam width:
  $$ef = k + 11.0 \cdot \sqrt{\frac{d}{32}} \cdot (-\ln(\max(1 - r^*, 0.002)))$$
- At runtime, interrogates search progress at adaptive intervals:
  $$\Delta t = \max\left(\Delta t_{min}, \Delta t_0 \cdot \frac{r^* - \hat{r}}{r^*}\right)$$
- Terminates search early the moment predicted achieved recall $\hat{r} \ge r^*$, saving $30-50\%$ of distance evaluations.

---

## 6. Vectorized Execution Engine & Advanced Joins

### 6.1 Worst-Case Optimal (WCO) Leapfrog Triejoin
- Standard binary hash joins suffer from intermediate Cartesian explosions on cyclic graph patterns (e.g. triangles $R(u,v) \bowtie S(v,w) \bowtie T(w,u)$ explode to $O(N^2)$).
- Akasic-Hybrid implements **Leapfrog Triejoin** over sorted CSR adjacency arrays.
- Iterators advance using exponential seek (`np.searchsorted`), guaranteeing the **Atserias-Grohe-Marx (AGM) bound** $O(|E|^{3/2})$.

### 6.2 Factorized Representation Trees
- Flattens redundant Cartesian product records into factorized tree structures:
  $$\text{Root} \to \text{Vehicles} \to \{\text{Chargers}\} \to \{\text{Incidents}\}$$
- Prevents redundant vector distance recomputation when multiple vehicles connect to the same charging hub.

### 6.3 Sideways Information Passing (SIP)
- As relational and graph operators filter candidate vertices, they generate compact `valid_offsets` bitsets.
- These bitsets are passed sideways directly into HNSW-LSM vector search kernels, pruning invalid graph paths before computing costly floating-point vector distances.

