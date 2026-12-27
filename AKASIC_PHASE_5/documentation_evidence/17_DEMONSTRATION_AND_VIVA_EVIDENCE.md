# 17 — Demonstration and Viva Evidence

## Verified PowerShell Demonstration Commands
```powershell
# 1. Full non-slow pytest suite
.venv\Scripts\python.exe -m pytest tests -v -m "not slow"

# 2. 9-Gate Definition-of-Done Verification
.venv\Scripts\python.exe run.py verify

# 3. Concurrency Race Reproductions (FK & Graph)
.venv\Scripts\python.exe AKASIC_PHASE_5\concurrency\reproduce_phase5a_races.py

# 4. Phase 5 Benchmarks (Track A & Track B)
.venv\Scripts\python.exe AKASIC_PHASE_5\benchmarks\run_phase5_benchmarks.py
```

## 3-Minute / 5-Minute / 10-Minute Viva Flow
- **3-Minute:** Run `run.py verify` (9/9 gates), show `reproduce_phase5a_races.py` (`reproduced: false`), and show a hybrid 3-model query.
- **5-Minute:** Add `test_phase3_5_correctness.py` (SQLite 3VL differential + crash recovery) and `test_phase5_concurrency_and_empirical.py`.
- **10-Minute:** Walk through `alqp2_summary` / `phase5_track_a_summary.json` and `phase5_track_b_e2e.json` charts explaining why `B2_always_A` dominates small CPU datasets while `ALQP 2.0` eliminates `ALQP 1.0`'s probing overhead.
