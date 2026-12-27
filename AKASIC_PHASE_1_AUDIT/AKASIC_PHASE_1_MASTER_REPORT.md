# Akasic-Hybrid Phase 1 Master Audit Report

> **Audit Date:** 2026-12-27 | **Tentative Exam Date:** 2026-12-27 + 3 days (30 December 2026)  
> **Repository State:** Branch `main`, Commit `51cebcd` (Original source code, data, `results/`, PDF, and DOCX remain **100% unmodified**).

---

## 1. Executive Summary: What Akasic-Hybrid Actually Is

Akasic-Hybrid is a **single-node, in-memory-first Python/NumPy/Numba multi-model database prototype and research testbed** with WAL-backed crash recovery, a FastAPI server, a Typer CLI, and a 3-surface web studio (`#/`, `#/app`, `#/demo`). It combines columnar relational `RowGroup`s with `ZoneMap`s, dual-direction `CSRGraph` + `EdgeDeltaBuffer`, and a native `HNSWLSMTree` under a unified 64-bit Entity ID (`table_id:16 | offset:48`) and an **Adaptive Learned Query Planner (ALQP)** for filtered vector search.

**Current Maturity Assessment:**
- **Database Engineering:** `6.5 / 10` — Strong individual storage/index primitives and working WAL crash recovery, undermined by unwired `BufferManager`, bypassed MVCC `record_write()`, broken `DELETE` rollback, missing FK enforcement, and `EdgeDeltaBuffer` `INF_TS` visibility bug.
- **Research & ALQP:** `7.0 / 10` — Genuine ECQO micro-probing, GLS formulation, and 3-strategy execution, undermined by scale mismatch (`N=20k` vs `N=800`), inverted `compute_gls` args in `rq1_planner.py`, cold-start JIT spikes, and un-gated probe overhead causing simpler variants to beat Full ALQP.
- **Correctness & Testing:** `7.0 / 10` — `72 passed, 1 skipped` (`9/9` verify gates pass), but unit tests miss integration bugs in `bridge.py` (`DELETE` rollback, SQL MVCC conflicts) and `delta.py` (`INF_TS`).
- **UI/UX & Product Readiness:** `5.5 / 10` — Polished paper-editorial design, but undermined by fake-success toasts on 404/422 errors, hardcoded ALQP plan panel in Ask, stale `Export CSV`, `1536x864` nav overlap, static `#/app/data`, and a broken `2-Min Tour` query.
- **Practical Exam Readiness:** `6.5 / 10` — Impressive live OS crash test (`os._exit(1)`) and 17-command demo studio, but vulnerable to examiner probing on Ask Console hardcoding, `DELETE` rollback, FK enforcement, and paper/report discrepancies unless **Roadmap B** is executed.

---

## 2. Top Findings Across All Subsystems

### Strongest Engineering Achievements
1. **Live Multi-Process OS Crash Recovery (`os._exit(1)`):** `WALManager` (CRC32 + `fsync`) + 2-pass `RecoveryManager` genuinely recovers committed cross-store (`REL+VEC+GRAPH`) transactions and discards uncommitted ones, surviving truncated WAL tails (`diag_txn_wal_results.json`, `test_crash_process.py`).
2. **Native Tripartite Storage Primitives:** Columnar `RowGroup`s with `ZoneMap` pruning + `DICTIONARY` encoding (`store.py`), dual-direction `CSRGraph` + BFS/Dijkstra (`csr.py`, `traversal.py`), and native `HNSWLSMTree` + tombstone-triggered `VectorCompactor` (`hnsw.py`, `lsm.py`, `compactor.py`) all work and achieve `Recall@10 = 1.0` in diagnostics.
3. **Genuine Strategy A / B / C Execution (`strategy_runners.py`):** Strategy A (SIMD pre-filter + exact), B (inline filtered HNSW), and C (blind 2-hop HNSW) execute distinct algorithms.
4. **Offline-First 3-Surface Web Studio & Real-Stack Adapter:** Clean editorial UI (`web/`) plus real optional PostgreSQL/Neo4j/Qdrant benchmarking (`real_stack.py`).

### Biggest Technical Weaknesses
1. **`EdgeDeltaBuffer` `INF_TS` Bug (`delta.py:89`):** `snapshot_ts < e.tombstone_ts` evaluates `INF_TS < INF_TS -> False`, hiding all active delta edges when `snapshot_ts == INF_TS`.
2. **ACID / MVCC Ordering Bugs (`bridge.py`):** `ROLLBACK` fails to undo `DELETE` (`count_after_rollback=0`); `txn_manager.record_write()` is never called in SQL DML; auto-commit `commit()` runs *before* writes; in-memory stores mutate *before* `wal_manager.append`.
3. **Disconnected Architecture (`pool.py`, `engine.py`, `sip.py`, `leapfrog.py`, `binder`):** `BufferManager` is never pinned by any store (`0` hits/misses); `operators/engine.py`, `sip.py`, `wco_join/leapfrog.py`, `binder/__init__.py`, and `quantization/__init__.py` are unused or empty.
4. **Cypher `(alias:Label)` Parser Bug (`grammar.py:461`):** Regex alternation fails on `(cs:charging_stations)`, silently dropping graph joins.
5. **ALQP Benchmark & Routing Flaws:** `rq1_planner.py:182` inverts `compute_gls(sg, sl)`; cold Numba JIT adds `~700 ms` to row 0; `router.py` trains a single `DecisionTreeClassifier(max_depth=5)` at `N=20,000` with a hardcoded `sg >= 0.20 -> B` override, mis-routing `N=800` queries.

### Biggest UI & Usability Weaknesses
1. **Fake Success Toasts on Failures:** `#/app/connect` `Test` (HTTP 404) and `#/app/import` `Execute` (HTTP 422) display green success messages.
2. **Hardcoded Ask Plan Panel & Stale CSV Export:** `web/app.js:816, 854-862` always renders `STRATEGY B` (`σ̂_l = 0.060`), and `Export CSV` exports stale preset columns after custom SQL.
3. **Broken `2-Min Tour`:** `WCO Leapfrog Triangles` returns HTTP 400.
4. **Layout & Rendering:** `1536x864` nav collision (`ENGINE LIVE` overlaps `About`), unparsed LaTeX in `#/app/compare`, 4 SVG `height="auto"` console errors, and static `#/app/data`.

---

## 3. Recommended Action Plan (Before 30 December)

Execute **Roadmap B** (`11_RECOMMENDED_ROADMAP.md`, ~25 hours over 2 days + 1 day verification/rehearsal):
1. **Day 1 (P0):** Fix `EdgeDeltaBuffer` `INF_TS`, Cypher `(alias:Label)` regex + `2-Min Tour`, `DELETE` rollback + WAL/MVCC ordering, UI fake-success toasts / `Export CSV` / `1536x864` nav / SVG errors, and HNSW duplicate offset deletion.
2. **Day 2 (P1):** Wire live ALQP telemetry into Ask Console + real `/api/compare/run`, upgrade `#/app/data` to live `/schema` & `/api/stats/*`, fix `compute_gls` + JIT warmup + scale-aware probe gating, and enforce Foreign Keys + `VectorIndexDef` params.
3. **Day 3:** Full `pytest` + `run.py verify` + browser walkthrough + 3-min/5-min viva rehearsal.

---

## 4. Index of Phase 1 Deliverables
- `01_PROJECT_INTELLIGENCE.md` — Project understanding, architecture & sequence diagrams
- `02_FEATURE_INVENTORY.md` — Exhaustive feature inventory & status classification
- `03_DATABASE_ENGINE_AUDIT.md` — Storage, indexing, BufferManager, MVCC/WAL, Schema/ER
- `04_QUERY_PLANNER_AND_RESEARCH_AUDIT.md` — Parser, 10-query traces, ALQP formulas & regret analysis
- `05_UI_UX_AND_PRODUCT_AUDIT.md` — Live browser exploration, control inventory & console/network errors
- `06_TESTING_AND_BENCHMARK_AUDIT.md` — Pytest, `run.py verify`, boundary diagnostics & benchmark audit
- `07_PAPER_REPORT_DISCREPANCIES.md` — Claim verification matrix (PDF & DOCX vs. code)
- `08_COMPETITIVE_AND_RESEARCH_ANALYSIS.md` — FANNS/LQO literature & product UI comparisons
- `09_ADVANCED_IMPROVEMENT_PROPOSALS.md` — Scored P0–P3 improvement catalogue
- `10_DBMS_PRACTICAL_READINESS.md` — Concept coverage, viva risks & 3/5/10-min demo plans
- `11_RECOMMENDED_ROADMAP.md` — Roadmaps A, B, C & 30 Dec execution plan
- `evidence/` — Screenshots, test logs, benchmark reproductions, query traces, and diagnostic scripts/outputs
