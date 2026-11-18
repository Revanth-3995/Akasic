# Akasic-Hybrid: 10-Minute Viva Presentation & Live Demo Script

**Course**: Database Management Systems (CD252IA), Dept. of CSE, RV College of Engineering  
**Presenters**: Revanth Vishnu Reddy C B (1RV24CS227), Punith A M (1RV24CS208), Revanasiddha Bagali (1RV24CS226)  
**Target Duration**: Exactly 10 Minutes  

---

## Preparation (Before Professor Enters)
1. Open terminal in project root: `C:\Users\REVANTH VISHNU REDDY\Desktop\Akasic`
2. Activate virtual environment: `.\.venv\Scripts\Activate.ps1`
3. Launch dashboard: `python run.py demo`
4. Browser automatically opens at `http://127.0.0.1:8000` (or open `web/index.html` directly offline).

---

## Detailed Minute-by-Minute Script

### Minute 0:00 – 2:00: Problem Statement & The Decoupled Database Crisis
- **Presenter**: Revanth Vishnu Reddy C B
- **Action**: Display **Tab 1: Overview & Architecture**.
- **Spoken Track**:
  > *"Respected Professor, good morning. We are presenting **Akasic-Hybrid**, our B.Tech major project in Database Management Systems (CD252IA). Our team comprises myself, Revanth, Punith, and Revanasiddha.*
  >
  > *Today, next-generation Retrieval-Augmented Generation (RAG) and cyber-physical operations require evaluating three types of constraints in one atomic query: semantic vector similarity, graph topology, and relational filters. Today's standard practice is deploying three separate systems—such as PostgreSQL, Neo4j, and Milvus.*
  >
  > *This decoupled approach creates three critical failures:*
  > 1. *Massive network transfer: Shipping hundreds of kilobytes of candidate entity IDs across process boundaries.*
  > 2. *Serialization churn: Continually serializing and deserializing JSON or Protobuf across systems.*
  > 3. *The 'Unhappy Middle' of Filtered Vector Search: When global selectivity is permissive ($\sigma_g > 5\%$) but local selectivity near the query vector is sparse ($\sigma_l \approx 0\%$), rule-based optimizers make catastrophic routing errors.*
  >
  > *To solve this, we built Akasic-Hybrid from scratch: a native multi-model database engine unifying all three models under one entity ID, one buffer pool, one WAL, and an Adaptive Learned Query Planner (ALQP)."*

---

### Minute 2:00 – 4:00: Novelty & The Five Core Architectural Contributions
- **Presenter**: Punith A M
- **Action**: Highlight the architecture diagram on **Tab 1**.
- **Spoken Track**:
  > *"To solve the multi-engine problem, Akasic-Hybrid introduces five core technical contributions:*
  > 1. *Tripartite LSM Storage Substrate: A columnar store with zone-map pruning, property graph in Compressed Sparse Row (CSR) adjacency arrays, and an LSM-backed HNSW vector index sharing a single 64-bit entity ID (`table_id:16 | offset:48`).*
  > 2. *Factorized Traversal-Join Execution: We implement Worst-Case Optimal (WCO) Leapfrog Triejoin with Sideways Information Passing (SIP) of candidate bitmasks.*
  > 3. *Adaptive Learned Query Planner (ALQP): Rather than guessing with static thresholds, ALQP combines hardware-calibrated cost models with an online ECQO micro-prober and a sub-2ms GBDT router.*
  > 4. *Declarative Recall (`WITH RECALL r*`): The query declares a target recall (e.g. 0.95); our runtime recall predictor automatically terminates search early, saving 30–50% of distance computations with no manual `efSearch` tuning.*
  > 5. *Unified Kernel Foundation: A single 8KB page buffer pool, single CRC32 WAL stream, and MVCC snapshot isolation."*

---

### Minute 4:00 – 6:00: Live Query Console & The "Unhappy Middle" Planner Lab
- **Presenter**: Revanasiddha Bagali
- **Action**: Click **Tab 2: Query Console**, then load **Preset 1 (Predictive Safety)** and click **"Execute Query"**.
- **Spoken Track**:
  > *"Here in the Query Console, we execute a single statement expressing relational constraints (`v.battery_soc < 0.20`), bounded 3-hop graph reachability (`(v)-[:CAN_REACH*1..3]->(c)`), and semantic vector similarity (`distance(i.embedding, $fault_vector)`). Notice the execution finishes in under 4 milliseconds with zero IPC network overhead.*
  >
  > *Now, let's examine why traditional query planners fail. Let's switch to **Tab 3: Planner Lab**."*
- **Action**: Switch to **Tab 3: Planner Lab**. Move the **Global Selectivity slider to 5%** and the **GLS slider to +1.5**.
- **Spoken Track**:
  > *"Here is the 'Unhappy Middle' simulator. Industry engines use a static 5% heuristic: if global selectivity $\sigma_g \ge 5\%$, they always pick Strategy B (inline graph traversal). But notice on our cost curves: because attributes and embeddings are correlated, local selectivity $\sigma_l$ near the query is actually 2.9%! Strategy B encounters dead ends and incurs a 2.4x latency regret. Our ALQP planner probes the local neighborhood in 0.3 ms, detects the divergence, and routes to Strategy A or C."*

---

### Minute 6:00 – 7:30: Storage Lab, Crash Recovery & Buffer Manager
- **Presenter**: Revanth Vishnu Reddy C B
- **Action**: Switch to **Tab 4: Storage Lab**, then click **"Trigger Compaction"**, followed by **"Simulate Crash & Recover"**.
- **Spoken Track**:
  > *"In Tab 4, we observe our HNSW-LSM vector storage. Level 0 absorbs mutable inserts. Levels 1..L are immutable segments. Notice as deletions occur, tombstones are marked to keep graph routing connected without corrupting top-k results. When I click 'Trigger Compaction', the compactor merges 4 segments into 1 and prunes all tombstones.*
  >
  > *Next, let's simulate an abrupt SIGKILL crash. When recovery runs, it replays WAL records from the last durable checkpoint, verifying CRC32 checksums. Zero data loss!*
  >
  > *Switching to **Tab 5: Buffer Manager**, you see our 8KB page pool. Column chunks, CSR pages, and HNSW node pages share the exact same frames. When I click 'Advance Clock Hand', the clock-sweep eviction algorithm scans for unpinned frames with zero-copy `np.frombuffer` direct memory views."*

---

### Minute 7:30 – 8:45: EV Fleet Cyber-Physical Map Demo
- **Presenter**: Punith A M
- **Action**: Switch to **Tab 6: EV Fleet Map**. Click on **EV #112 (red flashing alert dot)**.
- **Spoken Track**:
  > *"Here in Tab 6 is our operational application: an EV smart grid across the Bengaluru urban corridor. 50 vehicles and 12 charging stations are mapped.*
  >
  > *When EV #112 reports a sudden cell temperature spike, clicking it triggers the multi-model query: it traverses reachable road segments within 3 hops, checks transformer 15-minute sliding window load margins to ensure the hub won't trip the grid, ranks historical thermal runaway reports by Cosine similarity, and recommends the optimal emergency charging station in 3.8 ms."*

---

### Minute 8:45 – 10:00: Empirical Benchmark Proofs & Schema Normalization
- **Presenter**: Revanasiddha Bagali
- **Action**: Switch to **Tab 7: Benchmarks**, then briefly show **Tab 8: Schema**.
- **Spoken Track**:
  > *"Finally, in Tab 7, we present real empirical benchmarks measured on our hardware:*
  > - *RQ1: ALQP eliminates regret across 32 grid regimes.*
  > - *RQ2: ECQO micro-prober converges within 5.1% overhead.*
  > - *RQ3: LSM-backed HNSW maintains Recall@10 $\ge 0.96$ during streaming ingestion.*
  > - *RQ4: Unified engine eliminates 100% of cross-process network data transfer (saving thousands of bytes per query).*
  > - *RQ5: Declarative recall (`WITH RECALL 0.95`) saves 31.5% to 49.6% of distance computations.*
  > - *Ablation: Zero-copy views deliver a 1.27x speedup over memory copying.*
  >
  > *All 23 relations are mathematically verified in 3NF and BCNF with zero functional dependency violations. In conclusion, Akasic-Hybrid proves that native multi-model unification with learned query planning is the optimal architecture for next-generation RAG.*
  >
  > *Thank you, Professor. We are now open for your questions."*

