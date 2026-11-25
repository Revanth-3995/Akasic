# Akasic-Hybrid: Technical Reviewer & Presentation Q&A

Every answer below reflects measured behavior in the current repository and empirical outputs in `results/`.

### Q1: Why is Simulated SQLite faster than Akasic on `rel_low_battery` (`0.18 ms` vs `4.97 ms`) and at `N<=2000` in RQ4?
**Answer**: SQLite is implemented in compiled C and keeps small `N=300..2000` tables hot in OS page cache. Akasic-Hybrid's query parser, AST binder, MVCC visibility checks, and operator pipeline execute in CPython + NumPy/Numba, paying fixed Python dispatch overhead (~4–6 ms) per query. Akasic overtakes the simulated 3-process stack at `N=3,000` (`25.50 ms` vs `26.81 ms`) and outperforms separate local DB servers (`PostgreSQL + Neo4j + Qdrant`: `45–881 ms`) where cross-process serialization and TCP/HTTP hops dominate.

### Q2: Why did Real PostgreSQL+Neo4j+Qdrant take ~881 ms on `hybrid_predictive_safety` in `results/rq4_real_stack.csv`?
**Answer**: Two reasons, stated transparently:
1. Genuine cross-engine network hops: 4 sequential round-trips across three separate server processes (`PostgreSQL:15432` -> `Neo4j:17687` -> `PostgreSQL` -> `Qdrant:16333`), serializing intermediate ID lists over TCP/Bolt/HTTP.
2. Client lifecycle cost: `RealConventionalStack.execute_recipe` opens fresh driver/HTTP connections per query rather than maintaining long-lived connection pools. Pooling reduces client handshake latency, though multi-service serialization, multiple MVCC snapshots, and lack of cross-engine predicate pushdown remain structural bottlenecks.

### Q3: Does ALQP always beat ablations and static heuristics on every workload?
**Answer**: No — and `results/gap_alqp_ablation.json` reports this candidly:
- At the "Unhappy Middle" boundary (`sigma_g = 0.05` with high skew `GLS >= 0.8`), ALQP cuts median latency significantly vs the static 5% cutoff (**median regret `1.34x` vs static `1.79x`**) because ECQO micro-probing detects sparse local voids (~1.76% local selectivity) and avoids Strategy B dead-ends.
- However, on uniform or ultra-restrictive workloads (`sigma_g = 0.01`), `~0.9–1.5 ms` of ECQO probing + GBDT routing overhead hurts relative to **cost-model-only (`1.10x` median regret)** and keeps overall mean regret near static (`3.68x` vs `3.78x`).

### Q4: How do you guarantee atomic rollback without 2-Phase Commit (2PC)?
**Answer**: All three stores (Columnar Relational chunks, Property Graph CSR/Deltas, and HNSW-LSM vector memtables) share a single 64-bit entity space and append mutations under monotonically increasing LSNs to **one unified CRC32-verified WAL**. Wait-free MVCC readers see committed timestamps only. On a process crash (`os._exit(1)`) before `COMMIT`, WAL redo replays only committed transactions and discards trailing uncommitted/corrupt frames (`0` orphans verified across repeated OS crash tests). By contrast, committing SQLite or PostgreSQL before writing Neo4j/Qdrant leaves `1` cross-store orphan without an external XA/Saga coordinator.

### Q5: What does WCO Leapfrog Triejoin achieve in practice here?
**Answer**: For triangle enumeration, our Leapfrog Triejoin matches brute-force exact triangle counts (`137..45,593` triangles verified). Because the iterator runs in interpreted Python bytecode, it is slower than vectorized naive loops on small graphs (`|V| <= 300`); its value is structural protection against Cartesian intermediate blowup on cyclic patterns.

### Q6: What is the honest caveat on `WITH RECALL r*` (RQ5)?
**Answer**: `DeclarativeRecallPredictor` cuts distance computations by `35.2%–61.6%` compared to conservative fixed `efSearch=128` (`43.7%` saved at `r*=0.95`), achieving `>= 0.944` recall across all targets. However, because our clustered synthetic test vectors have high baseline separability (`achieved_recall = 0.944` even at `r* = 0.70`), dynamic target tracking at loose targets (`r* < 0.80`) is conservative rather than tight.

### Q7: How isolated are Demo Mode and Workspace Mode?
**Answer**: Completely isolated on disk and at runtime:
- `data/demo_db/` is restored from immutable `data/demo_pristine/` via `POST /api/demo/reset` (`< 4s`).
- `Workspace Mode` writes exclusively into `data/workspace_db/` via `/api/connectors/*`, `/api/import/*`, and `/api/workspace/*`.
- Saved credentials live in git-ignored `config/connections.local.json`, and secrets are always masked (`********`) in API responses and UI views.
