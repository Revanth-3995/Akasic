# 08 — Competitive & Research Analysis

---

## 1. Research Positioning: Filtered ANNS & Learned Query Optimization

### Filtered Approximate Nearest-Neighbor Search (FANNS)
Modern FANNS literature (2024–2025) addresses the **"connectivity breakdown"** problem—when metadata filters sever proximity graph paths in HNSW/Vamana—via three main paradigms:
1. **Structural Graph Repairs (ACORN, Filtered-DiskANN, SeRF)**:
   - **ACORN (SIGMOD 2024)**: Uses 2-hop neighborhood expansion (`ACORN-1` / `ACORN-γ`) during HNSW search/construction to bridge filtered-out nodes. *Comparison:* Akasic's Strategy C (`blind_two_hop` in `hnsw.py:251-258`) is a lightweight runtime analogue of ACORN-1's 2-hop fallback, without ACORN-γ's predicate-aware index construction.
   - **SeRF / Dynamic Segment Graphs**: Specialized range-filtering index structures for numerical attributes.
   - **Filtered-DiskANN**: SSD-backed Vamana graph with label-aware beam search.
2. **Cost-Based & Adaptive Routing**: Recent multi-engine evaluations (Milvus, Qdrant, pgvector, Weaviate) show static filter-vs-search thresholds fail under skewed correlations. Akasic's **ECQO micro-probing + GLS divergence** ($\log_2(\sigma_l / \sigma_g)$) is a genuine, well-motivated contribution for online local selectivity estimation, though its current evaluation suffers from scale mismatch (`N=800` vs `N=20,000` training) and un-gated probe overhead.

### Learned Query Optimization (Neo, Bao, Lero, PilotScope)
- **Neo (VLDB 2019)** & **Lero (VLDB 2023)**: End-to-end neural plan generation / pairwise plan ranking.
- **Bao (SIGMOD 2021)** & **PilotScope**: Practical hint-steering over existing optimizers via contextual bandits, minimizing plan regressions.
- *Takeaway for Akasic:* Akasic's `GBDTStrategyRouter` (actually a depth-5 `DecisionTreeClassifier`) is closer to **static cost-model distillation** than online RL/bandit steering because it trains on synthetic `AnalyticalCostModel` labels rather than live execution feedback. Adding **selective probe gating** and **online feedback/caching** would align it much more closely with Bao/PilotScope.

---

## 2. Competitive Product Comparison & Actionable UI/Engine Ideas

| Reference Product | Direct Source / Docs | Observed Capability | Adaptation for Akasic | Backend Needed | Effort | Demo Value |
|---|---|---|---|---|---|---|
| **Neo4j Browser** | `neo4j.com/docs/browser-manual` | `EXPLAIN` / `PROFILE` renders an interactive **operator tree** with rows, db hits, and memory per node; Graph view lets users click/expand nodes. | Render live ALQP + operator tree (`Scan` -> `CSR Expand` -> `Strategy A/B/C`) from `/explain` & `/query` instead of hardcoded HTML in Ask Console; add interactive road-network node inspector in `#/app/data`. | Return structured `plan_tree` + `alqp_telemetry` in `/query` response (already in `telemetry_logger`). | Low–Med (4–6h) | **Very High** |
| **PostgreSQL / DuckDB** | `postgresql.org/docs/current/sql-explain.html`, `duckdb.org` | `EXPLAIN (ANALYZE, BUFFERS)` shows exact operator timings, rows removed by filter, and buffer hits/misses. | Expose real `ZoneMap` chunks skipped, `RowGroup` rows scanned, `HNSW` distance computations, and `WAL LSN` in Ask Console's "How it ran" drawer. | Already tracked in `bridge.py` & `store.py`; expose in `QueryResult`. | Low (2–3h) | **High** |
| **Qdrant Web UI** | `qdrant.tech/documentation/web-ui` | Collection browser showing vector dimensions, distance metric, segment counts, indexed vs unindexed points, and interactive similarity search. | Upgrade `#/app/data` ("Unified Data Browser") from 3 static cards to live tabs fetching `/schema`, `/api/stats/vector`, `/api/stats/graph`, and sample rows. | Endpoints `/schema`, `/api/stats/*` **already exist** in `app.py`! | Low–Med (3–5h) | **High** |
| **SurrealDB Studio** | `surrealdb.com/docs/surrealist` | Multi-model query editor with schema explorer sidebar, table/JSON/graph result views, and saved query templates. | Add a compact Schema Sidebar in `#/app/ask` (clickable tables/columns from `/schema`) and fix `Export CSV` to bind to the active result set. | `/schema` already exists. | Low (2–3h) | **High** |
| **Supabase Studio** | `supabase.com/docs/guides/database/overview` | Clean Table Editor + SQL Editor with instant CSV/JSON export, live row counts, and clear error banners (never fake-success toasts). | Fix `#/app/connect` and `#/app/import` to surface real HTTP 4xx/5xx errors instead of fake success toasts. | None (frontend fix). | Low (1–2h) | **Critical** |
| **Memgraph / Kùzu** | `memgraph.com/docs`, `docs.kuzudb.com` | Native CSR graph traversal with clean Cypher `MATCH` support and visual subgraph exploration. | Fix `grammar.py:461` `(alias:Label)` regex so standard Cypher patterns work reliably in `#/app/ask` and `#/demo`. | 1-line regex fix in `grammar.py`. | Very Low (1h) | **Critical** |
