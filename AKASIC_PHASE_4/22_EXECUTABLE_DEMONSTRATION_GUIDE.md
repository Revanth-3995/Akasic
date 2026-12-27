# 22 — Executable Demonstration Guide (Phase 4)

```powershell
# 1. Verify all 3 Phase 4A integrity defects are fixed
.venv\Scripts\python.exe AKASIC_PHASE_4\diagnostics\reproduce_phase4a_defects.py

# 2. Run Phase 4 correctness & ALQP 2.0 tests
.venv\Scripts\python.exe -m pytest tests\test_phase4_correctness_and_alqp2.py -v

# 3. Run full non-slow pytest suite and 9-gate verification
.venv\Scripts\python.exe -m pytest tests -v -m "not slow"
.venv\Scripts\python.exe run.py verify

# 4. Reproduce ALQP 2.0 24-workload benchmark & charts
.venv\Scripts\python.exe AKASIC_PHASE_4\benchmarks\run_alqp2_benchmarks.py
```
