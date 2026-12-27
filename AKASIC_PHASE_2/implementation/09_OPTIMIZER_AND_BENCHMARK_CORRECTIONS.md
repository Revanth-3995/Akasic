# 09 — Optimizer & Benchmark Corrections

> **Original `results/` preserved untouched.** Corrected RQ1 output saved to `AKASIC_PHASE_2/evidence/benchmarks/rq1_alqp_corrected.{json,csv}`.

## 1. Corrections Applied (`benchmarks/rq1_planner.py`)
1. **Fixed Inverted `compute_gls` Arguments (`L182`):** Changed `compute_gls(sg, probe_res.sigma_l_hat)` to `compute_gls(probe_res.sigma_l_hat, sg)`.
2. **Added Numba JIT Warmup (`L111-116`):** Warmed up Strategies A, B, C and `ECQOMicroProber.probe` before timing the 32-query grid.

## 2. Before vs. After Measurement
- **Baseline (`results/rq1_alqp_comparison.json`):** `row0_lat_A_ms = 699.891 ms` (cold JIT), `mean_alqp_regret = 3.68x`, `median = 1.34x`.
- **Corrected (`AKASIC_PHASE_2/evidence/benchmarks/rq1_alqp_corrected.json`):** `row0_lat_A_ms = 4.785 ms` (warm), `mean_alqp_regret = 2.546x`, `median = 1.506x`.

## 3. Phase 3 Optimizer Redesign Specification
1. **Selective Probe Gating:** Skip ECQO probing when $\sigma_g < 0.02$ or $N < 1500$ (where Strategy A SIMD scan is faster than ~1 ms probing).
2. **Scale-Aware Cost-Sensitive Routing:** Remove hardcoded `sg >= 0.20 -> B` override in `router.py:106` and train/route using actual `total_objects`.
3. **Multi-Segment Probing & Cluster-Aware Cache:** Probe across all active `VectorSegment`s + `MemTable` (`prober.py:83-86`) and include quantized query vector in cache key.
4. **Fair Real-Stack Harness:** Move `psycopg`/`GraphDatabase`/`QdrantClient` connection creation outside the timed loop in `real_stack_adapter.py`.
