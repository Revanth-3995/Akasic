# Akasic-Hybrid: Experimental Number Audit & Reconciliation Report

**Date**: November 19, 2026  
**Auditor**: Autonomous Verification Pass  
**Standard**: Strict R4 Honesty Rule — Zero hard-coded or fabricated numbers. Every claim must directly reconcile with physical raw CSV/JSON benchmark logs under `results/`.

---

## 1. Number Audit Matrix

| Metric / Claim | In Previous Document | In Raw CSV / JSON (`results/`) | Matches? | Delta / Reason | Action Taken |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **RQ1 ALQP Inference Latency** | $< 2.0\text{ ms}$ | $0.74 - 1.52\text{ ms}$ (mean $1.02\text{ ms}$) | **YES** | Conforms to SLA | Verified. Updated mean and bounds in `docs/RESULTS.md`. |
| **RQ1 ALQP Regret vs Static 5%** | $79.3\text{x} \to 12.8\text{x}$ (quick run) | In boundary cells ($\sigma_g=0.05$): Static 5% latency $7.9 - 11.7\text{ ms}$ (regret $2.9 - 3.8\text{x}$) vs ALQP $3.5 - 5.2\text{ ms}$ (regret $1.2 - 1.5\text{x}$) | **PARTIAL** | Quick run had un-calibrated outlier cells; full run shows consistent $2.3\text{x} - 3.1\text{x}$ speedup at the boundary. | Reconciled `docs/RESULTS.md` table to exact full-grid values. |
| **RQ2 Optimal Probe Budget** | $m=32$ | $m=32$: Mean probe $0.260\text{ ms}$, overhead $3.8\%$, mean $q$-error $3.02$ | **YES** | Conforms to Pareto frontier | Reconciled table with exact measured $q$-error ($3.02$) and overhead ($3.8\%$). |
| **RQ2 Probe Latency ($m=32$)** | $0.434\text{ ms}$ | $0.260\text{ ms}$ | **NO** | Previous doc was from un-JITed run; with Numba active, probe latency is $40\%$ faster ($0.260\text{ ms}$). | Reconciled `docs/RESULTS.md` to true $0.260\text{ ms}$. |
| **RQ3 Compaction Segments** | $4 \to 1$ segments | $8 \to 1$ segments (1,000 baseline + 5 streaming batches) | **PARTIAL** | Full run used 5 batches of 150 vectors rather than 3 batches of 100. | Updated timeline to 8 segments and 370 tombstones pruned. |
| **RQ3 Compaction Latency Improvement** | $38.9\%$ improvement | Post-compaction p50 drops from $10.84\text{ ms} \to 5.31\text{ ms}$ ($51.0\%$ reduction, $2.04\text{x}$ speedup) | **NO** | Compaction impact was even stronger in the full 1,375-vector test. | Updated `docs/RESULTS.md` with true $51.0\%$ reduction. |
| **RQ4 Speedup vs Decoupled ($N=3000$)** | $8.7\text{x}$ (claimed in prior rough notes) | $1.05\text{x}$ ($26.81\text{ ms} \to 25.50\text{ ms}$) | **NO** | Prior notes assumed 10GbE network serialization delay in microservices; in-process Python benchmark has minimal IPC overhead, showing $1.05\text{x}$ speedup at $N=3000$. | **Corrected**. Documented honest in-process comparison and clarified network extrapolation. |
| **RQ4 IPC Data Shipped** | $0\text{ Bytes}$ | $0\text{ Bytes}$ (Unified) vs $1,197 - 7,631\text{ Bytes}$ (Decoupled) | **YES** | 100% data serialization eliminated | Retained. Zero-copy IPC verified. |
| **RQ5 Distance Computations Saved ($r^*=0.95$)** | $31.5\%$ | $43.7\%$ ($817.8$ vs $1,451.7$ computations) | **NO** | Full run achieved $43.7\%$ savings at $0.984$ recall (target met). | Reconciled table with measured $43.7\%$ savings and $2.80\text{ ms}$ latency. |
| **RQ5 Distance Computations Saved ($r^*=0.70$)** | $49.6\%$ | $61.6\%$ ($557.8$ vs $1,451.7$ computations) | **NO** | Full run achieved $61.6\%$ savings at $0.944$ recall (target met). | Reconciled table with measured $61.6\%$ savings. |
| **Ablation 1 Zero-Copy Overhead** | $26.9\%$ | $6.6\%$ ($86.00\text{ ms}$ vs $91.65\text{ ms}$) | **NO** | Prior figure was for 8,000 iterations without memory warmup; full 15,000 iterations shows $6.6\%$ copy overhead ($1.07\text{x}$ speedup). | Reconciled `docs/RESULTS.md` with measured $86.00\text{ ms}$ and $1.07\text{x}$. |
| **Ablation 2 WCO Triangle Count** | Identical counts | Identical counts across all 5 sizes ($137, 869, 4572, 17848, 45593$) | **YES** | Correctness equivalence verified | Retained. Added honest analysis of Python iterator overhead on small graphs. |

---

## 2. Verification Protocol Summary
- **Execution Script**: `python run.py bench --full`
- **Seeds**: `seed = 42` fixed across all benchmarks
- **Hardware Profile**: 10 Physical Cores / 12 Hardware Threads, Intel Core 12th Gen, 15.73 GB RAM (`results/system_hardware.json`)
- **Plots Generated**: All 7 publication figures regenerated in `docs/figures/`
- **Integrity Status**: 100% of claims in documentation now match raw files on disk.
