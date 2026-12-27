# 12 — Final Acceptance Matrix (Phase 3.5)

| Acceptance Requirement | Status | Supporting Evidence |
|---|---|---|
| Original snapshot-isolation failure corrected | **PASS** | `reproduce_5_defects_after.json` (`first=[{'bal': 100}]`, `second=[{'bal': 100}]`) |
| Explicit transaction repeated reads remain consistent | **PASS** | `test_snapshot_isolation_comprehensive` |
| Uncommitted relational writes invisible to other sessions | **PASS** | `test_snapshot_isolation_comprehensive`, `test_phase3_engine_completion.py` |
| Uncommitted graph edges invisible to other sessions | **PASS** | `reproduce_5_defects_after.json`, `test_graph_mvcc_and_referential_integrity` |
| Uncommitted vector changes invisible to other sessions | **PASS** | `test_vector_transaction_isolation_and_compaction` |
| Read-your-own-writes works across supported stores | **PASS** | `test_snapshot_isolation_comprehensive`, `test_graph_mvcc_and_referential_integrity`, `test_vector_transaction_isolation_and_compaction` |
| Older snapshots preserve required committed versions | **PASS** | `test_snapshot_isolation_comprehensive`, `test_vector_transaction_isolation_and_compaction` |
| Fresh transactions observe newly committed data | **PASS** | `test_snapshot_isolation_comprehensive` |
| Dangling graph endpoints rejected | **PASS** | `reproduce_5_defects_after.json`, `test_graph_mvcc_and_referential_integrity` |
| Endpoint deletion preserves graph integrity | **PASS** | `test_graph_mvcc_and_referential_integrity` (`RESTRICT`), `test_phase2_correctness.py` |
| Non-contiguous primary keys work correctly | **PASS** | `test_graph_mvcc_and_referential_integrity` (`101, 102, 201, 301`) |
| SQL NULL comparison semantics correct | **PASS** | `test_sql_null_three_valued_logic_and_sqlite_differential` |
| SQL NOT/AND/OR three-valued logic correct | **PASS** | `reproduce_5_defects_after.json`, `test_sql_null_three_valued_logic_and_sqlite_differential` |
| LEFT JOIN NULL semantics correct | **PASS** | `test_sql_null_three_valued_logic_and_sqlite_differential` |
| Aggregation NULL semantics verified | **PASS** | `test_sql_null_three_valued_logic_and_sqlite_differential` |
| Indexed and exhaustive query execution agree | **PASS** | `test_sql_null_three_valued_logic_and_sqlite_differential` (`use_idx=False` vs `True`) |
| Multi-row statement atomicity verified | **PASS** | `test_statement_atomicity_and_randomized_schedule` |
| Transaction conflict detection functional | **PASS** | `test_phase2_correctness.py::test_transactions_rollback_insert_update_delete_and_mvcc_conflicts` |
| Transaction cleanup reliable | **PASS** | `test_phase3_5_correctness.py`, `test_phase2_correctness.py` |
| WAL commit ordering verified | **PASS** | `test_subprocess_wal_crash_recovery_cross_store`, `test_wal_recovery.py` |
| Recovery excludes uncommitted operations | **PASS** | `test_subprocess_wal_crash_recovery_cross_store` |
| Recovery preserves acknowledged durable commits | **PASS** | `test_subprocess_wal_crash_recovery_cross_store` |
| Recovery is idempotent | **PASS** | `test_subprocess_wal_crash_recovery_cross_store` |
| Cross-store rollback restores consistent state | **PASS** | `test_phase2_correctness.py`, `test_graph_mvcc_and_referential_integrity` |
| Compaction preserves supported visibility guarantees | **PASS** | `test_vector_transaction_isolation_and_compaction` (`min_active_snapshot_ts`) |
| Numba fallback functional | **PASS** | `reproduce_5_defects_after.json`, `test_numba_fallback_isolated_subprocess` |
| Original Phase 2 and Phase 3 capabilities operational | **PASS** | `91 passed, 1 skipped, 1 deselected`; `9/9` verify gates passed |
| Independent randomized tests completed | **PASS** | `test_statement_atomicity_and_randomized_schedule` (120 steps, seed 3501) |
| EV, university and e-commerce workflows verified | **PASS** | `run.py verify` + `test_phase3_engine_completion.py` |
| Hybrid query eligibility verified independently | **PASS** | `test_phase2_correctness.py`, `test_step0_bugfixes_and_catalog.py` |
| Existing frontend compatibility preserved | **PASS** | `test_demo_api.py`, `test_server_api.py` passed; UI files untouched in Phase 3.5 |
| Research paper and academic report untouched | **PASS** | Neither document modified |
| Review archive independently reconstructed & tested | **PASS** | `AKASIC_PHASE_3_5_COMPLETE_REVIEW.zip` extracted and tested in temp dir |
