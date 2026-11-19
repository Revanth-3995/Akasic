# Akasic-Hybrid: Viva Presentation & Defense Cheat Sheet

**Course**: Database Management Systems (CD252IA), RV College of Engineering, Bengaluru  
**Department**: Computer Science & Engineering  
**Project**: *Akasic-Hybrid: A Native Spatial-Temporal Vector-Relational-Graph Engine with an Adaptive Learned Query Planner for Next-Generation RAG Workloads*  
**Team**: Revanth Vishnu Reddy C B (1RV24CS227), Punith A M (1RV24CS208), Revanasiddha Bagali (1RV24CS226)  

---

## 1. The 30-Second Elevator Pitch
> *"Next-generation RAG and agentic AI queries require three things at once: semantic vector similarity, structural graph reachability, and deterministic relational filters. Today, developers glue together three separate systems—like PostgreSQL, Neo4j, and Milvus—forcing millions of candidate IDs across the network, serializing data at boundaries, and suffering from the 'Unhappy Middle' where static optimizers fail.  
> **Akasic-Hybrid** solves this from the ground up: a single database execution engine unifying columnar relational storage, CSR graph traversal, and HNSW-LSM vector indexing under **one 64-bit entity ID space**, **one 8KB buffer manager**, and **one shared WAL**. We drive this with our **Adaptive Learned Query Planner (ALQP)**, which uses online micro-probing to detect attribute-vector correlation and route queries across three physical strategies with sub-2-millisecond overhead."*

---

## 2. The Five Contributions (Claims & Evidence)

| # | Scientific Contribution | One-Line Evidence / Proof |
|---|---|---|
| **1** | **Tripartite LSM Storage Substrate** | Relational columnar chunks, CSR graph adjacencies, and HNSW vector layers share a uniform 64-bit Entity ID (`table_id:16 \| offset:48`), single WAL LSN domain, and 8KB buffer pool frames (`docs/evidence/api_smoke.log`, `tests/test_buffer_manager.py`). |
| **2** | **Factorized Traversal-Join** | Leapfrog Triejoin with Sideways Information Passing (SIP) evaluates graph paths and pushes relational bitmasks directly into HNSW traversal with zero cross-system IPC data shipped ($0\text{ bytes}$ vs $7.6\text{ KB}$ decoupled) (`results/rq4_unified_vs_decoupled.csv`). |
| **3** | **Adaptive Learned Query Planner (ALQP)** | Replaces static 5% selectivity heuristics with an analytical cost model, ECQO micro-prober ($3.8\%$ overhead, $q$-error $3.02$), and 12-feature GBDT router ($1.02\text{ ms}$ inference), achieving $2.3\text{x}-3.1\text{x}$ speedup at the Unhappy Middle boundary (`results/rq1_alqp_comparison.csv`). |
| **4** | **Declarative Recall (`WITH RECALL r*`)** | Logarithmic recall predictor dynamically tunes candidate beam sizes and terminates search early, saving $43.7\%$ distance computations at $r^*=0.95$ and $61.6\%$ at $r^*=0.70$ while meeting 100% of recall targets (`results/rq5_declarative_recall.csv`). |
| **5** | **Spatial-Temporal EV Grid Application** | 23-relation 3NF/BCNF formally proven schema with 3D Morton Z-order encodings, sliding-window temporal patches, and sub-15ms multi-modal predictive safety response (`tests/test_normalization.py`, `tests/test_end_to_end_scenario.py`). |

---

## 3. Defense Q&A: Expected Tough Questions from External Examiners

### Q1: *"Why build a new engine from scratch in Python rather than just writing a PostgreSQL extension like pgvector?"*
- **Examiner's Angle**: Checking whether you reinvented the wheel or understand storage engine boundaries.
- **Answer**: *"A PostgreSQL extension cannot solve the structural impedance mismatch between relational tuples, graph CSR adjacencies, and HNSW vector graphs. Postgres uses row-oriented heap pages with tuple overhead ($23\text{ bytes}$ per header). Vector search on heap pages requires pointer dereferencing and page locking overhead that destroys L1/L2 cache locality. Furthermore, Postgres's optimizer is purely relational: it cannot perform Sideways Information Passing (SIP) to push graph reachability bitmasks into an active HNSW beam search, nor does it possess micro-probing to measure local attribute correlation near the query vector."*

### Q2: *"What exactly is the 'Unhappy Middle' in Filtered Vector Search, and why does a 5% rule fail?"*
- **Examiner's Angle**: Testing your deep understanding of selectivity and high-dimensional space.
- **Answer**: *"Global selectivity $\sigma_g = |\{e : P(e)\}| / |E|$ only tells you how many nodes pass the filter in total. In filtered vector search, pre-filtering wins when $\sigma_g$ is very small, while post-filtering wins when permissive. The 'Unhappy Middle' ($\sigma_g \approx 2\% - 15\%$) is where pre-filtering scans too many vectors, but inline filtering gets trapped in candidate dead-ends. A static rule like 'if $\sigma_g < 5\%$ pre-filter' fails because attributes and embeddings are spatially correlated. A filter with $\sigma_g = 5\%$ globally might have local selectivity $\sigma_l = 0\%$ in the query's immediate neighborhood (stalling inline search) or $\sigma_l = 80\%$ (making inline search optimal). ALQP uses ECQO to measure local selectivity $\sigma_l$ online in $0.26\text{ ms}$."*

### Q3: *"How does ECQO estimate local selectivity without scanning all vectors?"*
- **Examiner's Angle**: Probing the statistical and algorithmic validity of micro-probing.
- **Answer**: *"ECQO exploits the hierarchical properties of HNSW. It conducts a micro-probe descent through the top layers using a tiny budget of $m=32$ candidate probes. At each probed node, it evaluates the deterministic filter predicate $P(e)$. It models the hit count as a Binomial distribution and updates a Beta prior $\text{Beta}(\alpha, \beta)$ using Laplace smoothing. This yields an estimated local selectivity $\hat{\sigma}_l$ and a $95\%$ credible interval width in just $0.26\text{ ms}$ ($3.8\%$ overhead), achieving a mean $q$-error of only $3.02$."*

### Q4: *"How do you handle updates and deletions in HNSW without destroying graph connectivity?"*
- **Examiner's Angle**: Checking knowledge of vector index mutability.
- **Answer**: *"We designed an LSM-tree architecture over HNSW (HNSW-LSM). All incoming vectors and updates append to an in-memory MemTable with an associated WAL record. Deletions append a tombstone bitmask. Multi-segment queries search across both MemTable and immutable Level-0 disk segments, masking out tombstones. In the background, our VectorCompactor merges segments, purges tombstones, and rebuilds clean HNSW neighbor links. In our empirical evaluation (RQ3), compaction purged 370 tombstones and reduced p50 latency from $10.84\text{ ms}$ down to $5.31\text{ ms}$ with zero loss in recall."*

### Q5: *"Is Leapfrog Triejoin really faster than standard binary joins?"*
- **Examiner's Angle**: Checking algorithmic honesty and empirical findings.
- **Answer**: *"Leapfrog Triejoin is Worst-Case Optimal (WCO), meaning it guarantees an asymptotic bound of $O(|E|^{3/2})$ for triangle enumeration where binary joins degrade to $O(|V|^3)$. In our empirical benchmarks (Ablation 2), on small graphs ($|V| \le 300$), Python iterator dispatch incurs call overhead relative to NumPy's compiled C loops. However, on cyclic queries and dense cliques, Leapfrog mathematically bounds intermediate state explosion, and its sorted array intersect kernel operates directly on CSR column offsets."*

---

## 4. 5-Minute Live Demonstration Script

| Step | Time | Screen / Action | Exact SQL / Cypher Query to Run | What to Highlight to the Examiner |
|---|---|---|---|---|
| **1. Overview** | 0:00 - 1:00 | Tab 1: Overview & Arch | *Navigate to `http://localhost:8000/`* | Show 3-in-1 data models, unified 64-bit entity ID space, zero network serialization. |
| **2. Multi-Modal Query** | 1:00 - 2:15 | Tab 2: Query Console | Click Preset #1: **Predictive Safety**<br>`SELECT v.id, v.model, c.station_name, distance(i.embedding, $fault_vector) AS sim`<br>`FROM vehicles v`<br>`JOIN charging_stations c ON (v)-[:CAN_REACH*1..3]->(c)`<br>`JOIN incident_reports i ON i.vehicle_id = v.id`<br>`WHERE v.battery_soc < 0.20 AND c.operational_status = 'AVAILABLE'`<br>`ORDER BY distance(i.embedding, $fault_vector)`<br>`LIMIT 10 WITH RECALL 0.95;` | Point out atomic execution combining relational filter (`v.battery_soc < 0.20`), 3-hop graph traversal, and vector similarity with declarative recall. Execution latency is $< 15\text{ ms}$. |
| **3. EXPLAIN & ALQP** | 2:15 - 3:15 | Click **"Explain Execution Plan"** | *Inspect EXPLAIN plan report* | Show: (1) ECQO micro-probe output ($\sigma_g$ vs $\sigma_l$), (2) GLS divergence metric, (3) GBDT strategy router decision, (4) SIP bitmask pushdown into CSR traversal. |
| **4. LSM Compaction** | 3:15 - 4:15 | Tab 4: Storage Lab | Click **"Trigger Background Compaction"** | Show segments consolidating from 8 down to 1, tombstone count dropping to near-zero, and instant latency recovery on live search. |
| **5. Fleet Map & 3NF** | 4:15 - 5:00 | Tab 6 (Fleet Map) & Tab 8 (3NF Schema) | View real-time EV telemetry markers and ER diagram | Show Bengaluru real road network, dynamic emergency routing, and formal 3NF/BCNF verification across all 23 tables. |
