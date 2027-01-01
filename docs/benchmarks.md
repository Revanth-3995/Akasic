# Benchmarks and Experimental Results

This document records the quantitative evaluation of Akasic-Hybrid, separating **current optimizer and end-to-end evaluations** from **historical subsystem experiments** collected on an earlier version. All measurements are traceable to retained artifacts in `results/`.

## 1. Experimental Environment
Recorded in `results/optimizer_environment.json`:
- **OS**: Windows 11 (AMD64)
- **CPU**: 12 logical cores (Intel64 Family 6 Model 154)
- **RAM**: 15.73 GB
- **Python**: CPython 3.12.6, NumPy 2.0.2, Numba 0.68.1, scikit-learn 1.9.1

## 2. Policy Comparison (30 Held-Out Workloads)
Evaluated across 10 policies $\times$ 30 workloads ($N \in \{500, 2000, 10000, 25000\}$, $d \in \{32, 64, 128\}$, selectivities 1%–80%, uniform & skewed, $k = 10$, target recall = 0.95). Source: `results/optimizer_policy_summary.json` and `results/optimizer_policy_raw.csv`.

| Policy | Mean Total (ms) | Mean Planning (ms) | Mean Regret | Recall@10 | Target Met |
|---|---:|---:|---:|---:|---:|
| Static 5% Rule | 13.42 | 0.00 | 1.45 | 0.787 | 14/30 |
| Always A | 13.73 | 0.00 | 1.01 | 1.000 | 30/30 |
| Always B | 17.10 | 0.00 | 2.70 | 0.696 | 6/30 |
| Always C | 166.58 | 0.00 | 26.82 | 0.689 | 6/30 |
| Cost Model v1 | 11.57 | 0.04 | 1.01 | 0.930 | 25/30 |
| ALQP v1 (Default) | 19.01 | 0.73 | 2.88 | 0.830 | 18/30 |
| ALQP v2 | 12.57 | 0.96 | 1.28 | 0.933 | 25/30 |
| Gated Cost v2 | 10.68 | 0.57 | 1.08 | 0.943 | 24/30 |
| Empirical Tree | 14.49 | 0.76 | 1.20 | 1.000 | 30/30 |
| Residual Cost | 11.50 | 0.97 | 1.37 | 0.930 | 23/30 |

### Key Observations
- **Lowest Mean Latency**: **Gated Cost v2** (`10.68` ms) achieves a **43.8% reduction** in mean total latency compared to ALQP v1 (`19.01` ms), and a **62.7% reduction** in mean regret (`1.0765` vs `2.8848`; `62.5%` using rounded values `1.08` vs `2.88`).
- **Best Recall**: **Always A** and **Empirical Tree** both achieve `1.000` Recall@10 and `30/30` target attainment (note: Empirical Tree selected Strategy A on all 30 workloads, showing no strategy switching).
- **Why ALQP v1 Regressed**: The default ALQP v1 probed every query (`0.0%` probe avoidance) and selected Strategy B 17 times even though Always B met the recall target in only 6/30 workloads.
- **Exact Search Competitiveness**: At $N \le 25{,}000$ in Python, exact scoring (Strategy A) remains highly competitive; larger scales ($N \gg 10^5$) were not benchmarked.

![Policy Latency Comparison](assets/benchmarks/policy_latency_comparison.svg)
![Policy Recall and Regret](assets/benchmarks/policy_recall_and_regret.svg)
![Latency vs Dataset Size](assets/benchmarks/latency_vs_dataset_size.svg)

## 3. End-to-End API Comparison
Measured through `akasic.connect().execute()` ($N = 1{,}000$, $d = 32$, 5 measured calls after warm-up). Source: `results/optimizer_e2e_api.json`.

| Nominal Selectivity | ALQP v1 (median) | ALQP v2 (median) |
|---|---:|---:|
| 1% | 5.20 ms | 4.34 ms |
| 20% | 4.99 ms | 5.31 ms |
| 60% | 9.43 ms | 8.30 ms |

ALQP v2 is faster at 1% and 60% (avoiding unnecessary probes) but shows a **regression at 20%** (`5.31` ms vs `4.99` ms) due to v2 planning overhead.

## 4. Historical Subsystem Experiments
> **Note**: These experiments were recorded on an earlier engine revision under different conditions and should not be compared directly against Section 2 timings.

- **LSM Ingestion & Compaction (`results/rq3_hnsw_lsm_streaming.json`)**: Compacting 8 accumulated segments (375 tombstones) into 1 segment reduced search latency by **51.0% p50** (`10.837` ms $\to$ `5.309` ms) and **51.4% p95** (`12.341` ms $\to$ `5.993` ms), while maintaining Recall@10 at `0.995`.
- **Micro-Prober Accuracy (`results/rq2_ecqo_microprobe.json`)**: Default sample size $m=32$ achieved median q-error `2.29` at `0.260` ms probe latency (`3.76%` overhead), though sparse-neighbor queries can yield high mean q-error.
- **Unified vs Simulated Decoupled (`results/rq4_unified_vs_decoupled.json`)**: Compared against an in-process SQLite + simulated serialization baseline, the unified path was `0.84x`–`1.05x` (slower at 3 of 4 tested sizes up to $N=3{,}000$).

![Historical LSM Compaction](assets/benchmarks/lsm_compaction_historical.svg)

## 5. Reproduction Commands

```bash
# Quick subsystem benchmark suite (RQ1-RQ5 + ablations)
python run.py bench --quick

# Full 10-policy optimizer & end-to-end comparison
python benchmarks/run_optimizer_benchmarks.py

# Regenerate SVG charts from results/
python benchmarks/generate_readme_charts.py

# Retrain experimental empirical router (outputs results/empirical_train_records.csv & empirical_model.pkl)
python scripts/train_empirical_router.py
```
