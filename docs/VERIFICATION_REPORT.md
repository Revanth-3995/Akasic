# Akasic-Hybrid: Step 0 Baseline Verification Report

**Date**: November 19, 2026  
**Auditor**: Autonomous Verification Agent (DeepMind Antigravity)  
**Host Environment**: Microsoft Windows 11 Enterprise (AMD64), Intel 12th/13th Gen Core (10C/12T, 1.70 GHz base), 15.73 GB RAM  
**Python Environment**: CPython 3.12.6, NumPy 2.0.2, Numba 0.68.1, scikit-learn 1.9.1, pytest 9.2.0, ruff 0.15.5  
**Baseline Git Commit Target**: `fix-0`

---

## 1. Executive Summary

A comprehensive baseline verification audit was executed against the Akasic-Hybrid repository prior to introducing functional fixes or code refactorings. 
All commands were executed directly on the host machine and raw logs captured to `docs/evidence/`.

Key findings:
1. **Core Unit/Integration Tests Pass**: 53 of 53 tests in `tests/` pass in 11.29s (`docs/evidence/test_run.log`).
2. **JIT Kernels Active**: Numba JIT compilation is strictly active (`Dispatcher=True`, `fallback=False`) for vector distances and relational scan/predicate kernels (`docs/evidence/env_check.log`).
3. **High Code Coverage**: Core engine line coverage is **83%** (3,260 statements, 558 misses) (`docs/evidence/coverage.log`).
4. **Verification Gates Pass**: All 9 definition-of-done gates pass in `python run.py verify` in 38.69s (`docs/evidence/verify_run.log`).
5. **Issues Identified**:
   - `pytest -m slow` fails with exit code 5/1 because 0 tests are marked `@pytest.mark.slow` (`docs/evidence/pytest_slow.log`).
   - `ruff check .` reports 840 linting/formatting errors (`docs/evidence/ruff.log`).
   - `akasic/spatial/encoding.py`, `akasic/temporal/patch.py`, and `akasic/api/cli/repl.py` have 0% test coverage.
   - Benchmark data in `results/` was generated under `--quick` mode with minimal repetitions; several CSV files contain only small summary rows.
   - The interactive web dashboard and API endpoints were validated only by file existence and mock unit tests, not live HTTP server interaction.

---

## 2. Baseline Verification Evidence Table

| Area / Subsystem | Claimed in Documentation | Evidence File | Actually Passes? | Finding & Details |
|---|---|---|:---:|---|
| **Python & Dependency Environment** | Self-contained venv, Numba active, no fallback | `docs/evidence/env_check.log` | **YES** (with packaging fix) | Required `pyproject.toml` fix to prevent multi-package discovery in flat layout. Numba 0.68.1 JIT compiles L2/Cosine/IP and bitwise relational kernels. |
| **Non-Slow Unit & Integration Tests** | 53+ tests passing across all engine subsystems | `docs/evidence/test_run.log` | **YES** | 53 passed in 11.29s. All relational, vector, graph, WAL, MVCC, and planner unit tests pass. |
| **Slow Test Marker Suite** | Comprehensive slow stress test suite available | `docs/evidence/pytest_slow.log` | **PARTIAL / NONE** | Pytest collected 53 items and deselected all 53 (exit code 5/1). Zero tests are currently decorated with `@pytest.mark.slow`. |
| **Line Code Coverage** | $\ge 80\%$ test coverage on engine core | `docs/evidence/coverage.log` | **YES** (83%) | Total statements: 3,260; Missed: 558; Coverage: 83%. However, `spatial/encoding.py` (0%), `temporal/patch.py` (0%), and `cli/repl.py` (0%) have no unit tests. |
| **Code Style & Linting** | Production-grade clean Python code | `docs/evidence/ruff.log` | **NO** | 840 errors found (mostly I001 import order, F401 unused imports, RUF022 `__all__` sorting, BLE001 exception catching). |
| **Comprehensive Verification Gates** | All 9 DoD gates pass via `python run.py verify` | `docs/evidence/verify_run.log` | **YES** | All 9 gates reported `PASSED`. Gate durations: Phase 1: 6.53s, Phase 2: 6.58s, Phase 3: 5.36s, Phase 4: 6.83s, Phase 5: 6.15s, Phase 6: 7.07s, Phase 7: 6.70s, Phase 8: 0.02s, Phase 9: 0.00s. Total: 38.69s. |
| **Columnar Relational & Zone Maps** | 3NF columnar storage with vectorized SIMD-style kernels and zone-map pruning | `docs/evidence/test_run.log` | **YES** | `test_zone_map_pruning`, `test_column_chunk_encodings`, `test_relational_table_store_scan_and_pruning`, `test_mvcc_visibility` all pass. |
| **HNSW-LSM Vector Storage & Compactor** | Native HNSW, geometric LSM leveling, tombstone tracking, compaction merge | `docs/evidence/test_run.log` | **YES** | `test_hnsw_recall_against_brute_force` ($\ge 0.95$), `test_vector_compaction`, `test_lsm_tree_flush_and_search` pass. |
| **Graph CSR, Traversal, WAL, MVCC & Buffer Manager** | Dual CSR (Fwd/Bwd), $k$-hop BFS, Dijkstra, CRC32 WAL recovery, Snapshot Isolation, 8KB Buffer Pool | `docs/evidence/test_run.log` | **YES** | `test_csr_build_and_neighbors`, `test_bfs_k_hop`, `test_dijkstra_shortest_path`, `test_wal_recovery`, `test_mvcc_txn`, `test_buffer_manager` all pass. |
| **Factorized & WCO Leapfrog Execution** | Worst-Case-Optimal Leapfrog Triejoin, factorized tree, SIP bitmasks | `docs/evidence/test_run.log` | **YES** | `test_leapfrog_array_iterator_and_intersect`, `test_find_triangles_wco_vs_naive_fixed`, `test_find_triangles_property`, `test_factorized_representation_compression_and_equivalence` all pass. |
| **Adaptive Learned Query Planner (ALQP)** | Analytical cost model, ECQO micro-prober, GLS metric, GBDT router ($<2$ ms), declarative recall | `docs/evidence/test_run.log` | **YES** | Unit tests pass for cost model, prober convergence, router latency ($< 2$ ms), and early termination with recall bounds. |
| **Unified SQL/Cypher Hybrid Parser & Client** | Multi-model SQL/Cypher parser, DBAPI `akasic.connect()`, FastAPI server | `docs/evidence/test_run.log` | **YES** | Grammar parses multi-model DDL/DML and hybrid SELECTs; client executes end-to-end queries. |
| **Schema & Normalization Constraints** | 23 relations + B2 extensions mathematically verified in 3NF and BCNF | `docs/evidence/test_run.log` | **YES** | `test_schema_normalization_3nf_and_bcnf` passes and generates `docs/NORMALIZATION.md`. |
| **Empirical Benchmarks (RQ1-RQ5)** | Full experimental evaluation matching numbers in `docs/RESULTS.md` | `results/*.csv` | **PARTIAL** | CSV files are present and match verification gate existence checks, but were produced with minimal fast/quick runs. Full benchmark suite with error bars and repetitions is required. |
| **Web Dashboard (8 Tabs)** | Offline, zero-CDN interactive UI | `web/index.html`, `web/app.js` | **PARTIAL** | Files exist and verify gate passes, but live HTTP server smoke test and automated DOM/route test have not been run. |

---

## 3. Discrepancy & Gap Analysis

1. **Packaging Defect**:
   - `pip install -e .` initially failed due to top-level flat layout discovery. Resolved by explicitly declaring `[tool.setuptools.packages.find] include = ["akasic*"]` in `pyproject.toml`.
2. **Slow Marker Absence**:
   - `pytest -m slow` failed because no tests were tagged with `slow`. Tests that perform heavier synthetic data generation or compaction loops should be tagged or dedicated slow tests provided.
3. **Untested Subsystems**:
   - `akasic/spatial/encoding.py` (3D Morton / Hilbert spatial encodings) and `akasic/temporal/patch.py` (sliding-window temporal patch retrieval) have 0% test coverage.
   - `akasic/api/cli/repl.py` (CLI REPL) has 0% coverage.
4. **Crash Testing Rigor**:
   - Existing crash tests in `tests/test_wal_recovery.py` simulate crashes in-process by discarding unwritten memory structures. An out-of-process crash test with `os._exit(1)` is needed to demonstrate true crash durability.
5. **INSERT Constraint Enforcement**:
   - Need to verify whether `RelationalTableStore.insert()` actively rejects NOT NULL, CHECK, and FOREIGN KEY violations at ingestion time.
6. **Benchmark Validation**:
   - `results/*.csv` files were generated with `--quick`. A full benchmark run with multiple seeds, repetitions, and CI calculation must be executed and cross-checked against `docs/RESULTS.md`.

---

## 4. Next Actions (Step 1 & Step 2)
- Step 1: Execute exhaustive Spec-Compliance Audit against the complete project brief (`docs/SPEC_AUDIT.md`).
- Step 2: Implement missing tests (spatial, temporal, CLI, crash test via `os._exit`), fix ruff errors, and enforce schema constraints on INSERT. Tag `fix-1`, `fix-2`, `fix-3`.
