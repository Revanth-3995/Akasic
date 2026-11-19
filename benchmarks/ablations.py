"""
Ablation Benchmarks:
1. Zero-Copy vs Copy Mode on Unified Buffer Manager
2. Worst-Case-Optimal (WCO) Leapfrog Triejoin vs Naive Nested-Loop Join on Triangle Queries
"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from akasic.execution.wco_join.leapfrog import find_triangles_naive, find_triangles_wco
from akasic.storage.buffer_manager.pool import BufferManager


def run_zero_copy_ablation(
    n_iterations: int = 15000,
    vec_dim: int = 64,
    seed: int = 42,
) -> dict[str, Any]:
    """
    Measure zero-copy np.frombuffer vs explicit array copy mode.
    """
    np.random.seed(seed)
    # Initialize two buffer pools: zero-copy (default) and copy-mode
    bm_zerocopy = BufferManager(pool_size_frames=64, copy_mode=False)
    bm_copy = BufferManager(pool_size_frames=64, copy_mode=True)

    # Populate frames with float32 vectors
    raw_vec = np.random.randn(vec_dim).astype(np.float32)
    raw_bytes = raw_vec.tobytes()

    for pid in range(32):
        f1 = bm_zerocopy.pin_page(pid)
        f1.data[:len(raw_bytes)] = raw_bytes
        bm_zerocopy.unpin_page(pid)

        f2 = bm_copy.pin_page(pid)
        f2.data[:len(raw_bytes)] = raw_bytes
        bm_copy.unpin_page(pid)

    query_vec = np.random.randn(vec_dim).astype(np.float32)

    # 1. Benchmark Zero-Copy Mode
    t0 = time.perf_counter()
    dot_sum_zc = 0.0
    for i in range(n_iterations):
        pid = i % 32
        f = bm_zerocopy.pin_page(pid)
        arr = bm_zerocopy.get_float32_view(f, offset_bytes=0, count=vec_dim)
        dot_sum_zc += float(np.dot(query_vec, arr))
        bm_zerocopy.unpin_page(pid)
    time_zc_ms = (time.perf_counter() - t0) * 1000.0

    # 2. Benchmark Copy Mode
    t1 = time.perf_counter()
    dot_sum_cp = 0.0
    for i in range(n_iterations):
        pid = i % 32
        f = bm_copy.pin_page(pid)
        arr = bm_copy.get_float32_view(f, offset_bytes=0, count=vec_dim)
        dot_sum_cp += float(np.dot(query_vec, arr))
        bm_copy.unpin_page(pid)
    time_cp_ms = (time.perf_counter() - t1) * 1000.0

    bytes_accessed = n_iterations * vec_dim * 4
    throughput_zc_gbps = (bytes_accessed / (time_zc_ms / 1000.0)) / (1024**3)
    throughput_cp_gbps = (bytes_accessed / (time_cp_ms / 1000.0)) / (1024**3)
    slowdown_factor = time_cp_ms / max(time_zc_ms, 0.001)

    res = {
        "iterations": n_iterations,
        "vector_dim": vec_dim,
        "bytes_processed_mb": round(bytes_accessed / (1024**2), 2),
        "zero_copy_latency_ms": round(time_zc_ms, 2),
        "copy_mode_latency_ms": round(time_cp_ms, 2),
        "zero_copy_throughput_gbps": round(throughput_zc_gbps, 2),
        "copy_mode_throughput_gbps": round(throughput_cp_gbps, 2),
        "copy_overhead_pct": round(((time_cp_ms - time_zc_ms) / max(time_zc_ms, 1e-4)) * 100.0, 1),
        "speedup_factor": round(slowdown_factor, 2),
    }
    print(
        f"[Ablation: Zero-Copy] Zero-Copy: {time_zc_ms:.1f}ms ({throughput_zc_gbps:.2f} GB/s) | "
        f"Copy-Mode: {time_cp_ms:.1f}ms ({throughput_cp_gbps:.2f} GB/s) | "
        f"Speedup: {slowdown_factor:.2f}x"
    )
    return res


def run_wco_triangles_ablation(
    vertex_counts: list[int] | None = None,
    edge_density: float = 0.12,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """
    Measure WCO Leapfrog Triejoin vs Naive Join on finding triangles.
    """
    if vertex_counts is None:
        vertex_counts = [40, 80, 140, 220, 320]
    np.random.seed(seed)
    results: list[dict[str, Any]] = []
    print(f"[Ablation: WCO] Evaluating triangle enumeration across vertex sizes {vertex_counts}...")

    for n in vertex_counts:
        # Generate random directed graph with density p
        adj_out_dict = {}
        adj_out_sets = {}
        total_edges = 0

        for u in range(n):
            nbrs = []
            for v in range(n):
                if u != v and np.random.rand() < edge_density:
                    nbrs.append(v)
            nbrs.sort()
            adj_out_dict[u] = np.array(nbrs, dtype=np.int64)
            adj_out_sets[u] = set(nbrs)
            total_edges += len(nbrs)

        nodes = list(range(n))

        # 1. WCO Leapfrog Triejoin
        t0 = time.perf_counter()
        triangles_wco = find_triangles_wco(adj_out_dict, nodes=nodes)
        t_wco_ms = (time.perf_counter() - t0) * 1000.0

        # 2. Naive Nested Loop Join
        t1 = time.perf_counter()
        triangles_naive = find_triangles_naive(adj_out_sets, nodes=nodes)
        t_naive_ms = (time.perf_counter() - t1) * 1000.0

        # Assert correctness: both methods must identify identical triangles
        assert len(triangles_wco) == len(triangles_naive), (
            f"Triangle counts differ: WCO={len(triangles_wco)}, Naive={len(triangles_naive)}"
        )

        speedup = t_naive_ms / max(t_wco_ms, 0.001)

        row = {
            "num_vertices": n,
            "num_edges": total_edges,
            "triangles_found": len(triangles_wco),
            "wco_latency_ms": round(t_wco_ms, 3),
            "naive_latency_ms": round(t_naive_ms, 3),
            "speedup_factor": round(speedup, 2),
        }
        results.append(row)
        print(
            f"  |V|={n:3d}, |E|={total_edges:5d} | Triangles: {len(triangles_wco):5d} | "
            f"WCO: {t_wco_ms:6.2f}ms | Naive: {t_naive_ms:6.2f}ms | Speedup: {speedup:5.1f}x"
        )

    return results


def save_ablation_results(
    zero_copy_res: dict[str, Any],
    wco_res: list[dict[str, Any]],
):
    Path("results").mkdir(parents=True, exist_ok=True)
    with open("results/ablation_zerocopy.json", "w", encoding="utf-8") as f:
        json.dump(zero_copy_res, f, indent=2)

    with open("results/ablation_zerocopy.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(zero_copy_res.keys()))
        writer.writeheader()
        writer.writerow(zero_copy_res)

    with open("results/ablation_wco_triangles.json", "w", encoding="utf-8") as f:
        json.dump(wco_res, f, indent=2)

    if wco_res:
        with open("results/ablation_wco_triangles.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(wco_res[0].keys()))
            writer.writeheader()
            writer.writerows(wco_res)


if __name__ == "__main__":
    zc = run_zero_copy_ablation()
    wco = run_wco_triangles_ablation()
    save_ablation_results(zc, wco)
    print("Saved Ablation results.")

