# 13 — Benchmark Methodology (Phase 4)

Script: [run_alqp2_benchmarks.py](file:///c:/Users/REVANTH%20VISHNU%20REDDY/Desktop/Akasic/AKASIC_PHASE_4/benchmarks/run_alqp2_benchmarks.py)
- **Timing:** Monotonic `time.perf_counter()` in milliseconds. Each strategy (`A`, `B`, `C`) runs 1 warm-up call to eliminate cold Numba JIT bias, followed by 3 measured execution repetitions (median reported).
- **Information Fairness:** Every planner pays the **actual runtime** of its planning and probing; no planner receives oracle selectivities.
- **Ground Truth:** Exact brute-force `compute_distance` over `store.scan(predicates)` surviving offsets.
- **Raw Data:** Saved per-query in `AKASIC_PHASE_4/benchmarks/alqp2_raw_results.csv` and aggregated in `AKASIC_PHASE_4/benchmarks/alqp2_summary.json`.
