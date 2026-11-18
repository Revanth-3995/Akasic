# Akasic-Hybrid: 15-Slide Presentation Deck Outline

**Course**: Database Management Systems (CD252IA), Dept. of CSE, RV College of Engineering  
**Title**: *Akasic-Hybrid: A Native Spatial-Temporal Vector-Relational-Graph Engine with an Adaptive Learned Query Planner for Next-Generation RAG Workloads*  
**Team**: Revanth Vishnu Reddy C B (1RV24CS227), Punith A M (1RV24CS208), Revanasiddha Bagali (1RV24CS226)  

---

### Slide 1: Title & Academic Credentials
- **Header**: Akasic-Hybrid
- **Subtitle**: A Native Spatial-Temporal Vector-Relational-Graph Engine with an Adaptive Learned Query Planner for Next-Generation RAG Workloads
- **Course**: CD252IA — Database Management Systems (B.Tech Major Project)
- **Institution**: RV College of Engineering, Bengaluru – Department of Computer Science & Engineering
- **Authors**: Revanth Vishnu Reddy C B (1RV24CS227), Punith A M (1RV24CS208), Revanasiddha Bagali (1RV24CS226)
- **Visual**: RVCE Logo + Akasic Engine Tripartite Icon

---

### Slide 2: Motivation & Background: The Rise of Multi-Model RAG
- **Core Message**: Next-generation RAG (GraphRAG, Agentic AI) requires 3 constraints in ONE query:
  1. Semantic Similarity (high-dimensional vector search)
  2. Structural Relationships (multi-hop graph reachability)
  3. Deterministic Filtering (columnar relational predicates)
- **Real-World Domain**: Spatial-temporal Electric Vehicle (EV) fleets and smart grid cyber-physical infrastructure.
- **Example Query**: Available EVs near downtown with battery health > 85%, reachable emergency charging hubs, and failure reports similar to a fault narrative.

---

### Slide 3: The Industry Crisis: Decoupled Multi-Engine Deployments
- **Standard Practice**: Stitched-together pipelines: PostgreSQL (Relational) + Neo4j (Graph) + Milvus (Vector).
- **The Three Severe Failure Modes**:
  1. *Massive Network Transfer*: Tens of thousands of candidate entity IDs shipped over sockets.
  2. *Serialization Churn*: Constant conversion to/from JSON/Protobuf across system boundaries.
  3. *Fragmented Optimizers*: Zero cross-model cost visibility $\implies$ globally suboptimal query execution.
  4. *Distributed Transactions*: Fragile 2-phase commit (2PC) bottlenecking write throughput.

---

### Slide 4: The Research Problem: The "Unhappy Middle" of Filtered Vector Search
- **The Dilemma**:
  - *Pre-filtering (Strategy A)*: Great when restrictive ($\sigma_g < 1\%$), collapses to linear scan when permissive.
  - *Post-filtering*: Fails when restrictive (may never collect $k$ valid items).
  - *Inline filtering (Strategy B)*: Good when valid items are dense; stalls when valid items are sparse in query neighborhood.
- **Why Static 5% Rules Fail**: Global Selectivity $\sigma_g \ne$ Local Selectivity $\sigma_l$ near query vector $q$ due to attribute-vector correlation.
- **The Goal**: A learned planner that routes based on local selectivity without guessing.

---

### Slide 5: Proposed Solution: Akasic-Hybrid Engine Overview
- **Core Concept**: Unify all three data models natively from scratch under:
  - **ONE 64-bit Global Entity ID Space** (`table_id:16 | offset:48`)
  - **ONE Unified 8KB Page Buffer Pool** (Clock-sweep eviction, zero-copy views)
  - **ONE Shared Write-Ahead Log (WAL)** (Single LSN stream with CRC32)
  - **ONE MVCC Snapshot Domain** (First-committer-wins snapshot isolation)
- **Visual**: Diagram from `docs/figures/architecture.png`

---

### Slide 6: The Five Novel Contributions
1. **Tripartite LSM Storage Substrate**: Columnar + CSR Graph + HNSW-LSM vector index.
2. **Factorized Traversal-Join Engine**: Worst-Case-Optimal (WCO) Leapfrog Triejoin with Sideways Information Passing (SIP).
3. **Adaptive Learned Query Planner (ALQP)**: Cost model + online ECQO micro-prober + sub-2ms GBDT router.
4. **Declarative Recall (`WITH RECALL r*`)**: Runtime recall estimation with dynamic early stopping.
5. **Unified SQL/Cypher Extension**: Declarative surface language combining relational, graph, vector, and spatial-temporal clauses.

---

### Slide 7: Tripartite Storage Substrate Internals
- **Columnar Relational Store**: 2,048-row groups, Zone Maps (min/max), RLE & Dictionary encodings, SIMD selection bitmasks.
- **Graph Property Store**: Forward and backward Compressed Sparse Row (CSR) arrays for $O(1)$ neighbor slicing; dynamic `EdgeDeltaBuffer` for mutations.
- **Vector Storage (HNSW-LSM)**: Level 0 MemTable + Level 1..L immutable segments; tombstone bitmaps preserve graph routing connectivity around updates.

---

### Slide 8: Unified Kernel Foundation
- **Unified Buffer Pool**: 8KB frames serving Column Chunks, CSR pages, and HNSW node pages; distances evaluated directly on pinned frames (`np.frombuffer`).
- **Shared CRC32 WAL**: Single monotonic LSN stream; checkpointing and idempotent crash recovery replaying into fresh MemTables.
- **MVCC Snapshot Isolation**: Row versions (`begin_ts`, `end_ts`); non-blocking reads; write conflict detection.

---

### Slide 9: Adaptive Learned Query Planner (ALQP)
- **Analytical Hardware Cost Model**: Calibrated to host memory bandwidth and cache latency ($c_{scan}, c_{dist}, c_{traverse}$).
- **ECQO Online Micro-Prober**: Low-depth greedy descent on upper HNSW layers, $m=32$ vertex sample, Beta prior $(\alpha=\beta=1.0)$, momentum smoothing in $< 0.4$ ms.
- **Global-Local Selectivity Divergence**: $\text{GLS} = \log_2(\sigma_l / \sigma_g)$.
- **GBDT Strategy Router**: 12-dimensional feature vector, sub-2ms inference, cost model fallback.

---

### Slide 10: Vectorized Engine: WCO Leapfrog Triejoin & SIP
- **Leapfrog Triejoin**: Eliminates intermediate Cartesian product explosions on cyclic graph queries (triangles, cliques); AGM bound $O(|E|^{3/2})$.
- **Factorized Tree Representation**: Compresses redundant multi-way join outputs into hierarchical trees.
- **Sideways Information Passing (SIP)**: Prunes non-matching candidate IDs before computing expensive floating-point vector distances.

---

### Slide 11: Cyber-Physical EV Smart-Grid Application & Schema
- **Domain**: Bengaluru metropolitan area with 50 connected EVs and 12 charging stations.
- **Physical Schema**: 23 relations rooted in `entities (id, entity_type, created_at, status)`.
- **Normalization Proof**: Formally audited in `docs/NORMALIZATION.md`—strictly satisfies 3NF and BCNF with zero functional dependency violations.
- **Visual**: ER Diagram from `docs/figures/er_diagram.png`

---

### Slide 12: Empirical Evaluation: RQ1 (ALQP Regret) & RQ2 (ECQO Accuracy)
- **RQ1 Results**: ALQP eliminates the catastrophic 79.3x latency regret of static 5% rules at boundary regimes ($\sigma_g = 0.05, \text{GLS} \ge 1.5$).
- **RQ2 Results**: ECQO micro-prober ($m=32$) estimates local selectivity with only **0.43 ms probe latency** (**5.1% total query overhead**).
- **Visual**: Plots from `docs/figures/rq1_planner_regret.png` and `rq2_ecqo_accuracy.png`

---

### Slide 13: Empirical Evaluation: RQ3 (LSM Ingestion) & RQ4 (Zero-IPC Data)
- **RQ3 Results**: Recall@10 remains stable $\ge 0.96$ during streaming ingestion with tombstones; compaction prunes 147 dead nodes in 1.22s, speeding queries by 38.9%.
- **RQ4 Results**: Decoupled systems ship thousands of bytes across processes; Akasic-Hybrid achieves **0 bytes cross-process transfer**.
- **Visual**: Plots from `docs/figures/rq3_lsm_ingestion.png` and `rq4_unified_vs_decoupled.png`

---

### Slide 14: Empirical Evaluation: RQ5 (Declarative Recall) & Ablations
- **RQ5 Results**: `WITH RECALL r*` saves **31.5% distance computations at $r^*=0.95$** and **49.6% at $r^*=0.70$**, reducing latency by up to 58%.
- **Ablation 1 (Zero-Copy)**: Direct buffer frame views deliver a **1.27x speedup (26.9% overhead saved)** over explicit copying.
- **Ablation 2 (WCO Triangles)**: Correctly identifies 6,984 triangles, proving AGM scaling $O(|E|^{1.5})$ vs $O(|E|^2)$.
- **Visual**: Plots from `docs/figures/rq5_declarative_recall.png` and `ablation_zero_copy.png`

---

### Slide 15: Conclusion & Live Demonstration
- **Summary**: Akasic-Hybrid proves that native multi-model database unification with learned query planning resolves the fundamental performance and planning bottlenecks of decoupled architectures.
- **Definition-of-Done Status**: All 9 Verification Gates PASSED. 53+ Unit/Integration tests green.
- **Live System Walkthrough**:
  - Tab 2: Query Console (Predictive Safety Pipeline)
  - Tab 3: Planner Lab ("Unhappy Middle" Simulator)
  - Tab 4: Storage Lab (Compaction & Crash Recovery)
  - Tab 6: EV Fleet Map (Bengaluru Urban Dispatch)
- **Thank You & Viva Q&A**

