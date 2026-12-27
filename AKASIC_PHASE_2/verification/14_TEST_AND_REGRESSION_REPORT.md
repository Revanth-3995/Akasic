# 14 — Test and Regression Report

## 1. Before vs. After Test Results

| Check | Phase 1 Baseline | Phase 2 Final |
|---|---|---|
| `pytest tests -v -m "not slow"` | **72 passed, 1 skipped, 1 deselected** (`93.70s`) | **78 passed, 1 skipped, 1 deselected** (`97.54s`, exit `0`) |
| `python run.py verify` | **9/9 gates PASSED** (`1m51s`) | **9/9 gates PASSED** (`1m47s`, exit `0`) |
| `tests/test_phase2_correctness.py` | N/A | **6/6 PASSED** (`13.80s`) |

- **Skipped (`1`):** `tests/test_real_connectors_and_stack.py::test_real_connectors_import_and_three_way` (requires running external PostgreSQL, Neo4j, and Qdrant servers).
- **Deselected (`1`):** `tests/test_benchmarks_quick.py::test_benchmarks_quick_smoke` (`@pytest.mark.slow`; writes `results/system_hardware.json`).
- **Logs Saved:** `AKASIC_PHASE_2/verification/pytest_final.txt`, `AKASIC_PHASE_2/verification/verify_final.txt`.

## 2. Verified Phase 2 Regression Coverage (`tests/test_phase2_correctness.py`)
1. `test_parser_combined_alias_label_and_binder_validation`: `(h:hubs)` combined syntax, rejection of `OR`/`HAVING`/`UNION`/`LEFT JOIN`/subqueries/`DROP`, unknown columns, ambiguity, duplicate aliases, invalid hops, recall bounds, vector dims, missing params.
2. `test_three_model_hybrid_against_bruteforce_reference`: Verifies relational + CSR graph + cosine HNSW results match exact brute-force ground truth.
3. `test_transactions_rollback_insert_update_delete_and_mvcc_conflicts`: Verifies `DELETE` rollback, multi-mutation rollback, concurrent `Session` `WriteConflictError`, and disjoint concurrent commits.
4. `test_foreign_key_enforcement_and_wal_recovery`: Verifies invalid FK rejection, nullable FK, parent `DELETE` `RESTRICT`, and idempotent WAL recovery.
5. `test_graph_delta_inf_ts_and_hnsw_duplicate_offset_and_buffer_pool`: Verifies `EdgeDeltaBuffer` `INF_TS` visibility + `tombstone_edge`, `HNSWIndex` duplicate offset superseding & deletion, `M`/`ef_construction` propagation, and `BufferManager.hit_rate == 0.0`.
6. `test_custom_db_dir_isolation`: Verifies `set_db_dir()` isolates independent databases without demo overwrite.
