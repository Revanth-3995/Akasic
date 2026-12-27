# 11 — Recommended Implementation Roadmap

> **Constraint:** Tentative practical examination is **30 December 2026** (~3 days from today, 27 December 2026).  
> **Rule:** Reserve Day 3 (29–30 Dec) for integration testing, `run.py verify`, demo rehearsal, and viva preparation.

---

## Three Alternative Roadmaps

### Roadmap A — Conservative Reliability (Exam-Safe Minimum, ~10 hrs)
- **Scope:** Execute **P0-1 through P0-5** only (`EdgeDeltaBuffer` `INF_TS` bug, Cypher `(alias:Label)` regex, `ROLLBACK` for `DELETE` + WAL-before-write + `record_write()`, UI fake-success toasts / stale CSV export / `1536x864` nav overlap / SVG console errors, HNSW duplicate offset deletion).
- **Pros:** Lowest regression risk; eliminates all live demo crashes, 400/404/422 errors, and ACID bugs.
- **Cons:** Ask Console `HOW IT RAN` panel remains hardcoded (`STRATEGY B`), `#/app/data` remains static, and ALQP benchmark regret issue remains unaddressed.

### Roadmap B — Balanced High-Impact Transformation (**RECOMMENDED**, ~25 hrs over 2 days)
- **Day 1 (27–28 Dec, ~12 hrs) — P0 Correctness & UI Integrity:**
  - `P0-1` (1h): Fix `EdgeDeltaBuffer.out_neighbors()` `INF_TS` visibility bug (`delta.py:89`).
  - `P0-2` (2h): Fix Cypher `(alias:Label)` regex (`grammar.py:461`) + fix `2-Min Tour` WCO query.
  - `P0-3` (4h): Fix `DELETE` `ROLLBACK`, WAL-before-write ordering, and `txn_manager.record_write()` (`bridge.py`).
  - `P0-4` (3h): Fix UI fake-success toasts on 404/422, stale `Export CSV`, `1536x864` nav collision, and SVG `height="auto"` errors (`web/app.js`, `styles.css`).
  - `P0-5` (2h): Fix `HNSWIndex` duplicate offset deletion (`hnsw.py`) and `serve --db` (`repl.py`).
- **Day 2 (28–29 Dec, ~13 hrs) — P1 Live Telemetry, Constraints & ALQP Fix:**
  - `P1-1` (4h): Wire live ALQP strategy, selectivity, and operator stats from `/query` into Ask Console's `HOW IT RAN` panel; make `/api/compare/run` use real `live_ms` and render LaTeX cleanly.
  - `P1-2` (4h): Upgrade `#/app/data` to fetch live `/schema`, `/api/stats/vector`, `/api/stats/graph`, and `/api/stats/buffer` (fixing `hit_rate` to `0.0` on 0 accesses).
  - `P1-3` (3h): Fix `compute_gls(sl, sg)` in `rq1_planner.py:182`, add JIT warmup, and add scale-aware selective probe gating in `router.py`/`bridge.py`.
  - `P1-4` (2h): Enforce Foreign Key (`ColumnDef.references`) validation on INSERT/UPDATE in `store.py` (or `bridge.py`) and pass `VectorIndexDef` `M`/`ef_construction` to `lsm.py`/`compactor.py`.
- **Day 3 (29–30 Dec) — Freeze, Verify & Rehearse:**
  - Run `pytest tests -v`, `run.py verify`, and full browser walkthrough of `#/`, `#/app`, `#/demo`.
  - Rehearse 3-min and 5-min demos; prepare honest answers for `BufferManager` and schema count differences.

### Roadmap C — Ambitious Full-Engine & Research Overhaul (~50+ hrs — **NOT RECOMMENDED before 30 Dec**)
- **Scope:** Includes Roadmap B + `P2-1` (wire `BufferManager` 8 KB pages into `RelationalTableStore`), `P2-2` (online recall early-stopping), `P2-3` (persistent real-stack benchmarking), plus `P3` (Lark grammar + Semantic Binder + WCO Leapfrog integration + paper/report rewrite).
- **Why Rejected for 30 Dec:** High regression risk (`BufferManager` integration touches every relational scan/insert) with insufficient time for stabilization before the practical exam. Save `P2`/`P3` for post-exam submission or paper revision.

---

## Recommendation Justification
**Roadmap B** is strongly recommended: it fixes every verified correctness bug (`P0`), eliminates every misleading/hardcoded UI element (`P1-1`, `P1-2`), resolves the ALQP benchmark/routing anomaly (`P1-3`), and closes the biggest DBMS examiner vulnerability (FK enforcement + `DELETE` rollback + MVCC isolation) while leaving a full day for verification and rehearsal before **30 December**.
