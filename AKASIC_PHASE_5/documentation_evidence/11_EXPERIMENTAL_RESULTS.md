# 11 — Experimental Results (Phase 5 Held-Out & End-to-End)

## 1. Track A — Held-Out 30-Workload Evaluation (`N=500..25,000`, `dim=32..128`, Seeds `501..505`)
Source: [phase5_track_a_summary.json](file:///c:/Users/REVANTH%20VISHNU%20REDDY/Desktop/Akasic/AKASIC_PHASE_5/benchmarks/phase5_track_a_summary.json)

| Planner | Mean Regret | Median Regret | IQR | p95 Regret | Mean Total (ms) | Geomean Speedup vs v1 | Mean Recall@10 | Recall Attainment (`>=0.95`) | Oracle Acc | Probe Avoidance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `B1_static_5pct` | 1.4504 | 1.0591 | 0.8442 | 2.7838 | 13.4242 | 1.2275x | 0.7867 | 46.67% | 33.33% | 100.00% |
| `B2_always_A` | 1.0137 | 1.0000 | 0.0000 | 1.0219 | 13.7274 | 1.5578x | 1.0000 | 100.00% | 93.33% | 100.00% |
| `B3_always_B` | 2.6966 | 1.8759 | 1.4277 | 8.3756 | 17.0971 | 0.8428x | 0.6956 | 20.00% | 6.67% | 100.00% |
| `B4_always_C` | 26.8206 | 3.9124 | 15.3670 | 133.9362 | 166.5799 | 0.2613x | 0.6889 | 20.00% | 0.00% | 100.00% |
| `B5_cost_v1` | 1.0109 | 1.0126 | 0.0289 | 1.0919 | 11.5694 | 1.6232x | 0.9300 | 83.33% | 76.67% | 100.00% |
| `B6_alqp_v1` | 2.8848 | 1.3714 | 0.8207 | 3.4971 | 19.0122 | 1.0000x | 0.8300 | 60.00% | 46.67% | 0.00% |
| `B7_alqp_v2_synth` | 1.2846 | 1.1603 | 0.2824 | 2.0634 | 12.5741 | 1.3082x | 0.9333 | 83.33% | 80.00% | 63.33% |
| `B8_cost_v2_gated` | **1.0765** | **1.0641** | **0.1092** | **1.3470** | **10.6778** | **1.5187x** | 0.9433 | 80.00% | 76.67% | 63.33% |
| `B9_empirical_tree` | 1.1999 | 1.1115 | 0.1200 | 1.6608 | 14.4887 | 1.3304x | **1.0000** | **100.00%** | **93.33%** | 63.33% |
| `B10_residual_cost` | 1.3661 | 1.2239 | 0.6456 | 2.0132 | 11.5039 | 1.2453x | 0.9300 | 76.67% | 70.00% | 63.33% |

## 2. Track B — True End-to-End SQL (`conn.execute`, `N=1000, dim=32`)
Source: [phase5_track_b_e2e.json](file:///c:/Users/REVANTH%20VISHNU%20REDDY/Desktop/Akasic/AKASIC_PHASE_5/benchmarks/phase5_track_b_e2e.json)
- `e2e_1pct`: `alqp_v1 = 5.2044 ms` (`probe=True`) vs `alqp_v2 = 4.3383 ms` (`probe=False`)
- `e2e_20pct`: `alqp_v1 = 4.9888 ms` (`probe=True`) vs `alqp_v2 = 5.3056 ms` (`probe=False`)
- `e2e_60pct`: `alqp_v1 = 9.4297 ms` (`probe=True`) vs `alqp_v2 = 8.3033 ms` (`probe=False`)

## 3. Key Scientific Interpretation
- **`B8_cost_v2_gated`** achieved the lowest mean total latency (**`10.6778 ms`**) and lowest regret among probing-capable planners (`1.0765` mean, `1.3470` p95) because it switches to HNSW (`B`) at `N=25,000` high selectivity while avoiding `63.33%` of unnecessary probes.
- **`B9_empirical_tree`** achieved **`100%` recall attainment** and **`93.33%` oracle accuracy** (matching `B2_always_A` in quality while paying `0.7613 ms` planning overhead).
- All 4 charts (`01_quality_regret_comparison`, `02_latency_vs_scale_25k`, `03_recall_attainment`, `04_track_b_e2e_sql`) are saved in PNG and SVG formats under `AKASIC_PHASE_5/benchmarks/charts/`.
