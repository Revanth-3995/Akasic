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

## 4. 5-Minute Live Demonstration Quick Reference

### Keyboard Controls & Hotkeys
- **1..9**: Switch immediately to any view (1: Demo Studio, 2: Overview, 3: Query Console, 4: Planner Lab, 5: Storage Lab, 6: Fleet Map, 7: Benchmarks, 8: Verification, 9: Schema)
- **P**: Toggle Presentation Mode (full screen focus, enlarged text)
- **N**: Toggle Presenter Notes & Viva Q&A Drawer
- **Ctrl+K**: Open Command Palette for quick search and action execution
- **← / →**: Navigate through Demo Studio Scenes 1 through 9

| Scene | Time | Action | What to Highlight to the Examiner |
|---|---|---|---|
| **Scene 1: One Engine, 3 Models** | 0:00 - 1:00 | Click **"Execute Hybrid Pipeline"** | Point out zero-IPC data transfer, unified 64-bit entity addressing `(table_id:16 \| offset:48)`, sub-millisecond execution. |
| **Scene 2: Live Race vs Decoupled** | 1:00 - 2:00 | Select N=3,000, Click **"Run Live Race"**, Click **"Simulate Atomic Rollback"** | Point out crossover at N=3,000 (25.5 ms vs 26.8 ms), 7,631 bytes saved, single WAL sequence guaranteeing atomic rollback without 2PC. |
| **Scene 3: The Unhappy Middle** | 2:00 - 3:00 | Click **"Preset: Unhappy Middle (&sigma;=5%, GLS=+1.5)"** | Show static 5% heuristic picking Strategy B with 3.81x regret; ALQP ECQO micro-probe measures local density and routes with 1.00x optimal. |
| **Scene 4: Declarative Recall** | 3:00 - 3:45 | Drag **Target Recall slider** to 0.95 | Show dynamic early-termination threshold &tau;; saves 43.7% distance computations while guaranteeing user recall SLA. |
| **Scene 5: Ingestion & Compaction** | 3:45 - 4:15 | Click **"+ Ingest 100 Vectors"**, then **"Trigger Compaction"** | Show Level 0 MemTable fill, immutable segment flush, geometric consolidation, and tombstone purging. |
| **Scene 6: Crash & Recovery** | 4:15 - 4:45 | Click **"Simulate Hard Crash (SIGKILL)"** | Watch unified WAL redo pass verifying CRC32 checksums and replaying mutations up to LSN without data divergence. |
| **Scene 7: Predictive Safety** | 4:45 - 5:00 | Click **"Trigger Low-SoC Alert (#112)"** | Watch EV #112 route to Indiranagar Hub #02 in 0.74 ms with query stage latency waterfall breakdown. |
