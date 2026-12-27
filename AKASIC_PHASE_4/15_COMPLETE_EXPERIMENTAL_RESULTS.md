# 15 — Complete Experimental Results (Phase 4)

Source: [alqp2_summary.json](file:///c:/Users/REVANTH%20VISHNU%20REDDY/Desktop/Akasic/AKASIC_PHASE_4/benchmarks/alqp2_summary.json), [alqp2_raw_results.csv](file:///c:/Users/REVANTH%20VISHNU%20REDDY/Desktop/Akasic/AKASIC_PHASE_4/benchmarks/alqp2_raw_results.csv)

| Planner / Baseline | Mean Regret | Median Regret | p95 Regret | Mean Plan (ms) | Mean Total (ms) | Mean Recall@10 | Strategy Acc | Probe Avoidance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `B1_static_5pct` | 1.6822 | 1.1601 | 3.3416 | 0.0004 | 3.7696 | 0.7125 | 37.50% | 100.00% |
| `B2_always_A` | 1.0152 | 1.0000 | 1.1006 | 0.0000 | 2.2827 | 1.0000 | 91.67% | 100.00% |
| `B3_always_B` | 2.4630 | 2.1648 | 5.0871 | 0.0000 | 4.6013 | 0.5750 | 8.33% | 100.00% |
| `B4_always_C` | 20.0184 | 4.1604 | 55.5475 | 0.0000 | 35.3233 | 0.5750 | 0.00% | 100.00% |
| `B5_cost_v1` | 1.0245 | 1.0132 | 1.0701 | 0.0244 | 2.2285 | 0.9875 | 95.83% | 100.00% |
| `B7_alqp_v1` | 3.3933 | 1.4524 | 3.4862 | 0.4440 | 7.7254 | 0.7708 | 54.17% | 0.00% |
| `A2_cost_v2_gated` | 1.1477 | 1.0948 | 1.4258 | 0.1717 | 2.3775 | 0.9708 | 91.67% | 95.83% |
| `A4_alqp_v2_nogate` | 1.5034 | 1.3524 | 2.2661 | 0.6473 | 2.9022 | 0.9417 | 83.33% | 0.00% |
| `B8_alqp_v2` | **1.2559** | **1.1635** | **1.7079** | **0.3235** | **2.5490** | **0.9417** | **87.50%** | **83.33%** |

Charts generated in `AKASIC_PHASE_4/benchmarks/charts/`:
- `01_planner_regret_comparison.png`
- `02_planning_overhead.png`
- `03_latency_vs_scale.png`
