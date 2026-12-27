# 01 — Phase 2 Implementation Summary

> **Branch:** `feat/akasic-phase-2-engine-strengthening` | **Date:** 2026-12-27  
> **Scope:** Database engine correctness (Phase 2A) + Essential UI integrity fixes & live product investigation (Phase 2B).  
> **Preserved:** `results/*.json|csv`, `DBMS_paper_Revised_final (2).pdf`, `Akasic_Hybrid_Report (2).docx`, and all existing user data.

---

## 1. Summary of Implemented Improvements

| Subsystem | Defect / Gap Fixed | Changed Files |
|---|---|---|
| **Graph Storage** | `EdgeDeltaBuffer.out_neighbors()` `INF_TS < INF_TS` bug hid all active delta edges; added `tombstone_edge()`. | `akasic/storage/graph/delta.py` |
| **Vector Storage** | `HNSWIndex` duplicate `entity_offset` left old `node_id` searchable; `VectorMemTable` & `VectorCompactor` hardcoded `M=16, ef=100`. | `akasic/storage/vector/hnsw.py`, `lsm.py`, `compactor.py` |
| **Buffer Manager** | `hit_rate` returned `1.0` when `hits + misses == 0`; now returns `0.0` and exposes `total_accesses`. | `akasic/storage/buffer_manager/pool.py` |
| **Relational Constraints** | Added `restore_deleted_row()`, composite `unique_constraints`, strict `CHECK` errors, and `has_active_key()` for FK checks. | `akasic/storage/relational/store.py` |
| **Parser & Binder** | Fixed `(alias:Label)` Cypher regex bug; rejected `OR`/`HAVING`/`UNION`/`LEFT JOIN`/subqueries/`DROP`; parsed `REFERENCES`/`UNIQUE`/`CHECK`; implemented `SemanticBinder`. | `akasic/api/parser/grammar.py`, `akasic/api/binder/__init__.py`, `validator.py` |
| **Bridge, TXN, WAL, FK** | Enforced WAL-before-write, `DELETE` rollback, `txn_manager.record_write()` with PK-stable conflict EIDs, multi-session `Session`, FK `RESTRICT`, and structured `telemetry`. | `akasic/api/planner_bridge/bridge.py`, `akasic/api/client.py` |
| **CLI & FastAPI Server** | Fixed `akasic serve --db` via `AKASIC_DB_PATH`/`set_db_dir`; exposed `telemetry` in `/query`; fixed `/health` probe & `/api/compare/run` provenance. | `akasic/api/cli/repl.py`, `akasic/api/server/app.py` |
| **Benchmarks** | Fixed inverted `compute_gls(sg, sl)` args and added Numba JIT warmup in `rq1_planner.py`. | `benchmarks/rq1_planner.py` |
| **Essential UI Fixes** | Fixed fake-success toasts (404/422), stale CSV export, hardcoded Ask `HOW IT RAN` panel, `1536x864` nav overlap, 4 SVG `height="auto"` errors, raw LaTeX, `2-Min Tour` query, and wired `#/app/data`. | `web/app.js`, `web/index.html`, `web/ds.css`, `web/illustrations.js` |
| **Regression Tests** | Added permanent Phase 2 regression suite covering all fixed engine defects. | `tests/test_phase2_correctness.py` |

## 2. Remaining Architectural Limitations (Deferred to Phase 3)
- `BufferManager` 8 KB pages, `execution/operators/engine.py`, `sip.py`, `wco_join/leapfrog.py`, `factorized/tree.py`, and `DeclarativeRecallPredictor` early-stopping remain standalone/unwired (`08_DISCONNECTED_COMPONENT_INTEGRATION_PLAN.md`).
- Major UI redesign (Concept A/B/C) and ALQP router algorithm redesign are deferred to Phase 3.
