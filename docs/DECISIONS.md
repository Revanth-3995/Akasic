# Akasic-Hybrid: Engineering Design Decisions Log

This document records all formal design decisions, alternatives considered, justifications, and trade-offs made during the development of Akasic-Hybrid.

---

## Decision D-001: Unified 64-bit Entity Identifier Representation

- **Decision**: Represent all entities across relational rows, graph vertices, and vector embeddings using a single 64-bit unsigned integer formatted as `(table_id: 16 bits) | (row_offset: 48 bits)`.
- **Alternatives Considered**:
  - UUIDv4 (128-bit): High memory footprint, requires expensive hash lookups in CSR and HNSW internal structures.
  - Separate 32-bit IDs with cross-reference join tables: High cross-model dereferencing overhead, breaks zero-copy direct array addressing.
- **Justification**: A 16-bit `table_id` accommodates up to 65,536 distinct relations/subtypes, while a 48-bit `offset` supports up to 281 trillion entities per table. Direct offset addressing enables $O(1)$ memory-mapped array index dereferencing in both CSR adjacency and columnar chunks without auxiliary index lookups.

---

## Decision D-002: Tripartite Storage Substrate with Unified WAL and Buffer Manager

- **Decision**: Store relational data in columnar row-groups with zone maps, graph topology in forward/backward Compressed Sparse Row (CSR) arrays with an in-memory delta structure, and vectors in an LSM-tree of immutable HNSW segments. All three models read through a unified 8KB page buffer pool and write through a single shared Write-Ahead Log (WAL).
- **Alternatives Considered**:
  - Independent storage engines with two-phase commit (2PC): High latency, distributed deadlock vulnerability, massive network serialization tax.
  - Pure relational representation (storing graph edges as adjacency tables and vectors as BLOBs): Incurred $O(\log N)$ or hash lookup overhead on every graph hop and vector distance calculation.
- **Justification**: Unified buffer management allows pinned pages of vectors and CSRs to be traversed in CPU cache without copying, while a single WAL sequence guarantees atomic transactions across relational attributes, graph links, and vector embeddings.

---

## Decision D-003: Physical Strategy Selection Rules in ALQP

- **Decision**:
  - **Strategy A (SIMD Pre-filtering)**: Triggered when global selectivity $\sigma_g \ll 0.05$ or when the valid candidate set cardinality is smaller than the HNSW bottom-layer beam width. Relational scans generate a compact bitset; exact distance is computed only over valid vectors.
  - **Strategy B (Factorized Native Traversal-Join)**: Triggered when $\sigma_g > 0.3$ and local selectivity is approximately equal to global selectivity ($\text{GLS} \approx 0$). Relational filters and graph edges are evaluated inline during HNSW neighbor expansion; factorization prevents Cartesian explosion.
  - **Strategy C (Adaptive Local Navigation)**: Triggered when $|\text{GLS}| \ge 1.0$ (strong attribute-embedding correlation) or when local selectivity $\sigma_l$ diverges sharply from $\sigma_g$. At each expansion, the engine adaptively switches between 1-hop valid expansion, blind 2-hop jump, and distance-directed expansion.
- **Alternatives Considered**:
  - Static 5% selectivity cutoff: Fails when local clustering diverges from global selectivity ("unhappy middle").
  - Cost-model-only without micro-probing: Cannot detect spatial/semantic correlation before query execution.

---

## Decision D-004: ECQO Micro-Probing with Beta Prior and Momentum

- **Decision**: Estimate local selectivity $\sigma_l(P, q)$ before planning by performing a lightweight greedy descent through cache-pinned upper HNSW layers to sample $n_s$ neighbor nodes around $q$. Evaluate relational predicates on samples using zone maps and columnar point lookups. Model local selectivity with a Beta prior:
  $$\hat{\sigma}_l = \frac{v + \alpha}{n_s + \alpha + \beta}$$
  Refine with momentum $\mu = 0.8$ and learning rate decay $\gamma = 0.95$.
- **Alternatives Considered**:
  - Full bottom-layer exploratory walk: Probing overhead $> 15\%$ of total query execution time.
  - Kernel density estimation on vector space: Computationally prohibitive at query time for $d \ge 64$.
- **Justification**: Upper HNSW layers are small ($< 1\%$ of index memory) and permanently pinned in the buffer pool. A 50-node probe incurs $< 1.5$ ms overhead while achieving low estimation error ($q\text{-error} < 1.3$).

---

## Decision D-005: Declarative Recall Predictor with Adaptive Interrogation

- **Decision**: Support `WITH RECALL r*` syntax (defaulting to 0.95). A lightweight GBDT / regression model monitors runtime search features (k-th candidate distance, queue stability, distance evaluations) and predicts current recall $\hat{r}$. The interrogation interval is dynamically modulated:
  $$\Delta t = \max\left(\Delta t_{min}, \Delta t_0 \cdot \frac{r^* - \hat{r}}{r^*}\right)$$
  Search halts immediately when $\hat{r} \ge r^*$.
- **Alternatives Considered**:
  - Manual tuning of `efSearch` per query: Users cannot predict the exact `ef` required across varying query vectors and filter selectivities.
  - Fixed-interval recall checks: Excessive regression inference overhead during the early phases of search.

---

## Decision D-006: Schema Integrity, Constraints, and Normalization

- **Decision**:
  - Primary application profile: Smart-Grid & EV Fleet Management (23 physical relations + B2 conceptual extensions).
  - Foreign key constraints default to `RESTRICT` to prevent dangling references; junction tables (`route_edges`, `report_similarity`) enforce `ON DELETE CASCADE`.
  - Check constraints enforce valid physical domains (`soc_pct` $\in [0, 100]$, `battery_health_pct` $\in [0, 100]$, `latitude` $\in [-90, 90]$, `longitude` $\in [-180, 180]$).
  - All relations verified to satisfy 3NF and BCNF via candidate-key closure analysis.
- **Alternatives Considered**:
  - Relaxing constraints for raw ingestion speed: Risks graph corruption and invalid vector references.

---

## Decision D-007: Buffer Manager Zero-Copy Distance Views

- **Decision**: HNSW node pages store vector coordinates and neighbor lists contiguously. During vector search, distances are evaluated directly on pinned buffer frames using `np.frombuffer(frame.data, dtype=np.float32)` without copying memory to user space. An explicit copy mode flag is maintained for benchmarking ablation studies.
- **Justification**: Eliminating memory allocation and copy overhead in the innermost distance loop reduces L3 cache pressure and improves throughput by up to $3\times$.

---

## Decision D-008: Explicit Package Discovery Configuration in pyproject.toml

- **Decision**: Configure `[tool.setuptools.packages.find] where = ["."] include = ["akasic*"]` in `pyproject.toml`.
- **Alternatives Considered**:
  - Reorganizing the entire repository structure into `src/akasic` layout during the audit pass.
- **Justification**: In flat layout repositories containing top-level folders like `sql`, `web`, `data`, `results`, setuptools auto-discovery aborts due to multiple discovered non-package directories. Explicit inclusion restricts package discovery strictly to `akasic*`, allowing clean editable installs (`pip install -e .`) without moving existing directory assets.

---

## Decision D-009: Verification Audit and Evidence Logging Policy

- **Decision**: All operational and verification assertions must be supported by raw timestamped command outputs stored in `docs/evidence/`. No benchmark metric or test assertion may be recorded in primary documentation without corresponding physical log backing.
- **Justification**: Eliminates phantom passing claims and ensures complete reproducibility for academic defense and viva examination.

---

## Decision D-010: UI 2.0 Honesty, Zero-CDN Architecture, and "Two Worlds" Animated Simulation

- **Decision**: 
  - Complete purge of all hardcoded/fake measurements in the web console; all numbers on screen must carry an explicit Provenance Badge: `LIVE` (engine execution in session), `CACHED` (from empirical benchmark file in `results/` or `docs/evidence/`), `DESIGN` (structural invariant, e.g. "3 processes vs 1"), or `SIMULATION` (clearly designated client/local illustration).
  - Unify Scene 3 and Planner Lab by driving both from a dedicated backend REST endpoint `POST /api/planner/simulate`, running the exact same `AnalyticalCostModel` and `GBDTStrategyRouter`.
  - Replace all static white matplotlib PNG benchmark figures with native dark-theme SVG charts rendered directly from empirical JSON/CSV files in `results/`, complete with takeaways, caveats, and source badges.
  - Implement the "Two Worlds" comparison (Scene 2) contrasting the decoupled baseline (`Decoupled baseline (local simulation: SQLite + separate graph process + hnswlib)`) with the unified Akasic engine across 5 scoreboard dimensions, honestly reporting decoupled's advantage at small $N < 1,000$ and crossover at $N = 3,000$ ($1.05\times$).
  - Maintain 100% offline, zero-CDN compliance: all SVGs, canvas renderers, and CSS design system rules are locally vendored with no external font or script dependencies.

---

## Known Limitations and Future Work

1. **Host Language and JIT Warmup**: Implemented in Python 3.12 with Numba JIT kernels. First-run compilation adds a small one-time warmup overhead. Future work: compile performance-critical kernels to native Rust / C++ shared libraries.
2. **Predicate-Aware Product Quantization (iFVS)**: Currently prioritized as P2. Vector storage currently uses 32-bit floating point embeddings. Future extension: integrate PQ / residual vector quantization directly into LSM segments.
3. **Distributed Scale-Out**: The current engine is optimized for single-node multi-core systems with unified buffer management. Distributed partitioning across NUMA nodes or cluster nodes is reserved for future research.


---

## Decision D-009: Premium Dashboard Redesign & Live Demo Studio Architecture

- **Decision**: Redesign the browser-based dashboard into an offline-first, dependency-free database management console and presentation studio:
  1. **Aesthetic & Layout**: Modern dark technical theme (`#0B0F14` base, `#11161D` card, `#171D26` borders, 8% white borders) inspired by Linear/Vercel/Grafana, featuring a collapsible left navigation rail organized into 4 workflow sections (PRESENT, EXPLORE, EVIDENCE, REFERENCE) and a persistent top status bar with real-time WAL LSN, buffer hit rate, active ALQP strategy, and database health dot.
  2. **Live Demo Studio**: Create an interactive 9-scene presentation studio with Presentation Mode (hotkeys 1–9, full-screen toggle, enlarged typography), an automated 9-scene guided tour, and an integrated viva presenter drawer (anticipated professor questions and verified responses).
  3. **Zero External Dependencies**: All visuals implemented in native HTML5, CSS custom properties, responsive inline SVG, and Canvas. No CDN calls, no npm bundling, and strict reliance on high-quality system font stacks (`Inter`, `Segoe UI Variable`, `system-ui`, and `Consolas`/`Cascadia Code` for code).
  4. **Empirical Honesty (Rule R5)**: Decoupled baselines explicitly labeled *"Decoupled baseline (local simulation: SQLite + separate graph process + hnswlib)"*. All benchmark values and planner regret numbers directly derived from live API runs or raw results in `results/`.
- **Alternatives Considered**:
  - React/Vue/Tailwind with Vite: Rejected due to npm build overhead, CDN dependencies, and runtime weight.
  - Slide-only presentation: Rejected because the user requires a live, interactive database product console demonstrating real queries, WAL crash recovery, and engine telemetry.
- **Justification**: A pure vanilla JS/CSS architecture is resilient, 100% offline-capable, lightning-fast (<50ms initial paint), and directly inspectable by university evaluators without opaque client-side bundle layers.

---

## Decision D-011: Step 0 Engine Verification Fixes, Pristine Demo Snapshot, and Frozen Core Boundary

- **Decision**:
  - Fixed genuine engine correctness gaps discovered by comparing SQL/Cypher results against independent brute-force Python checks (`tests/test_step0_bugfixes_and_catalog.py`):
    1. Added utility & DDL/DML command execution (`SHOW TABLES`, `DESCRIBE`, `STATS`, `SHOW WAL TAIL`, `SHOW SEGMENTS`, `SHOW BUFFER`, `COMPACT`, `CHECKPOINT`, `UPDATE`, `DELETE`) and explicit `BEGIN` / `COMMIT` / `ROLLBACK` undo tracking.
    2. Separated exact relational/graph/aggregate/Dijkstra queries (`Mode 1`) from vector/hybrid top-k search (`Mode 2`) so non-vector queries never run random vector truncation or drop `GROUP BY`.
    3. Executed real `CSRGraph` / `EdgeDeltaBuffer` traversals during hybrid joins, indexed the target vector index explicitly (e.g., `incident_embeddings`, `report_embeddings`, `vehicle_embeddings`), wired `DeclarativeRecallPredictor.predict_initial_ef()`, and respected scalar predicates inside `JOIN ... ON` / `CROSS JOIN`.
    4. Persisted `telemetry_readings` and semantic embeddings via the WAL cleanly, and synchronized MVCC `TransactionManager` clocks (`_current_ts`, `_next_txn_id`) past replayed WAL records on reopen so time-travel `AS OF SNAPSHOT` queries remain strictly monotonic across restarts.
  - Materialized a deterministic pristine database snapshot in `data/demo_pristine/` (`preset="demo"`, `random_seed=42`) via `scripts/init_pristine_demo.py` so `/api/demo/reset` restores clean state in under 10 seconds without mutating tests (`tests/test_server_api.py` isolated to `TemporaryDirectory`).
  - Froze the core storage/execution/planner modules after `demo-0`; subsequent orchestration and database connector features live strictly in `akasic/demo/`, `akasic/connectors/`, `scripts/`, and thin FastAPI routes.
- **Justification**: Live demos and head-to-head database comparisons require every command result to match relational/graph/vector ground truth identically across cold reopens and crash-recovery resets.

---

## Decision D-012: Real Multi-Process Conventional Simulator & Fast-Reload Reset

- **Decision**: Implemented `ConventionalStack` (`akasic/demo/conventional.py`, `worker_proc.py`, `crash_worker.py`) using file-backed SQLite (`WAL` checkpointed on sync), two genuine child OS processes (`graph` and `vector`) bound to localhost ephemeral TCP sockets with length-prefixed `pickle` IPC, and authentic `os._exit(1)` child crash verification. Bypassed heavy top-level `akasic/__init__.py` imports in `worker_proc.py` via direct `distance.py` + `hnsw.py` module loading and added live TCP `reload` on reset so `POST /api/demo/reset` completes well under 10 seconds.
- **Justification**: Gives every head-to-head latency, wire byte count, IPC hop count, and crash-orphan check genuine live measurements (`LIVE`) cleanly separated from optional RTT delay projections (`PROJECTION`).

---

## Decision D-013: Console Shell, Offline Dark/Light SVGs, Provenance Badges & Legacy Archival

- **Decision**:
  - Archived the prior dashboard cleanly into `web_legacy/` (served at `/legacy` temporarily until the final Identity Scrub Pass) and built the new product console (`web/design-system.css`, `web/styles.css`, `web/charts.js`, `web/index.html`, `web/app.js`).
  - Enforced 100% offline compliance (zero CDN links, zero external fonts/images), native CSS-variable-driven SVGs (eliminating static white PNG charts), explicit provenance tags (`LIVE`, `CACHED`, `DESIGN`, `PROJECTION`), Presentation Mode (`>= 18px`), Quick Jump Palette (`Ctrl+K`), Guided Tours (`8-min` & `3-min`), Presenter Notes Drawer (`N`), and Reset (`R`).
  - Stripped all student/course/institution identifiers from the new `web/` surface cleanly ahead of the final Identity Scrub Pass.

---

## Decision D-014: Self-Contained Portable Real Conventional Stack (PostgreSQL 17.4 + Neo4j 5.26 + Qdrant)

- **Decision**: Rather than requiring OS-wide installers or Docker Desktop, `scripts/real_stack.py` installs and runs portable localhost-bound instances under git-ignored `data/real_stack/` on non-conflicting ports (`15432` PostgreSQL 17.4, `17687/17474` Neo4j 5.26.0 on portable Temurin JDK 21, `16333/16334` Qdrant), alongside `psycopg[binary]`, `neo4j`, and `qdrant-client` in `.venv`.
- **Justification**: Requires zero administrator/UAC prompts, never collides with pre-existing DB ports (`5432`, `7687`, `6333`), keeps external Workspace Mode ports free for connecting user databases, and resets cleanly under one script.

---

## Decision D-015: Real Connector Drivers, Isolated Workspace Storage, and Three-Way Head-to-Head

- **Decision**: Implemented `akasic/connectors/` (`PostgresConnector`, `Neo4jConnector`, `QdrantConnector`, `ConnectorManager`, `importer.py`) and `akasic/demo/real_stack_adapter.py`. Credentials are persisted exclusively in git-ignored `config/connections.local.json` with secret masking (`"********"`) in API responses. Imported external datasets live cleanly in `data/workspace_db/` (isolated from `data/demo_pristine/`), while `POST /api/demo/run` supports `baseline_mode = auto | simulated | real | three_way`.
- **Justification**: Keeps Demo Mode deterministic and zero-config when external servers are stopped, while enabling genuine 3-way network benchmarking and real PostgreSQL partial-commit crash verification when running locally.

---

## Decision D-016: SaaS-Grade Bright Front End Architecture (Step 0 Audit)

- **Decision**: Front-end only reconstruction into three cohesive routes (`#/` Landing Page, `#/app` Product Workspace, and always-accessible `#/demo` Presenter Overlay). Replaced dark/purple themes with a bright, crisp, confident SaaS design system (`#FFFFFF` background, `#F7F8FA` surfaces, `#0B1220` typography, `#2563EB` primary accent, zero CDN dependencies, pure inline SVGs). Existing UI preserved in `web_old/` for reference and deleted upon Step 5 completion. Backend API contracts remain completely frozen.
- **Justification**: Elevates the product presentation to top-tier enterprise database console standards (Stripe/Linear/Vercel quality) while strictly maintaining honest benchmark provenance, live execution realism, and zero identity markers.

---

## Decision D-017: Pixel-Specific Paper Design System & Empirical Token Extraction

- **Decision**: Adopt the extracted visual tokens from Reference A (LiveEver, `https://google-account-migration.onrender.com/`) as the authoritative design system (`--paper: #ecebe2`, elevated cards `#f5f3ea` with subtle linear gradient, `--ink: #17191d`, `--green: #2f6f4f`, `--line: #c7c3b4`, Newsreader serif display, Inter body, JetBrains Mono technical eyebrow/provenance tags). Adopt the structural tension and narrative beats from Reference B (Namma Mentors, `https://nammamentors.com/`): imperative contrast headline, question speech bubbles around Borromean brand mark, stakes section with red-cross problem list, 4-step loop stepper with auto-advance, honest proof section, and plan-card pathways. All fonts are strictly vendored OFL woff2 assets in `web/fonts/` for 100% offline runtime. Backend remains 100% frozen.
- **Justification**: Creates a distinctive, authoritative, editorial-grade database console aesthetic directly aligned with the author's reference vision while strictly respecting copyright and academic integrity (zero copied copy/images, zero fake social proof).

---

## Decision D-018: Layout Repair, Responsive Nav Architecture & Landing Upgrade (v2.3)

- **Decision**:
  - Rebuilt navigation into two distinct specialized nav bars:
    * **Landing Nav (`#/`)**: 72px sticky 3-column CSS grid (`auto 1fr auto`, max 1320px centered): brand lockup (40px mark + 22px serif wordmark on one line; tagline shown only at $\ge 1536$px), centered links (Product, How it works, Proof, FAQ), and right actions (RESEARCH PROTOTYPE chip, secondary Watch demo, primary Try this product ->).
    * **App Nav (`#/app...`)**: same shell, single-row icon+label links (Home, Connect, Import, Data, Ask, Compare, History, Help, About) collapsing gracefully ($\ge 1440$ full, 1100–1439 5 primary + More popover, $< 1100$ drawer). Actions: chips ENGINE LIVE & REAL STACK, Demo pill. Inside the app, removed redundant 'Try this product' CTA button.
  - Resolved root causes of horizontal overflow and heading orphans across all viewports (1024 to 2560 and 1.25x/1.5x scaling).
  - Enforced `text-wrap: balance` and measured max-width to eliminate orphan single-word line breaks in all display headings.
  - Restructured hero sections to guarantee minimum height `calc(100vh - 72px)` with vertical centering in a 12-column grid, eliminating empty space $> 280$px at screen bottom.
- **Justification**: Fixes real layout clipping observed at 1881px and laptop scaling (1280px / 1.25x) while maintaining 100% frozen backend, zero external CDNs, and complete test suite integrity.


