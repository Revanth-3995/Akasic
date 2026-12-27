# Akasic-Hybrid Phase 3.5 — Consolidated Master Correctness Report

**Branch:** `feat/akasic-phase-3-5-correctness`  
**Before Test Suite:** `84 passed, 1 skipped, 1 deselected in 37.54s` (`AKASIC_PHASE_3_5/baseline/pytest_baseline.txt`)  
**After Test Suite:** `91 passed, 1 skipped, 1 deselected in 55.09s` (`AKASIC_PHASE_3_5/verification/pytest_final.txt`)  
**9-Gate Verification:** `9/9 gates PASSED` (`AKASIC_PHASE_3_5/verification/verify_final.txt`)

## Overview

Phase 3.5 reproduced, root-caused, fixed, and independently verified all five defects surfaced during Phase 3 review, plus vector transaction isolation (`HNSWIndex` / `HNSWLSMTree` / `VectorCompactor`):
1. Snapshot Isolation (`bridge.py`, `store.py`, `strategy_runners.py`, `prober.py`).
2. Graph Dirty Reads & Visibility (`delta.py`, `traversal.py`, `bridge.py`).
3. Graph Referential Integrity (`grammar.py`, `validator.py`, `delta.py`, `bridge.py`).
4. SQL NULL & Three-Valued Logic (`grammar.py`, `validator.py`, `bridge.py`, `store.py`).
5. Numba `@njit` Fallback Portability (`leapfrog.py`, `kernels.py`, `distance.py`).
6. Vector MVCC & Snapshot-Safe Compaction (`hnsw.py`, `lsm.py`, `compactor.py`, `strategy_runners.py`, `bridge.py`).

Detailed evidence and acceptance status are recorded in `AKASIC_PHASE_3_5/01` through `14` and `AKASIC_PHASE_3_5/evidence/issue_register.json`.
