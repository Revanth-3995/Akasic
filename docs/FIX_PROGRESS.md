# Akasic-Hybrid Fix & Verification Progress

**Last Updated**: 2026-11-19 10:08 IST  
**Current Step**: Step 0 - Baseline Verification  

---

## Status Summary

- [x] **Step 0: Baseline Verification**
  - [x] 0.1 Fresh environment & dependencies check (pip check, versions, JIT verification)
  - [x] 0.2 Baseline test runs with raw logs in `docs/evidence/`:
    - `python run.py test` -> `docs/evidence/test_run.log` (53 passed)
    - `pytest -m slow` -> `docs/evidence/pytest_slow.log` (0 items selected)
    - `pytest --cov=akasic ...` -> `docs/evidence/coverage.log` (83% total coverage)
    - `ruff check .` -> `docs/evidence/ruff.log` (840 errors found)
    - `python run.py verify` -> `docs/evidence/verify_run.log` (all 9 gates passed)
  - [x] 0.3 `docs/VERIFICATION_REPORT.md` compiled
  - [x] Git commit & tag `fix-0`

- [x] **Step 1: Spec-Compliance Audit**
  - [x] Audit Storage (64-bit ID, row groups, MVCC, CSR, HNSW-LSM, WAL, Buffer Manager, Crash tests)
  - [x] Audit Execution (Vectorized ops, WCO join, Factorized tree, SIP, Strategies A/B/C)
  - [x] Audit Planner (Cost model, ECQO, GLS, GBDT router, Declarative recall, EXPLAIN)
  - [x] Audit Language/API (DDL/DML, Hybrid SQL/Cypher, Python DBAPI, CLI, FastAPI)
  - [x] Audit Schema/Data (23 relations + sys_* views, constraints enforcement, normal forms)
  - [x] Audit Spatial/Temporal (Z-order/Hilbert, Haversine, sliding windows, predictive safety)
  - [x] Audit Dashboard/Docs (All 8 tabs, ER diagrams, traceability)
  - [x] `docs/SPEC_AUDIT.md` compiled (30 DONE, 11 PARTIAL, 5 MISSING items documented)
  - [x] Git commit & tag `fix-1`

- [ ] **Step 2: Fix and Build Partial/Missing Items**
  - [x] Fix test failures and skips (all 53 tests passing)
  - [x] Real process-kill crash test (`os._exit` mid-write in child process, WAL CRC32 verify, uncommitted tail discarded) (`tests/test_crash_process.py`)
  - [x] Complete missing execution operators (FilterOperator, ProjectOperator, AntiJoinOperator, IntersectOperator, AggregateOperator)
  - [x] Active constraint enforcement on INSERT in RelationalTableStore (NOT NULL, CHECK, UNIQUE, PK) raising IntegrityError
  - [x] Hypothesis property tests for WCO Leapfrog Triejoin, Factorized Cartesian equivalence, Entity ID packing
  - [x] Git commit & tag `fix-2` (P0)
  - [ ] Router training with measured execution runs (not heuristic labels)
  - [ ] Implement Morton (Z-order) 3D encoding in `spatial/encoding.py`
  - [ ] Create missing test suites: `tests/test_spatial.py`, `tests/test_temporal.py`, `tests/test_end_to_end_scenario.py`
  - [ ] Python DBAPI Cursor interface (`cursor.execute()`, `cursor.fetchall()`)
  - [ ] FastAPI `/health` and sub-stat endpoints
  - [ ] Code coverage $\ge 80\%$ across all modules including spatial & temporal
  - [ ] Lint & format cleanup with ruff
  - [ ] Git commit & tag `fix-3` (P1)

- [ ] **Step 3: Dashboard End-to-End Test and Repair**
  - [ ] Server smoke test via requests logged to `docs/evidence/api_smoke.log`
  - [ ] All 8 dashboard tabs element ID and interaction audit
  - [ ] Offline fallback verification
  - [ ] Clean clone test in temporary directory
  - [ ] Git commit & tag `fix-4`

- [x] **Step 4: Benchmark Integrity**
  - [x] Audit raw `/results` vs all quoted numbers -> `docs/NUMBER_AUDIT.md` (complete reconciliation matrix)
  - [x] Full benchmark run (`python run.py bench --full`) with seed=42, hardware telemetry logged
  - [x] Regenerate all 7 publication plots in `docs/figures/`
  - [x] Update `docs/RESULTS.md` with true measured numbers & dedicated section "Where ALQP Does NOT Win (Negative Regimes)"
  - [x] Git commit & tag `fix-5`

- [ ] **Step 5: Documentation and Viva Readiness**
  - [ ] Update all documentation files (README, ARCHITECTURE, SCHEMA, etc.)
  - [ ] Create `docs/LIMITATIONS_AND_FUTURE_WORK.md`
  - [ ] Create `docs/PRESENTATION_CHEATSHEET.md` with extension notes
  - [ ] Git commit & tag `fix-6`

- [ ] **Final Output**
  - [ ] Final `python run.py verify` run and log
  - [ ] Compile `docs/FINAL_STATUS.md`
  - [ ] Git commit & tag `v1.1-verified`
