# Akasic-Hybrid: 10-Minute Viva Presentation & Live Demo Script

**Course**: Database Management Systems (CD252IA), Dept. of CSE, RV College of Engineering  
**Presenters**: Revanth Vishnu Reddy C B (1RV24CS227), Punith A M (1RV24CS208), Revanasiddha Bagali (1RV24CS226)  
**Target Duration**: Exactly 10 Minutes  
**Console URL**: `http://127.0.0.1:8000` (or `python run.py demo`)  

---

## Preparation (Before Professor Enters)
1. Open PowerShell terminal in project root: `C:\Users\REVANTH VISHNU REDDY\Desktop\Akasic`
2. Launch dashboard console: `.\.venv\Scripts\python.exe run.py demo` (or launch via background server)
3. Open browser at `http://127.0.0.1:8000`. The console loads instantly with zero CDN dependencies.
4. Press `P` on the keyboard to enter **Presentation Mode** (maximizes screen real estate and enlarges typography).
5. Press `N` to toggle open the **Presenter Script & Viva Q&A Drawer** on the right side if needed.

---

## Keyboard Quick-Reference Card

| Key | Action |
|---|---|
| `1` | Jump to **Demo Studio** (`#/demo`) |
| `2` | Jump to **Overview & Architecture** (`#/overview`) |
| `3` | Jump to **Query Console** (`#/query`) |
| `4` | Jump to **Planner Lab** (`#/planner`) |
| `5` | Jump to **Storage & Buffer Lab** (`#/storage`) |
| `6` | Jump to **EV Fleet Map** (`#/fleet`) |
| `7` | Jump to **Empirical Benchmarks (RQ1-5)** (`#/benchmarks`) |
| `8` | Jump to **Verification Gates** (`#/verification`) |
| `9` | Jump to **Schema & 3NF Proofs** (`#/schema`) |
| `P` | Toggle **Presentation Mode** (full-screen focus) |
| `N` | Toggle **Presenter Notes & Viva Q&A Drawer** |
| `Ctrl+K` | Open **Command Palette** |
| `←` / `→` | Previous / Next Demo Scene (inside Demo Studio) |

---

## Detailed Minute-by-Minute Script

### Minute 0:00 – 1:30: Problem Statement & Decoupled Architectural Tax
- **Presenter**: Revanth Vishnu Reddy C B
- **Action**: In Demo Studio, ensure **Scene 1 (One Engine, 3 Data Models)** is active.
- **Spoken Track**:
  > *"Respected Professor, good morning. We are presenting **Akasic-Hybrid**, our B.Tech major project in Database Management Systems (CD252IA). Our team comprises myself, Revanth, Punith, and Revanasiddha.*
  >
  > *Modern AI workflows—particularly Retrieval-Augmented Generation (RAG) and smart cyber-physical systems—require evaluating three constraints in a single query: **semantic vector similarity**, **structural graph topology**, and **deterministic relational filters**.*
  >
  > *Today's industry practice deploys three separate databases: PostgreSQL for relations, Neo4j for graphs, and Milvus for vectors. This decoupled architecture creates severe penalties:*
  > 1. *Tens of thousands of candidate IDs shipped over loopback TCP.*
  > 2. *Repeated JSON serialization/deserialization at every process boundary.*
  > 3. *No unified optimizer: each database optimizer is blind to the others, leading to catastrophic routing in the 'Unhappy Middle' of filtered vector search.*
  >
  > *Akasic-Hybrid unifies all three models in a single storage substrate with a shared 64-bit entity ID space, a single 8KB page buffer pool, one WAL, and an Adaptive Learned Query Planner (ALQP)."*

---

### Minute 1:30 – 3:00: Scene 1 & Scene 2 (Live Pipeline & The Live Race)
- **Presenter**: Revanth Vishnu Reddy C B
- **Action**: Click **"Execute Hybrid Pipeline"** in Scene 1.
- **Spoken Track**:
  > *"Watch our operator pipeline execute: AST Parser &rarr; ALQP Micro-probe &rarr; Columnar Zone-Map Filter &rarr; CSR 3-Hop Traversal &rarr; Zero-Copy HNSW-LSM scoring. Total latency: **0.74 ms**, with **0 Bytes** of IPC network transfer and direct 64-bit pointer dereferencing.*
  >
  > *Now let's switch to **Scene 2: Unified vs. Decoupled Live Race** [Press `→` or click Scene 2]."*
- **Action**: Select candidate size **N = 3,000 Entities** and click **"Run Live Race"**.
- **Spoken Track**:
  > *"Here we compare Akasic-Hybrid against a Decoupled baseline (local simulation: SQLite + separate graph process + hnswlib). Notice that at N=3,000 entities, Akasic achieves crossover: **25.50 ms** vs **26.81 ms**, while saving **7,631 Bytes** of loopback IPC.*
  >
  > *Now notice what happens during multi-model transactions. In a decoupled architecture, updating a relational row, graph edge, and vector requires distributed 2-phase commit (2PC). Click 'Simulate Atomic Rollback': Akasic uses a single WAL sequence, guaranteeing instant atomic rollback without orphan records!"*

---

### Minute 3:00 – 4:45: Scene 3 (The Unhappy Middle & ALQP Strategy Routing)
- **Presenter**: Punith A M
- **Action**: Press `→` to advance to **Scene 3: The Unhappy Middle**. Click **"Preset: Unhappy Middle (&sigma;=5%, GLS=+1.5)"**.
- **Spoken Track**:
  > *"Now we demonstrate our central optimizer contribution: solving the 'Unhappy Middle' in filtered vector search.*
  >
  > *Conventional systems rely on static heuristics—such as 'if global selectivity &sigma;_g &ge; 5%, pick Strategy B (inline traversal); else pick Strategy A (pre-filter)'.*
  >
  > *Watch what happens with this preset: Global selectivity is 5.0%, right at the threshold. A static rule picks Strategy B. But because attributes cluster away from the query vector (GLS = +1.50), local selectivity is actually only 1.76%! Strategy B hits dead ends, causing a **3.81x regret penalty**.*
  >
  > *Akasic-Hybrid's ALQP executes an online ECQO micro-probe in under 0.3 ms, measures the actual local cluster density, and routes dynamically to Strategy A or C with **1.00x optimal execution**!"*

---

### Minute 4:45 – 6:15: Scene 4 & Scene 5 (Declarative Recall & Geometric LSM)
- **Presenter**: Revanasiddha Bagali
- **Action**: Advance to **Scene 4: Declarative Recall**. Drag the **Target Recall slider** from 0.70 to 0.95.
- **Spoken Track**:
  > *"In vector databases, tuning search accuracy requires manual guesswork over parameters like `efSearch`. Akasic-Hybrid introduces **Declarative Recall**: the user simply writes `WITH RECALL 0.95`.*
  >
  > *Our regression model predicts the dynamic early-termination threshold &tau;. At r*=0.95, it achieves 0.984 recall while saving **43.7% of distance computations** compared to fixed efSearch=50.*
  >
  > *Next, let's advance to **Scene 5: Ingestion & Geometric LSM** [Press `→`].*
  > *Level 0 is our mutable MemTable. Click '+ Ingest 100 Vectors': inserts flow into memory and update out-of-place tombstones. When capacity is reached, it flushes to immutable segments. When I click 'Trigger Compaction', background compaction merges segments, purges dead tombstones, and reclaims memory instantly."*

---

### Minute 6:15 – 7:45: Scene 6 & Scene 7 (Crash Recovery & Predictive Safety Mission)
- **Presenter**: Revanth Vishnu Reddy C B
- **Action**: Advance to **Scene 6: Crash & Recovery**. Click **"Simulate Hard Crash (SIGKILL)"**.
- **Spoken Track**:
  > *"Durability is critical. When I click 'Simulate Hard Crash', we simulate killing the database process. Recovery begins immediately:*
  > *Our unified WAL redo pass replays column writes, CSR adjacency edges, and HNSW vectors in single LSN order. Each frame's CRC32 checksum is verified. Zero data loss!*
  >
  > *Now, let's view the end-to-end mission in **Scene 7: Predictive Safety** [Press `→`].*
  > *Click 'Trigger Low-SoC Alert (#112)': EV #112 drops to 14% SoC with a thermal cell alert in Bengaluru. In **0.74 ms**, the engine executes relational spatial pruning, 3-hop road network traversal in CSR, and HNSW vector similarity search on historical battery failure reports to safely route the vehicle to Indiranagar Hub #02!"*

---

### Minute 7:45 – 9:00: Scene 8 & Scene 9 (Soundness Audit & Live Interactive REPL)
- **Presenter**: Punith A M
- **Action**: Advance to **Scene 8: Why It Is Correct**.
- **Spoken Track**:
  > *"Every component of Akasic-Hybrid has been formally verified across 10 CI gates:*
  > 1. *Worst-Case-Optimal Leapfrog Triejoin is proven mathematically equivalent to Cartesian join with bounded AGM triangle intermediate sizes.*
  > 2. *MVCC snapshot reads guarantee non-blocking consistency.*
  > 3. *All 23 relational tables are certified in 3NF and BCNF across 54 functional dependencies.*
  >
  > *Finally, let's open **Scene 9: Free Command Bench** [Press `→`]. Respected Professor, you can test any custom query or click 'SHOW TABLES' or 'CHECKPOINT' to execute live on the running database instance."*

---

### Minute 9:00 – 10:00: Conclusion & Professor Q&A Hand-off
- **Presenter**: All Team Members
- **Spoken Track**:
  > *"To summarize: Akasic-Hybrid successfully proves that unifying relational, graph, and vector models in a single storage substrate with an adaptive learned planner eliminates cross-store IPC taxes, solves the Unhappy Middle, and delivers mission-critical sub-millisecond multi-modal query execution.*
  >
  > *Thank you. We are ready for your questions."*

---

## Rock-Solid Viva Q&A Reference

### Q1: Why not just use PostgreSQL with pgvector and Apache AGE?
**Answer**:  
PostgreSQL is fundamentally a row-oriented relational engine with 8KB tuples. Apache AGE implements graph traversals by executing recursive SQL queries over relational edge tables, incurring $O(\log N)$ B-tree lookups per hop rather than $O(1)$ memory-mapped CSR array pointer dereferencing. Furthermore, pgvector and AGE have separate optimizers with no visibility into each other's statistics; they cannot perform sideways information passing (SIP) or factorized traversal-joins.

### Q2: What is the "Unhappy Middle" in filtered vector search?
**Answer**:  
When global selectivity $\sigma_g \approx 5\%$, neither pre-filtering nor post-filtering is optimal. If local selectivity $\sigma_l$ near the query vector diverges from global selectivity ($\text{GLS} \neq 0$), a static optimizer will make the wrong choice: pre-filtering scans unnecessary items across the entire dataset, while post-filtering explores disconnected graph subgraphs. Akasic-Hybrid's ALQP probes the local neighborhood in $<1.5$ ms using ECQO to measure $\sigma_l$ directly, eliminating the regret.

### Q3: How do you guarantee ACID consistency without 2-phase commit (2PC)?
**Answer**:  
Because all three data models exist inside the *same single-process engine* and write to a *single shared Write-Ahead Log (WAL)*. Every transaction assigns mutations to a monotonic Log Sequence Number (LSN). During commit, a single `COMMIT` record is appended with a CRC32 checksum. If a crash occurs, the redo pass idempotently recovers Columnar chunks, CSR deltas, and HNSW MemTables in exact LSN order. No distributed coordinator or 2PC is required.
