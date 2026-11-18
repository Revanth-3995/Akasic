"""
Visualization Plotter for Akasic-Hybrid Benchmark Results.
Generates 7 publication-quality PNG figures in docs/figures/.
Uses Matplotlib with Agg non-interactive backend.
"""

from __future__ import annotations
import json
from pathlib import Path
from typing import Any, Dict, List
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


FIG_DIR = Path("docs/figures")
FIG_DIR.mkdir(parents=True, exist_ok=True)

# Styling defaults
plt.rcParams.update({
    "font.size": 11,
    "axes.labelsize": 12,
    "axes.titlesize": 13,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "legend.fontsize": 10,
    "figure.titlesize": 14,
    "grid.alpha": 0.3,
})


def plot_rq1(json_path: str = "results/rq1_alqp_comparison.json"):
    p = Path(json_path)
    if not p.exists():
        return
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))

    # Regret comparison
    static_regrets = [d["static_regret"] for d in data]
    alqp_regrets = [d["alqp_regret"] for d in data]

    # Subplot 1: Regret Cumulative Distribution / Boxplot
    try:
        bp = ax1.boxplot(
            [static_regrets, alqp_regrets],
            tick_labels=["Static 5% Threshold", "Adaptive ALQP (Ours)"],
            patch_artist=True,
            medianprops=dict(color="black", linewidth=1.5),
        )
    except TypeError:
        bp = ax1.boxplot(
            [static_regrets, alqp_regrets],
            labels=["Static 5% Threshold", "Adaptive ALQP (Ours)"],
            patch_artist=True,
            medianprops=dict(color="black", linewidth=1.5),
        )
    bp["boxes"][0].set_facecolor("#ff9999")
    bp["boxes"][1].set_facecolor("#99ff99")
    ax1.set_ylabel("Regret Ratio (Chosen / Oracle Best)")
    ax1.set_title("RQ1: Query Latency Regret Distribution")
    ax1.grid(True, linestyle="--")
    ax1.axhline(1.0, color="gray", linestyle=":", label="Oracle Best (1.0)")
    ax1.legend()

    # Subplot 2: Latency across selectivities
    sg_unique = sorted(list(set(d["sigma_g"] for d in data)))
    alqp_lats = []
    static_lats = []
    strat_a_lats = []
    strat_b_lats = []

    for sg in sg_unique:
        subset = [d for d in data if d["sigma_g"] == sg]
        alqp_lats.append(np.mean([d["alqp_latency_ms"] for d in subset]))
        static_lats.append(np.mean([d["static_latency_ms"] for d in subset]))
        strat_a_lats.append(np.mean([d["lat_A_ms"] for d in subset]))
        strat_b_lats.append(np.mean([d["lat_B_ms"] for d in subset]))

    ax2.plot(sg_unique, strat_a_lats, "r--o", label="Fixed Strategy A (Scan)")
    ax2.plot(sg_unique, strat_b_lats, "b--s", label="Fixed Strategy B (Inline HNSW)")
    ax2.plot(sg_unique, static_lats, "m-^", label="Static 5% Rule")
    ax2.plot(sg_unique, alqp_lats, "g-D", linewidth=2.2, label="ALQP (Ours)")

    ax2.set_xlabel(r"Global Selectivity ($\sigma_g$)")
    ax2.set_ylabel("Mean Latency (ms)")
    ax2.set_title("RQ1: Latency across Selectivity Regimes")
    ax2.set_yscale("log")
    ax2.grid(True, which="both", linestyle="--")
    ax2.legend()

    plt.tight_layout()
    out = FIG_DIR / "rq1_planner_regret.png"
    plt.savefig(out, dpi=300)
    plt.close()
    print(f"Generated {out}")


def plot_rq2(json_path: str = "results/rq2_ecqo_microprobe.json"):
    p = Path(json_path)
    if not p.exists():
        return
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)

    sample_sizes = sorted(list(set(d["sample_size_m"] for d in data)))
    mean_q_errors = []
    mean_overheads = []
    mean_probe_lat = []

    for m in sample_sizes:
        subset = [d for d in data if d["sample_size_m"] == m]
        mean_q_errors.append(np.mean([d["q_error"] for d in subset]))
        mean_overheads.append(np.mean([d["overhead_pct"] for d in subset]))
        mean_probe_lat.append(np.mean([d["probe_latency_ms"] for d in subset]))

    fig, ax1 = plt.subplots(figsize=(8, 5))

    color = "tab:blue"
    ax1.set_xlabel("ECQO Probe Sample Size ($m$)")
    ax1.set_ylabel(r"Mean $q$-error vs True $\sigma_l$", color=color)
    line1 = ax1.plot(sample_sizes, mean_q_errors, color=color, marker="o", linewidth=2, label="$q$-error")
    ax1.tick_params(axis="y", labelcolor=color)
    ax1.grid(True, linestyle="--")

    ax2 = ax1.twinx()
    color = "tab:red"
    ax2.set_ylabel("Probe Overhead (% of total query time)", color=color)
    line2 = ax2.plot(sample_sizes, mean_overheads, color=color, marker="s", linestyle="--", linewidth=2, label="Overhead %")
    ax2.tick_params(axis="y", labelcolor=color)

    lines = line1 + line2
    labels = [l.get_label() for l in lines]
    ax1.legend(lines, labels, loc="upper right")

    plt.title("RQ2: ECQO Micro-Probe Accuracy vs Overhead")
    plt.tight_layout()
    out = FIG_DIR / "rq2_ecqo_accuracy.png"
    plt.savefig(out, dpi=300)
    plt.close()
    print(f"Generated {out}")


def plot_rq3(json_path: str = "results/rq3_hnsw_lsm_streaming.json"):
    p = Path(json_path)
    if not p.exists():
        return
    with open(p, "r", encoding="utf-8") as f:
        root = json.load(f)
    timeline = root.get("timeline", [])

    stages = [d["stage"].replace("stream_batch_", "Batch ").replace("post_compaction", "Compacted") for d in timeline]
    p50 = [d["p50_latency_ms"] for d in timeline]
    p95 = [d["p95_latency_ms"] for d in timeline]
    p99 = [d["p99_latency_ms"] for d in timeline]
    recalls = [d["recall_at_10"] for d in timeline]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)

    # Subplot 1: Latency percentiles
    ax1.plot(stages, p50, "g-o", label="p50 Latency")
    ax1.plot(stages, p95, "b-s", label="p95 Latency")
    ax1.plot(stages, p99, "r-^", label="p99 Latency")
    ax1.set_ylabel("Query Latency (ms)")
    ax1.set_title("RQ3: HNSW-LSM Concurrent Streaming Latency & Compaction")
    ax1.grid(True, linestyle="--")
    ax1.legend()

    # Subplot 2: Recall@10
    ax2.plot(stages, recalls, "m-D", linewidth=2, label="Recall@10")
    ax2.set_xlabel("Ingestion Stage")
    ax2.set_ylabel("Recall@10 vs Exact")
    ax2.set_ylim([0.80, 1.02])
    ax2.axhline(0.95, color="gray", linestyle=":", label="0.95 SLA")
    ax2.grid(True, linestyle="--")
    ax2.legend()

    plt.tight_layout()
    out = FIG_DIR / "rq3_lsm_ingestion.png"
    plt.savefig(out, dpi=300)
    plt.close()
    print(f"Generated {out}")


def plot_rq4(json_path: str = "results/rq4_unified_vs_decoupled.json"):
    p = Path(json_path)
    if not p.exists():
        return
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)

    sizes = [d["dataset_size_n"] for d in data]
    dec_lats = [d["decoupled_latency_ms"] for d in data]
    uni_lats = [d["unified_latency_ms"] for d in data]
    bytes_kb = [d["decoupled_ipc_bytes"] / 1024.0 for d in data]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

    # Latency comparison
    x = np.arange(len(sizes))
    width = 0.35
    ax1.bar(x - width/2, dec_lats, width, label="Decoupled (SQLite+Graph+HNSW)", color="#ff7f7f")
    ax1.bar(x + width/2, uni_lats, width, label="Unified Akasic-Hybrid", color="#7fbf7f")
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"N={s}" for s in sizes])
    ax1.set_ylabel("End-to-End Query Latency (ms)")
    ax1.set_title("RQ4: Latency Comparison")
    ax1.grid(True, linestyle="--", axis="y")
    ax1.legend()

    # Network / IPC Bytes shipped
    ax2.bar(x - width/2, bytes_kb, width, label="Decoupled IPC Shipped", color="#e74c3c")
    ax2.bar(x + width/2, [0]*len(sizes), width, label="Unified (0 KB Zero-Copy)", color="#2ecc71")
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"N={s}" for s in sizes])
    ax2.set_ylabel("Cross-Engine IPC Data Transfer (KB)")
    ax2.set_title("RQ4: Cross-System Serialization Overhead")
    ax2.grid(True, linestyle="--", axis="y")
    ax2.legend()

    plt.tight_layout()
    out = FIG_DIR / "rq4_unified_vs_decoupled.png"
    plt.savefig(out, dpi=300)
    plt.close()
    print(f"Generated {out}")


def plot_rq5(json_path: str = "results/rq5_declarative_recall.json"):
    p = Path(json_path)
    if not p.exists():
        return
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)

    targets = [d["target_recall"] for d in data]
    achieved = [d["achieved_recall"] for d in data]
    saved_pct = [d["dist_comps_saved_pct"] for d in data]

    fig, ax1 = plt.subplots(figsize=(8, 5))

    ax1.plot(targets, achieved, "b-o", linewidth=2, label="Achieved Recall")
    ax1.plot(targets, targets, "k--", label="Ideal Parity ($r^*$)")
    ax1.set_xlabel("Target Recall $r^*$ (`WITH RECALL r*`)")
    ax1.set_ylabel("Achieved Recall@10", color="b")
    ax1.tick_params(axis="y", labelcolor="b")
    ax1.grid(True, linestyle="--")

    ax2 = ax1.twinx()
    ax2.bar(targets, saved_pct, width=0.02, alpha=0.35, color="g", label="Distance Comps Saved %")
    ax2.set_ylabel("Distance Computations Saved (%)", color="g")
    ax2.tick_params(axis="y", labelcolor="g")

    plt.title("RQ5: Declarative Recall Enforcement and Computational Savings")
    plt.tight_layout()
    out = FIG_DIR / "rq5_declarative_recall.png"
    plt.savefig(out, dpi=300)
    plt.close()
    print(f"Generated {out}")


def plot_ablations(
    zc_path: str = "results/ablation_zerocopy.json",
    wco_path: str = "results/ablation_wco_triangles.json",
):
    # 1. Zero copy plot
    p_zc = Path(zc_path)
    if p_zc.exists():
        with open(p_zc, "r", encoding="utf-8") as f:
            zc_data = json.load(f)

        fig, ax = plt.subplots(figsize=(6, 4.5))
        modes = ["Zero-Copy (Shared Frame)", "Explicit Copy Mode"]
        lats = [zc_data["zero_copy_latency_ms"], zc_data["copy_mode_latency_ms"]]
        bars = ax.bar(modes, lats, color=["#2ecc71", "#e67e22"], width=0.5)
        ax.set_ylabel("Execution Time (ms)")
        ax.set_title("Ablation 1: Zero-Copy Buffer Access Overhead")
        ax.grid(True, linestyle="--", axis="y")

        for b, lat in zip(bars, lats):
            ax.text(b.get_x() + b.get_width()/2, lat + 1, f"{lat:.1f} ms", ha="center", va="bottom")

        plt.tight_layout()
        out1 = FIG_DIR / "ablation_zero_copy.png"
        plt.savefig(out1, dpi=300)
        plt.close()
        print(f"Generated {out1}")

    # 2. WCO Triangles plot
    p_wco = Path(wco_path)
    if p_wco.exists():
        with open(p_wco, "r", encoding="utf-8") as f:
            wco_data = json.load(f)

        vertices = [d["num_vertices"] for d in wco_data]
        wco_lats = [d["wco_latency_ms"] for d in wco_data]
        naive_lats = [d["naive_latency_ms"] for d in wco_data]

        fig, ax = plt.subplots(figsize=(7, 4.8))
        ax.plot(vertices, naive_lats, "r--o", linewidth=1.8, label="Naive Join $O(|E|^2)$")
        ax.plot(vertices, wco_lats, "g-s", linewidth=2.2, label="WCO Leapfrog Triejoin $O(|E|^{3/2})$")
        ax.set_xlabel("Number of Graph Vertices $|V|$")
        ax.set_ylabel("Triangle Enumeration Latency (ms)")
        ax.set_title("Ablation 2: Worst-Case Optimal Join Scaling")
        ax.set_yscale("log")
        ax.grid(True, which="both", linestyle="--")
        ax.legend()

        plt.tight_layout()
        out2 = FIG_DIR / "ablation_wco_triangles.png"
        plt.savefig(out2, dpi=300)
        plt.close()
        print(f"Generated {out2}")


def generate_all_plots():
    print("Generating publication figures...")
    plot_rq1()
    plot_rq2()
    plot_rq3()
    plot_rq4()
    plot_rq5()
    plot_ablations()
    print("All benchmark plots generated in docs/figures/.")


if __name__ == "__main__":
    generate_all_plots()
