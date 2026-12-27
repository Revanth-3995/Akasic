# 09 — Advanced Improvement Proposals

---

## Scoring Methodology
Each proposal is scored `1–10` across 7 dimensions:
- **Tech Impact**: Correctness, performance, or architectural integrity gain.
- **DBMS Relevance**: Value in a university DBMS practical examination (ACID, indexing, query processing, schema).
- **Novelty**: Genuine research/engineering contribution.
- **Exam Impact**: Direct protection against examiner questions or live demo failures.
- **Demo Impact**: Visual/interactive impressiveness during live presentation.
- **Feasibility**: Achievability without destabilizing the codebase.
- **Rel. Risk** *(10 = highest risk of regression; lower is safer)*.

Priority tiers: **P0** (Critical correctness/demo-blocking), **P1** (Highest-value pre-exam), **P2** (Advanced if time permits), **P3** (Longer-term post-exam research).

---

## P0 — Critical Correctness & Stability Fixes

| ID | Proposal | Existing Problem & Evidence | Proposed Solution | Files | Hrs | Tech | DBMS | Nov | Exam | Demo | Feas | Risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **P0-1** | **Fix `EdgeDeltaBuffer` `INF_TS` Visibility Bug** | `delta.py:89` (`snapshot_ts < e.tombstone_ts`) fails when both equal `INF_TS`, hiding all active delta edges. | Change to `snapshot_ts < e.tombstone_ts or (snapshot_ts == INF_TS and e.tombstone_ts == INF_TS)` (or `<=` with `tombstone_ts` sentinel check). | `akasic/storage/graph/delta.py` | 1 | 10 | 8 | 2 | 9 | 7 | 10 | 1 |
| **P0-2** | **Fix Cypher `(alias:Label)` Parser Regex** | `grammar.py:461` alternation `(?::Label\|alias)` fails on `(cs:charging_stations)`, leaving `graph_pattern=None`. | Support optional `alias` followed by optional `:Label` in `grammar.py:461`; verify `2-Min Tour` WCO query syntax or align catalog. | `akasic/api/parser/grammar.py`, `akasic/demo/catalog.py` | 2 | 10 | 9 | 2 | 10 | 9 | 10 | 2 |
| **P0-3** | **Fix `ROLLBACK` for `DELETE` & Enforce WAL-Before-Write + MVCC `record_write()`** | `bridge.py:546-593` records no undo for `DELETE`; `L442-477` mutates memory before WAL; `record_write()` never called. | Log WAL before MemTable mutation; move auto-commit `commit()` after WAL; record `rel_restore`/`vec_restore` on `DELETE`; call `txn_manager.record_write()` in DML. | `akasic/api/planner_bridge/bridge.py` | 4 | 10 | 10 | 3 | 10 | 8 | 9 | 3 |
| **P0-4** | **Fix UI Fake-Success Toasts, Stale CSV Export & `1536x864` Nav Overlap** | `#/app/connect` Test (404) & `#/app/import` (422) show green success; `Export CSV` exports old preset; `1536x864` clips `About`; 4 SVG console errors. | Check `res.ok` before success toast; bind `Export CSV` to active `lastQueryResult`; adjust CSS breakpoint for `1536px`; fix `svg` `height` attribute in `app.js`. | `web/app.js`, `web/styles.css` | 3 | 7 | 5 | 1 | 9 | 10 | 10 | 2 |
| **P0-5** | **Fix `HNSWIndex` Duplicate Offset Deletion & `serve --db`** | `hnsw.py:71-80` leaves old duplicate `node_id` searchable on `delete()`; `repl.py:99` ignores `--db`. | Track `offset_to_nodes: dict[int, list[int]]` or reject/tombstone prior `node_id` on insert; pass `--db` to server config. | `akasic/storage/vector/hnsw.py`, `akasic/api/cli/repl.py` | 2 | 8 | 7 | 2 | 7 | 5 | 10 | 2 |

---

## P1 — Highest-Value Improvements Before the Practical (30 Dec)

| ID | Proposal | Existing Problem & Evidence | Proposed Solution | Files | Hrs | Tech | DBMS | Nov | Exam | Demo | Feas | Risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **P1-1** | **Wire Live ALQP Telemetry & Real `/api/compare/run` to UI** | Ask Console hardcodes `"STRATEGY B"` & `plan-tree-details` (`app.js:816,854`); `/api/compare/run` discards `live_ms` (`app.py:482`). | Return `alqp_telemetry` (`strategy`, `sigma_g`, `sigma_l_hat`, `gls`, `ef_search`, `dist_comps`, `zonemap_skipped`) in `/query` & render live in Ask; use real `live_ms` in `/api/compare/run` and fix LaTeX rendering. | `akasic/api/server/app.py`, `web/app.js` | 4 | 8 | 8 | 4 | 10 | 10 | 9 | 2 |
| **P1-2** | **Upgrade `#/app/data` to Live Unified Data & Internals Browser** | `#/app/data` shows 3 static cards while `/schema`, `/api/stats/buffer`, `/api/stats/vector`, `/api/stats/graph`, `/telemetry` sit unused. | Fetch live `/schema` and `/api/stats/*` to render table schemas, row counts, HNSW segments/tombstones, CSR edge counts, and WAL LSN. | `web/app.js`, `web/index.html` | 4 | 7 | 9 | 3 | 9 | 10 | 9 | 2 |
| **P1-3** | **Fix `compute_gls` Arg Order, JIT Warmup & Scale-Aware ALQP Routing** | `rq1_planner.py:182` inverts `compute_gls(sg, sl)`; cold JIT adds 700ms to row 0; `router.py` trains at `N=20k` vs `N=800` eval. | Fix `compute_gls(sl, sg)`, add explicit JIT warmup before timing, pass `total_objects` dynamically, and add selective probe gating ($\sigma_g < 0.02$ or $N < 1500$). | `benchmarks/rq1_planner.py`, `akasic/planner/gbdt/router.py`, `bridge.py` | 4 | 9 | 7 | 8 | 8 | 7 | 8 | 3 |
| **P1-4** | **Enforce Foreign Keys & Respect `VectorIndexDef` Params** | `ColumnDef.references` is never checked (`store.py:244`); `lsm.py:51` & `compactor.py:95` hardcode `M=16, ef=100`. | Validate FK existence in `RelationalTableStore` / `EngineCoordinator` on INSERT/UPDATE; pass `M` and `ef_construction` from `VectorIndexDef`. | `akasic/storage/relational/store.py`, `lsm.py`, `compactor.py` | 3 | 8 | 10 | 2 | 9 | 5 | 9 | 3 |

---

## P2 — Advanced Features (If Time Permits)

| ID | Proposal | Existing Problem | Proposed Solution | Files | Hrs | Tech | DBMS | Nov | Exam | Demo | Feas | Risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **P2-1** | **Wire `BufferManager` to `RelationalTableStore` RowGroups** | `BufferManager` is never pinned by any store; `hit_rate` is `1.0` on 0 accesses. | Fix `hit_rate` to `0.0` when `hits+misses==0`; optionally page-back `ColumnChunk` float32 buffers via `BufferManager.pin_page`. | `pool.py`, `store.py` | 6 | 9 | 10 | 4 | 8 | 7 | 6 | 6 |
| **P2-2** | **Wire `DeclarativeRecallPredictor` Online Early-Stopping** | `estimate_recall` & `should_terminate` are dead code (`predictor.py:50-83`). | Call `should_terminate` inside `HNSWIndex._search_layer` at adaptive intervals when `WITH RECALL` is specified. | `hnsw.py`, `strategy_runners.py`, `predictor.py` | 4 | 8 | 6 | 8 | 6 | 6 | 7 | 4 |
| **P2-3** | **Fix `real_stack_adapter.py` Persistent Connections & SQL Injection** | Opens new PG/Neo4j/Qdrant connections inside timed loop; interpolates `_sqlite_where`. | Reuse persistent clients outside timing loop for fair comparison; replace `_sqlite_where` with parameterized/allowlisted predicates. | `real_stack_adapter.py`, `conventional.py` | 3 | 8 | 6 | 3 | 7 | 6 | 9 | 2 |

---

## P3 — Longer-Term Research & Product Enhancements (Post-Exam)

1. **Formal Lark/ANTLR Grammar + Semantic Binder** (`akasic/api/binder/__init__.py` + `lark` already in `requirements.txt`): Replace regex parser, support `OR`, subqueries, `DROP`/`ALTER`, and compile-time column/type validation.
2. **Real GBDT / Contextual Bandit Router + Online Feedback Loop**: Replace synthetic-trained `DecisionTreeClassifier` with online latency feedback (à la Bao/PilotScope) and query-cluster-aware ECQO caching.
3. **True Disk-Backed Paged Storage & Segment Persistence**: Persist `RowGroup`s and `HNSW` segments via `BufferManager` 8 KB pages instead of full WAL replay on startup.
4. **Integrate WCO `LeapfrogTriejoin` into `EngineCoordinator` & Optimize**: Fix the 20x Python overhead (e.g., Numba-accelerated sorted array intersection) and wire cyclic `MATCH` patterns to it.
5. **Reconcile Paper & Report**: Update `DBMS_paper_Revised_final (2).pdf` and `Akasic_Hybrid_Report (2).docx` after final code freeze using `07_PAPER_REPORT_DISCREPANCIES.md`.
