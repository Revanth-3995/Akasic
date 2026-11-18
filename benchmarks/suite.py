"""
Master Benchmark Suite for Akasic-Hybrid.
Executes RQ1 - RQ5 + Ablations, persists results to results/, and generates plots in docs/figures/.
"""

from __future__ import annotations
import argparse
import sys
import time
from pathlib import Path
from typing import Optional

from benchmarks.ablations import (
    run_wco_triangles_ablation,
    run_zero_copy_ablation,
    save_ablation_results,
)
from benchmarks.hardware import save_hardware_info
from benchmarks.plotter import generate_all_plots
from benchmarks.rq1_planner import run_rq1_grid, save_rq1_results
from benchmarks.rq2_ecqo import run_rq2_benchmark, save_rq2_results
from benchmarks.rq3_lsm import run_rq3_benchmark, save_rq3_results
from benchmarks.rq4_decoupled import run_rq4_benchmark, save_rq4_results
from benchmarks.rq5_recall import run_rq5_benchmark, save_rq5_results


def run_full_suite(fast_mode: bool = False):
    print("=" * 80)
    print("AKASIC-HYBRID COMPREHENSIVE EXPERIMENTAL BENCHMARK SUITE")
    print(f"Mode: {'FAST / DEMO' if fast_mode else 'FULL RIGOROUS'}")
    print("=" * 80)

    # 1. System Hardware Snapshot
    print("\n[Step 0/6] Profiling Hardware & Environment...")
    hw_path = save_hardware_info()
    print(f"Hardware snapshot saved to {hw_path}")

    # Scale factors based on fast_mode
    n_samples_rq1 = 600 if fast_mode else 1200
    queries_rq1 = 2 if fast_mode else 3

    n_samples_rq2 = 800 if fast_mode else 1500
    queries_rq2 = 10 if fast_mode else 15

    init_vecs_rq3 = 600 if fast_mode else 1000
    stream_batches_rq3 = 3 if fast_mode else 5
    batch_size_rq3 = 100 if fast_mode else 150

    sizes_rq4 = [400, 800, 1500] if fast_mode else [500, 1000, 2000, 3000]

    n_vecs_rq5 = 1000 if fast_mode else 2000
    queries_rq5 = 15 if fast_mode else 25

    zc_iters = 8000 if fast_mode else 15000
    wco_verts = [30, 60, 100, 160] if fast_mode else [40, 80, 140, 220, 300]

    # RQ1
    print("\n" + "-" * 60)
    print("RUNNING RQ1: ALQP Strategy Selection vs Static Threshold across sigma_g x GLS")
    print("-" * 60)
    t0 = time.perf_counter()
    res_rq1 = run_rq1_grid(
        n_samples=n_samples_rq1,
        num_queries_per_cell=queries_rq1,
        sigma_g_values=[0.01, 0.05, 0.20, 0.60],
        gls_targets=[0.2, 0.8, 1.5, 2.5],
    )
    save_rq1_results(res_rq1)
    print(f"RQ1 completed in {time.perf_counter() - t0:.1f}s")

    # RQ2
    print("\n" + "-" * 60)
    print("RUNNING RQ2: ECQO Micro-Prober Accuracy and Latency Overhead")
    print("-" * 60)
    t0 = time.perf_counter()
    res_rq2 = run_rq2_benchmark(
        n_samples=n_samples_rq2,
        num_queries=queries_rq2,
        sample_sizes=[8, 16, 32, 64],
    )
    save_rq2_results(res_rq2)
    print(f"RQ2 completed in {time.perf_counter() - t0:.1f}s")

    # RQ3
    print("\n" + "-" * 60)
    print("RUNNING RQ3: HNSW-LSM Streaming Read/Write Ingestion & Compaction")
    print("-" * 60)
    t0 = time.perf_counter()
    res_rq3 = run_rq3_benchmark(
        initial_vectors=init_vecs_rq3,
        streaming_batches=stream_batches_rq3,
        batch_size=batch_size_rq3,
    )
    save_rq3_results(res_rq3)
    print(f"RQ3 completed in {time.perf_counter() - t0:.1f}s")

    # RQ4
    print("\n" + "-" * 60)
    print("RUNNING RQ4: Unified Engine vs Decoupled 3-System Baseline")
    print("-" * 60)
    t0 = time.perf_counter()
    res_rq4 = run_rq4_benchmark(
        dataset_sizes=sizes_rq4,
        num_queries=10,
    )
    save_rq4_results(res_rq4)
    print(f"RQ4 completed in {time.perf_counter() - t0:.1f}s")

    # RQ5
    print("\n" + "-" * 60)
    print("RUNNING RQ5: Declarative Recall (WITH RECALL r*) vs Fixed efSearch")
    print("-" * 60)
    t0 = time.perf_counter()
    res_rq5 = run_rq5_benchmark(
        n_vectors=n_vecs_rq5,
        num_queries=queries_rq5,
        target_recalls=[0.70, 0.85, 0.90, 0.95, 0.98],
    )
    save_rq5_results(res_rq5)
    print(f"RQ5 completed in {time.perf_counter() - t0:.1f}s")

    # Ablations
    print("\n" + "-" * 60)
    print("RUNNING ABLATIONS: Zero-Copy & WCO Leapfrog Triejoin")
    print("-" * 60)
    t0 = time.perf_counter()
    res_zc = run_zero_copy_ablation(n_iterations=zc_iters)
    res_wco = run_wco_triangles_ablation(vertex_counts=wco_verts)
    save_ablation_results(res_zc, res_wco)
    print(f"Ablations completed in {time.perf_counter() - t0:.1f}s")

    # Generate Publication Plots
    print("\n" + "-" * 60)
    print("GENERATING PUBLICATION PLOTS IN docs/figures/...")
    print("-" * 60)
    generate_all_plots()

    print("\n" + "=" * 80)
    print("BENCHMARK SUITE EXECUTION COMPLETE. ALL DATA PERSISTED.")
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(description="Akasic-Hybrid Benchmark Suite")
    parser.add_argument("--fast", action="store_true", help="Run fast demo configuration (~1-2 minutes)")
    parser.add_argument("--plots-only", action="store_true", help="Regenerate plots from existing results")
    args = parser.parse_args()

    if args.plots_only:
        generate_all_plots()
        return

    run_full_suite(fast_mode=args.fast)


if __name__ == "__main__":
    main()

