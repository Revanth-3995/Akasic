# 11 — Performance Regression Report (Phase 3.5)

Measured on a 500-row table (`AKASIC_PHASE_3_5/benchmarks/perf_phase3_5.json`) after all Phase 3.5 MVCC, graph, and 3VL fixes:

| Benchmark | Mean Latency (50 reps) | Notes |
|---|---|---|
| `SELECT id FROM t WHERE grp = 3;` (SecondaryHashIndex) | **1.396 ms** | Snapshot-filtered index lookup |
| `SELECT id FROM t WHERE NOT (val = 999) AND val > 100;` (3VL AST) | **7.859 ms** | Recursive-descent 3VL evaluation |

Full non-slow pytest suite (`91 passed, 1 skipped, 1 deselected`) completed in `55.09s` (vs `37.54s` baseline for `84 passed`, with the increase driven by the 7 new Phase 3.5 multi-session, subprocess, and 120-step randomized tests). `run.py verify` completed 9/9 gates in `48s`.
