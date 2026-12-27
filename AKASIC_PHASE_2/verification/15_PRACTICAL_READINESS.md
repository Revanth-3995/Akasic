# 15 — Practical Examination Readiness

## 1. Acceptance Criteria Checklist

| Criterion | Status | Evidence |
|---|---|---|
| Existing user work preserved | **PASS** | `results/`, PDF, DOCX untouched; branch `feat/akasic-phase-2-engine-strengthening` |
| Previously working functionality operational | **PASS** | `78 passed, 1 skipped, 1 deselected`; `run.py verify` `9/9 PASSED` |
| Graph queries do not silently drop patterns | **PASS** | `test_parser_combined_alias_label_and_binder_validation` (`(h:hubs)`) |
| Invalid columns & unsupported clauses error clearly | **PASS** | `SemanticBinder` + `_reject_unsupported_clauses` + `#/app/ask` HTTP 400 |
| Three-model queries satisfy all predicates | **PASS** | `test_three_model_hybrid_against_bruteforce_reference` |
| INSERT / UPDATE / DELETE rollback & cross-store consistency | **PASS** | `test_transactions_rollback_insert_update_delete_and_mvcc_conflicts` |
| SQL-level write conflicts detected | **PASS** | `Session` `s1`/`s2` `WriteConflictError` |
| WAL recovery & repeated idempotence | **PASS** | `test_foreign_key_enforcement_and_wal_recovery` + `test_wal_recovery.py` |
| Foreign-key behaviour defined & verified | **PASS** | `RESTRICT` enforced in `bridge.py` (`test_foreign_key_enforcement_and_wal_recovery`) |
| Graph `EdgeDeltaBuffer` `INF_TS` fixed | **PASS** | `test_graph_delta_inf_ts_and_hnsw_duplicate_offset_and_buffer_pool` |
| HNSW duplicate offset & deleted vector exclusion | **PASS** | `HNSWIndex.insert()` supersedes old `node_id`; `delete()` tombstones all |
| Requested DB path respected (`serve --db`) | **PASS** | `test_custom_db_dir_isolation` + `repl.py` |
| Misleading buffer statistics corrected | **PASS** | `BufferManager.hit_rate == 0.0` when `total_accesses == 0` |
| Query telemetry based on actual execution | **PASS** | `metadata["telemetry"]` + `#/app/ask` live `HOW IT RAN` |
| Failed API operations do not show fake success | **PASS** | `#/app/connect` & `#/app/import` verified in browser |
| CSV export reflects current result | **PASS** | Verified in `#/app/ask` (`Exported 3 rows`) |
| Guided demo commands verified | **PASS** | `#/demo` `2-Min Tour` 4/4 steps HTTP 200 |
| Real browser exploration & 3 design concepts | **PASS** | `10_COMPLETE_UI_PRODUCT_AUDIT.md` + `design_concepts/concept_{a,b,c}*.html` |
| Mobile `390x844` responsiveness | **PARTIAL** | Desktop `1280`–`1920` PASS; mobile `390x844` has header overlap (deferred to Phase 3) |

## 2. Recommended Live Demo Script (30 Dec Exam)
1. **Live Hybrid Query (`#/app/ask`):** Run `Flagship 3-Model Predictive Safety Join`, then run a custom `SELECT` (`LIMIT 3`) to show `HOW IT RAN` switching from `HYBRID_3_MODEL` to `STRATEGY A (RELATIONAL)` live.
2. **2-Min Tour & OS Crash Test (`#/demo`):** Run `2-Min Tour` (4/4 steps live) and `Trigger Crash Test` (`os._exit(1)` -> `0 Orphans` in Akasic single-WAL).
3. **ACID & Constraint Proof (Terminal):** Run `python -m pytest tests/test_phase2_correctness.py -v` (`6/6 PASSED` in ~14s) to prove `DELETE` rollback, concurrent `Session` MVCC conflict detection, and Foreign Key `RESTRICT` live.
