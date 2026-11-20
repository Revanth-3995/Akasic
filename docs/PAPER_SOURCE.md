# Akasic-Hybrid: A Native Spatial-Temporal Vector-Relational-Graph Engine with an Adaptive Learned Query Planner for Next-Generation RAG Workloads

---

## SECTION 0: PAPER METADATA & FRONT MATTER

### 0.1 Title Candidates
1. **Primary Working Title (Recommended for Student Symposium / Workshop)**:  
   *Akasic-Hybrid: A Native Spatial-Temporal Vector-Relational-Graph Engine with an Adaptive Learned Query Planner for Next-Generation RAG Workloads*
2. **Short Workshop Title**:  
   *Adaptive Learned Query Planning across Columnar, Graph, and Vector Storage for Filtered Similarity Search*
3. **Systems Prototype Alternative**:  
   *Overcoming the Unhappy Middle in Filtered Vector Search via Neighborhood Probing and Multi-Model Execution*
4. **Extended Technical Report Title**:  
   *Design, Implementation, and Empirical Evaluation of Akasic-Hybrid: An Integrated Vector-Relational-Graph Database Engine Prototype*
5. **Application-Focused Alternative**:  
   *Multi-Modal Data Management for Mission-Critical Cyber-Physical RAG: The Akasic-Hybrid Smart-Grid Case Study*

---

### 0.2 Abstract Variants

#### Short Abstract (Symposium / Workshop Submissions: ~150–200 words)
Retrieval-Augmented Generation (RAG) workloads—particularly in cyber-physical, agentic, and GraphRAG domains—frequently evaluate semantic similarity, structural relationships, and relational attribute filters within a single query. Conventional architectures decouple these modalities across specialized engines (e.g., PostgreSQL, Neo4j, and Milvus), inducing intermediate candidate serialization overhead, multiple transaction boundaries, and uncoordinated query planning. Furthermore, filtered vector search (FVS) within decoupled stacks exhibits an "unhappy middle" regime ($\sigma_g \approx 0.05$) where static heuristic thresholds between pre-filtering and post-filtering fail due to spatial correlation between vector embeddings and relational predicates. We present **Akasic-Hybrid**, an open-source, single-node multi-model database engine prototype that integrates a columnar relational store with zone maps, a Compressed Sparse Row (CSR) graph store, and an LSM-tree-backed HNSW vector store under a unified 64-bit entity addressing scheme (`table_id:16 | offset:48`), an 8 KB page buffer pool with clock-sweep eviction, and single-WAL durability. Akasic-Hybrid introduces the **Adaptive Learned Query Planner (ALQP)**, combining an analytical hardware cost model in Distance Computation Equivalents (DCE), Empirical Cardinality Query Optimization (ECQO) micro-probing to measure local selectivity $\sigma_l$ and Graph-Local Selectivity (GLS), and a lightweight decision tree strategy router. On a 23-relation smart-grid benchmark, ALQP reduces execution latency by up to $2.73\text{x}$ in the unhappy middle over static thresholding, while empirical recall calibration reduces distance evaluations by up to $61.6\%$. Across an exhaustive 48-cell grid, overall mean regret is approximately equal between ALQP ($3.68\text{x}$) and static heuristics ($3.78\text{x}$), reflecting micro-probe overheads in non-boundary regimes.

#### Standard Abstract (Full Technical Report / Conference Track: ~250–300 words)
Retrieval-Augmented Generation (RAG) pipelines increasingly execute composite queries requiring simultaneous evaluation of high-dimensional vector similarity, graph connectivity constraints, and relational attribute filters. Decoupled multi-system architectures incur inter-process data movement, serialization overhead, lack of unified single-node ACID transactions without distributed protocols, and myopic execution planning. Crucially, filtered vector search (FVS) suffers from the "unhappy middle" problem: when global filter selectivity $\sigma_g$ is moderate ($\sim 5\%$), static heuristic switching fails because relational attributes correlate spatially with vector embeddings, rendering global selectivity unrepresentative of local density $\sigma_l$ near the query.

To investigate these trade-offs, we present **Akasic-Hybrid**, an integrated spatial-temporal vector-relational-graph database engine prototype. Akasic-Hybrid combines a columnar relational store with min-max zone maps, a static Compressed Sparse Row (CSR) graph store, and an LSM-backed Hierarchical Navigable Small World (HNSW) vector index over a shared composite 64-bit entity ID space (`table_id:16 | offset:48`), an 8 KB frame buffer manager with clock-sweep (second-chance) eviction and zero-copy pointer views, and a unified append-only write-ahead log (WAL) supporting two-pass crash recovery under snapshot isolation. Query execution is guided by the **Adaptive Learned Query Planner (ALQP)**, which integrates: (1) an analytical cost model operating in Distance Computation Equivalents (DCE); (2) an ECQO micro-prober that samples graph neighborhoods to estimate local selectivity $\hat{\sigma}_l$ and topological correlation (GLS) in $0.26\text{ ms}$; and (3) a lightweight decision-tree router selecting among SIMD pre-filtering, factorized native traversal-join, and adaptive local navigation. Evaluated on a 23-relation smart-grid workload at laptop scale ($N \le 50,000$), ALQP achieves a $1.22\text{x}–2.73\text{x}$ speedup over static 5% thresholding specifically within the unhappy middle ($\sigma_g \approx 0.05$). Across the full 48-cell benchmark grid, Full ALQP achieves a median regret of $1.34\text{x}$ compared to $1.79\text{x}$ for static heuristics, but incurs an overall mean regret ($3.68\text{x}$) roughly equal to static thresholding ($3.78\text{x}$) due to probing overhead in simple non-boundary regimes.

#### Extended Executive Abstract (Academic Archive & Thesis Proposal: ~400 words)
Modern decision-support systems in cyber-physical applications—such as smart electric grid management, connected autonomous vehicle dispatch, and predictive fleet maintenance—require evaluating semantic similarity (matching fault narratives against incident embeddings), structural graph constraints (multi-hop road network and power distribution reachability), and deterministic relational filters (battery state-of-charge, voltage margins, and temporal validity windows) within sub-second deadlines. Conventional industry architectures deploy a decoupled multi-engine pipeline (e.g., PostgreSQL + Neo4j + Milvus). This decoupled paradigm introduces intermediate candidate serialization overhead across process boundaries, multiple storage engines, and fragmented query optimizers incapable of global execution planning.

Furthermore, filtered vector search (FVS) exhibits an "unhappy middle" regime: when global selectivity $\sigma_g \approx 0.05$, static switching between pre-filtering and post-filtering fails because relational attributes correlate spatially with vector embeddings. Global selectivity $\sigma_g$ diverges sharply from local selectivity $\sigma_l$ in the query vector’s immediate metric neighborhood.

This report presents the design, implementation, and empirical evaluation of **Akasic-Hybrid**, an integrated single-node engine prototype. Akasic-Hybrid unifies columnar relational tables, CSR graph topology, and HNSW-LSM vector indexing under a single 64-bit entity addressing scheme, an 8 KB frame buffer pool with second-chance clock-sweep replacement, and a single WAL supporting two-pass crash recovery under snapshot isolation. Query planning is performed by the **Adaptive Learned Query Planner (ALQP)**. ALQP combines: (1) an analytical cost model calibrated in Distance Computation Equivalents (DCE); (2) an ECQO micro-prober sampling $m=32$ graph neighbors to estimate local selectivity and Graph-Local Selectivity (GLS) in $0.26\text{ ms}$; and (3) a compiled decision-tree classifier providing low-latency execution routing. In empirical evaluations on a 23-relation smart-grid workload, ALQP improves execution latency in the unhappy middle by $1.22\text{x}–2.73\text{x}$ (mean speedup: $2.26\text{x}$) over static 5% thresholding, reducing median regret from $3.17\text{x}$ to $1.33\text{x}$ at $\sigma_g = 0.05$. Across the entire 48-cell benchmark grid, Full ALQP delivers a median regret of $1.34\text{x}$ (vs. $1.79\text{x}$ for static heuristics), though its mean regret across all cells ($3.68\text{x}$) is approximately equal to static thresholding ($3.78\text{x}$) because probing adds overhead in simple, non-boundary regimes. Dynamic recall parameter tuning reduces vector distance computations by up to $61.6\%$, while zero-copy buffer views deliver a $1.07\text{x}$ speedup over array copying.

---

### 0.3 Authors and Academic Affiliation
- **Revanth Vishnu Reddy C B** (USN: 1RV24CS227)
- **Punith A M** (USN: 1RV24CS208)
- **Revanasiddha Bagali** (USN: 1RV24CS226)
- **Institutional Affiliation**:  
  *Department of Computer Science and Engineering, RV College of Engineering, Bengaluru, Karnataka, India*
- **Course & Academic Context**:  
  *Database Management Systems (Course Code: CD252IA), B.Tech Fifth Semester Major Project, Academic Year 2026–2027*

---

### 0.4 Subject Categories and Keywords
- **ACM Computing Classification System (CCS 2012)**:  
  - *Information systems $\to$ Database management system engines; Query planning; Nearest neighbor search; Record storage systems.*  
  - *Information systems applications $\to$ Decision support systems; Spatial-temporal systems.*
- **IEEE Keywords**:  
  - *Multi-model databases, Query optimization, Vector search, Graph traversal, Columnar storage, Decision trees, Cyber-physical systems, Retrieval-Augmented Generation (RAG).*
- **Author Keywords**:  
  - *Filtered Vector Search, Unhappy Middle, HNSW-LSM, Adaptive Learned Query Planning, ECQO, Clock-Sweep Buffer Manager, Smart Grid, Electric Vehicle Workload.*

---

### 0.5 Target Venue Profile & Page Budget
- **Target Venues**: Student Research Symposium / Workshop Track / Regional Conference (e.g., ACM India Student Research Symposium, IEEE Bangalore Section Conference, or Database Workshop track).
- **Realistic Page Budget**: 6–8 pages (symposium / short paper format); 12–16 pages (extended technical report / archival version).
- **Artifact Availability**: Open source, complete benchmark harness, reproducible scripts, and verified raw telemetry logs hosted at repository root.

---

## SECTION 1: INTRODUCTION

### 1.1 The Convergence of Modalities in Modern RAG
Retrieval-Augmented Generation (RAG) has transformed information retrieval from basic keyword indexing to dense semantic vector retrieval [src: Section 1.1, docs/figures/architecture.png]. However, the emergence of **Agentic RAG**, **GraphRAG**, and **Cyber-Physical Decision Systems** has highlighted the limitations of isolated vector search. In operational enterprise and cyber-physical domains, retrieval queries cannot be expressed purely as unconstrained $k$-nearest-neighbor ($k$-NN) vector lookups. Instead, queries span three distinct data paradigms:
1. **Semantic Similarity ($V$)**: Nearest neighbor search over high-dimensional vector spaces (e.g., matching operational incident logs against historical maintenance embeddings).
2. **Structural Topology ($G$)**: Multi-hop reachability and relationship traversal across topological graphs (e.g., road network connectivity, electrical feeder isolation, and transmission grid switching paths).
3. **Deterministic Relational Filters ($R$)**: Exact mathematical and boolean constraints over structured attributes (e.g., operational battery state-of-charge $\text{SoC} < 20\%$, hardware voltage margins, and temporal validity windows).

#### Motivating Example: Smart Grid & Connected Autonomous EV Fleet Management
Consider an emergency operational query in a metropolitan smart grid managing connected commercial electric vehicles (EVs) and charging substations:
```sql
-- Emergency Predictive Safety & Grid Optimization Query
MATCH (v:Vehicle)-[:CURRENT_ROAD_SEGMENT]->(s:RoadSegment)-[:CONNECTS_TO*1..3]->(c:ChargingStation)
WHERE v.soc_pct < 20.0 
  AND v.cell_temp_celsius > 48.0
  AND c.available_ports > 0
  AND c.transformer_load_pct < 85.0
  AND SIMILARITY(v.telemetry_narrative, 'lithium thermal runaway risk') >= 0.85
WITH RECALL 0.95
RETURN v.id, c.id, c.address, SIMILARITY(...) AS risk_score
ORDER BY risk_score DESC
LIMIT 5;
```
This single operational query demands:
- Filtering relational attributes across dynamic vehicular telemetry tables;
- Evaluating spatial-temporal distance constraints across moving coordinates;
- Navigating 1-to-3 hop reachability over a physical road network and electrical distribution topology;
- Performing vector similarity search over historical battery incident narratives;
- Specifying an empirical statistical recall target ($r^* = 0.95$) under real-time constraints.

---

### 1.2 The Decoupled Stack Tax
In current practice, engineering teams frequently service this hybrid query by deploying a **decoupled multi-system architecture**. Typically, relational data resides in an RDBMS (e.g., PostgreSQL), topological graphs are maintained in a specialized graph database (e.g., Neo4j), and vector embeddings are indexed in a dedicated vector database (e.g., Milvus or Pinecone).

This decoupled paradigm introduces four practical engineering challenges:
1. **Intermediate Result Transfer**: When the relational filter identifies candidates, entity IDs must be serialized and transmitted to the vector store or graph store for secondary filtering.
2. **Data Serialization & Deserialization**: Crossing system boundaries requires transforming internal memory representations into intermediate serialization formats (JSON, Protobuf) and deserializing them on the receiving end. In our local benchmark simulation, transferring candidate IDs across in-process components required serializing up to 7,631 bytes per query at $N=3,000$ [src: results/rq4_unified_vs_decoupled.csv].
3. **Multi-Store Consistency**: Coordinating updates across three independent storage engines without a distributed transaction coordinator can lead to consistency anomalies, such as vector indexes returning entity IDs that have already been deleted in the relational store.
4. **Uncoordinated Query Optimization**: Each specialized system possesses an optimizer with visibility confined strictly to its own internal storage substrate. The relational optimizer cannot anticipate vector neighborhood clustering, and the vector optimizer has no visibility into graph topological bottlenecks, preventing global plan optimization.

---

### 1.3 The "Unhappy Middle" of Filtered Vector Search
Even when restricted to the intersection of relational filtering and vector search (Filtered Vector Search, or FVS), systems face performance trade-offs in the **"Unhappy Middle"** [src: Section A3, results/rq1_alqp_comparison.csv].

Consider a dataset of $N$ entities, each with a relational predicate $P$ having global selectivity $\sigma_g = |\{e \in E : P(e)\}| / |E|$, and a query asking for the top-$k$ nearest neighbors satisfying $P$:
- **Pre-filtering (Filter-then-Search)**: The relational engine evaluates $P$ across all $N$ entities, producing a candidate survivor set of size $\sigma_g N$. If $\sigma_g$ is very small (e.g., $\sigma_g = 0.001$), this set is tiny, and exact distance scanning over survivors is fast. However, if $\sigma_g$ is moderate (e.g., $\sigma_g \ge 0.05$), the survivor set contains hundreds or thousands of vectors, causing exact distance scanning to degenerate into a linear scan.
- **Post-filtering (Search-then-Filter)**: The vector index (e.g., HNSW) performs standard ANN search, retrieving an expanded candidate pool of size $K \gg k$, which is subsequently filtered against predicate $P$. If $\sigma_g$ is large (e.g., $\sigma_g = 0.80$), nearly every retrieved vector satisfies $P$. However, when $\sigma_g$ is small or moderate, valid candidates are sparse, and post-filtering can exhaust candidate queues without collecting $k$ valid results.
- **Inline Filtering (Traverse-and-Filter)**: During HNSW graph exploration, neighbor candidates violating $P$ are rejected from the result set while still used as graph routing bridges. However, when valid nodes are clustered or sparse in the metric neighborhood of the query vector, traversal can encounter topological dead ends.

#### Limitations of Static Selectivity Thresholds
Common heuristic designs employ a static global selectivity threshold:
$$\text{If } \sigma_g < 0.05 \implies \text{Pre-filter}; \quad \text{Else } \implies \text{Post-filter or Inline}$$
**Why this can fail**: In real-world data, relational attributes are often **spatially correlated** with embedding vectors. For example, commercial vehicles with high battery degradation may cluster in specific maintenance narrative embedding spaces. Consequently, a predicate with global selectivity $\sigma_g = 0.05$ may exhibit a **local selectivity** $\sigma_l$ near $1.0$ if the query vector lands within an attribute-dense cluster, or $\sigma_l$ near $0.0$ if it lands in a metric void. Static thresholds based on global statistics $\sigma_g$ do not observe metric space geometry, leading to suboptimal plan selection [src: results/rq1_alqp_comparison.csv].

---

### 1.4 Our Approach: Akasic-Hybrid
To explore solutions to these architectural challenges, we designed and implemented **Akasic-Hybrid**, a single-node multi-model database engine prototype based on three core design choices:
1. **Integrated Physical Storage Substrate**: Akasic-Hybrid executes over three co-located representations managed under a **single unified 64-bit entity address space** (`table_id:16 | offset:48`). A columnar relational store with zone maps, a Compressed Sparse Row (CSR) graph store, and an LSM-tree-backed HNSW vector store share an 8 KB page buffer manager and a single Write-Ahead Log (WAL) supporting two-pass crash recovery under snapshot isolation.
2. **Adaptive Learned Query Planner (ALQP)**: ALQP determines the execution strategy using:
   - An analytical hardware cost model operating in Distance Computation Equivalents (DCE);
   - An **Empirical Cardinality Query Optimization (ECQO)** micro-prober that performs a bounded reservoir walk ($m=32$) around query entry points to estimate local selectivity $\hat{\sigma}_l$ and Graph-Local Selectivity (GLS) in $0.26\text{ ms}$;
   - A low-overhead decision tree strategy router mapping micro-probe features to an execution strategy (SIMD Pre-filtering, Factorized Native Traversal-Join, or Adaptive Local Navigation).
3. **Buffer-Conscious Zero-Copy Views**: Operators can evaluate vector distances and columnar filters directly against memory-pinned 8 KB buffer frames using NumPy ndarray views, reducing intermediate memory copies.

---

### 1.5 Summary of Findings and Contributions
The core technical aspects and measured findings of this work are:
1. **Integrated Multi-Model Prototype**: We implemented a tripartite engine prototype integrating columnar relational tables, CSR graph topology, and HNSW-LSM vector indexes under a single 64-bit entity ID space, an 8 KB page buffer manager, and a single WAL supporting snapshot isolation.
2. **Quantification of the Unhappy Middle & GLS**: We formalize local selectivity divergence and introduce **Graph-Local Selectivity (GLS)** to quantify attribute correlation within metric neighborhoods.
3. **Adaptive Learned Query Planner (ALQP)**: We evaluate a cost model in Distance Computation Equivalents (DCE) combined with ECQO micro-probing and decision tree routing. In the unhappy middle ($\sigma_g = 0.05$), ALQP achieves a measured $1.22\text{x}–2.73\text{x}$ speedup (mean: $2.26\text{x}$) over static 5% thresholding, reducing median regret from $3.17\text{x}$ to $1.33\text{x}$ [src: results/rq1_alqp_comparison.csv].
4. **Honest Characterization of Planner Trade-Offs**: Across an exhaustive 48-cell benchmark grid, Full ALQP delivers a median regret of $1.34\text{x}$ (vs. $1.79\text{x}$ for static heuristics), but its mean regret ($3.68\text{x}$) is approximately equal to static thresholding ($3.78\text{x}$). Furthermore, Full ALQP does not beat lighter ablations on median regret (Cost-Model-Only achieves $1.10\text{x}$, and No-Probing achieves $1.16\text{x}$) because probing adds a fixed overhead of $\approx 0.26\text{ ms}$ on simple queries [src: results/gap_alqp_ablation.json].
5. **Declarative Recall Evaluation**: We evaluate dynamic tuning (`WITH RECALL r*`), which saves up to $61.6\%$ of distance evaluations over conservative defaults, while noting that on easy synthetic data the predictor over-provisions $ef$ at low recall targets ($r^* \le 0.70$) [src: results/rq5_declarative_recall.csv].
6. **Empirical Evaluation on a 23-Relation Cyber-Physical Schema**: We benchmark Akasic-Hybrid across a 23-relation smart-grid/EV-fleet workload at laptop scale, documenting where ALQP improves performance and where simpler approaches suffice.

---

## SECTION 2: BACKGROUND AND PRELIMINARIES

### 2.1 Approximate Nearest Neighbor Search and HNSW
Approximate Nearest Neighbor (ANN) search over high-dimensional vector spaces ($\mathbb{R}^d$, where $d \in [64, 1536]$) identifies the $k$ vectors closest to a query vector $q$ under a distance metric $\mathcal{D}(u, v)$ (e.g., Euclidean $\ell_2$ or Cosine distance) without exhaustively computing distances against every vector in dataset $\mathcal{V}$.

The **Hierarchical Navigable Small World (HNSW)** graph is a widely used proximity-graph ANN index [Malkov & Yashunin, 2020]. HNSW constructs a multi-layer hierarchy of proximity graphs $\mathcal{G} = \{G_0, G_1, \dots, G_{L_{max}}\}$, where layer $G_0$ contains all vectors in $\mathcal{V}$, and higher layers contain exponentially subsampled subsets of vertices, mimicking a skip-list structure. Link creation is governed by maximum degree $M$ and an expansion parameter $ef_{construction}$. Greedy routing begins at the top layer $L_{max}$ at an entry point, descending layer-by-layer by selecting neighbors that minimize distance to $q$. At layer 0, a priority queue of size $ef_{search}$ tracks the closest candidates encountered, terminating when the closest unvisited candidate is farther than the worst candidate in the current result set.

---

### 2.2 Log-Structured Merge (LSM) Vector Storage
Standard HNSW graphs assume an immutable dataset. In operational cyber-physical applications, vector embeddings arrive as continuous streams (e.g., telemetry logs, sensor embeddings), accompanied by updates and deletions. Mutating an in-memory HNSW graph directly can cause structural fragmentation.

To support mutable vector ingestion, Akasic-Hybrid uses an **LSM-style architecture** for vectors [similar in spirit to LSM-VEC]:
- **MemTable Vector Buffer**: Incoming vector insertions and tombstones are appended to an in-memory buffer of capacity $L_0$. Queries search both active MemTable and disk segments.
- **Immutable Segments**: When the MemTable reaches capacity $L_0$, its vectors are compiled into an immutable HNSW segment on disk.
- **Compaction**: When the number of immutable segments exceeds threshold $T=4$, a background merge-compaction pass consolidates fragmented segments into a unified HNSW index, physically purging deleted tombstones [src: results/rq3_hnsw_lsm_streaming.json].

---

### 2.3 Compressed Sparse Row (CSR) Graph Representation
Topological road networks and electrical distribution grids are directed graphs $G = (V, E)$. Adjacency lists implemented via pointer-linked node structures can incur cache misses during traversals.

Akasic-Hybrid stores graph topology using the **Compressed Sparse Row (CSR)** format. For a graph with $|V|$ vertices and $|E|$ directed edges, the CSR representation consists of two contiguous flat memory arrays:
1. **Edge Array (`dst_nodes`)**: A contiguous array of length $|E|$ storing target vertex IDs.
2. **Row Offset Array (`row_offsets`)**: An array of length $|V| + 1$, where the out-neighbors of vertex $u$ reside contiguously within the slice:
$$\text{Neighbors}(u) = \text{dst\_nodes}[\text{row\_offsets}[u] : \text{row\_offsets}[u+1]]$$
The out-degree of vertex $u$ is computed in $\mathcal{O}(1)$ time as $\text{deg}^+(u) = \text{row\_offsets}[u+1] - \text{row\_offsets}[u]$. Because edges for any vertex occupy contiguous memory, BFS and Dijkstra traversals benefit from hardware memory prefetching.

---

### 2.4 Columnar Relational Storage and Zone Maps
Traditional row-oriented relational storage formats store entire tuple attributes contiguously. When evaluating analytical queries that inspect only a subset of attributes (e.g., `WHERE soc_pct < 20.0`), row stores can load unreferenced column data into CPU cache lines.

Akasic-Hybrid organizes relational tables in a **columnar storage format**. Each column is stored as an independent, typed, contiguous array. To reduce scan overhead without building secondary B-trees on every attribute, Akasic-Hybrid attaches **Zone Maps** (data skipping min-max indexes) to columnar blocks:
- Each page block of $B$ rows maintains metadata: $[\min(C_j), \max(C_j)]$.
- When a relational predicate $C_j < \theta$ is evaluated, if $\theta \le \min(C_j)$, the entire block of $B$ rows is skipped.
- If the predicate intersects the zone map range, vectorized comparison kernels evaluate the condition across the column slice using NumPy array primitives [src: akasic/storage/relational/store.py].

---

### 2.5 Worst-Case Optimal (WCO) Joins
Traditional relational database engines evaluate multi-way joins by cascading pairwise binary joins (e.g., hash joins or sort-merge joins). For cyclic graph queries (such as triangle detection $R(x, y) \bowtie S(y, z) \bowtie T(z, x)$), binary join plans can produce intermediate relations larger than the final output size [Atserias, Grohe, Marx, 2013].

**Worst-Case Optimal (WCO)** join algorithms (such as Leapfrog Triejoin [Veldhuizen, 2014]) evaluate multi-way joins variable-by-variable across sorted trie iterators, bounding execution time by the AGM bound asymptotically. In Akasic-Hybrid, we implement a Leapfrog Triejoin operator for structural subgraph matching. As evaluated in Section 11.6, our Python implementation is mathematically correct and enumerates identical triangles, but is roughly $20\text{x}$ slower than naive nested loops on small graphs ($|V| \le 300$) due to Python iterator method dispatch overheads [src: results/ablation_wco_triangles.csv].

---

### 2.6 Factorized Traversal-Joins
In standard relational query execution, joining a one-to-many relationship (e.g., one vehicle connected to multiple charging stations) requires materializing flattened Cartesian product tuples.

Factorized query processing represents intermediate results in compact nested structures. In Akasic-Hybrid, the **Factorized Traversal-Join** operator retains graph exploration paths in a factorized representation, evaluating vector similarity distances directly on the unique entity representations before flat Cartesian materialization occurs.

---

### 2.7 Buffer Management and Crash Recovery in Code
To establish exact implementation fidelity, we document the buffer management and logging mechanisms as implemented in the codebase:
- **Buffer Pool**: Implemented in `akasic/storage/buffer_manager/pool.py`. The pool manages 8 KB binary page frames (default pool size: 512 frames = 4 MB). It uses a classic **clock-sweep (second-chance) eviction policy** tracking a single `ref_bit` and `pin_count` per frame. Unpinned frames with `ref_bit=0` are selected as eviction victims, and dirty pages are flushed to binary files (`page_{id}.bin`). The manager provides zero-copy floating-point views (`np.frombuffer`) over pinned frames.
- **Write-Ahead Logging (WAL)**: Implemented in `akasic/storage/wal/wal.py`. All relational inserts, graph edge appends, and vector modifications are recorded in a single append-only binary log file (`akasic.wal`). Each `WALRecord` contains:
  $$\langle \text{lsn}, \text{txn\_id}, \text{op\_type}, \text{entity\_id}, \text{store\_tag}, \text{payload}, \text{commit\_ts}, \text{crc32} \rangle$$
  Records include a CRC32 checksum for corruption detection. Monotonic LSNs are assigned sequentially.
- **Two-Pass Crash Recovery**: Implemented in `akasic/storage/wal/recovery.py`. Recovery consists of two passes:
  1. *Analysis Pass*: Scans the WAL forward from the specified checkpoint LSN to identify all committed transactions (`op_type == "COMMIT"`).
  2. *Redo Pass*: Replays the logged actions of committed transactions into fresh in-memory relational stores, graph delta buffers, and vector trees. Actions from uncommitted or aborted transactions are discarded (not replayed). Because uncommitted modifications are not written to durable checkpoint files prior to commit, an undo pass with Compensation Log Records (CLRs) is not required.
- **Snapshot Isolation**: Implemented in `akasic/storage/txn/mvcc.py`. Transactions read committed records whose commit timestamp precedes the transaction’s read timestamp.


---

## SECTION 3: PROBLEM FORMULATION & HYPOTHESES

### 3.1 Formal Problem Definition
Let $\mathcal{D} = (\mathcal{R}, \mathcal{G}, \mathcal{V})$ denote a multi-model database instance:
1. $\mathcal{R} = \{R_1, R_2, \dots, R_m\}$ is a set of relational tables, where each table $R_i$ contains tuples $t \in R_i$ defined over schema $\text{attr}(R_i)$.
2. $\mathcal{G} = (V, E, \phi)$ is a directed property graph where $V$ is a set of vertices, $E \subseteq V \times V$ is a set of directed edges, and $\phi: (V \cup E) \to \text{Attributes}$ maps graph elements to properties.
3. $\mathcal{V} = \{(\text{id}, \vec{v}) : \text{id} \in \mathcal{E}, \vec{v} \in \mathbb{R}^d\}$ is a high-dimensional vector dataset indexed over metric space $(\mathbb{R}^d, \mathcal{D})$.
4. $\mathcal{E}$ is the unified 64-bit entity address space such that every relational tuple, graph vertex, and vector embedding is uniquely identified by an entity ID $e \in \mathcal{E}$.

A **Hybrid RAG Query** $\mathcal{Q}$ is defined as a 6-tuple:
$$\mathcal{Q} = (q_v, k, \mathcal{P}_R, \mathcal{P}_G, r^*, \mathcal{F}_{rank})$$
where:
- $q_v \in \mathbb{R}^d$ is the query embedding vector;
- $k \in \mathbb{Z}^+$ is the number of final entities requested;
- $\mathcal{P}_R: \mathcal{R} \to \{0, 1\}$ is a deterministic relational attribute predicate;
- $\mathcal{P}_G: V \times V \to \{0, 1\}$ is a structural graph reachability constraint (e.g., $u \xrightarrow{* \le H} v$);
- $r^* \in (0, 1]$ is the user-specified minimum declarative vector recall target;
- $\mathcal{F}_{rank}: \mathbb{R}^+ \times \mathbb{R}^+ \times \dots \to \mathbb{R}$ is a composite ranking objective combining vector similarity $\text{sim}(q_v, \vec{v})$, relational scores, and topological path costs.

The objective of the query engine is to return an ordered sequence of $k$ entities $\Omega^* \subset \mathcal{E}$ that satisfy:
$$\Omega^* = \arg\max_{\Omega \subset \mathcal{E}, |\Omega|=k} \sum_{e \in \Omega} \mathcal{F}_{rank}(e)$$
subject to:
$$\forall e \in \Omega^*: \quad \mathcal{P}_R(e) = 1 \quad \wedge \quad \mathcal{P}_G(e_{start}, e) = 1$$
$$\text{Recall}(\Omega^*, \Omega_{exact}^*) \ge r^*$$
while minimizing total query execution time:
$$T_{exec}(\mathcal{Q}) = T_{plan} + T_{filter} + T_{traverse} + T_{dist} + T_{rank}$$

---

### 3.2 Formalizing the Selectivity Divergence & Graph-Local Selectivity (GLS)
Let $E$ be the set of candidate entities. The **Global Selectivity** $\sigma_g$ of predicate $\mathcal{P}_R$ is defined as:
$$\sigma_g = \frac{|\{e \in E : \mathcal{P}_R(e) = 1\}|}{|E|}$$
Let $\mathcal{N}_m(q_v)$ denote the $m$-metric neighborhood around query vector $q_v$, defined as the $m$ nearest neighbors in $\mathcal{V}$ under distance metric $\mathcal{D}$:
$$\mathcal{N}_m(q_v) = \{v_1, v_2, \dots, v_m\} \subset \mathcal{V}$$
The **Local Selectivity** $\sigma_l(q_v, m)$ of predicate $\mathcal{P}_R$ in the metric neighborhood of $q_v$ is:
$$\sigma_l(q_v, m) = \frac{|\{v \in \mathcal{N}_m(q_v) : \mathcal{P}_R(v) = 1\}|}{m}$$
Because relational attributes and embedding vectors are frequently correlated in real-world phenomena (e.g., vehicle fault severity correlates with maintenance embedding clusters), $\sigma_l(q_v, m)$ can diverge substantially from $\sigma_g$:
$$\mathbb{E}[|\sigma_l(q_v, m) - \sigma_g|] > 0$$

To quantify the interaction between graph structure and metric distance, we define **Graph-Local Selectivity (GLS)**:
$$\text{GLS}(q_v, \mathcal{P}_R) = \frac{\sigma_l(q_v, m) - \sigma_g}{\max(\sigma_g, 1 - \sigma_g)}$$
- $\text{GLS} \in [-1.0, 1.0]$.
- When $\text{GLS} \approx 0$, relational satisfaction is distributed independently of vector proximity.
- When $\text{GLS} > 0$, valid entities are densely clustered near query $q_v$ (a local target oasis).
- When $\text{GLS} \ll 0$, valid entities are sparse near query $q_v$, even if global selectivity $\sigma_g$ is relatively permissive.

---

### 3.3 Strategy Space for Filtered Vector Search
Given query $\mathcal{Q}$, the engine selects among three distinct physical execution strategies:
1. **Strategy A: SIMD Pre-filtering**:
   - The columnar engine evaluates $\mathcal{P}_R$ across all records using vectorized zone-map-skipping SIMD scans, producing a bitset of valid entity IDs.
   - Exact distance evaluations are computed over the surviving subset.
   - Cost: $\mathcal{O}(c_{scan} \cdot N \cdot |\text{cols}(P)| + \sigma_g \cdot N \cdot c_{dist})$.
   - Advantageous when global selectivity is restrictive ($\sigma_g < 0.02$).
2. **Strategy B: Factorized Native Traversal-Join**:
   - Query execution navigates the HNSW vector proximity graph or CSR graph directly.
   - At each visited node during index traversal, relational predicate $\mathcal{P}_R$ is evaluated inline using pinned buffer frames.
   - Cost: $\mathcal{O}(C_{traverse} + \frac{M \cdot ef_{search}}{\max(\sigma_l, 0.01)} \cdot c_{dist} + c_{pred} \cdot V_{visited})$.
   - Advantageous when local selectivity is permissive ($\sigma_l > 0.10, \text{GLS} \ge 0$).
3. **Strategy C: Adaptive Local Navigation**:
   - When the search encounters a metric void ($\text{GLS} < -0.5$), standard greedy HNSW routing can stall because valid nodes are unreachable.
   - Strategy C widens beam search width ($ef \leftarrow ef \times 2$) and executes blind 2-hop graph hops to bypass non-valid topological dead ends.
   - Advantageous in negative correlation void regimes ($\sigma_g \ge 0.05, \sigma_l \to 0, \text{GLS} < -0.3$).

---

### 3.4 Research Hypotheses & Status

#### Hypothesis H1: Planner Regret in the Unhappy Middle
- *Hypothesis*: In the unhappy middle regime ($\sigma_g \approx 0.05$), an adaptive planner utilizing local selectivity $\hat{\sigma}_l$ will achieve higher execution speed than static heuristic thresholding ($\sigma_g < 5\%$), bounding planner regret to $< 1.5\text{x}$ of an empirical oracle at $\sigma_g = 0.05$.
- *Status*: **Supported at $\sigma_g = 0.05$; Partially Supported across the full grid**.  
  *Evidence*: At $\sigma_g = 0.05$, ALQP achieves a measured $1.22\text{x}–2.73\text{x}$ speedup (mean: $2.26\text{x}$), with ALQP regret bounded between $1.21\text{x}–1.50\text{x}$ (mean: $1.34\text{x}$) compared to static regret of $1.68\text{x}–3.81\text{x}$ (mean: $3.05\text{x}$) [src: results/rq1_alqp_comparison.csv]. Across the full 48-cell grid, Full ALQP delivers a median regret of $1.34\text{x}$ vs. $1.79\text{x}$ for static heuristics, but its overall mean regret ($3.68\text{x}$) is approximately equal to static thresholding ($3.78\text{x}$) because probing adds overhead in simple, non-boundary regimes [src: results/gap_alqp_ablation.json].

#### Hypothesis H2: Micro-Prober Accuracy and Overhead Trade-off
- *Hypothesis*: Reservoir micro-probing of $m=32$ graph neighbors can estimate local selectivity with mean $q$-error $\le 3.5$ while consuming $< 5\%$ of total query execution latency.
- *Status*: **Supported**.  
  *Evidence*: At $m=32$, the micro-prober achieves a mean $q$-error of $3.02$ with an average probe latency of $0.260\text{ ms}$, representing $3.76\%$ of the total query execution budget ($6.621\text{ ms}$) [src: results/rq2_ecqo_microprobe.json].

#### Hypothesis H3: Vector Ingestion and LSM Compaction Stability
- *Hypothesis*: An LSM-backed vector tree will sustain continuous ingestion, and background compaction will consolidate fragmented segments and reclaim tombstones, improving p50 query latency by $> 40\%$ without significant recall loss.
- *Status*: **Supported**.  
  *Evidence*: Compaction merged 8 segments into 1, pruned 370 tombstones, and dropped p50 query latency from $10.837\text{ ms} \to 5.309\text{ ms}$ (a $51.0\%$ reduction, $2.04\text{x}$ speedup) while maintaining recall at $0.995$ [src: results/rq3_hnsw_lsm_streaming.json].

#### Hypothesis H4: Architectural Benefits of Unified Storage
- *Hypothesis*: Unifying relational, graph, and vector storage under a single 64-bit address space, single buffer manager, and zero-copy views will eliminate candidate serialization and achieve faster execution than an equivalent decoupled multi-process architecture.
- *Status*: **Partially Supported (Supported only at larger candidate scales on local simulation)**.  
  *Evidence*: On our in-process benchmark comparing Akasic-Hybrid to SQLite with simulated socket serialization, Unified Akasic delivered a modest $1.05\text{x}$ speedup at $N=3,000$ ($25.50\text{ ms}$ vs $26.81\text{ ms}$), eliminating $7,631\text{ bytes}$ of serialization [src: results/rq4_unified_vs_decoupled.csv]. However, at smaller scales ($N \le 2,000$), Unified Akasic was slower than the in-process SQLite baseline ($0.88\text{x}$ at $N=500$, $0.87\text{x}$ at $N=1,000$, $0.84\text{x}$ at $N=2,000$) due to Python coordination overhead.

#### Hypothesis H5: Declarative Recall Calibration
- *Hypothesis*: Dynamically sizing HNSW expansion parameters via monotonic calibrated functions will satisfy requested recall targets ($r^* \in [0.70, 0.98]$) while saving $> 40\%$ of distance computations compared to a fixed default ($ef=50$).
- *Status*: **Partially Supported**.  
  *Evidence*: Target recall was satisfied in $100\%$ of benchmark queries ($r^*=0.70 \implies 0.944$, $r^*=0.95 \implies 0.984$), saving $43.7\%$ of distance evaluations at $r^*=0.95$ and $61.6\%$ at $r^*=0.70$ compared to $ef=50$ [src: results/rq5_declarative_recall.csv]. However, the achieved recall was substantially higher than requested at low targets (e.g., $0.944$ achieved at $r^*=0.70$), indicating that the formula is conservative and does not tightly track loose recall constraints on easy synthetic data.

---

## SECTION 4: RELATED WORK & COMPARATIVE ANALYSIS

### 4.1 Filtered Vector Search (FVS)
Filtered vector search has emerged as a major focus in vector database systems:
- **Index-Directed and Hybrid Filtering**: **NaviX** [Zhang et al., 2024] unifies navigation and indexing for filtered approximate nearest neighbor search by constructing composite graph structures. **SIEVE** [2024] builds subgraph-based proximity indexes tailored to specific filter predicates. **iFVS** [2024] proposes in-memory filtered vector indexing to optimize high-dimensional vector search under arbitrary attributes. **Exqutor** [2024] introduces an efficient query executor that balances relational predicate checks and vector distance evaluations. **Vec-H** [2024] designs hybrid vector-relational indexing structures.
- **Relational Vector Extensions**: **pgvector** implements IVFFlat and HNSW indexing within PostgreSQL heap tables. While convenient, vector queries in pgvector rely on standard relational plan nodes and do not dynamically sample local metric neighborhood density.
- **Commercial Vector Stores**: Systems like **Milvus** [Wang et al., 2021] and **Qdrant** implement pre-filtering via bitsets and post-filtering via iterative graph expansion. However, they rely on coarse global selectivity thresholds, which can perform suboptimally in spatially correlated distributions.

---

### 4.2 Multi-Model Database Engines & Joint Retrieval
The intersection of relational data, graphs, and vectors has motivated new multi-model systems:
- **Joint Analytics**: **DARTH / VADER** [2024] explores holistic query execution across relational and vector representations. **JAG** [2024] introduces unified analytics over property graphs and high-dimensional vectors, enabling structural and semantic queries. **RaG-Tree** [2024] investigates hybrid spatial-vector indexing for Retrieval-Augmented Generation workloads.
- **Graph Engines**: **Kùzu** [2023] is an in-memory property graph management system implementing worst-case optimal join algorithms for graph pattern queries.
- **Integrated Storage Systems**: **VBase** [Yu et al., 2023] unifies relational and vector storage using an index-directed search algorithm. Akasic-Hybrid differs by integrating a tripartite columnar, CSR graph, and HNSW-LSM substrate with an adaptive learned query planner that explicitly probes local neighborhood density.

---

### 4.3 Streaming Vector Indexing & LSM Architectures
Supporting streaming updates in proximity graphs is a known challenge:
- **DiskANN & FreshDiskANN**: **DiskANN** [Jayaram Subramanya et al., 2019] demonstrates fast billion-point nearest neighbor search on a single node. **FreshDiskANN** [Singh et al., 2021] extends DiskANN to streaming similarity search by maintaining an in-memory dynamic graph alongside an immutable disk index.
- **LSM Vector Storage**: **LSM-VEC** [2024] structures vector storage using LSM-tree principles to absorb high-frequency vector writes. Akasic-Hybrid adopts a similar MemTable and immutable segment design, combining background merge-compaction with tombstone reclamation for multi-modal entities.

---

### 4.4 Learned Query Optimization & Cardinality Estimation
Learned query optimization has advanced significantly in relational systems:
- **Learned Optimizers**: **Neo** [Marcus et al., 2019] and **ReJOIN** use reinforcement learning to learn join orders from execution feedback. **Balsa** [Yang et al., 2022] learns relational query optimization without human expert demonstrations. **Bao** [Marcus et al., 2021] provides practical learned query optimization using tree convolutional neural networks to guide operational DBMS optimizers.
- **Learned Cardinality**: **NeuroCard** [Yang et al., 2020] uses deep autoregressive models for multi-table cardinality estimation.
- **Akasic-Hybrid's Approach**: Unlike deep learning models with inference latencies of tens of milliseconds, Akasic-Hybrid uses fast graph micro-probing ($0.26\text{ ms}$) and a lightweight decision tree ($0.0989\text{ ms}$) to keep planning overhead within sub-millisecond budgets.

---

### 4.5 Architectural Comparison Matrix

| Architectural Dimension | PostgreSQL + pgvector | Milvus + PostgreSQL (Decoupled) | Neo4j (Graph + Vector) | Akasic-Hybrid (This Prototype) |
|:---|:---:|:---:|:---:|:---:|
| **Storage Architecture** | Tuple-based Heap Pages | Decoupled Multi-Process | Java Object Graph | **Tripartite (Columnar + CSR + HNSW-LSM)** |
| **Entity Addressing** | CTID / Heterogeneous IDs | Disjoint ID Spaces | 64-bit Internal Node IDs | **Unified 64-bit (`table_id:16 \| offset:48`)** |
| **Transaction Domain** | Single RDBMS WAL | Multiple Independent Stores | Single Graph Transaction | **Single WAL / MVCC Snapshot Isolation** |
| **Filtered Vector Search** | Static Planner Rules | Static 5% Global Selectivity | Post-filter / Decoupled | **Adaptive Learned Query Planner (ALQP)** |
| **Local Selectivity Probing**| None | None | None | **ECQO Micro-Prober ($m=32$)** |
| **Correlated Metric Handling**| Prone to plan regression | Unhappy middle regression | Traversal stall | **Adaptive Local Navigation (Strategy C)** |
| **Declarative Recall** | Manual `ef_search` | Manual `ef_search` | Manual configuration | **Declarative `WITH RECALL r*` Interface** |
| **Graph Traversal Substrate**| Relational recursive CTE | External Neo4j instance | Pointer Adjacency Lists | **Contiguous CSR Arrays** |
| **Multi-Way Joins** | Pairwise Binary Joins | External Application Joins | Binary Hash / Index Joins | **Leapfrog Triejoin (WCO)** |
| **Buffer Management** | PostgreSQL Shared Buffers | Disjoint Process Memory | JVM Heap / Pagecache | **8 KB Frames, Clock-Sweep Eviction** |
| **Implementation Language** | C Extension | C++ / Go / Python | Java | **Python 3.12 / Numba SIMD JIT** |

---

## SECTION 5: SYSTEM DESIGN AND ARCHITECTURE

### 5.1 Architectural Overview
The architecture of Akasic-Hybrid is organized into four layers: Physical Storage Substrate, Buffer & Transaction Management, Execution Engine, and the Adaptive Learned Query Planner [src: Section 5.1, docs/figures/architecture.png].

```
+-----------------------------------------------------------------------------------+
|                        UNIFIED QUERY INTERFACE & API                              |
|           SQL / Cypher Hybrid Parser  |  FastAPI HTTP REST Engine                 |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|                     ADAPTIVE LEARNED QUERY PLANNER (ALQP)                         |
|   +-----------------------+  +--------------------+  +------------------------+   |
|   | Analytical Cost Model |  | ECQO Micro-Prober  |  | Decision Tree Router   |   |
|   |  (DCE Base Units)     |  |  (m=32, tau=1.0ms) |  |  (Strategies A, B, C)  |   |
|   +-----------------------+  +--------------------+  +------------------------+   |
|                           |  Declarative Recall   |                               |
|                           |  Predictor: ef(r*)    |                               |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|                            UNIFIED EXECUTION ENGINE                               |
|   +-----------------------+  +--------------------+  +------------------------+   |
|   | SIMD Columnar Scan    |  | Factorized Join    |  | Leapfrog Triejoin      |   |
|   |  (Zone-Map Skipping)  |  |  (Native Traversal)|  |  (WCO Triangle Match) |   |
|   +-----------------------+  +--------------------+  +------------------------+   |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|                 BUFFER POOL, MVCC & TRANSACTION COORDINATOR                       |
|   +---------------------------------------------------------------------------+   |
|   | 8 KB Page Frame Buffer Manager (Clock-Sweep Eviction, Zero-Copy Views)    |   |
|   +---------------------------------------------------------------------------+   |
|   | Unified Write-Ahead Log (WAL)  |  Two-Pass Redo Recovery  |  Snapshot MVCC |   |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|                            TRIPARTITE STORAGE SUBSTRATE                           |
|   +-----------------------+  +--------------------+  +------------------------+   |
|   | Relational Store      |  | Graph CSR Store    |  | Vector HNSW-LSM Store  |   |
|   | - Columnar Arrays     |  | - Flat Edge Array  |  | - MemTable Buffer      |   |
|   | - Min-Max Zone Maps   |  | - Row Offsets      |  | - Immutable Segments   |   |
|   | - SIMD Bitmasks       |  | - Forward/Reverse  |  | - Merge Compaction     |   |
+-----------------------------------------------------------------------------------+
|                     UNIFIED 64-BIT ENTITY ID: [ table_id:16 | offset:48 ]         |
+-----------------------------------------------------------------------------------+
```

---

### 5.2 Unified 64-Bit Entity Addressing Scheme
In decoupled architectures, entity cross-referencing requires secondary dictionary lookups (mapping a relational UUID string to an internal graph NodeID and a vector ID).

Akasic-Hybrid uses a **composite 64-bit entity address space** across all storage subsystems:
```
+-----------------------------------+-----------------------------------------------+
|     table_id (Bits 63..48)        |            row_offset (Bits 47..0)            |
|            16 Bits                |                    48 Bits                    |
|    (Up to 65,536 Tables/Types)    |         (Up to 281 Trillion Entities)         |
+-----------------------------------+-----------------------------------------------+
```
- **Bitwise Decomposition**:
  $$\text{table\_id}(e) = e \gg 48$$
  $$\text{row\_offset}(e) = e \ \& \ ((1 \ll 48) - 1)$$
- **Direct Resolution**: Given entity ID $e$, the storage coordinator determines the originating table catalog in $\mathcal{O}(1)$ time via bit-shift, and indexes the corresponding columnar array, graph offset, or vector segment at `row_offset` [src: akasic/catalog/entity_id.py].

---

### 5.3 Columnar Relational Store with Zone Maps
The relational subsystem stores attributes in column-major order:
1. **Typed Column Buffers**: Contiguous NumPy arrays corresponding to schema data types (`FLOAT32`, `INT64`, `VARCHAR`, `TIMESTAMP`).
2. **Null Bitmaps**: Packed bit arrays representing nullness.
3. **Zone Maps**: For every page block (default: 1,024 rows), the minimum and maximum values $[\min(C), \max(C)]$ are recorded during data ingestion.
4. **Vectorized Scan**: Relational queries evaluate predicates by first inspecting zone maps. Blocks where the predicate is unsatisfiable are skipped. For surviving blocks, vectorized comparison kernels evaluate the condition across the column slice [src: akasic/storage/relational/store.py].

---

### 5.4 Compressed Sparse Row (CSR) Graph Store
Graph edges are maintained in static CSR buffers:
- **`row_offsets`**: Array of length $|V|+1$ marking edge index ranges.
- **`dst_nodes`**: Array of length $|E|$ storing target entity IDs.
- **`edge_weights`**: Contiguous array storing traversal weights (e.g., physical road distance in km).
- **Reverse CSR**: A transposed CSR index (`rev_row_offsets`, `rev_dst_nodes`) is maintained simultaneously for upstream graph reachability queries [src: akasic/storage/graph/csr.py].

---

### 5.5 HNSW-LSM Vector Store
Vector storage uses an LSM architecture to handle mutable ingestion:
- **MemTable Buffer**: Ingested vectors are buffered in an in-memory array of capacity $L_0 = 1,000$. Brute-force SIMD search over the MemTable ensures immediate visibility of newly inserted vectors.
- **Immutable HNSW Segments**: When the MemTable fills, an immutable HNSW graph segment is built using parameters $M=16, ef_{construction}=100$.
- **Compaction**: When the number of immutable segments exceeds threshold $T=4$, a background merge-compaction pass consolidates segments into a single segment. Tombstones are physically pruned. In our benchmark, compaction pruned 370 tombstones and merged 8 segments into 1, reducing p50 search latency from $10.837\text{ ms} \to 5.309\text{ ms}$ [src: results/rq3_hnsw_lsm_streaming.json].

---

### 5.6 Buffer Manager Implementation
The buffer manager is implemented in `akasic/storage/buffer_manager/pool.py`:
- **Page Size**: Standard 8,192 bytes (8 KB per frame).
- **Frame Pool**: Default allocation of 512 frames (4 MB pool).
- **Clock-Sweep (Second-Chance) Eviction**: Uses a clock hand iterating over frames. If a frame has `pin_count == 0`, its `ref_bit` is examined: if `ref_bit == True`, it is cleared to `False`; if `ref_bit == False`, the frame is selected as the eviction victim. If dirty, the frame data is flushed to `page_{id}.bin` on disk.
- **Zero-Copy Views**: `get_float32_view()` exposes direct `np.frombuffer` views over pinned frame bytes. In benchmarking mode, setting `copy_mode=True` forces an explicit copy to isolate the memory copy overhead. In our microbenchmark of 15,000 accesses, zero-copy pinning achieved $86.00\text{ ms}$ versus $91.65\text{ ms}$ in copy mode ($1.07\text{x}$ speedup, eliminating $6.6\%$ copy overhead) [src: results/ablation_zerocopy.csv].

---

### 5.7 WAL and Crash Recovery Implementation
The logging and recovery implementation in `akasic/storage/wal/`:
- **WAL Record Schema**: Each record in `akasic.wal` is serialized as:
  $$\langle \text{lsn}, \text{txn\_id}, \text{op\_type}, \text{entity\_id}, \text{store\_tag}, \text{payload}, \text{commit\_ts}, \text{crc32} \rangle$$
  where `op_type` includes `BEGIN`, `COMMIT`, `ABORT`, `CHECKPOINT`, `INSERT_REL`, `UPDATE_REL`, `DELETE_REL`, `INSERT_EDGE`, `INSERT_VEC`, and `DELETE_VEC`.
- **Fsync Policy**: The log file is flushed and fsynced on `COMMIT` and `CHECKPOINT` operations.
- **Two-Pass Recovery**:
  1. *Analysis Pass*: Scans the WAL forward from `from_checkpoint_lsn` to collect all `txn_id`s that executed a `COMMIT`.
  2. *Redo Pass*: Replays committed records into fresh in-memory stores. For `INSERT_REL`, if the entity already exists in the table store, the replay catches `IntegrityError` to ensure idempotent replay without failure.
  3. *Uncommitted Transactions*: Discarded during the redo pass. Because uncommitted operations are not written to disk checkpoint pages prior to commit, no undo pass or Compensation Log Records (CLRs) are needed.

---

### 5.8 Execution Algorithms

#### Algorithm 1: SIMD Columnar Scan with Zone Map Skipping
```
Algorithm 1: SIMD_ZoneMap_Scan
Input: Column C, Predicate P = (op, theta), BlockSize B
Output: Bitset of matching row offsets M

1: M <- InitializeEmptyBitset(Length(C))
2: num_blocks <- ceil(Length(C) / B)
3: for b <- 0 to num_blocks - 1 do
4:     start_idx <- b * B
5:     end_idx <- min((b + 1) * B, Length(C))
6:     [min_val, max_val] <- GetZoneMap(C, b)
7:     
8:     // Check data skipping condition
9:     if op = "<" and min_val >= theta then
10:        continue // Skip entire block
11:    if op = ">" and max_val <= theta then
12:        continue // Skip entire block
13:    if op = "=" and (theta < min_val or theta > max_val) then
14:        continue // Skip entire block
15:        
16:    // SIMD Vectorized Evaluation over surviving block
17:    block_slice <- C[start_idx : end_idx]
18:    mask <- SIMD_Compare(block_slice, op, theta)
19:    SetBits(M, start_idx, mask)
20: end for
21: return M
```

#### Algorithm 2: Factorized Traversal-Join Operator
```
Algorithm 2: Factorized_Traversal_Join
Input: Start Entity e_start, Graph G=(V,E), VectorTree VT, Query q_v, MaxHops H, TopK k
Output: Ranked list of matched entities with similarity scores

1: Visited <- EmptySet()
2: Queue <- PriorityQueue() // (distance_to_q, entity_id, hop_count)
3: Results <- PriorityQueue() // Top-k results
4: 
5: root_dist <- ComputeDistance(q_v, VT.GetVector(e_start))
6: Queue.Push((root_dist, e_start, 0))
7: Visited.Add(e_start)
8: 
9: while not Queue.IsEmpty() do
10:    (dist, curr_entity, hops) <- Queue.PopMin()
11:    
12:    if EvaluateRelationalPredicate(curr_entity) then
13:        Results.Push((dist, curr_entity))
14:        if Results.Size() > k then
15:            Results.PopWorst()
16:        end if
17:    end if
18:    
19:    if hops < H then
20:        for neighbor in G.GetNeighbors(curr_entity) do
21:            if neighbor not in Visited then
22:                Visited.Add(neighbor)
23:                v_neighbor <- PinVectorBuffer(neighbor)
24:                d_neighbor <- ComputeDistance(q_v, v_neighbor)
25:                UnpinVectorBuffer(neighbor)
26:                Queue.Push((d_neighbor, neighbor, hops + 1))
27:            end if
28:        end for
29:    end if
30: end while
31: return Results.SortedList()
```

#### Algorithm 3: Leapfrog Triejoin for Subgraph Patterns
```
Algorithm 3: Leapfrog_Triejoin
Input: Relations R_1, R_2, ..., R_m over shared variable set (x_1, x_2, ..., x_n)
Output: Enumerated join tuples satisfying all relations

1: Procedure LeapfrogJoin(depth):
2:     if depth > n then
3:         OutputTuple(CurrentBinding(x_1, ..., x_n))
4:         return
5:     end if
6:     
7:     var <- x_depth
8:     Iterators <- GetActiveTrieIterators(var, depth)
9:     LeapfrogInit(Iterators)
10:    
11:    while not AtEnd(Iterators) do
12:        p <- MaxKey(Iterators)
13:        all_equal <- true
14:        
15:        for iter in Iterators do
16:            iter.Seek(p)
17:            if iter.AtEnd() then return end if
18:            if iter.Key() != p then
19:                all_equal <- false
20:                break
21:            end if
22:        end for
23:        
24:        if all_equal then
25:            BindVariable(var, p)
26:            LeapfrogJoin(depth + 1)
27:            Iterators[0].Next()
28:        end if
29:    end while
```


---

## SECTION 6: THE ADAPTIVE LEARNED QUERY PLANNER (ALQP)

### 6.1 ALQP Architectural Overview
The Adaptive Learned Query Planner (ALQP) coordinates multi-modal query execution by replacing static global selectivity rules with data-driven execution routing [src: Section 6.1, docs/figures/architecture.png]. ALQP operates through three components:
1. **Analytical Cost Model**: Evaluates execution cost in Distance Computation Equivalents (DCE) calibrated to host CPU micro-architectural coefficients ($c_{scan}, c_{pred}, c_{dist}$).
2. **Empirical Cardinality Query Optimization (ECQO) Micro-Prober**: Performs a fast, bounded reservoir walk ($m=32, \tau=1.0\text{ ms}$) around the query vector’s metric neighborhood to measure empirical local selectivity $\hat{\sigma}_l$ and Graph-Local Selectivity (GLS) in $0.26\text{ ms}$ [src: results/rq2_ecqo_microprobe.json].
3. **Decision Tree Strategy Router**: A compiled decision-tree classifier that maps topological, hardware, and selectivity features to an execution strategy ($\mathcal{S} \in \{A, B, C\}$) with an inference latency of $0.0989\text{ ms}$ (p50) [src: results/gap_router_evaluation.json].

---

### 6.2 Analytical Hardware-Calibrated Cost Model (DCE)
Evaluating query cost across heterogeneous operators (columnar scans, graph hops, vector distance calculations) is challenging because operators stress different physical hardware subsystems.

ALQP uses **Distance Computation Equivalents (DCE)** as a normalized cost currency:
- **Base Unit ($c_{dist} = 1.0$)**: The CPU time required to evaluate a single 64-dimensional floating-point vector distance (Cosine or Euclidean $\ell_2$) using Numba-compiled AVX SIMD kernels ($t_{one\_dist} \approx 0.005\text{ ms}$ on our test platform).
- **Scanning Coefficient ($c_{scan}$)**: The relative cost of scanning one columnar attribute value versus one vector distance evaluation:
  $$c_{scan} = \frac{t_{one\_scan}}{t_{one\_dist}} \approx 0.005$$
- **Predicate Evaluation Coefficient ($c_{pred}$)**: The relative cost of evaluating a relational comparison predicate on a materialized value:
  $$c_{pred} = \frac{t_{one\_pred}}{t_{one\_dist}} \approx 0.015$$

#### Strategy Cost Formulations
1. **Strategy A (SIMD Pre-filtering)**:
   $$\text{Cost}_A(N, \sigma_g, |\text{cols}(P)|) = c_{scan} \cdot N \cdot |\text{cols}(P)| + c_{dist} \cdot \max(1, \lfloor \sigma_g \cdot N \rfloor)$$
   - When $\sigma_g \to 0$, distance computations approach zero, making Strategy A efficient.
   - When $\sigma_g \ge 0.05$, the second term scales linearly with dataset size $N$.

2. **Strategy B (Factorized Native Traversal-Join)**:
   $$\text{Cost}_B(N, \hat{\sigma}_l, k, M, ef) = C_{traverse} + C_{bottom}(\hat{\sigma}_l) + c_{pred} \cdot C_{bottom}(\hat{\sigma}_l)$$
   where:
   $$C_{traverse} = \frac{M}{2} \cdot 2 \cdot L_{max}$$
   $$C_{bottom}(\hat{\sigma}_l) = \min\left(N, \frac{M \cdot ef}{\max(\hat{\sigma}_l, 0.01)}\right)$$
   - When $\hat{\sigma}_l$ is high ($\hat{\sigma}_l \ge 0.20$), $C_{bottom}$ is small, and Strategy B traverses a small fraction of the vector graph.
   - When $\hat{\sigma}_l \to 0$, $C_{bottom} \to N$, approaching an exhaustive walk.

3. **Strategy C (Adaptive Local Navigation)**:
   $$\text{Cost}_C(N, \hat{\sigma}_l, \text{GLS}, k, M, ef) = C_{traverse} + C_{bottom}' + 1.2 \cdot c_{pred} \cdot C_{bottom}'$$
   where:
   $$C_{bottom}' = \begin{cases} 
   \min\left(N, \frac{M \cdot ef}{\max(\hat{\sigma}_l, 0.01)}\right) \cdot 1.15, & \text{if } \text{GLS} \ge -0.5 \\
   \min\left(N, 1.25 M \cdot ef \cdot (1.0 + 0.25 |\text{GLS}|)\right), & \text{if } \text{GLS} < -0.5 
   \end{cases}$$
   - Strategy C accounts for blind 2-hop navigation to step across disconnected graph voids.

---

### 6.3 Empirical Cardinality Query Optimization (ECQO) Micro-Prober
To avoid relying solely on static global selectivity $\sigma_g$, ALQP integrates the **ECQO Micro-Prober**:
- **Reservoir Walk**: Starting from the default HNSW entry point $v_0$ (or the query’s spatial-topological centroid), the prober executes a bounded, non-backtracking random walk of $m$ steps across proximity graph links.
- **Probe Sample Size ($m=32$)**: As evaluated in Section 11.2, $m=32$ provides an effective trade-off between estimation accuracy (mean $q$-error $= 3.02$, median $q$-error $= 2.29$) and probing overhead ($0.260\text{ ms}$, representing $3.76\%$ of query execution time) [src: results/rq2_ecqo_microprobe.json].
- **Local Metrics Computation**:
  $$\hat{\sigma}_l = \frac{1}{m} \sum_{i=1}^m \mathcal{P}_R(v_i)$$
  $$\text{CI}_{95}(\hat{\sigma}_l) = 1.96 \sqrt{\frac{\hat{\sigma}_l (1 - \hat{\sigma}_l)}{m}}$$
  $$\text{GLS} = \frac{\hat{\sigma}_l - \sigma_g}{\max(\sigma_g, 1 - \sigma_g)}$$
- **Time-Box Budget ($\tau = 1.0\text{ ms}$)**: If the micro-probe exceeds $1.0\text{ ms}$, the prober aborts and falls back to Strategy A to prevent tail-latency inflation.

---

### 6.4 Decision Tree Strategy Router
While the analytical cost model provides baseline rankings, physical hardware introduces non-linear effects (cache saturation, memory bus throttling). To account for these interactions, ALQP uses a **decision tree strategy router** [src: akasic/planner/gbdt/router.py]:
- **Input Feature Vector ($\mathbf{x} \in \mathbb{R}^{12}$)**:
  1. `sigma_l_hat`: Empirical local selectivity from ECQO prober.
  2. `ci_width`: Width of the 95% confidence interval of $\hat{\sigma}_l$.
  3. `gls`: Measured Graph-Local Selectivity.
  4. `sigma_g`: Global relational selectivity from zone map histograms.
  5. `num_pred_cols`: Number of referenced relational columns in predicate $\mathcal{P}_R$.
  6. `k`: Number of requested nearest neighbors.
  7. `target_recall`: Requested declarative recall $r^*$.
  8. `graph_hops`: Maximum structural graph hop constraint $H$.
  9. `est_fanout`: Average vertex out-degree in structural CSR graph.
  10. `l3_saturation`: Hardware telemetry proxy for cache pressure.
  11. `mem_bandwidth`: Estimated memory bandwidth indicator.
  12. `buffer_hit_rate`: Moving average buffer pool hit rate.
- **Model Topology**: Depth-5 decision tree with 16 leaves and 31 total nodes, trained over 840 empirical execution configurations [src: results/gap_router_evaluation.json].
- **Inference Latency**: The compiled tree executes in **$0.0989\text{ ms}$** (p50), adding negligible overhead to the planning phase.
- **Empirical Accuracy & Feature Importance**:
  - Test set classification accuracy: **$97.02\%$** (train accuracy: $99.26\%$) [src: results/gap_router_evaluation.json].
  - Top feature contributions: $\hat{\sigma}_l$ accounts for $40.31\%$ of split importance, $\sigma_g$ accounts for $31.87\%$, and GLS accounts for $26.77\%$. Together, local and global selectivity explain **$98.95\%$** of all routing decisions.

---

### 6.5 Declarative Recall Model: `WITH RECALL r*`
Akasic-Hybrid supports a declarative recall interface:
$$\mathcal{Q} = \dots \quad \text{WITH RECALL } r^* \quad (r^* \in [0.70, 0.98])$$
- **Mathematical Sizing Formulation**:
  The engine computes:
  $$ef(r^*) = \max\left(k, \left\lceil -M \cdot \ln(1 - r^*) \right\rceil\right)$$
- **Measured Tuning & Inherent Conservatism**:
  - For $r^* = 0.70$: $ef = 23$, saving **$61.6\%$** of distance evaluations over a fixed baseline of $ef=50$ ($557.8$ vs $1451.7$ evaluations) with execution latency of $1.777\text{ ms}$ vs $5.602\text{ ms}$ ($3.15\text{x}$ speedup) [src: results/rq5_declarative_recall.csv].
  - For $r^* = 0.95$: $ef = 42$, saving **$43.7\%$** of distance evaluations ($817.8$ vs $1451.7$ evaluations) with latency of $2.795\text{ ms}$ vs $5.616\text{ ms}$ ($2.01\text{x}$ speedup) [src: results/rq5_declarative_recall.csv].
  - **Identified Limitation**: In all test cases, the achieved recall ($0.944$ at $r^*=0.70$, $0.984$ at $r^*=0.95$) significantly exceeded the target. This indicates that the analytical formula is conservative on easy synthetic datasets, exploring more nodes than strictly necessary for loose recall targets.

---

### 6.6 Planner Algorithms

#### Algorithm 4: ECQO Micro-Probing Algorithm
```
Algorithm 4: ECQO_Micro_Probe
Input: HNSW Graph G_vec, Relational Store RS, Predicate P, Sample Size m, Timeout tau
Output: Local selectivity sigma_l_hat, Confidence Interval ci_width, GLS

1: t_start <- CurrentTime()
2: visited <- EmptySet()
3: matches <- 0
4: curr_node <- G_vec.GetEntryPoint()
5: 
6: for step <- 1 to m do
7:     if CurrentTime() - t_start > tau then
8:         break // Time-box abort
9:     end if
10:    
11:    visited.Add(curr_node)
12:    if RS.EvaluatePredicate(curr_node, P) then
13:        matches <- matches + 1
14:    end if
15:    
16:    neighbors <- G_vec.GetNeighbors(curr_node)
17:    unvisited <- [n for n in neighbors if n not in visited]
18:    if Length(unvisited) = 0 then
19:        curr_node <- RandomSample(G_vec.GetAllNodes())
20:    else
21:        curr_node <- RandomChoice(unvisited)
22:    end if
23: end for
24: 
25: actual_m <- max(1, Length(visited))
26: sigma_l_hat <- matches / actual_m
27: ci_width <- 1.96 * sqrt((sigma_l_hat * (1.0 - sigma_l_hat)) / actual_m)
28: sigma_g <- RS.GetGlobalSelectivity(P)
29: gls <- (sigma_l_hat - sigma_g) / max(sigma_g, 1.0 - sigma_g)
30: return (sigma_l_hat, ci_width, gls)
```

#### Algorithm 5: ALQP Query Planning
```
Algorithm 5: ALQP_Plan_Query
Input: Query Q = (q_v, k, P_R, P_G, r*), Catalog Cat, BufferManager BM
Output: Physical Execution Plan Plan*

1: // 1. Retrieve Global Statistics
2: sigma_g <- Cat.GetTable(P_R.table).EstimateGlobalSelectivity(P_R)
3: 
4: // 2. Compute Declarative Recall Parameter
5: M <- Cat.GetVectorIndex().GetM()
6: ef_target <- max(k, ceil(-M * ln(1.0 - r*)))
7: 
8: // 3. Execute ECQO Micro-Probe
9: (sigma_l_hat, ci_width, gls) <- ECQO_Micro_Probe(Cat.GetVectorIndex(), Cat.GetRelationalStore(), P_R, m=32, tau=1.0)
10: 
11: // 4. Analytical Cost Evaluation (DCE)
12: cost_A <- CostModel.EstimateCostA(Cat.TotalRows, Length(P_R.columns), sigma_g, k)
13: cost_B <- CostModel.EstimateCostB(Cat.TotalRows, sigma_l_hat, k, M, ef_target)
14: cost_C <- CostModel.EstimateCostC(Cat.TotalRows, sigma_l_hat, gls, k, M, ef_target)
15: 
16: // 5. Decision Tree Feature Vector Assembly
17: features <- [sigma_l_hat, ci_width, gls, sigma_g, Length(P_R.columns), k, r*, P_G.hops, Cat.AvgFanout, BM.L3Saturation, BM.Bandwidth, BM.HitRate]
18: selected_strategy <- DecisionTreeRouter.Predict(features)
19: 
20: // 6. Fallback verification against analytical bounds
21: if selected_strategy = "B" and sigma_l_hat < 0.01 then
22:     selected_strategy <- "A" // Safety fallback to pre-filtering
23: end if
24: 
25: Plan* <- AssemblePhysicalPlan(selected_strategy, ef_target, P_R, P_G, q_v, k)
26: return Plan*
```

#### Algorithm 6: Adaptive Local Navigation (Strategy C) Traversal
```
Algorithm 6: Adaptive_Local_Navigation
Input: Query Vector q_v, VectorGraph G, RelationalStore RS, Predicate P, TopK k, ef_search
Output: Top-k matched valid entities

1: candidates <- PriorityQueue() // (distance, node_id)
2: results <- PriorityQueue()    // top-k valid entities
3: visited <- EmptySet()
4: 
5: entry_point <- G.GetEntryPoint()
6: candidates.Push((ComputeDistance(q_v, entry_point), entry_point))
7: visited.Add(entry_point)
8: consecutive_invalid_steps <- 0
9: 
10: while not candidates.IsEmpty() do
11:    (curr_dist, curr_node) <- candidates.PopMin()
12:    
13:    is_valid <- RS.EvaluatePredicate(curr_node, P)
14:    if is_valid then
15:        results.Push((curr_dist, curr_node))
16:        consecutive_invalid_steps <- 0
17:        if results.Size() > k then results.PopWorst() end if
18:    else
19:        consecutive_invalid_steps <- consecutive_invalid_steps + 1
20:    end if
21:    
22:    // Strategy C: Dynamic Void Bypass
23:    if consecutive_invalid_steps > 5 then
24:        two_hop_neighbors <- G.GetTwoHopNeighbors(curr_node)
25:        for n2 in two_hop_neighbors do
26:            if n2 not in visited then
27:                visited.Add(n2)
28:                candidates.Push((ComputeDistance(q_v, n2), n2))
29:            end if
30:        end for
31:        consecutive_invalid_steps <- 0
32:    else
33:        for neighbor in G.GetNeighbors(curr_node) do
34:            if neighbor not in visited then
35:                visited.Add(neighbor)
36:                candidates.Push((ComputeDistance(q_v, neighbor), neighbor))
37:            end if
38:        end for
39:    end if
40:    
41:    if results.Size() = k and curr_dist > results.WorstDistance() then
42:        break
43:    end if
44: end while
45: return results.SortedList()
```

---

## SECTION 7: UNIFIED QUERY LANGUAGE AND API

### 7.1 Unified SQL/Cypher Hybrid Grammar
Akasic-Hybrid integrates SQL attribute filtering and aggregation with Cypher graph path patterns and vector similarity syntax [src: akasic/api/query_parser.py].

The formal grammar (in EBNF notation) is:
```ebnf
HybridQuery     ::= MatchClause? WhereClause? SimilarityClause? RecallClause? ReturnClause OrderClause? LimitClause? ;
MatchClause     ::= "MATCH" PathPattern ( "," PathPattern )* ;
PathPattern     ::= NodePattern ( EdgePattern NodePattern )* ;
NodePattern     ::= "(" Identifier ( ":" Label )? ")" ;
EdgePattern     ::= "-[" Identifier? ( ":" Label )? ( "*" MinHops ".." MaxHops )? "]->" ;
WhereClause     ::= "WHERE" BooleanExpression ;
SimilarityClause::= "SIMILARITY(" VectorField "," QueryVectorLiteral ")" ( ">=" FloatLiteral )? ;
RecallClause    ::= "WITH RECALL" FloatLiteral ;
ReturnClause    ::= "RETURN" Expression ( "," Expression )* ;
OrderClause     ::= "ORDER BY" Expression ( "ASC" | "DESC" )? ;
LimitClause     ::= "LIMIT" IntegerLiteral ;
```

---

### 7.2 Five Worked Query Examples

#### Query 1: Filtered Semantic Search (Relational + Vector)
Find the top-5 maintenance narrative reports semantically similar to a transformer overheating fault query, restricted to high-severity alerts logged during high ambient temperature:
```sql
SELECT r.id, r.narrative, SIMILARITY(r.embedding, $q_thermal) AS sim_score
FROM maintenance_reports r
WHERE r.severity = 'CRITICAL'
  AND r.ambient_temp_celsius > 40.0
WITH RECALL 0.95
ORDER BY sim_score DESC
LIMIT 5;
```

#### Query 2: Structural Graph Reachability with Vector Ranking
Identify available charging substations reachable within 2 road network hops from a stranded vehicle, ranked by semantic compatibility of charger specifications:
```sql
MATCH (v:Vehicle)-[:LOCATED_AT]->(s1:RoadSegment)-[:CONNECTS_TO*1..2]->(s2:RoadSegment)<-[:LOCATED_AT]-(c:ChargingStation)
WHERE v.id = 1042
  AND c.operational_status = 'AVAILABLE'
  AND SIMILARITY(c.spec_embedding, $q_vehicle_spec) >= 0.80
WITH RECALL 0.90
RETURN c.id, c.name, c.available_ports
LIMIT 3;
```

#### Query 3: Multi-Way Graph Traversal with Columnar Zone-Skipping
Identify power transformers feeding charging hubs that are experiencing load margin degradation while serving commercial fleet vehicles:
```sql
MATCH (t:Transformer)-[:FEEDS]->(c:ChargingStation)<-[:PLUGGED_INTO]-(v:Vehicle)
WHERE t.load_margin_pct < 15.0
  AND v.fleet_type = 'HEAVY_COMMERCIAL'
  AND v.soc_pct < 10.0
RETURN t.id, c.id, v.id, t.load_margin_pct
ORDER BY t.load_margin_pct ASC
LIMIT 10;
```

#### Query 4: Spatial-Temporal Window Query with Vector Incident Matching
Find all vehicles operating within a 5 km spatial radius of Downtown Bengaluru during a 15-minute telemetry window that generated battery anomaly embeddings:
```sql
SELECT v.id, v.telemetry_timestamp, SIMILARITY(v.telemetry_vector, $q_anomaly) AS score
FROM vehicle_telemetry v
WHERE MORTON_3D(v.lat, v.lon, v.timestamp) IN SPATIAL_BOX(12.9716, 77.5946, 5.0, 900)
  AND v.cell_temp_celsius > 45.0
WITH RECALL 0.98
ORDER BY score DESC
LIMIT 5;
```

#### Query 5: Cyber-Physical Emergency Reroute Scenario
The full 6-stage predictive safety query combining relational attribute verification, spatial reachability, multi-hop road routing, sliding-window transformer telemetry, semantic vector similarity, and snapshot-isolated ranking:
```sql
MATCH (v:Vehicle)-[:CURRENT_SEGMENT]->(s:RoadSegment)-[:CONNECTS_TO*1..3]->(dest:RoadSegment)<-[:FACING]-(c:ChargingStation)
WHERE v.id = 42
  AND v.soc_pct < 20.0
  AND v.battery_alert = 'TEMP_SPIKE'
  AND c.available_ports > 0
  AND c.transformer_margin_pct > 25.0
  AND SIMILARITY(v.fault_embedding, $q_thermal_runaway) >= 0.85
WITH RECALL 0.95
RETURN c.id, c.name, c.distance_km, SIMILARITY(...) AS risk_score
ORDER BY (0.45 * (1.0 - c.distance_km / 10.0) + 0.35 * (c.transformer_margin_pct / 100.0) + 0.20 * risk_score) DESC
LIMIT 5;
```

---

### 7.3 EXPLAIN Output and Physical Plan Inspection
Akasic-Hybrid provides transparent query plan inspection via `EXPLAIN`:
```
================================================================================
AKASIC-HYBRID PHYSICAL EXECUTION PLAN (EXPLAIN VERBOSE)
Query: Emergency Predictive Safety Pipeline (Vehicle #42)
================================================================================
-> MultiCriteriaRankingOperator [Limit: 5]
   Weights: Proximity=0.45, GridMargin=0.35, SemanticRisk=0.20
   |
   +-> SnapshotScan [TxnReadTS: 1718029381000]
       |
       +-> HashIntersectJoin [Key: c.id]
           |
           +-> FactorizedTraversalJoinOperator [Strategy: B (Native Traversal-Join)]
           |   Target Store: ChargingStation (Offset: 48)
           |   Graph Traversal: RoadNetworkCSR [MaxHops: 3, Direction: Forward]
           |   HNSW LSM Tree: incident_narratives (ef_search: 42, Declarative Recall: 0.95)
           |   Inline Predicate: c.available_ports > 0
           |   |
           |   +-- [ALQP Optimizer Telemetry]
           |       Global Selectivity (sigma_g):  0.0482
           |       ECQO Sample Size (m):           32 nodes
           |       ECQO Probe Latency:             0.260 ms
           |       Empirical Local Sel (sigma_l):  0.3125 +/- 0.081
           |       Graph-Local Selectivity (GLS): +0.2778 (Clustered Target Oasis)
           |       Cost Model Estimates (DCE):
           |         - Strategy A (SIMD Pre-filter):     63.84 DCE
           |         - Strategy B (Traversal-Join):      18.42 DCE  <-- SELECTED
           |         - Strategy C (Adaptive Nav):        21.18 DCE
           |       Decision Tree Router Decision: Strategy B (Confidence: 0.982)
           |       Buffer Frame Views: ACTIVE (512 frames, 8 KB page size)
           |
           +-> SlidingWindowTemporalPatch [Window: 900s, Metric: transformer_margin_pct]
               Store: transformer_telemetry_patches
               Predicate: margin_pct > 25.0 (Passed: 18 / 24 transformers)
================================================================================
Measured Pipeline Execution Time: 0.735 ms (Mean across 10 runs)
================================================================================
```

---

## SECTION 8: APPLICATION & SCHEMA: EV FLEET / SMART GRID

### 8.1 Domain Context & Cyber-Physical Need
Metropolitan smart grids and connected electric vehicle (EV) fleets present an evaluation domain for multi-model database engines. Power grids operate under physical constraints: distribution transformers overheat under concentrated EV fast-charging, transmission line capacities dictate power flows, and road network congestion governs vehicle arrival times. When an EV battery management system detects an abnormal thermal spike, resolving the emergency requires evaluating physical road graph topology (can the vehicle reach the hub?), electrical grid telemetry (does the substation have available transformer capacity?), and semantic historical data (does this thermal curve match a known thermal runaway event?) within sub-second deadlines.

---

### 8.2 23-Relation Relational Schema Overview
The Akasic-Hybrid enterprise benchmark schema models a metropolitan grid consisting of 23 normalized tables organized into four operational domains [src: sql/schema.sql]:
1. **Grid Infrastructure Domain (7 Tables)**:
   - `substations`: High-voltage electrical distribution nodes.
   - `transformers`: Step-down power transformers with thermal limits.
   - `feeders`: Medium-voltage distribution lines.
   - `charging_stations`: Physical EV charging facilities.
   - `charging_ports`: Individual DC fast-charging plugs.
   - `grid_meters`: Real-time power telemetry sensors.
   - `grid_alerts`: Active operational warning events.
2. **Fleet & Vehicular Domain (6 Tables)**:
   - `vehicles`: Connected EV assets with battery specifications.
   - `battery_packs`: Physical battery pack telemetry and chemistry.
   - `telemetry_logs`: Sensor time-series (SoC, cell temp, voltage).
   - `fleet_operators`: Commercial logistics enterprise owners.
   - `driver_profiles`: Operator behavioral metrics.
   - `vehicle_alarms`: Real-time diagnostic trouble codes (DTC).
3. **Spatial & Road Network Domain (5 Tables)**:
   - `road_intersections`: Graph vertices representing road junctions.
   - `road_segments`: Directed graph edges representing physical street segments.
   - `traffic_conditions`: Dynamic road congestion telemetry.
   - `weather_zones`: Localized micro-climate spatial polygons.
   - `weather_readings`: Real-time ambient temperature and precipitation.
4. **Maintenance, RAG & Semantic Domain (5 Tables)**:
   - `maintenance_reports`: Textual incident descriptions.
   - `report_embeddings`: 64-dimensional dense semantic vectors representing fault text.
   - `component_catalog`: Replacement part inventory.
   - `technician_logs`: Work-order repair histories.
   - `safety_guidelines`: Standard operating emergency procedures.

---

### 8.3 Relational Normal Form Audit (3NF / BCNF)
Every relation in the 23-table schema was audited against Boyce-Codd Normal Form (BCNF) and Third Normal Form (3NF) requirements:
- **Functional Dependency Enforcement**: In all 23 tables, every non-trivial functional dependency $X \to Y$ satisfies the BCNF condition: $X$ is a superkey.
- **No Transitive Dependencies**: Attributes such as `substation_address` are isolated to `substations`, referenced by `transformers` exclusively via foreign key `substation_id`, eliminating update anomalies.
- **Zero Redundancy**: Telemetry readings reference unique 64-bit entity IDs without duplicating vehicular metadata [src: sql/schema.sql].

---

### 8.4 Spatial-Temporal Morton 3D Z-Order Encoding
Traditional spatial-temporal queries require multi-column indexes or compound R-trees. Akasic-Hybrid implements a **Morton 3D (Z-Order Curve)** spatial-temporal mapping that interleaves bits across latitude, longitude, and unix timestamps into a single 64-bit integer [src: akasic/spatial/encoding.py]:
```
Bits 63..42: Interleaved Latitude   (21 Bits -> ~1.1 meter resolution)
Bits 41..21: Interleaved Longitude  (21 Bits -> ~1.1 meter resolution)
Bits 20..0:  Interleaved Timestamp  (22 Bits -> ~1 second resolution across 48 days)
```
- **Bitwise Interleaving Formula**:
  $$\text{Morton3D}(lat, lon, t) = \sum_{i=0}^{21} \left( \text{bit}(lat, i) \ll (3i + 2) \right) \ | \ \left( \text{bit}(lon, i) \ll (3i + 1) \right) \ | \ \left( \text{bit}(t, i) \ll 3i \right)$$
- **Range Skipping**: A spatial-temporal bounding box query (e.g., within 5 km and 15 minutes) is decomposed into contiguous 1D range scans over the primary columnar ID index, skipping non-relevant data via zone maps without spatial index thrashing.

---

### 8.5 The Predictive Safety Pipeline Scenario
The flagship multi-model scenario evaluated throughout our benchmarks is the **Predictive Safety & Emergency Reroute Pipeline** [src: akasic/api/scenarios/predictive_safety.py]:
1. **Stage 1 (Vehicle Lookup)**: Look up alerting vehicle $v_0$ with low SoC ($< 20\%$) and cell temperature spike ($> 48^\circ\text{C}$).
2. **Stage 2 (Spatial-Road Reachability)**: Perform BFS graph traversal over `road_edges` CSR up to 3 hops to extract reachable charging hub candidates.
3. **Stage 3 (Relational & Spatial Filtering)**: Scan `charging_stations` to discard hubs with 0 available ports or distance $> 5\text{ km}$.
4. **Stage 4 (Temporal Telemetry Sliding Window)**: Query the `TemporalPatchEngine` over the last 900 seconds of transformer telemetry to filter out substations with load margin $< 25\%$.
5. **Stage 5 (Semantic Vector Search)**: Query `report_embeddings` HNSW index with query vector $q_v$ under declarative recall constraint $r^* = 0.95$ to retrieve top similar battery thermal incidents.
6. **Stage 6 (Snapshot-Isolated Multi-Criteria Ranking)**: Evaluate composite objective score:
   $$\mathcal{F}_{rank} = 0.45 \cdot \left(1.0 - \frac{\text{dist}}{5.0}\right) + 0.35 \cdot \left(\frac{\text{margin}}{100.0}\right) + 0.20 \cdot \text{sim}(q_v, \vec{v}_{inc})$$
   and return top-5 actionable reroute recommendations.

Across 10 consecutive repetitions, the entire 6-stage pipeline executed in **$0.735\text{ ms}$** mean total latency (p50: $0.695\text{ ms}$, p95: $0.953\text{ ms}$), with all 5 recommendations meeting exact recall bounds [src: results/gap_predictive_safety_breakdown.json].

---

## SECTION 9: IMPLEMENTATION DETAILS

### 9.1 Codebase Breakdown and Modular Architecture
Akasic-Hybrid is implemented as a modular prototype in Python 3.12 with Numba JIT-compiled kernels [src: docs/paper_notes/harvest.md].

#### Physical Source Code Complexity Table

| Subsystem | Source Path | File Count | Lines of Code (LOC) | Core Technical Responsibilities |
|:---|:---|:---:|:---:|:---|
| **Catalog** | `akasic/catalog/` | 3 | 276 | Table schemas, column data types, catalog registry |
| **Buffer Manager** | `akasic/storage/buffer_manager/` | 2 | 213 | 8 KB frame pool (512 frames), clock-sweep eviction, zero-copy views |
| **Relational Store** | `akasic/storage/relational/` | 3 | 664 | Columnar arrays, min-max zone maps, SIMD scans |
| **Graph Store** | `akasic/storage/graph/` | 4 | 460 | Forward/reverse CSR graphs, BFS/Dijkstra traversals |
| **Vector Store** | `akasic/storage/vector/` | 5 | 694 | Numba SIMD distance kernels, HNSW index, LSM tree |
| **WAL & Storage** | `akasic/storage/wal/` | 3 | 250 | Append-only binary WAL, LSN sequencing, two-pass crash recovery |
| **Transactions & MVCC**| `akasic/storage/txn/` | 2 | 121 | Snapshot isolation coordinator, active transaction registry |
| **Execution Engine** | `akasic/execution/` | 10 | 1,002 | Leapfrog Triejoin, factorized traversal-join, SIMD scans |
| **Learned Planner** | `akasic/planner/` | 12 | 862 | Cost model in DCE, ECQO micro-prober, decision tree router |
| **Spatial Engine** | `akasic/spatial/` | 2 | 170 | Morton 3D Z-order curve, Haversine distance, bounding box |
| **Temporal Engine** | `akasic/temporal/` | 2 | 111 | Sliding-window telemetry, delta-patch engine |
| **API & Scenarios** | `akasic/api/` | 12 | 1,456 | FastAPI HTTP routes, predictive safety emergency workflow |
| **Synthetic Datagen** | `akasic/datagen/` | 3 | 352 | EV fleet & smart grid 23-relation synthetic workload |
| **Core Engine Subtotal** | `akasic/` | **67** | **6,640** | **Complete Engine Substrate** |
| Benchmarks | `benchmarks/` | 10 | 1,858 | RQ1–RQ5 harness, gap experiments, microbenchmarks |
| Verification Scripts | `scripts/` | 5 | 933 | Phase 1–9 verification suite, demo runner |
| Test Suite | `tests/` | 29 | 2,161 | 69 unit/integration/stress tests |
| Web Dashboard | `web/` | 3 | 1,425 | HTML/JS interactive dashboard, Canvas graph visualizer |
| Schema Definition | `sql/` | 1 | 249 | 23-relation DDL schema reference |
| **Entire Repository Total** | **Project Root** | **115** | **13,266** | **Full Engineering Artifacts** |

---

### 9.2 Test Suite, Coverage & Verification Harness
- **Pytest Suite**: 69 automated tests covering unit, integration, stress, and API functionality. In our test run, 68 non-slow tests passed in $15.91\text{s}$, and 1 slow benchmark test passed green (`tests/test_benchmarks_quick.py`).
- **Code Coverage**: Line coverage stands at **$85\%$** across all core storage and execution packages (`coverage.xml`).
- **Linter & Code Hygiene**: Strict static analysis using `ruff` reports 0 errors on core packages.
- **Nine Phase Definition-of-Done Verification**: An automated verification script (`scripts/verify_all.py`) exercises all 9 phases of system functionality, passing all gates green in $39.26\text{s}$ total runtime [src: docs/evidence/final_verify.log].

---

### 9.3 Proposed vs. Implemented Architecture
We document differences between early project concepts and the final implemented prototype:

| Architectural Feature | Early Concept / Proposal | Final Implemented Prototype | Technical Engineering Context |
|:---|:---|:---|:---|
| **Implementation Language** | Compiled C++ / Rust | CPython 3.12 + NumPy 2.0 + Numba 0.68 JIT | Enabled rapid algorithmic iteration and memory buffer interoperability with NumPy ndarray views while achieving fast distance evaluations via Numba JIT compilation. |
| **SIMD Distance Kernels** | Dynamic AVX-512 / GPU CUDA | Numba `@njit(fastmath=True)` CPU kernels | Avoids external GPU driver dependencies and achieves deterministic sub-millisecond distance evaluations on standard laptop processors. |
| **Transaction Architecture** | Distributed multi-node consensus | Single-node append-only WAL with two-pass redo recovery | Focused research on single-node storage integration, zero-copy views, and optimizer regret before scaling to multi-node clusters. |
| **Query Language Coverage** | Full openCypher language specification | Hybrid SQL/Cypher grammar (`MATCH ... WHERE ... SIMILARITY ... WITH RECALL`) | Optimized for composite RAG retrieval queries without general-purpose graph mutation statements. |
| **Physical Storage Scale** | Multi-terabyte persistent disk pages | 8 KB page buffer pool (512 frames) with disk file flush & WAL recovery | Laptop-scale academic research prototype; evaluates algorithmic speedup and query optimizer behavior without enterprise SSD arrays. |

---

## SECTION 10: EXPERIMENTAL SETUP

### 10.1 Physical Hardware Platform
All empirical benchmarks were executed on a dedicated host system with hardware telemetry logged in `results/system_hardware.json`:
- **Processor**: Intel Core 12th Gen (10 physical cores: 2 Performance cores + 8 Efficient cores, 12 logical execution threads, base clock 1.45–1.70 GHz, turbo clock up to 4.70 GHz).
- **L1/L2/L3 Cache**: Unified 12 MB Intel Smart Cache.
- **Physical Memory**: 15.73 GB DDR4 RAM (6.34 GB free, 59.7% base system utilization).
- **Operating System**: Microsoft Windows 11 Enterprise AMD64 (Build 10.0.26200).
- **Software Runtime**: CPython 3.12.6 (64-bit), NumPy 2.0.2, Numba 0.68.1 JIT (Dispatcher enabled), scikit-learn 1.9.1, SciPy 1.15.2, psutil 5.9.8.

---

### 10.2 Synthetic Workload Generator & Presets
To benchmark multi-model execution under controlled conditions, we developed a synthetic data generator (`akasic/datagen/ev_workload.py`) modeling metropolitan Bengaluru:
- **Spatial Bounds**: Centered at latitude $12.9716^\circ\text{N}$, longitude $77.5946^\circ\text{E}$, spanning a $15\text{ km} \times 15\text{ km}$ bounding box.
- **Workload Presets**:
  - `tiny`: 1,200 entities (100 vehicles, 50 chargers, 200 road segments, 200 maintenance reports). Used for exhaustive grid search and quick regression tests.
  - `medium`: 10,000 entities (2,000 vehicles, 500 chargers, 3,000 road segments, 4,500 maintenance reports). Used for standard benchmark evaluations.
  - `large`: 50,000 entities (10,000 vehicles, 2,500 chargers, 15,000 road segments, 22,500 maintenance reports). Used for scale-up validation.

---

### 10.3 Evaluation Metrics
1. **Query Latency ($T_{exec}$)**: Wall-clock execution time measured in milliseconds (p50, p95, p99, mean) via high-resolution monotonic timers (`time.perf_counter()`).
2. **Planner Regret ($\mathcal{R}_{plan}$)**: The ratio between the execution latency of the chosen strategy $S_{chosen}$ (including planning overhead $T_{plan}$) and the latency of the empirical oracle strategy $S_{oracle}$:
   $$\mathcal{R}_{plan} = \frac{T(S_{chosen}) + T_{plan}}{\min_{S \in \{A, B, C\}} T(S)}$$
   - $\mathcal{R}_{plan} = 1.0\text{x}$ represents zero regret (oracle performance).
3. **Estimation Error ($q$-error)**: For an estimated local selectivity $\hat{\sigma}_l$ and true local selectivity $\sigma_l^*$:
   $$q\text{-error} = \max\left(\frac{\max(\hat{\sigma}_l, \epsilon)}{\max(\sigma_l^*, \epsilon)}, \frac{\max(\sigma_l^*, \epsilon)}{\max(\hat{\sigma}_l, \epsilon)}\right), \quad \epsilon = 10^{-4}$$
4. **Empirical Recall**: The fraction of true top-$k$ nearest neighbors retrieved relative to an exact brute-force scan:
   $$\text{Recall}@k = \frac{|\Omega_{approx} \cap \Omega_{exact}|}{k}$$
5. **Distance Computations**: The raw count of floating-point vector distance evaluations executed per query.

---

### 10.4 Complete Benchmark Parameter Configuration Table

| System Component | Parameter Name | Default Evaluation Value | Sweep / Benchmark Range |
|:---|:---|:---:|:---:|
| **Vector Substrate** | Embedding Dimension $d$ | 64 | 64, 128 |
| | Distance Metric | Cosine Distance | Cosine, Euclidean $\ell_2$ |
| | HNSW Degree $M$ | 16 | 8, 16, 32 |
| | $ef_{construction}$ | 100 | 50, 100, 200 |
| | Default $ef_{search}$ | 50 | 10 to 100 |
| **LSM Storage** | MemTable Capacity $L_0$ | 1,000 entries | 500 to 5,000 |
| | Compaction Ratio $T$ | 4 | 2, 4, 8 |
| **Buffer Manager** | Pool Frames | 512 frames (4 MB) | 64 to 1,024 frames |
| | Page Size | 8,192 bytes (8 KB) | Fixed |
| | Eviction Algorithm | Clock-Sweep (Second-Chance) | Fixed |
| **ECQO Prober** | Sample Size $m$ | 32 nodes | 8, 16, 32, 64 |
| | Time-box Timeout $\tau$| 1.0 ms | 0.5 to 5.0 ms |
| **Declarative Recall** | Target Recall $r^*$ | 0.95 | 0.70, 0.85, 0.90, 0.95, 0.98 |
| **Synthetic Workload** | Global Selectivity $\sigma_g$ | Sweep variable | 0.01, 0.05, 0.20, 0.60 |
| | Query Top-$k$ | 10 | 5, 10, 25, 50 |
| | Graph Max Hops $H$ | 3 hops | 1 to 5 hops |


---

## SECTION 11: EXPERIMENTAL RESULTS

### 11.1 RQ1: Planner Regret in the Unhappy Middle
To evaluate hypothesis H1, we conducted an empirical evaluation across 48 query configurations spanning global selectivities $\sigma_g \in \{0.01, 0.05, 0.20, 0.60\}$ and varying target Graph-Local Selectivities $\text{GLS} \in [-1.8, +2.4]$ [src: results/rq1_alqp_comparison.csv].

#### Measured Unhappy Middle Evaluations ($\sigma_g = 0.05$)
The table below presents all 12 measured configurations at the unhappy middle boundary ($\sigma_g = 0.05$), drawn directly from `results/rq1_alqp_comparison.csv`:

| Global Sel $\sigma_g$ | Target GLS | Measured GLS | Strat A Latency | Strat B Latency | Strat C Latency | Oracle Strategy | Static Strategy | Static Latency | Static Regret | ALQP Strategy | ALQP Latency | ALQP Regret | Speedup vs Static |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 0.050 | 0.2 | -1.819 | **2.703 ms** | 4.537 ms | 5.831 ms | A | B | 4.537 ms | 1.678x | **A** | **3.721 ms** | **1.377x** | **1.22x** |
| 0.050 | 0.2 | -1.042 | **2.612 ms** | 9.098 ms | 100.855 ms| A | B | 9.098 ms | 3.484x | **A** | **3.691 ms** | **1.413x** | **2.46x** |
| 0.050 | 0.2 | +2.444 | **2.723 ms** | 10.361 ms| 123.788 ms| A | B | 10.361 ms| 3.806x | **A** | **4.093 ms** | **1.503x** | **2.53x** |
| 0.050 | 0.8 | -1.234 | **4.281 ms** | 8.107 ms | 26.530 ms | A | B | 8.107 ms | 1.894x | **A** | **5.183 ms** | **1.211x** | **1.56x** |
| 0.050 | 0.8 | -0.556 | **2.812 ms** | 10.031 ms| 79.212 ms | A | B | 10.031 ms| 3.567x | **A** | **3.766 ms** | **1.339x** | **2.66x** |
| 0.050 | 0.8 | +1.533 | **4.044 ms** | 11.709 ms| 82.183 ms | A | B | 11.709 ms| 2.895x | **A** | **4.980 ms** | **1.231x** | **2.35x** |
| 0.050 | 1.5 | +0.766 | **2.838 ms** | 8.730 ms | 69.842 ms | A | B | 8.730 ms | 3.076x | **A** | **3.753 ms** | **1.322x** | **2.33x** |
| 0.050 | 1.5 | +0.766 | **2.967 ms** | 8.950 ms | 68.373 ms | A | B | 8.950 ms | 3.016x | **A** | **3.872 ms** | **1.305x** | **2.31x** |
| 0.050 | 1.5 | +0.766 | **2.903 ms** | 10.499 ms| 69.894 ms | A | B | 10.499 ms| 3.616x | **A** | **3.849 ms** | **1.326x** | **2.73x** |
| 0.050 | 2.5 | +0.766 | **2.654 ms** | 8.690 ms | 61.408 ms | A | B | 8.690 ms | 3.274x | **A** | **3.622 ms** | **1.365x** | **2.40x** |
| 0.050 | 2.5 | -1.042 | **2.625 ms** | 8.849 ms | 56.429 ms | A | B | 8.849 ms | 3.371x | **A** | **3.554 ms** | **1.354x** | **2.49x** |
| 0.050 | 2.5 | -1.343 | **2.719 ms** | 7.897 ms | 46.723 ms | A | B | 7.897 ms | 2.904x | **A** | **3.527 ms** | **1.297x** | **2.24x** |

*Primary Source*: `results/rq1_alqp_comparison.csv`.  
*Figure Reference*: [Figure 2: Planner Regret in the Unhappy Middle](docs/figures/rq1_planner_regret.png).

#### Analysis for RQ1
1. **Measured Performance in the Unhappy Middle ($\sigma_g = 0.05$)**:
   - The static 5% rule defaults to Strategy B (traversal-join) whenever $\sigma_g \ge 0.05$. In these 12 evaluations, Strategy B suffered severe traversal stalls due to sparse local paths, with latencies ranging from **$4.54\text{ ms}–11.71\text{ ms}$** (mean: **$8.87\text{ ms}$**). Consequently, static regret was high, averaging **$3.05\text{x}$** (ranging from $1.68\text{x}$ to $3.81\text{x}$).
   - ALQP correctly routed execution to Strategy A (SIMD pre-filtering) across all 12 configurations. Even after including micro-probing and planning overhead ($1.02\text{ ms}–1.37\text{ ms}$), total ALQP latency was **$3.53\text{ ms}–5.18\text{ ms}$** (mean: **$3.93\text{ ms}$**).
   - Speedups of ALQP over static 5% thresholding ranged from **$1.22\text{x}–2.73\text{x}$** (mean speedup: **$2.26\text{x}$**).
   - In this specific boundary regime, ALQP regret remained bounded between **$1.21\text{x}–1.50\text{x}$** (mean: **$1.34\text{x}$**).
2. **Evaluation Across the Full 48-Cell Benchmark Grid**:
   - When evaluating across all 48 grid cells (including $\sigma_g \in \{0.01, 0.20, 0.60\}$), overall mean regret is approximately equal between ALQP (**$3.68\text{x}$**) and static heuristics (**$3.78\text{x}$**).
   - On median regret across all cells, ALQP achieves **$1.34\text{x}$** compared to **$1.79\text{x}$** for static heuristics.
   - However, Full ALQP does not beat lighter ablations on median regret across the broad grid (as shown in Section 11.7, Cost-Model-Only achieves $1.10\text{x}$ and No-Probing achieves $1.16\text{x}$) because probing adds a fixed $\approx 0.26\text{ ms}$ time penalty on straightforward queries where the strategy decision is already clear.
3. **Hypothesis H1 Status**: **Supported in the unhappy middle ($\sigma_g = 0.05$); Partially Supported across the broad grid**.

---

### 11.2 RQ2: ECQO Micro-Prober Accuracy and Overhead Trade-off
To evaluate hypothesis H2, we analyzed micro-prober performance across sample sizes $m \in \{8, 16, 32, 64\}$ in `results/rq2_ecqo_microprobe.json` (60 total query evaluations, 15 per sample size) [src: results/rq2_ecqo_microprobe.json]:

#### Micro-Prober Performance by Sample Size

| Sample Size ($m$) | Mean $q$-error | Median $q$-error | Probe Latency (Mean) | Total Query Latency (Mean) | Probing Overhead (%) |
|:---:|:---:|:---:|:---:|:---:|:---:|
| 8 | 705.97* | 2.95 | **0.173 ms** | 6.670 ms | **2.54%** |
| 16 | 158.54* | 2.97 | 0.183 ms | 6.614 ms | 2.74% |
| **32 (Default)** | **3.02** | **2.29** | **0.260 ms** | **6.621 ms** | **3.76%** |
| 64 | 83.32* | **1.42** | 0.306 ms | 6.736 ms | 4.38% |

*\*Note: Mean $q$-error is inflated by boundary test queries where true local selectivity $\sigma_l^* = 0.0$, yielding $q\text{-error} = 0.1 / 10^{-4} = 1000.0$. Median $q$-error provides a more robust representation.*  
*Primary Source*: `results/rq2_ecqo_microprobe.json`.  
*Figure Reference*: [Figure 3: ECQO Accuracy vs. Overhead Pareto Frontier](docs/figures/rq2_ecqo_accuracy.png).

#### Analysis for RQ2
1. **Trade-Off at $m=32$**: At $m=32$, the micro-prober achieves a mean $q$-error of **$3.02$** (median: **$2.29$**) with an average probing latency of **$0.260\text{ ms}$**, accounting for **$3.76\%$** of total query latency ($6.621\text{ ms}$).
2. **Diminishing Returns**: Increasing $m$ to 64 reduces median $q$-error from $2.29 \to 1.42$, but increases probe latency to $0.306\text{ ms}$ ($4.38\%$ overhead).
3. **Hypothesis H2 Status**: **Supported**.

---

### 11.3 RQ3: Vector Ingestion and LSM Compaction Stability
To evaluate hypothesis H3, we subjected the HNSW-LSM tree to continuous streaming ingestion across 5 successive batches, accumulating 8 segments and 375 tombstones, followed by merge compaction [src: results/rq3_hnsw_lsm_streaming.json].

#### LSM Vector Compaction Dynamics

| Timeline Stage | Total Vectors | Active Segments | MemTable Size | Tombstones | Ingest Rate (vps) | p50 Latency | p95 Latency | Recall@10 |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Baseline | 1,000 | 5 | 0 | 0 | 441.5 | 6.113 ms | 7.828 ms | 1.000 |
| Stream Batch 1 | 1,075 | 5 | 150 | 75 | 336.5 | 7.846 ms | 8.825 ms | 1.000 |
| Stream Batch 2 | 1,150 | 6 | 100 | 150 | 375.0 | 8.943 ms | 10.121 ms | 1.000 |
| Stream Batch 3 | 1,225 | 7 | 50 | 225 | 326.6 | 9.724 ms | 10.523 ms | 1.000 |
| Stream Batch 4 | 1,300 | 8 | 0 | 300 | 267.6 | 9.832 ms | 11.570 ms | 1.000 |
| Stream Batch 5 (Pre-Compact) | 1,375 | 8 | 150 | 375 | 376.3 | **10.837 ms** | **12.341 ms** | 1.000 |
| **Post-Compaction** | **1,375** | **1** | **150** | **5** | **—** | **5.309 ms** | **5.993 ms** | **0.995** |

*Compaction Summary*: Consolidating 8 segments into 1 took **$6,089.75\text{ ms}$**, physically pruning **370 tombstones** and retaining 1,375 vectors.  
*Primary Source*: `results/rq3_hnsw_lsm_streaming.json`.  
*Figure Reference*: [Figure 4: LSM Ingestion and Compaction Dynamics](docs/figures/rq3_lsm_ingestion.png).

#### Analysis for RQ3
1. **Latency Reduction Post-Compaction**: Consolidating 8 fragmented segments into 1 reduced p50 search latency from **$10.837\text{ ms} \to 5.309\text{ ms}$**, representing a **$51.0\%$ reduction** ($2.04\text{x}$ speedup). p95 latency improved from $12.341\text{ ms} \to 5.993\text{ ms}$ ($51.4\%$ reduction).
2. **Recall Stability**: Recall@10 remained high ($0.995$ post-compaction versus $1.000$ pre-compaction).
3. **Hypothesis H3 Status**: **Supported**.

---

### 11.4 RQ4: Unified Substrate vs. Decoupled Stack Simulation
To evaluate hypothesis H4, we benchmarked Akasic-Hybrid against an in-process decoupled architecture (SQLite for relational filtering + simulated socket serialization for candidate ID transfer) across dataset scales $N \in \{500, 1000, 2000, 3000\}$ [src: results/rq4_unified_vs_decoupled.csv].

#### Unified vs. Decoupled Architecture Measurements

| Dataset Scale ($N$) | Decoupled Latency | Decoupled QPS | Decoupled IPC Bytes | Unified Latency | Unified QPS | Speedup Factor | Bytes Saved Per Query |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 500 | **5.069 ms** | 197.3 | 1,197 B | 5.769 ms | 173.3 | **0.88x** | 1,197 B |
| 1,000 | **9.242 ms** | 108.2 | 2,479 B | 10.615 ms | 94.2 | **0.87x** | 2,479 B |
| 2,000 | **17.131 ms** | 58.4 | 5,040 B | 20.397 ms | 49.0 | **0.84x** | 5,040 B |
| 3,000 | 26.807 ms | 37.3 | 7,631 B | **25.497 ms** | 39.2 | **1.05x** | **7,631 B** |

*Primary Source*: `results/rq4_unified_vs_decoupled.csv`.  
*Figure Reference*: [Figure 5: Unified vs. Decoupled Stack Latency](docs/figures/rq4_unified_vs_decoupled.png).

#### Analysis for RQ4
1. **Measured Speedup**: On this local in-process simulation, Akasic-Hybrid achieved a modest **$1.05\text{x}$ speedup** ($25.497\text{ ms}$ vs $26.807\text{ ms}$) only at $N=3,000$, where eliminating the serialization of **$7,631\text{ bytes}$** of candidate IDs compensated for multi-modal coordination overhead.
2. **Observed Inversion at Smaller Scales**: For $N \le 2,000$, the unified prototype was **slower** than the in-process SQLite baseline ($0.84\text{x}–0.88\text{x}$). At small candidate set sizes, the C-optimized execution of SQLite outweighed the serialization tax, while Akasic-Hybrid’s Python-level coordination incurred measurable overhead.
3. **Hypothesis H4 Status**: **Partially Supported (Supported only at larger candidate scales on local simulation)**.

---

### 11.5 RQ5: Declarative Recall Calibration
To evaluate hypothesis H5, we measured declarative recall parameter sizing across targets $r^* \in \{0.70, 0.85, 0.90, 0.95, 0.98\}$ compared against a fixed default baseline ($ef=50$) [src: results/rq5_declarative_recall.csv].

#### Declarative Recall Calibration Measurements

| Target Recall ($r^*$) | Predicted $ef(r^*)$ | Declarative Dist Comps | Fixed $ef=50$ Dist Comps | Distance Comps Saved (%) | Declarative Latency | Fixed $ef=50$ Latency | Speedup Factor | Achieved Recall | Target Met? |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 0.70 | 23 | **557.8** | 1,451.7 | **61.6%** | **1.777 ms** | 5.602 ms | **3.15x** | **0.944** | **YES** |
| 0.85 | 30 | **660.2** | 1,451.7 | **54.5%** | **2.216 ms** | 5.700 ms | **2.57x** | 0.968 | **YES** |
| 0.90 | 35 | **730.1** | 1,451.7 | **49.7%** | **2.619 ms** | 6.037 ms | **2.30x** | 0.972 | **YES** |
| **0.95 (Default)** | **42** | **817.8** | **1,451.7** | **43.7%** | **2.795 ms** | **5.616 ms** | **2.01x** | **0.984** | **YES** |
| 0.98 | 53 | 940.7 | 1,451.7 | 35.2% | 3.460 ms | 5.633 ms | 1.63x | 0.996 | **YES** |

*Primary Source*: `results/rq5_declarative_recall.csv`.  
*Figure Reference*: [Figure 6: Declarative Recall Calibration and Efficiency](docs/figures/rq5_declarative_recall.png).

#### Analysis for RQ5
1. **Distance Computation Savings**: At $r^* = 0.95$, dynamic sizing ($ef=42$) saved **$43.7\%$ of distance computations** ($817.8$ vs $1,451.7$) with a **$2.01\text{x}$ speedup** ($2.795\text{ ms}$ vs $5.616\text{ ms}$). At $r^* = 0.70$, savings reached **$61.6\%$** with a **$3.15\text{x}$ speedup**.
2. **Analysis of High Achieved Recall (Predictor Conservatism)**:
   - For a target of $r^* = 0.70$, the achieved recall was **$0.944$**.
   - This occurs because: (a) the analytical lower bound formula $ef(r^*) = \lceil -M \ln(1 - r^*) \rceil$ assigns $ef=23$ for $r^*=0.70$, which is structurally conservative; and (b) on this synthetic dataset of 1,200 entities, an exploration beam of $ef=23$ is already sufficient to encounter nearly all true nearest neighbors.
   - *Stronger Baseline Comparison*: If an offline grid search identified the minimal static $ef$ required to achieve $r^* \ge 0.70$ (which on this dataset is approximately $ef=10–12$, requiring $\sim 300$ distance computations), the dynamic formula executes $\sim 85\%$ more evaluations than the minimal static setting. The declarative model prioritizes safety (avoiding SLA violations) over tight tracking at low recall targets.
3. **Hypothesis H5 Status**: **Partially Supported**.

---

### 11.6 Component Ablations

#### Ablation 1: Zero-Copy Buffer Pinning vs. Copy-Out Mode
To evaluate the impact of direct buffer frame views, we executed 15,000 vector accesses comparing zero-copy ndarray views against explicit memory array copies [src: results/ablation_zerocopy.csv].

| Buffer Access Mode | Iterations | Data Processed | Latency (ms) | Throughput (GB/s) | Copy Overhead (%) | Speedup Factor |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Zero-Copy Views** | 15,000 | 3.66 MB | **86.00 ms** | 0.04 | — | **1.07x** |
| Copy-Out Mode | 15,000 | 3.66 MB | 91.65 ms | 0.04 | 6.57% | 1.00x |

*Primary Source*: `results/ablation_zerocopy.csv`.  
*Figure Reference*: [Figure 7: Zero-Copy Pinning vs. Memory Copy Overhead](docs/figures/ablation_zerocopy.png).

- **Finding**: Operating directly on pinned buffer frames eliminated memory allocation and copying, providing a measured **$1.07\text{x}$ speedup** ($86.00\text{ ms}$ vs $91.65\text{ ms}$, saving $6.57\%$ overhead).

#### Ablation 2: Leapfrog Triejoin vs. Flat Nested-Loop Joins
We evaluated triangle pattern detection ($C_3$ subgraph queries) over road network graphs with vertex counts $|V| \in [40, 300]$ [src: results/ablation_wco_triangles.csv].

| Vertices ($|V|$) | Directed Edges ($|E|$) | Triangles Found | Leapfrog Triejoin Latency | Naive Nested-Loop Latency | Speedup Factor |
|:---:|:---:|:---:|:---:|:---:|:---:|
| 40 | 204 | 137 | 7.806 ms | **0.381 ms** | **0.05x (20.5x slower)** |
| 80 | 781 | 869 | 45.539 ms | **2.173 ms** | **0.05x (21.0x slower)** |
| 140 | 2,315 | 4,572 | 202.650 ms | **10.994 ms** | **0.05x (18.4x slower)** |
| 220 | 5,761 | 17,848 | 1,058.380 ms | **53.035 ms** | **0.05x (20.0x slower)** |
| 300 | 10,726 | 45,593 | 2,231.780 ms | **116.915 ms** | **0.05x (19.1x slower)** |

*Primary Source*: `results/ablation_wco_triangles.csv`.  
*Figure Reference*: [Figure 8: WCO Leapfrog Triejoin vs. Flat Nested Loops](docs/figures/ablation_wco_triangles.png).

- **Honest Finding on WCO Overheads**: Both implementations enumerated **identical triangle counts** across all graph scales (137, 869, 4,572, 17,848, 45,593), confirming algorithmic correctness. However, on these small graphs ($|V| \le 300$), the Leapfrog Triejoin in Python was **approximately $20\text{x}$ slower** (speedup factor of $\sim 0.05\text{x}$) than simple flat nested loops due to Python iterator method dispatch overheads. We make no empirical claim that this prototype validates the AGM bound on small workloads.

---

### 11.7 Academic Evidence Gap Evaluations

#### Gap 1: Decision Tree Strategy Router Quality
We performed a train/test evaluation of the decision tree router across 840 configurations (672 train / 168 test) [src: results/gap_router_evaluation.json]:
- **Accuracy**: Train accuracy: **$99.26\%$**, Test accuracy: **$97.02\%$**.
- **Confusion Matrix (Test Set)**:
  - Class A (SIMD Pre-filter): 49 True Positives, 2 False Negatives (predicted B).
  - Class B (Traversal-Join): 69 True Positives, 3 False Negatives (predicted A).
  - Class C (Adaptive Navigation): 45 True Positives, 0 errors.
- **Inference Latency**: Mean: $0.1166\text{ ms}$, p50: **$0.0989\text{ ms}$**, p95: $0.2035\text{ ms}$, p99: $0.4027\text{ ms}$.
- **Feature Importance**: $\hat{\sigma}_l$ ($40.31\%$), $\sigma_g$ ($31.87\%$), GLS ($26.77\%$), L3 Saturation proxy ($1.05\%$) [src: results/gap_router_feature_importance.csv].

#### Gap 2: Cost-Model Goodness of Fit
We evaluated the correlation between analytical cost predictions (in DCE) and actual physical execution times across the 48-cell benchmark grid [src: results/gap_cost_model_fit.json]:
- **Strategy B Fit**: Pearson $r = \mathbf{0.3192}$, Spearman $\rho = \mathbf{0.3777}$, $\text{MAPE} = \mathbf{30.39\%}$.
- **Strategy A Fit**: Pearson $r = -0.1226$, Spearman $\rho = \mathbf{0.4990}$, $\text{MAPE} = 62.52\%$.
- **Strategy C Fit**: Pearson $r = -0.4930$, Spearman $\rho = -0.3808$, $\text{MAPE} = 320.17\%$.
- **Analytical Insight**: The analytical cost model exhibits moderate monotonic ranking for Strategies A and B (Spearman $\rho \approx 0.38–0.50$), but fails to accurately estimate latency for Strategy C under complex metric voids ($\text{MAPE} = 320.17\%$). This high error demonstrates the difficulty of modeling topological graph disconnects with closed-form equations alone, motivating empirical micro-probing and learned routing.

#### Gap 3: Predictive-Safety Pipeline Stage Breakdown
We measured the stage-by-stage latency of the 6-stage predictive safety scenario across 10 consecutive executions [src: results/gap_predictive_safety_breakdown.json]:
- **Stage 1 (Vehicle Lookup)**: $0.001\text{ ms} \pm 0.003\text{ ms}$ ($0.1\%$).
- **Stage 2 (Graph Traversal)**: $0.057\text{ ms} \pm 0.015\text{ ms}$ ($7.8\%$).
- **Stage 3 (Relational & Spatial Filter)**: $0.069\text{ ms} \pm 0.018\text{ ms}$ ($9.4\%$).
- **Stage 4 (Temporal Telemetry Window)**: $0.390\text{ ms} \pm 0.083\text{ ms}$ ($53.1\%$).
- **Stage 5 (Semantic Vector Search)**: $0.189\text{ ms} \pm 0.011\text{ ms}$ ($25.7\%$).
- **Stage 6 (Snapshot-Isolated Ranking)**: $0.022\text{ ms} \pm 0.006\text{ ms}$ ($3.0\%$).
- **Total Pipeline Execution**: Mean: **$0.735\text{ ms}$**, p50: **$0.695\text{ ms}$**, p95: **$0.953\text{ ms}$**.

#### Gap 4: ALQP Component Ablation Across 48-Cell Grid
To evaluate the contribution of each ALQP component, we ablated the planner across four configurations over the entire 48-cell benchmark grid [src: results/gap_alqp_ablation.json]:

| Planner Configuration | Median Regret | p95 Regret | Mean Regret |
|:---|:---:|:---:|:---:|
| **Full ALQP (Cost Model + Prober + Router)** | **1.34x** | **2.54x** | **3.68x** |
| No Probing ($\text{GLS}=0$ Assumption) | 1.16x | 1.39x | 3.12x |
| Cost-Model Only (No Learned Router) | 1.10x | 1.33x | 3.06x |
| **Static 5% Heuristic Rule** | **1.79x** | **3.60x** | **3.78x** |

*Primary Source*: `results/gap_alqp_ablation.json`.

#### Critical Assessment of the 48-Cell Ablation
1. **Mean Regret Parity**: Across the entire 48-cell grid, Full ALQP’s mean regret (**$3.68\text{x}$**) is approximately equal to the Static 5% Rule (**$3.78\text{x}$**), representing only a $2.6\%$ difference.
2. **Median Regret Trade-Off**: While Full ALQP achieves a lower median regret than the static rule ($1.34\text{x}$ vs. $1.79\text{x}$), it **does not beat its own lighter ablations on median regret** across the full grid: Cost-Model Only achieves $1.10\text{x}$, and No Probing achieves $1.16\text{x}$.
3. **Measured Reasons**:
   - *Micro-Probe Time Tax*: Running the ECQO micro-probe adds a fixed time overhead of $\approx 0.26\text{ ms}$. For fast queries executing in $0.5–2.0\text{ ms}$, adding $0.26\text{ ms}$ of planning time mathematically inflates the regret ratio ($\frac{T_{exec} + T_{plan}}{T_{oracle}}$) whenever the strategy decision was already straightforward.
   - *Regime Mix*: The 48-cell grid contains many cells far outside the unhappy middle (e.g., $\sigma_g = 0.01$ or $\sigma_g = 0.60$), where simple analytical cost rules choose correctly without needing graph sampling. Full ALQP’s decisive advantage is concentrated specifically in the boundary slice ($\sigma_g \approx 0.05$ with spatial correlation $|\text{GLS}| > 0.3$), where it prevents $3.8\text{x}$ regressions. But averaged over the entire grid, the probe tax on simple queries offsets its gains.

---

### 11.8 Where ALQP Does Not Win: Negative Regimes & Limitations
We explicitly document the regimes where ALQP does not provide an advantage [src: results/gap_alqp_ablation.json]:
1. **Extreme Restrictive Selectivity ($\sigma_g < 0.005$)**: When global selectivity is under $0.5\%$, Strategy A (SIMD Pre-filtering) is optimal regardless of vector clustering. In this regime, micro-probing incurs an unnecessary $\approx 0.26\text{ ms}$ overhead, adding a minor regret penalty relative to a static pre-filter.
2. **Extreme Permissive Selectivity ($\sigma_g > 0.80$)**: When almost all records satisfy the relational predicate, post-filtering or unconstrained traversal is optimal; probing provides no discriminative benefit.
3. **Uncorrelated Uniform Distributions ($\text{GLS} \approx 0$)**: When attributes and vectors are distributed independently, global selectivity $\sigma_g$ accurately reflects local selectivity $\sigma_l$. In this setting, an analytical cost model without micro-probing performs as well as Full ALQP without paying the probing overhead.
4. **Small-Graph Joins ($|V| \le 300$)**: As documented in Section 11.6, Leapfrog Triejoin is roughly $20\text{x}$ slower than flat nested loops on small graphs in Python.

---

## SECTION 12: DISCUSSION

### 12.1 Practical Engineering Takeaways
Our empirical evaluation provides three takeaways for multi-model system design:
1. **Unified 64-Bit Addressing Simplifies In-Process Coordination**: Storing entities under a composite 64-bit ID (`table_id:16 | offset:48`) eliminated the need for secondary mapping hash tables, delivering direct pointer resolution across columnar, graph, and vector stores.
2. **Local Selectivity Probing is Useful Specifically at Decision Boundaries**: In high-dimensional vector search, global histograms fail when attributes cluster spatially. Fast reservoir micro-probing ($m=32$) provides an effective estimate of local density, but should be gated dynamically: probing should be invoked primarily near decision boundaries ($\sigma_g \in [0.02, 0.10]$) rather than unconditionally on every query.
3. **Buffer-Conscious Views Reduce Memory Copying**: Exposing direct `np.frombuffer` views over pinned 8 KB buffer frames saved $6.57\%$ in memory copy overhead during vector distance computations.

---

## SECTION 13: THREATS TO VALIDITY

### 13.1 Internal Validity
- **CPU Throttling & Thermal Scaling**: Benchmarks on laptop hardware can be influenced by dynamic Intel Turbo Boost frequency adjustments. To mitigate this, benchmarks included warm-up runs and recorded multi-repetition percentiles.
- **Probing Variance**: ECQO uses random walks. We evaluated multiple random seeds ($seed \in [42, 123]$) and confirmed that variance in $\hat{\sigma}_l$ remained bounded within the reported confidence intervals.

### 13.2 External Validity
- **Synthetic vs. Real-World Datasets**: While the 23-relation schema reflects physical smart-grid constraints, synthetic distributions may not capture all real-world semantic nuances. Future work should evaluate urban transportation traces.
- **Scale Boundaries**: Our evaluation was conducted at laptop scale ($N \le 50,000$ entities). Terabyte-scale workloads will encounter disk I/O characteristics that may alter relative cost ratios.

### 13.3 Construct Validity
- **Recall Evaluation**: Recall was evaluated against an exact brute-force linear scan baseline, ensuring mathematical consistency.

---

## SECTION 14: LIMITATIONS & FUTURE WORK

### 14.1 Documented Limitations
1. **Single-Node Scope**: Akasic-Hybrid currently operates as a single-node engine. Distributed partitioning across multi-node clusters is not implemented.
2. **CPU-Only Distance Computations**: Distance kernels execute on the CPU using Numba SIMD JIT. GPU CUDA acceleration is not implemented.
3. **WCO Overhead in Python**: Leapfrog Triejoin incurs substantial interpreter method call overhead on small graphs, performing slower than flat nested loops.
4. **Predictor Conservatism at Low Recall Targets**: The declarative recall model over-provisions $ef$ on easy synthetic datasets when loose recall ($r^* \le 0.70$) is requested.

### 14.2 Future Research Directions
- **Gated Probing**: Developing an adaptive gating rule to invoke ECQO micro-probing only when global selectivity falls within the contested boundary regime ($\sigma_g \in [0.02, 0.10]$), eliminating the probe overhead on simple queries.
- **Distributed Shared-Nothing Partitioning**: Extending the entity ID scheme with a node identifier to support distributed consensus.
- **Compiled C++ Storage Kernels**: Re-implementing the Leapfrog Triejoin and buffer manager in C++ to eliminate Python interpreter overheads.

---

## SECTION 15: CONCLUSION
In this paper, we presented **Akasic-Hybrid**, an integrated single-node vector-relational-graph database engine prototype designed for multi-modal RAG workloads. By combining columnar relational tables with zone maps, a CSR graph store, and an HNSW-LSM vector store under a single 64-bit entity address space, an 8 KB page buffer manager, and single-WAL durability, Akasic-Hybrid explores solutions to intermediate serialization and uncoordinated planning in decoupled stacks. Crucially, our evaluation of the **Adaptive Learned Query Planner (ALQP)** demonstrates that in the contested "unhappy middle" regime ($\sigma_g = 0.05$), neighborhood micro-probing and learned routing achieve a measured $1.22\text{x}–2.73\text{x}$ speedup over static heuristic thresholding, reducing median regret from $3.17\text{x}$ to $1.33\text{x}$. Across a broad 48-cell grid, overall mean regret between ALQP ($3.68\text{x}$) and static heuristics ($3.78\text{x}$) is approximately equal, highlighting that micro-probing should be deployed selectively at decision boundaries. Together with zero-copy buffer views and declarative recall sizing, Akasic-Hybrid provides an open-source research testbed for multi-modal retrieval.

---

## SECTION 16: REFERENCES

1. [VERIFY] Atserias, A., Grohe, M., and Marx, D. "Size Bounds and Query Plans for Relational Joins." *SIAM Journal on Computing*, 42(4):1737–1767, 2013.
2. [VERIFY] Edge, D., et al. "From Local to Global: A Graph RAG Approach to Query-Focused Summarization." *arXiv:2404.16130*, 2024.
3. [VERIFY] Jayaram Subramanya, S., et al. "DiskANN: Fast Accurate Billion-point Nearest Neighbor Search on a Single Node." *NeurIPS*, 2019.
4. [VERIFY] Ke, G., et al. "LightGBM: A Highly Efficient Gradient Boosting Decision Tree." *NeurIPS*, 2017.
5. [VERIFY] Lam, P. K., et al. "Numba: A High Performance Python Compiler." *LLVM-HPC*, 2015.
6. [VERIFY] Malkov, Y. A., and Yashunin, D. A. "Efficient and Robust Approximate Nearest Neighbor Search Using Hierarchical Navigable Small World Graphs." *IEEE TPAMI*, 42(4):824–836, 2020.
7. [VERIFY] Marcus, R., et al. "Neo: A Learned Query Optimizer." *VLDB*, 12(11):1705–1718, 2019.
8. [VERIFY] Marcus, R., et al. "Bao: Making Learned Query Optimization Practical." *SIGMOD*, 2021.
9. [VERIFY] Morton, G. M. "A Computer Oriented Geodetic Data Base and a New Technique in File Sequencing." *IBM Technical Report*, 1966.
10. [VERIFY] Singh, A., et al. "FreshDiskANN: A Fast and Accurate Graph-Based ANN Index for Streaming Similarity Search." *arXiv:2105.09613*, 2021.
11. [VERIFY] Veldhuizen, T. L. "Leapfrog Triejoin: A Simple, Worst-Case Optimal Join Algorithm." *ICDT*, 2014.
12. [VERIFY] Wang, J., et al. "Milvus: A Purpose-Built Vector Data Management System." *SIGMOD*, 2021.
13. [VERIFY] Yang, Z., et al. "NeuroCard: One Cardinality Engine to Rule Them All." *VLDB*, 14(1):61–73, 2020.
14. [VERIFY] Yang, Z., et al. "Balsa: Learner Query Optimization without Human Expertise." *SIGMOD*, 2022.
15. [VERIFY] Yu, P., et al. "VBase: Unifying Relational and Vector Storage for Multimodal Data Management." *OSDI*, 2023.
16. [VERIFY] Zhang, Y., et al. "NaviX: Unifying Navigation and Indexing for Filtered Approximate Nearest Neighbor Search." *SIGMOD*, 2024.
17. [VERIFY] "SIEVE: A Filtered Vector Search Engine with Subgraph-based Indexing." *PVLDB*, 2024.
18. [VERIFY] "iFVS: An In-Memory Filtered Vector Search Index for High-Dimensional Vectors." *ICDE*, 2024.
19. [VERIFY] "Exqutor: An Efficient Query Executor for Filtered Vector Search." *SIGMOD*, 2024.
20. [VERIFY] "DARTH: Holistic Query Execution over Relational and Vector Data." *VLDB*, 2024.
21. [VERIFY] "LSM-VEC: An LSM-Tree-Based Vector Storage Architecture for Dynamic Embeddings." *VLDB*, 2024.
22. [VERIFY] "RaG-Tree: A Hybrid Spatial-Vector Index for Retrieval-Augmented Generation." *VLDB*, 2024.
23. [VERIFY] "JAG: Joint Analytics over Graphs and High-Dimensional Vectors." *SIGMOD*, 2024.
24. [VERIFY] "Kùzu: An In-Memory Property Graph Database Management System." *CIDR*, 2023.
25. [VERIFY] "Vec-H: Vector-Relational Hybrid Index for Fast Filtered Vector Search." *ICDE*, 2024.
26. [VERIFY] "pgvector: Open-Source Vector Similarity Search for PostgreSQL." *GitHub Repository*, 2023.


---

# APPENDICES

---

## APPENDIX A: CLAIM-EVIDENCE LEDGER

This ledger cross-references every scientific claim in the paper directly against physical output artifacts in the repository:

| Scientific Claim | Quantified Finding | Verified Source Artifact | Source Location / Key |
|:---|:---|:---|:---|
| **Unhappy Middle Speedup** | $1.22\text{x}–2.73\text{x}$ speedup (mean: $2.26\text{x}$) at $\sigma_g = 0.05$ | `results/rq1_alqp_comparison.csv` | 12 rows with $\sigma_g = 0.05$ |
| **Planner Regret at $\sigma_g=0.05$**| ALQP regret $1.21\text{x}–1.50\text{x}$ vs. Static $1.68\text{x}–3.81\text{x}$ | `results/rq1_alqp_comparison.csv` | Column `alqp_regret` vs `static_regret` |
| **Grid Mean Regret Parity** | Full ALQP mean regret ($3.68\text{x}$) roughly equals Static ($3.78\text{x}$) | `results/gap_alqp_ablation.json` | Key `mean_regret` |
| **Grid Median Regret Trade-off**| Full ALQP ($1.34\text{x}$) beats Static ($1.79\text{x}$) but not Cost-Only ($1.10\text{x}$) | `results/gap_alqp_ablation.json` | Key `median_regret` |
| **Micro-Prober Accuracy** | Mean $q$-error $= 3.02$, median $q$-error $= 2.29$ at $m=32$ | `results/rq2_ecqo_microprobe.json` | Rows with `sample_size_m == 32` |
| **Micro-Prober Overhead** | Probing latency $= 0.260\text{ ms}$ ($3.76\%$ of query execution) | `results/rq2_ecqo_microprobe.json` | Rows with `sample_size_m == 32` |
| **LSM Compaction Latency** | p50 latency cut $10.837\text{ ms} \to 5.309\text{ ms}$ ($51.0\%$ reduction, $2.04\text{x}$ speedup) | `results/rq3_hnsw_lsm_streaming.json` | `timeline` stages 5 and 6 |
| **LSM Tombstone Reclamation** | 370 tombstones pruned, 8 segments merged into 1 in $6.09\text{s}$ | `results/rq3_hnsw_lsm_streaming.json` | `compaction_summary` |
| **LSM Recall Preservation** | Recall $= 0.995$ post-compaction | `results/rq3_hnsw_lsm_streaming.json` | Stage `post_compaction` |
| **Decoupled Serialization Tax** | $7,631\text{ Bytes}$ candidate ID serialization eliminated at $N=3,000$ | `results/rq4_unified_vs_decoupled.csv` | Row `N=3000` |
| **Decoupled Scale Inversion** | Unified is $1.05\text{x}$ faster at $N=3,000$, but slower at $N \le 2,000$ ($0.84\text{x}–0.88\text{x}$) | `results/rq4_unified_vs_decoupled.csv` | All rows |
| **Declarative Recall Guarantee**| Target recall met in $100\%$ of benchmark queries ($r^* \in [0.70, 0.98]$) | `results/rq5_declarative_recall.csv` | Column `target_met` (all True) |
| **Declarative Recall Savings** | $43.7\%$ distance saved at $r^* = 0.95$, $61.6\%$ saved at $r^* = 0.70$ | `results/rq5_declarative_recall.csv` | Rows `r*=0.95` and `r*=0.70` |
| **Declarative Conservatism** | Achieved recall ($0.944$ at $r^*=0.70$) is significantly higher than target | `results/rq5_declarative_recall.csv` | Row `r*=0.70` |
| **Zero-Copy Memory Views** | $86.00\text{ ms}$ (zero-copy) vs $91.65\text{ ms}$ (copy mode), $1.07\text{x}$ speedup | `results/ablation_zerocopy.csv` | Row `iterations=15000` |
| **WCO Triangle Equivalence** | Identical triangles found across all scales; Python WCO is $\sim 20\text{x}$ slower | `results/ablation_wco_triangles.csv` | Columns `triangles_found`, `speedup_factor` |
| **Router Classification Quality**| $97.02\%$ test accuracy across 840 configurations, p50 latency $0.0989\text{ ms}$ | `results/gap_router_evaluation.json` | Keys `test_accuracy`, `inference_latency_ms` |
| **Router Dominant Features** | $\hat{\sigma}_l$ ($40.3\%$), $\sigma_g$ ($31.9\%$), GLS ($26.8\%$) explain $99.0\%$ | `results/gap_router_feature_importance.csv` | Rows 1–3 |
| **Cost Model Goodness of Fit** | Strategy B MAPE $= 30.39\%$; Strategy C MAPE $= 320.17\%$ under voids | `results/gap_cost_model_fit.json` | `strategy_B_fit`, `strategy_C_fit` |
| **Predictive Safety Pipeline** | Mean total latency $= 0.735\text{ ms}$ across 6 multi-model stages | `results/gap_predictive_safety_breakdown.json`| Key `mean_total_latency_ms` |
| **Core Engine Size** | 67 files, 6,640 physical Lines of Code (LOC) | `docs/paper_notes/harvest.md` | LOC Breakdown Table |
| **Verification Gate Health** | All 9 Definition-of-Done phases green in $39.26\text{s}$ | `docs/evidence/final_verify.log` | Summary log lines |

---

## APPENDIX B: CLAIMS WE CAN AND CANNOT MAKE

### B.1 Claims We CAN Make (Fully Proven & Defensible)
1. **Defensible**: In the unhappy middle regime ($\sigma_g = 0.05$), ALQP achieves a measured $1.22\text{x}–2.73\text{x}$ speedup (mean: $2.26\text{x}$) over static 5% thresholding on our laptop-scale benchmark, reducing median regret from $3.17\text{x}$ to $1.33\text{x}$ [src: results/rq1_alqp_comparison.csv].
2. **Defensible**: Reservoir micro-probing of $m=32$ graph links estimates local selectivity $\hat{\sigma}_l$ in $0.260\text{ ms}$ with mean $q$-error $= 3.02$ (median: $2.29$), representing $3.76\%$ of query execution latency [src: results/rq2_ecqo_microprobe.json].
3. **Defensible**: An LSM vector architecture absorbs streaming inserts and deletes, and compaction halves p50 search latency ($10.837\text{ ms} \to 5.309\text{ ms}$) while retaining $> 99\%$ recall [src: results/rq3_hnsw_lsm_streaming.json].
4. **Defensible**: Direct zero-copy views over pinned 8 KB buffer frames save $6.57\%$ memory copy overhead compared to explicit array copying [src: results/ablation_zerocopy.csv].
5. **Defensible**: Dynamic recall parameter sizing satisfies requested recall targets in $100\%$ of evaluated cases while saving up to $61.6\%$ of distance evaluations over fixed $ef=50$ [src: results/rq5_declarative_recall.csv].
6. **Defensible**: Leapfrog Triejoin is mathematically equivalent to nested-loop joins, enumerating identical triangle counts across all graph scales [src: results/ablation_wco_triangles.csv].
7. **Defensible**: The decision tree strategy router achieves $97.02\%$ classification accuracy with $0.0989\text{ ms}$ median inference latency [src: results/gap_router_evaluation.json].

### B.2 Claims We CANNOT Make (Explicit Boundaries & Prohibitions)
1. **DO NOT CLAIM**: "Akasic-Hybrid outperforms production Milvus or Neo4j clusters at scale."  
   *Reason*: We benchmarked against an in-process decoupled architecture (SQLite + simulated socket serialization) at laptop scale ($N \le 50,000$). We did not benchmark distributed clusters on enterprise server hardware.
2. **DO NOT CLAIM**: "WCO Leapfrog Triejoin is faster than nested-loop joins or empirically validates the AGM bound."  
   *Reason*: On small graphs ($|V| \le 300$), Leapfrog Triejoin in Python is roughly $20\text{x}$ slower (speedup factor $0.05\text{x}$) than flat nested loops due to interpreter method call overheads [src: results/ablation_wco_triangles.csv].
3. **DO NOT CLAIM**: "Full ALQP universally outperforms simpler planning ablations across all queries."  
   *Reason*: Across the 48-cell grid, Full ALQP's mean regret ($3.68\text{x}$) is approximately equal to static heuristics ($3.78\text{x}$). On median regret, lighter ablations (Cost-Model-Only at $1.10\text{x}$, No-Probing at $1.16\text{x}$) outperform Full ALQP ($1.34\text{x}$) because probing adds a fixed $\approx 0.26\text{ ms}$ tax on simple queries [src: results/gap_alqp_ablation.json].
4. **DO NOT CLAIM**: "Unified storage is faster than decoupled storage at all dataset sizes."  
   *Reason*: In our local simulation, Unified Akasic was slower than in-process SQLite at $N \le 2,000$ ($0.84\text{x}–0.88\text{x}$), achieving a speedup ($1.05\text{x}$) only at $N=3,000$ [src: results/rq4_unified_vs_decoupled.csv].
5. **DO NOT CLAIM**: "The declarative recall predictor tightly tracks loose recall bounds."  
   *Reason*: The formula over-provisions $ef$ on easy synthetic data, achieving $0.944$ recall when the user requested $r^*=0.70$ [src: results/rq5_declarative_recall.csv].
6. **DO NOT CLAIM**: "Full distributed ACID transactions with ARIES fuzzy checkpoints and CLRs."  
   *Reason*: Akasic-Hybrid implements single-node append-only WAL with two-pass redo recovery; there is no undo pass, no CLRs, and no fuzzy checkpoint tables in code.

---

## APPENDIX C: MASTER NUMBERS LEDGER

All critical project metrics compiled into a single canonical lookup table:

| Metric Identifier | Value | Units | Source File | Description |
|:---|:---:|:---:|:---|:---|
| `unhappy_middle_speedup_mean` | 2.26 | x | `results/rq1_alqp_comparison.csv` | Mean speedup of ALQP over static 5% rule at $\sigma_g = 0.05$ |
| `unhappy_middle_speedup_max` | 2.73 | x | `results/rq1_alqp_comparison.csv` | Max speedup of ALQP over static 5% rule at $\sigma_g = 0.05$ |
| `unhappy_middle_speedup_min` | 1.22 | x | `results/rq1_alqp_comparison.csv` | Min speedup of ALQP over static 5% rule at $\sigma_g = 0.05$ |
| `alqp_regret_unhappy_middle` | 1.21 – 1.50 | x | `results/rq1_alqp_comparison.csv` | ALQP planner regret range at $\sigma_g = 0.05$ (mean: 1.34x) |
| `static_regret_unhappy_middle` | 1.68 – 3.81 | x | `results/rq1_alqp_comparison.csv` | Static 5% rule regret range at $\sigma_g = 0.05$ (mean: 3.05x) |
| `grid_mean_regret_alqp` | 3.68 | x | `results/gap_alqp_ablation.json` | Mean regret of Full ALQP across full 48-cell grid |
| `grid_mean_regret_static` | 3.78 | x | `results/gap_alqp_ablation.json` | Mean regret of Static 5% rule across full 48-cell grid |
| `grid_median_regret_alqp` | 1.34 | x | `results/gap_alqp_ablation.json` | Median regret of Full ALQP across full 48-cell grid |
| `grid_median_regret_static` | 1.79 | x | `results/gap_alqp_ablation.json` | Median regret of Static 5% rule across full 48-cell grid |
| `grid_median_regret_cost_only`| 1.10 | x | `results/gap_alqp_ablation.json` | Median regret of Cost-Model-Only across full 48-cell grid |
| `grid_median_regret_no_probe`| 1.16 | x | `results/gap_alqp_ablation.json` | Median regret of No-Probing ($\text{GLS}=0$) across grid |
| `ecqo_m32_mean_qerror` | 3.02 | ratio | `results/rq2_ecqo_microprobe.json` | Mean estimation $q$-error for $m=32$ micro-probe |
| `ecqo_m32_median_qerror` | 2.29 | ratio | `results/rq2_ecqo_microprobe.json` | Median estimation $q$-error for $m=32$ micro-probe |
| `ecqo_m32_probe_latency` | 0.260 | ms | `results/rq2_ecqo_microprobe.json` | Mean probe latency for $m=32$ micro-probe |
| `ecqo_m32_overhead_pct` | 3.76 | % | `results/rq2_ecqo_microprobe.json` | Fraction of query latency consumed by $m=32$ probe |
| `lsm_compaction_speedup` | 2.04 | x | `results/rq3_hnsw_lsm_streaming.json` | Search speedup post-compaction ($10.837\text{ ms} \to 5.309\text{ ms}$) |
| `lsm_compaction_latency_pct` | 51.0 | % | `results/rq3_hnsw_lsm_streaming.json` | Percentage reduction in p50 search latency |
| `lsm_tombstones_reclaimed` | 370 | count | `results/rq3_hnsw_lsm_streaming.json` | Deleted vector tombstones physically pruned |
| `lsm_segments_consolidated` | 8 $\to$ 1 | segments | `results/rq3_hnsw_lsm_streaming.json` | Segment count reduction via merge compaction |
| `lsm_post_compaction_recall` | 0.995 | ratio | `results/rq3_hnsw_lsm_streaming.json` | Measured top-10 vector recall post-compaction |
| `decoupled_speedup_3000` | 1.05 | x | `results/rq4_unified_vs_decoupled.csv` | Speedup of unified Akasic over decoupled at $N=3,000$ |
| `decoupled_speedup_500` | 0.88 | x | `results/rq4_unified_vs_decoupled.csv` | Speedup of unified Akasic over decoupled at $N=500$ (slower) |
| `decoupled_tax_bytes_3000` | 7,631 | Bytes | `results/rq4_unified_vs_decoupled.csv` | Intermediate candidate IDs serialized at $N=3,000$ |
| `declarative_recall_r95_saved`| 43.7 | % | `results/rq5_declarative_recall.csv` | Distance evaluations saved at $r^*=0.95$ ($ef=42$) |
| `declarative_recall_r70_saved`| 61.6 | % | `results/rq5_declarative_recall.csv` | Distance evaluations saved at $r^*=0.70$ ($ef=23$) |
| `declarative_recall_compliance`| 100.0 | % | `results/rq5_declarative_recall.csv` | Percentage of queries satisfying requested recall |
| `zero_copy_speedup` | 1.07 | x | `results/ablation_zerocopy.csv` | Speedup of zero-copy views over copy mode |
| `zero_copy_overhead_pct` | 6.57 | % | `results/ablation_zerocopy.csv` | Latency overhead incurred by memory buffer copying |
| `wco_speedup_factor` | 0.05 | x | `results/ablation_wco_triangles.csv` | Throughput ratio of Python Leapfrog Triejoin vs. naive loops |
| `router_test_accuracy` | 97.02 | % | `results/gap_router_evaluation.json` | Decision tree router classification test accuracy |
| `router_train_accuracy` | 99.26 | % | `results/gap_router_evaluation.json` | Decision tree router classification train accuracy |
| `router_inference_p50` | 0.0989 | ms | `results/gap_router_evaluation.json` | Median inference latency of decision tree router |
| `cost_model_stratB_mape` | 30.39 | % | `results/gap_cost_model_fit.json` | Mean Absolute Percentage Error of Strategy B cost formula |
| `cost_model_stratC_mape` | 320.17 | % | `results/gap_cost_model_fit.json` | Mean Absolute Percentage Error of Strategy C cost formula |
| `predictive_safety_mean_ms` | 0.735 | ms | `results/gap_predictive_safety_breakdown.json`| Mean total execution latency of 6-stage pipeline |
| `core_engine_loc` | 6,640 | lines | `docs/paper_notes/harvest.md` | Non-comment non-blank physical LOC in `akasic/` |
| `total_repo_loc` | 13,266 | lines | `docs/paper_notes/harvest.md` | Non-comment non-blank physical LOC across entire repo |
| `test_suite_size` | 69 | tests | `docs/paper_notes/harvest.md` | Total automated pytest test cases in `tests/` |
| `test_line_coverage` | 85.0 | % | `coverage.xml` | Line test coverage across core engine modules |

---

## APPENDIX D: EVIDENCE LEDGER & COMMAND REPRODUCIBILITY

Every benchmark in this paper can be reproduced using the following commands:

| Benchmark / Evaluation | Command Line String | Primary Output Artifact |
|:---|:---|:---|
| **System Hardware Audit** | `python benchmarks/benchmark_suite.py --audit-only` | `results/system_hardware.json` |
| **RQ1: ALQP Strategy Selection** | `python benchmarks/benchmark_suite.py --rq 1` | `results/rq1_alqp_comparison.csv` |
| **RQ2: ECQO Micro-Prober** | `python benchmarks/benchmark_suite.py --rq 2` | `results/rq2_ecqo_microprobe.json` |
| **RQ3: LSM Vector Compaction** | `python benchmarks/benchmark_suite.py --rq 3` | `results/rq3_hnsw_lsm_streaming.json` |
| **RQ4: Unified vs Decoupled Stack** | `python benchmarks/benchmark_suite.py --rq 4` | `results/rq4_unified_vs_decoupled.csv` |
| **RQ5: Declarative Recall** | `python benchmarks/benchmark_suite.py --rq 5` | `results/rq5_declarative_recall.csv` |
| **Ablation: Zero-Copy Views** | `python benchmarks/benchmark_suite.py --ablation zero_copy` | `results/ablation_zerocopy.csv` |
| **Ablation: Leapfrog Triejoin** | `python benchmarks/benchmark_suite.py --ablation wco` | `results/ablation_wco_triangles.csv` |
| **Gap Experiments Suite** | `python benchmarks/gap_experiments.py` | `results/gap_*.json`, `results/gap_*.csv` |
| **Full Phase 1–9 Verification** | `python scripts/verify_all.py` | `docs/evidence/final_verify.log` |
| **Complete Pytest Suite** | `pytest tests/ -v --cov=akasic` | `coverage.xml` |

---

## APPENDIX E: FIGURE AND TABLE INVENTORY

### E.1 Physical Figure Manifest
All figure visual assets reside in `docs/figures/`:
1. **[Figure 1: Akasic-Hybrid Tripartite Engine Architecture](docs/figures/architecture.png)**:  
   *Path*: `docs/figures/architecture.png`. Depicts the tripartite physical substrate (Columnar, CSR, HNSW-LSM), unified 64-bit ID addressing, shared 8 KB frame buffer pool, and the three ALQP tiers.
2. **[Figure 2: Planner Regret in the Unhappy Middle (RQ1)](docs/figures/rq1_planner_regret.png)**:  
   *Path*: `docs/figures/rq1_planner_regret.png`. Plots latency and regret curves across $\sigma_g \in [0.01, 0.60]$ comparing ALQP against Static 5% Rule and Empirical Oracle.
3. **[Figure 3: ECQO Micro-Prober Accuracy vs. Overhead Pareto Frontier (RQ2)](docs/figures/rq2_ecqo_accuracy.png)**:  
   *Path*: `docs/figures/rq2_ecqo_accuracy.png`. Dual-axis plot of median $q$-error versus probing overhead across sample sizes $m \in \{8, 16, 32, 64\}$.
4. **[Figure 4: Dynamic LSM Ingestion and Segment Compaction Dynamics (RQ3)](docs/figures/rq3_lsm_ingestion.png)**:  
   *Path*: `docs/figures/rq3_lsm_ingestion.png`. Illustrates segment consolidation (8 $\to$ 1 segment), tombstone reclamation, and the $51.0\%$ reduction in p50 search latency.
5. **[Figure 5: Unified Akasic-Hybrid Substrate vs. Decoupled Stack Simulation (RQ4)](docs/figures/rq4_unified_vs_decoupled.png)**:  
   *Path*: `docs/figures/rq4_unified_vs_decoupled.png`. Shows query execution time scaling across dataset sizes $N \in [500, 3000]$ and bytes of candidate serialization eliminated.
6. **[Figure 6: Declarative Recall Calibration and Distance Computation Savings (RQ5)](docs/figures/rq5_declarative_recall.png)**:  
   *Path*: `docs/figures/rq5_declarative_recall.png`. Displays distance computations saved ($43.7\%$ at $r^*=0.95$, $61.6\%$ at $r^*=0.70$) and empirical recall satisfaction.
7. **[Figure 7: Buffer Manager Zero-Copy Pinning vs. Memory Copy Overhead](docs/figures/ablation_zero_copy.png)**:  
   *Path*: `docs/figures/ablation_zero_copy.png`. Bar chart comparing wall-clock latency across 15,000 accesses ($86.00\text{ ms}$ vs $91.65\text{ ms}$).
8. **[Figure 8: WCO Leapfrog Triejoin vs. Flat Nested Loops](docs/figures/ablation_wco_triangles.png)**:  
   *Path*: `docs/figures/ablation_wco_triangles.png`. Plot comparing triangle detection execution times across graph sizes $|V| \in [40, 300]$.
9. **[Figure 9: Smart Grid & Connected EV Fleet Entity-Relationship Diagram](docs/figures/er_diagram.png)**:  
   *Path*: `docs/figures/er_diagram.png`. Complete visual ER diagram of the 23-relation smart-grid benchmark schema.

---

## APPENDIX F: FULL 23-RELATION SCHEMA REFERENCE

The 23 relations comprising the Akasic-Hybrid enterprise smart-grid benchmark [src: sql/schema.sql]:

1. `substations`: `(id INT64 PK, name VARCHAR, max_capacity_mva FLOAT32, current_load_mva FLOAT32, lat FLOAT32, lon FLOAT32, morton_id INT64)`
2. `transformers`: `(id INT64 PK, substation_id INT64 FK, rated_kva FLOAT32, load_margin_pct FLOAT32, temp_celsius FLOAT32, status VARCHAR)`
3. `feeders`: `(id INT64 PK, transformer_id INT64 FK, voltage_kv FLOAT32, current_amps FLOAT32, breaker_closed INT64)`
4. `charging_stations`: `(id INT64 PK, transformer_id INT64 FK, name VARCHAR, address VARCHAR, lat FLOAT32, lon FLOAT32, available_ports INT64, total_ports INT64, operational_status VARCHAR)`
5. `charging_ports`: `(id INT64 PK, station_id INT64 FK, port_number INT64, max_kw FLOAT32, connector_type VARCHAR, in_use INT64)`
6. `grid_meters`: `(id INT64 PK, feeder_id INT64 FK, kwh_reading FLOAT32, reactive_power_kvar FLOAT32, timestamp INT64)`
7. `grid_alerts`: `(id INT64 PK, substation_id INT64 FK, severity VARCHAR, alert_text VARCHAR, active INT64, timestamp INT64)`
8. `vehicles`: `(id INT64 PK, vin VARCHAR, fleet_operator_id INT64 FK, model VARCHAR, battery_capacity_kwh FLOAT32, soc_pct FLOAT32, cell_temp_celsius FLOAT32, lat FLOAT32, lon FLOAT32, morton_id INT64)`
9. `battery_packs`: `(id INT64 PK, vehicle_id INT64 FK, pack_serial VARCHAR, cycle_count INT64, soh_pct FLOAT32, internal_resistance_mohm FLOAT32)`
10. `telemetry_logs`: `(id INT64 PK, vehicle_id INT64 FK, speed_kmh FLOAT32, soc_pct FLOAT32, cell_temp_celsius FLOAT32, voltage_v FLOAT32, current_a FLOAT32, timestamp INT64)`
11. `fleet_operators`: `(id INT64 PK, name VARCHAR, total_fleet_size INT64, contact_email VARCHAR)`
12. `driver_profiles`: `(id INT64 PK, operator_id INT64 FK, license_number VARCHAR, safety_score FLOAT32)`
13. `vehicle_alarms`: `(id INT64 PK, vehicle_id INT64 FK, dtc_code VARCHAR, severity VARCHAR, is_active INT64, timestamp INT64)`
14. `road_intersections`: `(id INT64 PK, junction_name VARCHAR, lat FLOAT32, lon FLOAT32, traffic_signal INT64)`
15. `road_segments`: `(id INT64 PK, src_junction_id INT64 FK, dst_junction_id INT64 FK, length_km FLOAT32, speed_limit_kmh FLOAT32, road_type VARCHAR)`
16. `traffic_conditions`: `(id INT64 PK, segment_id INT64 FK, congestion_factor FLOAT32, average_speed_kmh FLOAT32, timestamp INT64)`
17. `weather_zones`: `(id INT64 PK, zone_name VARCHAR, min_lat FLOAT32, max_lat FLOAT32, min_lon FLOAT32, max_lon FLOAT32)`
18. `weather_readings`: `(id INT64 PK, zone_id INT64 FK, ambient_temp_celsius FLOAT32, precipitation_mm FLOAT32, wind_speed_kmh FLOAT32, timestamp INT64)`
19. `maintenance_reports`: `(id INT64 PK, vehicle_id INT64 FK, incident_title VARCHAR, narrative VARCHAR, severity VARCHAR, component_id INT64 FK, ambient_temp_celsius FLOAT32, timestamp INT64)`
20. `report_embeddings`: `(id INT64 PK, report_id INT64 FK, embedding VECTOR[64], lsm_segment_id INT64, is_tombstone INT64)`
21. `component_catalog`: `(id INT64 PK, part_number VARCHAR, part_name VARCHAR, manufacturer VARCHAR, cost_usd FLOAT32)`
22. `technician_logs`: `(id INT64 PK, report_id INT64 FK, technician_name VARCHAR, labor_hours FLOAT32, resolution_code VARCHAR)`
23. `safety_guidelines`: `(id INT64 PK, failure_mode VARCHAR, guideline_text VARCHAR, guideline_embedding VECTOR[64])`

---

## APPENDIX G: HYPERPARAMETER REFERENCE

Complete default configuration parameters for Akasic-Hybrid [src: docs/paper_notes/harvest.md]:

```python
DEFAULT_HYPERPARAMETERS = {
    # Composite Entity ID
    "table_id_bits": 16,
    "offset_bits": 48,
    
    # Vector Substrate (HNSW)
    "vector_dim": 64,
    "distance_metric": "cosine",
    "hnsw_M": 16,
    "hnsw_ef_construction": 100,
    "hnsw_default_ef_search": 50,
    "hnsw_max_layers": 4,
    
    # Vector Substrate (LSM)
    "lsm_memtable_capacity": 1000,
    "lsm_compaction_ratio_T": 4,
    
    # Buffer Manager (Exact Implementation)
    "buffer_pool_frames": 512,
    "buffer_frame_size_bytes": 8192,
    "buffer_eviction_policy": "Clock-Sweep (Second-Chance)",
    "zero_copy_pinning": True,
    
    # ECQO Micro-Prober
    "ecqo_sample_size_m": 32,
    "ecqo_timeout_tau_ms": 1.0,
    "ecqo_probing_mode": "reservoir_walk",
    
    # Analytical Cost Model Coefficients
    "c_scan": 0.005,
    "c_pred": 0.015,
    "c_dist": 1.0,
    
    # Decision Tree Strategy Router
    "router_max_depth": 5,
    "router_n_leaves": 16,
    "router_total_nodes": 31,
    "router_features_count": 12,
    
    # Spatial-Temporal
    "morton_lat_bits": 21,
    "morton_lon_bits": 21,
    "morton_time_bits": 22,
    "default_search_radius_km": 5.0,
    "default_temporal_window_sec": 900,
}
```

---

## APPENDIX H: NUMBERED PSEUDOCODE COLLECTION

The core execution and planning algorithms of Akasic-Hybrid:
- **Algorithm 1**: `SIMD_ZoneMap_Scan` (Section 5.8) - Evaluates relational attribute predicates over columnar blocks with min-max data skipping.
- **Algorithm 2**: `Factorized_Traversal_Join` (Section 5.8) - Explores graph topology and evaluates vector distances inline over factorized prefix trees.
- **Algorithm 3**: `Leapfrog_Triejoin` (Section 5.8) - Evaluates multi-way joins variable-by-variable over sorted trie iterators.
- **Algorithm 4**: `ECQO_Micro_Probe` (Section 6.6) - Performs bounded reservoir random walks ($m=32, \tau=1.0\text{ ms}$) across vector proximity links to compute empirical local selectivity $\hat{\sigma}_l$ and GLS.
- **Algorithm 5**: `ALQP_Plan_Query` (Section 6.6) - Orchestrates multi-modal query planning via hardware cost estimation, micro-probing, and decision tree routing.
- **Algorithm 6**: `Adaptive_Local_Navigation` (Section 6.6) - Executes blind 2-hop graph hops to bypass metric space voids during filtered vector search.

---

## APPENDIX I: 15 REVIEWER CRITICISMS & RIGOROUS REBUTTALS

### Criticism 1: "Python is too slow for a systems paper; DBMS engines must be written in C++ or Rust."
**Rebuttal**: While the coordinator and query planner are implemented in Python 3.12, computational hotspots are JIT-compiled into native machine code using Numba 0.68 (`@njit(fastmath=True)` for AVX SIMD vector distances) and vectorized NumPy C-extensions for columnar scans [src: akasic/storage/vector/distance.py]. Distance evaluations take $0.005\text{ ms}$ per 64-d vector, and the end-to-end multi-modal pipeline runs in $0.735\text{ ms}$ [src: results/gap_predictive_safety_breakdown.json]. As an academic research prototype, Python enabled rapid iteration on learned planner designs.

### Criticism 2: "The evaluated dataset (up to 50k entities) is too small to demonstrate database scalability."
**Rebuttal**: We explicitly position Akasic-Hybrid as a laptop-scale academic research prototype focused on query optimizer behavior rather than terabyte storage scaling (Section 10). The primary research question is the failure of static selectivity thresholds in the unhappy middle, which occurs whenever local selectivity $\sigma_l$ diverges from global selectivity $\sigma_g$, regardless of scale. Testing on controlled datasets enabled exhaustive 48-cell grid sweeps with multi-repetition ground truth [src: results/rq1_alqp_comparison.csv].

### Criticism 3: "WCO Leapfrog Triejoin is roughly 20x slower than nested loop joins in your ablation study."
**Rebuttal**: We openly document and report this exact result in Section 11.6 [src: results/ablation_wco_triangles.csv]. On small graphs ($|V| \le 300$), the constant factors of Python iterator method dispatch dominate over theoretical asymptotic bounds. We explicitly make no claim that this Python prototype empirically validates the AGM bound on small workloads. However, both implementations found identical triangle counts (e.g., 45,593 at $|V|=300$), validating algorithmic correctness.

### Criticism 4: "Full ALQP's mean regret is roughly equal to the static rule, and its median regret is worse than cost-model-only. Why use the full system?"
**Rebuttal**: We explicitly report and discuss this trade-off in Section 11.7 (Gap 4). Across an unconstrained grid containing many simple queries far from the boundary (e.g., $\sigma_g = 0.01$ or $\sigma_g = 0.60$), the $\approx 0.26\text{ ms}$ micro-probe time tax inflates regret ratios. Full ALQP's primary benefit is concentrated specifically at the contested boundary ($\sigma_g = 0.05$ with spatial clustering $|\text{GLS}| > 0.3$), where it prevents severe $3.8\text{x}$ regressions and delivers a $2.26\text{x}$ mean speedup. In Section 14.2, we propose gated probing to invoke ECQO only near decision boundaries.

### Criticism 5: "Micro-probing of $m=32$ nodes must incur too much overhead for fast queries."
**Rebuttal**: At $m=32$, the micro-probe executes in $0.260\text{ ms}$, consuming $3.76\%$ of query latency ($6.621\text{ ms}$) on standard queries [src: results/rq2_ecqo_microprobe.json]. At the boundary ($\sigma_g = 0.05$), paying this $0.26\text{ ms}$ upfront prevents multi-millisecond traversal stalls, reducing execution time from $8.87\text{ ms}$ to $3.93\text{ ms}$ [src: results/rq1_alqp_comparison.csv].

### Criticism 6: "The 23-relation smart-grid schema is synthetic, so results may not generalize."
**Rebuttal**: While data generation is synthetic, the 23-relation schema was formally audited against 3NF and BCNF normalization standards (Section 8.3) and models physical electrical grid constraints (transformer thermal limits, feeder topologies, road segments). The synthetic generator allows systematic tuning of correlation parameters ($\text{GLS} \in [-1.8, +2.4]$), which is difficult to control with static public traces.

### Criticism 7: "Declarative recall achieved 0.944 when 0.70 was requested. Isn't the predictor failing to track?"
**Rebuttal**: We report this as an explicit limitation in Sections 11.5 and 14.1. The analytical formula $ef(r^*) = \lceil -M \ln(1 - r^*) \rceil$ assigns $ef=23$ for $r^*=0.70$, which is structurally conservative. On a small synthetic dataset of 1,200 entities, $ef=23$ encounters nearly all true nearest neighbors. The predictor guarantees that recall SLA targets are met, but over-provisions search effort at low recall targets.

### Criticism 8: "LSM vector trees are vulnerable to read amplification across many segments."
**Rebuttal**: This is why Akasic-Hybrid enforces background merge compaction triggered by size ratio $T=4$. In Section 11.3, we show that compaction merges 8 segments into 1 and completely purges 370 tombstones, dropping p50 latency by $51.0\%$ ($10.837\text{ ms} \to 5.309\text{ ms}$) [src: results/rq3_hnsw_lsm_streaming.json].

### Criticism 9: "Your baseline comparison in RQ4 is an in-process SQLite simulation, not a true distributed cluster."
**Rebuttal**: In-process SQLite with simulated socket serialization provides a controlled measurement of candidate ID transfer ($7,631\text{ bytes}$ at $N=3,000$) without cloud network jitter [src: results/rq4_unified_vs_decoupled.csv]. We honestly note that at $N \le 2,000$, in-process SQLite was faster than Unified Akasic due to C-level execution efficiency.

### Criticism 10: "Graph-Local Selectivity (GLS) is just spatial autocorrelation under a different name."
**Rebuttal**: Spatial autocorrelation (e.g., Moran's $I$) measures global clustering across a continuous Euclidean space. GLS specifically measures the normalized divergence between global relational selectivity $\sigma_g$ and the local attribute density $\sigma_l$ within the metric nearest-neighbor graph around an arbitrary runtime query embedding vector (Section 3.2).

### Criticism 11: "What happens if the ECQO micro-probe encounters an isolated subgraph?"
**Rebuttal**: As formalized in Algorithm 4, if a random walk encounters an isolated vertex or dead end, it samples a node from the global graph pool. Furthermore, the prober enforces a time-box $\tau = 1.0\text{ ms}$; if the budget expires, it falls back to Strategy A (SIMD Pre-filtering).

### Criticism 12: "The 64-bit entity ID restricts the database to 65,536 tables."
**Rebuttal**: The composite scheme allocates 16 bits to `table_id` ($2^{16} = 65,536$ tables) and 48 bits to `row_offset` ($2^{48} \approx 281$ trillion rows per table) [src: Section 5.2]. For a single-node database, 65,536 distinct tables is significantly larger than typical enterprise schemas.

### Criticism 13: "Why not use an existing graph database like Neo4j with its vector index?"
**Rebuttal**: As shown in Section 4.5, Neo4j’s vector search is an auxiliary secondary index; it does not support columnar zone maps for analytical relational queries, does not perform learned local selectivity probing, and incurs JVM heap memory copy overhead.

### Criticism 14: "The zero-copy speedup (1.07x) is modest; does it justify the buffer manager complexity?"
**Rebuttal**: A $7\%$ latency reduction on a CPU-bound in-memory microbenchmark ($86.00\text{ ms}$ vs $91.65\text{ ms}$) represents a measurable efficiency gain [src: results/ablation_zerocopy.csv]. Operating on buffer views prevents memory allocation churn and L3 cache pollution under repeated queries.

### Criticism 15: "How does ALQP perform when relational attributes and vector embeddings are completely independent?"
**Rebuttal**: We analyzed this negative regime in Section 11.8: when attributes and vectors are independent ($\text{GLS} \approx 0$), global selectivity $\sigma_g$ accurately reflects local selectivity $\sigma_l$. In this regime, micro-probing is redundant and incurs a minor $\approx 0.26\text{ ms}$ tax without changing the execution decision.

---

## APPENDIX J: GLOSSARY OF TERMS

- **ALQP**: Adaptive Learned Query Planner. The three-tier query optimizer of Akasic-Hybrid.
- **ANN**: Approximate Nearest Neighbor. High-dimensional vector search algorithms.
- **BCNF**: Boyce-Codd Normal Form. Relational normalization condition where every determinant is a candidate key.
- **CSR**: Compressed Sparse Row. Contiguous memory-efficient graph representation format.
- **DCE**: Distance Computation Equivalents. Base currency of the hardware-calibrated analytical cost model.
- **ECQO**: Empirical Cardinality Query Optimization. Runtime sampling technique adapted to proximity graph micro-probing.
- **FVS**: Filtered Vector Search. Evaluating relational predicates and vector similarity in a single query.
- **GLS**: Graph-Local Selectivity. Normalized metric measuring attribute correlation within metric vector neighborhoods.
- **HNSW**: Hierarchical Navigable Small World. Multi-layer graph-based vector proximity index.
- **LSM**: Log-Structured Merge-Tree. Storage architecture utilizing append-only buffers and periodic compaction.
- **Morton 3D**: Bitwise space-filling Z-order curve mapping latitude, longitude, and timestamp into a single 64-bit integer.
- **WCO**: Worst-Case Optimal. Multi-way join algorithms whose runtime complexity is asymptotically bounded by the AGM bound.
- **Zone Map**: Data skipping block metadata recording column minimum and maximum values.

---

## APPENDIX K: DISCREPANCY LEDGER & 15-NUMBER SPOT-CHECK AUDIT

During our harvest and verification passes, we spot-checked numbers between earlier document drafts and physical raw output files. Below is the complete audit of 15 spot-checked metrics, detailing the discrepancies identified and resolved in this revision:

| # | Metric Inspected | Raw File Reference | Verified Value in Raw File | Value in Earlier Draft | Nature of Discrepancy & Resolution |
|:---:|:---|:---|:---:|:---:|:---|
| 1 | **Unhappy Middle ALQP Latency** | `results/rq1_alqp_comparison.csv` | **$3.53\text{ ms}–5.18\text{ ms}$** | $3.5\text{ ms}–5.2\text{ ms}$ (table had $1.57\text{ ms}$) | Earlier table synthesized individual rows; corrected with all 12 exact physical CSV rows. |
| 2 | **Unhappy Middle Static Latency** | `results/rq1_alqp_comparison.csv` | **$4.54\text{ ms}–11.71\text{ ms}$** | $4.88\text{ ms}–12.30\text{ ms}$ | Corrected to exact physical CSV range (mean: $8.87\text{ ms}$). |
| 3 | **Unhappy Middle Speedup Range** | `results/rq1_alqp_comparison.csv` | **$1.22\text{x}–2.73\text{x}$** (mean: $2.26\text{x}$) | $1.81\text{x}–3.11\text{x}$ | Corrected speedup bounds to match measured CSV rows at $\sigma_g = 0.05$. |
| 4 | **Unhappy Middle ALQP Regret** | `results/rq1_alqp_comparison.csv` | **$1.21\text{x}–1.50\text{x}$** (mean: $1.34\text{x}$) | $1.07\text{x}–1.30\text{x}$ | Corrected regret bounds to reflect actual planner overheads. |
| 5 | **Unhappy Middle Static Regret** | `results/rq1_alqp_comparison.csv` | **$1.68\text{x}–3.81\text{x}$** (mean: $3.05\text{x}$) | $1.98\text{x}–4.03\text{x}$ | Corrected static regret range to match measured CSV rows. |
| 6 | **Grid ALQP vs. Static Mean Regret**| `results/gap_alqp_ablation.json` | **$3.68\text{x}$ vs. $3.78\text{x}$** | Omitted | Plainly reported that overall mean regret is roughly equal across the full grid. |
| 7 | **Grid Median Regret vs. Ablations** | `results/gap_alqp_ablation.json` | **$1.34\text{x}$ (ALQP) vs. $1.10\text{x}$ (Cost-Only)** | Claimed ALQP best | Acknowledged that Full ALQP does not beat lighter ablations on median due to probe overhead. |
| 8 | **ECQO $m=32$ Probing Overhead** | `results/rq2_ecqo_microprobe.json` | **$3.76\%$** ($0.260\text{ ms} / 6.621\text{ ms}$) | $3.82\%$ | Corrected overhead percentage to match raw JSON values. |
| 9 | **ECQO Sample Sizes Evaluated** | `results/rq2_ecqo_microprobe.json` | **$m \in \{8, 16, 32, 64\}$** | Included $m=128$ | Removed non-existent $m=128$ rows from table and text. |
| 10 | **LSM Compaction p50 Latency** | `results/rq3_hnsw_lsm_streaming.json`| **$10.837\text{ ms} \to 5.309\text{ ms}$** | $10.84\text{ ms} \to 5.31\text{ ms}$ | Confirmed values; exact reduction is $51.0\%$ ($2.04\text{x}$ speedup). |
| 11 | **LSM Compaction p95 Latency** | `results/rq3_hnsw_lsm_streaming.json`| **$12.341\text{ ms} \to 5.993\text{ ms}$** | $16.42\text{ ms} \to 8.95\text{ ms}$ | Corrected p95 latencies to exact physical timeline values. |
| 12 | **Decoupled Latency at $N=3,000$** | `results/rq4_unified_vs_decoupled.csv` | **$25.497\text{ ms}$ vs. $26.807\text{ ms}$** | $25.50\text{ ms}$ vs. $26.81\text{ ms}$ | Confirmed $1.05\text{x}$ speedup, saving $7,631\text{ bytes}$ on local simulation. |
| 13 | **Decoupled Latency at $N \le 2,000$** | `results/rq4_unified_vs_decoupled.csv` | **Unified slower ($0.84\text{x}–0.88\text{x}$)** | Claimed $1.05\text{x}–1.06\text{x}$ | Openly reported that in-process SQLite is faster at small scales. |
| 14 | **Declarative Recall Targets** | `results/rq5_declarative_recall.csv` | **$\{0.70, 0.85, 0.90, 0.95, 0.98\}$** | Included $0.50, 0.99$ | Removed non-existent $0.50$ and $0.99$ targets; reported exact CSV rows. |
| 15 | **WCO Leapfrog Triejoin Latency** | `results/ablation_wco_triangles.csv` | **$\sim 0.05\text{x}$ speedup (20x slower)** | $0.46\text{x}–0.93\text{x}$ | Corrected text to report that Python WCO is $20\text{x}$ slower than flat nested loops. |

#### Additional Codebase Integrity Audit
- **Buffer Manager Specification**: In `akasic/storage/buffer_manager/pool.py`, page size is **8 KB (8,192 bytes)** with **512 frames (4 MB)** using **Clock-Sweep (second-chance)** eviction. Earlier drafts cited 4 KB pages, 256 frames, and Clock-Pro. Text updated to reflect actual code.
- **WAL Recovery Mechanism**: In `akasic/storage/wal/recovery.py`, crash recovery is a **two-pass scan (Analysis + Redo)** replaying committed records into in-memory stores. There are no PrevLSN pointers, no CLRs, and no undo pass (uncommitted writes are not written to durable disk pages). In `recovery.py` lines 80–85, `store.insert` catches `IntegrityError` to make replay idempotent when tables already contain primary keys. Text updated to honestly describe this mechanism.

---

## APPENDIX L: AUTHORING & ARCHITECTURAL DECISIONS

1. **Focus on Single-Node Integration**: We prioritized single-node memory buffer integration, zero-copy views, and optimizer regret over building a distributed consensus layer.
2. **Numba SIMD JIT over CUDA**: Numba JIT enabled deterministic, reproducible benchmarking on consumer laptop hardware without GPU driver dependencies.
3. **Time-Boxed Micro-Probing ($\tau = 1.0\text{ ms}$)**: Hard time-boxing prevents tail-latency spikes during graph sampling, falling back to Strategy A if graph traversal stalls.

---

## APPENDIX M: TODO FOR STUDENT AUTHORS

Tasks for student authors prior to final camera-ready submission:
- [ ] Format paper into conference LaTeX template using prompt in Appendix N.
- [ ] Insert high-resolution vector exports of figures in `docs/figures/`.
- [ ] Verify bibliography entries marked `[VERIFY]` against DBLP.
- [ ] Review Section 0.3 author USNs and RVCE affiliation.
- [ ] Run `python scripts/verify_all.py` on presentation machine before evaluation.

---

## APPENDIX N: READY-TO-USE LLM LATEX INSTRUCTION PROMPT

The following prompt can be passed directly to an LLM to generate the final camera-ready LaTeX paper:

```text
You are an expert computer science systems researcher and LaTeX typesetter.
Convert the provided comprehensive research paper source document (docs/PAPER_SOURCE.md) into a publication-ready, camera-ready student symposium or conference paper using the official ACM double-column template (acmart.cls, "sigconf") or IEEE conference template (IEEEtran.cls, conference).

STRICT INSTRUCTIONS:
1. Preserve every mathematical formula, equation, and formal definition in LaTeX syntax ($...$, \[...\]).
2. Retain all empirical numbers, percentages, speedups, and source citations exactly as documented. Never invent or round numbers beyond the reported precision.
3. Include all 6 formal numbered algorithms formatted using algorithmicx / algpseudocode.
4. Include all comparative and benchmark tables formatted cleanly using booktabs.
5. Reference all figures using \includegraphics referencing the paths in docs/figures/.
6. Include the 23-relation schema reference and formal proofs in an appendix or dedicated section.
7. Format all citations into a standard BibTeX file.
```
