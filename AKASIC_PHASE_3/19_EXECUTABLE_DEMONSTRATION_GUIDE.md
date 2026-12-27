# 19 — Executable Demonstration Guide (Phase 3)

## 1. Automated Verification Commands

Run from the repository root using the project virtual environment:

```powershell
# Run full non-slow pytest suite (expected: 84 passed, 1 skipped, 1 deselected)
.venv\Scripts\python.exe -m pytest tests -v -m "not slow"

# Run 9-gate end-to-end verification (expected: 9/9 gates PASSED)
.venv\Scripts\python.exe run.py verify

# Run Phase 3 engine completion & differential suite (expected: 6 passed)
.venv\Scripts\python.exe -m pytest tests/test_phase3_engine_completion.py -v
```

---

## 2. Live Demonstration Highlights

1. **General-Purpose Multi-Model Proof:** Run `tests/test_phase3_engine_completion.py` to demonstrate University (128d) and E-Commerce (32d) databases operating in complete isolation with SQLite-verified relational semantics, graph edges, and vector search.
2. **Hybrid Query & Telemetry:** Execute a hybrid query and inspect `rows_scanned`, `used_secondary_index`, `graph_nodes_visited`, `hnsw_nodes_visited`, `buffer_hits`, and `buffer_misses`.
3. **ACID & Fault Tolerance:** Demonstrate explicit `TxnState` transitions, dirty-read prevention, 40-step randomized txn oracle equivalence, and `WALCorruptionError` detection on mid-log corruption.
4. **WCO Triangle Speedup:** Run `benchmarks/ablations.py` to show `leapfrog_intersect` achieving `2.33x` speedup (`21.472 ms` vs `49.929 ms`) at `|V|=300, |E|=10738`.
