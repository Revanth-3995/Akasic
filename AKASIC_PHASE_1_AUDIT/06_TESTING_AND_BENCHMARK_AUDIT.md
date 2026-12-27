# 06 — Testing and Benchmark Audit

> **Evidence Artifacts:** `evidence/tests/pytest_output.txt`, `verify_output.txt`, `evidence/benchmarks/reproduce_quick.py`, `repro_summary.json`, `hardware_snapshot.json`, `evidence/diagnostics/diag_storage_results.json`, `diag_txn_wal_results.json`.

---

## 1. Existing Test Suite & Verification Gates

| Command | Result | Scope & Notes |
|---|---|---|
| `.venv\Scripts\python.exe -m pytest tests -v -m "not slow"` | **72 passed, 1 skipped, 1 deselected** (`93.70s`, exit `0`) | `test_crash_process.py` passed. Skipped: `test_real_connectors_import_and_three_way` (requires live PG/Neo4j/Qdrant). Deselected: `test_benchmarks_quick_smoke` (`@pytest.mark.slow`). |
| `.venv\Scripts\python.exe run.py verify` | **9/9 gates PASSED** (`1m51s`, exit `0`) | Phases 1–7 pytest gates + Phase 8 artifact existence + Phase 9 web file checks. |

---

## 2. Independent Boundary & Correctness Diagnostics (Disposable DBs)

Executed via `diag_storage.py` and `diag_txn_wal.py` in isolated `tempfile.mkdtemp()` directories:
- **Empty DB / Single Record / `k > N`**: Handled cleanly without crashes (`k=10` on 3 vectors returned 3 results).
- **ZoneMap Pruning**: 2 RowGroups (20 rows each), `score >= 25.0` skipped 1 chunk, scanned 20 rows.
- **MVCC Row Updates**: 9 updates to 1 row -> `total_rows_physical=10, active_row_count=1`.
- **HNSW Recall@10 & Compaction**: `dim=32, N=250` -> `mean_recall_at_10 = 1.0`. After 60/250 deletions + `VectorCompactor.compact()`, 0 deleted vectors returned, `recall@10 = 1.0`.
- **Graph Cycles & Disconnected Components**: `bfs_k_hop` and `dijkstra_shortest_path` terminated cleanly on cycles/self-loops and returned `(inf, [], [])` for disconnected nodes.
- **WAL Crash Recovery**: Committed vs uncommitted `REL+VEC+GRAPH` + 200-byte truncated WAL tail -> recovered only committed state across 2 consecutive reopens (`idempotent=True`).
- **4 Confirmed Correctness Failures**:
  1. `EdgeDeltaBuffer.out_neighbors()` (`delta.py:89`): `INF_TS < INF_TS` hides active delta edges when `snapshot_ts == INF_TS`.
  2. `HNSWIndex.delete(off)` (`hnsw.py:71-80`): Duplicate `entity_offset` leaves older duplicate node searchable.
  3. `EngineCoordinator` `ROLLBACK` after `DELETE` (`bridge.py:546-593`): Fails to restore deleted row (`count_after_rollback=0`).
  4. `EngineCoordinator` SQL `UPDATE` conflict detection: Never calls `txn_manager.record_write()`, so `WriteConflictError` is never raised.

---

## 3. Benchmark Suite Audit & Reproducibility

### 3.1 Architecture of `benchmarks/`
- **Subsystem-Only Execution**: `rq1_planner.py`, `rq2_ecqo.py`, `rq3_lsm.py`, `rq4_decoupled.py`, `rq5_recall.py`, and `ablations.py` **bypass `EngineCoordinator`, SQL/Cypher parser, WAL, and MVCC**, manually wiring internal Python objects.
- **RQ4 Decoupled Baselines**:
  - `rq4_decoupled.py` (`DecoupledSystemBaseline`) is an **in-process simulation** (`sqlite3(":memory:")` + Python `dict` BFS + `akasic.HNSWIndex` + `json.dumps/loads`).
  - `scripts/bench_real_stack.py` (`RealStackExecutor`) connects to real PostgreSQL 17.4, Neo4j 5.26, and Qdrant 1.20 on `demo_pristine` (`N=300` vehicles).

### 3.2 Methodological & Fairness Issues Identified
1. **Cold Numba JIT Spike in `rq1_planner.py`**: Row 0 `lat_A_ms = 699.89 ms` (reproduced: `739.36 ms`) vs Row 1 `4.00 ms` (reproduced: `1.96 ms`). Corrupts mean regret (`95.16x` on row 0) and `gap_cost_model_fit.json` (`pearson_r = -0.1226`, `mape_pct = 320.17%`).
2. **Asymmetric Connection Handling in `real_stack_adapter.py`**: `RealStackExecutor` opens and closes new `psycopg`, `GraphDatabase`, and `QdrantClient` connections **inside the timed query loop** (up to 4 new connections per `hybrid_safety` query) and runs `graph_shortest_path` via client-side Python `heapq` over Bolt, while Akasic uses a persistent in-process connection.
3. **Simulated Conventional Beats Akasic**: In `results/rq4_real_stack.json`, Simulated Conventional (`sqlite` + persistent TCP workers) is faster than Akasic on all 5 queries (`speedup_akasic_vs_sim = 0.04x–0.16x`). In `rq4_unified_vs_decoupled.json`, Unified is slower than Simulated Decoupled at `N=500, 1000, 2000` (`0.84x–0.88x`), reproduced at `0.85x` (`N=500`) and `0.84x` (`N=1000`).
4. **WCO Leapfrog Slowdown**: `ablation_wco_triangles.json` reports WCO is ~20x **slower** than Naive (`speedup_factor = 0.05`; reproduced `11.79 ms` vs `0.38 ms` at `|V|=40`, `85.08 ms` vs `2.75 ms` at `|V|=80`).
5. **RQ1 Argument Inversion & RQ5 Config Drift**: `rq1_planner.py:182` inverts `compute_gls(sg, sl)`; `rq5_recall.py` runs at `dim=32, ef_construction=64, fixed_ef=128` rather than the paper's `dim=64, ef_construction=100, fixed_ef=50`.

### 3.3 Quick Reproduction Summary (`repro_summary.json`, `30.25s`)
- **Zero-Copy (`5000` iters, `dim=64`)**: `57.8 ms` vs `68.0 ms` (`1.18x` speedup).
- **RQ3 Compaction (`400` init + `2x100` stream)**: `3 -> 1` segments, `100` tombstones pruned in `1784.58 ms`.
- **RQ5 (`N=500`, `r*=[0.70, 0.90, 0.95]`)**: `recall = 1.000` across all 3 targets; `29.1%` / `18.5%` / `13.9%` distance evaluations saved vs `ef=128`.
