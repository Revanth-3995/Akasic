#!/usr/bin/env python3
"""
Generate publication-quality SVG benchmark charts from retained experimental data in results/.

Usage:
    python benchmarks/generate_readme_charts.py
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT_DIR / "results"
OUT_DIR = ROOT_DIR / "docs" / "assets" / "benchmarks"
OUT_DIR.mkdir(parents=True, exist_ok=True)

POLICY_ORDER = [
    ("B8_cost_v2_gated", "Gated Cost v2"),
    ("B10_residual_cost", "Residual Cost"),
    ("B5_cost_v1", "Cost Model v1"),
    ("B7_alqp_v2_synth", "ALQP v2"),
    ("B1_static_5pct", "Static 5% Rule"),
    ("B2_always_A", "Always A"),
    ("B9_empirical_tree", "Empirical Tree"),
    ("B3_always_B", "Always B"),
    ("B6_alqp_v1", "ALQP v1 (Default)"),
    ("B4_always_C", "Always C"),
]


def _setup_style() -> None:
    plt.rcParams.update({
        "figure.facecolor": "#ffffff",
        "axes.facecolor": "#ffffff",
        "axes.edgecolor": "#cbd5e1",
        "axes.labelcolor": "#0f172a",
        "xtick.color": "#334155",
        "ytick.color": "#334155",
        "text.color": "#0f172a",
        "font.family": "sans-serif",
        "font.size": 10,
        "axes.grid": True,
        "grid.color": "#e2e8f0",
        "grid.linestyle": "--",
        "grid.linewidth": 0.7,
        "svg.fonttype": "none",
    })


def chart_policy_latency(summary: dict) -> None:
    # Exclude Always C (166.58 ms) from the main zoomed bar chart or annotate it clearly on a broken/full panel
    # Better: show two side-by-side panels (left: adaptive & exact policies 0-22 ms; right: planning overhead ms)
    # AND annotate Always C = 166.58 ms in the subtitle so there is no misleading truncation!
    policies = [p for p in POLICY_ORDER if p[0] != "B4_always_C"]
    labels = [label for _, label in policies]
    total_ms = [summary[key]["mean_total_ms"] for key, _ in policies]
    plan_ms = [summary[key]["mean_plan_ms"] for key, _ in policies]
    exec_ms = [max(0.0, t - p) for t, p in zip(total_ms, plan_ms)]

    y = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    ax.barh(y, exec_ms, color="#0f766e", label="Execution Time (ms)")
    ax.barh(y, plan_ms, left=exec_ms, color="#f59e0b", label="Planning Overhead (ms)")

    for idx, (tot, pl) in enumerate(zip(total_ms, plan_ms)):
        ax.text(tot + 0.35, idx, f"{tot:.2f} ms (plan {pl:.2f})", va="center", fontsize=8.8, color="#0f172a")

    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlim(0, 25.5)
    ax.set_xlabel("Mean Total Latency per Query (ms)")
    ax.set_title(
        "Mean Query Latency Across Optimization Policies (30 Held-Out Workloads, k=10, Target Recall=0.95)\n"
        "Note: Always C baseline (166.58 ms mean total, 0.00 ms plan) omitted from axis scale for readability",
        fontsize=10.5,
        pad=10,
    )
    ax.legend(loc="lower right", frameon=True, facecolor="#ffffff", edgecolor="#cbd5e1")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "policy_latency_comparison.svg", format="svg")
    plt.close(fig)


def chart_recall_and_regret(summary: dict) -> None:
    policies = POLICY_ORDER
    labels = [label for _, label in policies]
    recalls = [summary[key]["mean_recall"] for key, _ in policies]
    regrets = [summary[key]["mean_regret"] for key, _ in policies]
    targets = [round(summary[key]["recall_attainment_rate"] * summary[key]["count"]) for key, _ in policies]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.8), sharey=True)
    y = np.arange(len(labels))

    colors_rec = ["#0f766e" if r >= 0.93 else ("#d97706" if r >= 0.80 else "#dc2626") for r in recalls]
    ax1.barh(y, recalls, color=colors_rec)
    ax1.axvline(0.95, color="#0f172a", linestyle=":", linewidth=1.2, label="Target Recall (0.95)")
    for idx, (r, t) in enumerate(zip(recalls, targets)):
        ax1.text(r + 0.015, idx, f"{r:.3f} ({t}/30)", va="center", fontsize=8.5)
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels)
    ax1.invert_yaxis()
    ax1.set_xlim(0, 1.24)
    ax1.set_xlabel("Mean Recall@10 (and Target Met / 30)")
    ax1.set_title("Retrieval Quality (Recall@10)")
    ax1.legend(loc="lower right", fontsize=8.5)

    # Regret panel (log scale to show Always C = 26.82 alongside 1.01..2.88 honestly from 1.0)
    ax2.barh(y, regrets, color="#2563eb")
    ax2.axvline(1.0, color="#0f172a", linestyle=":", linewidth=1.2, label="Oracle Ideal (1.00)")
    for idx, reg in enumerate(regrets):
        ax2.text(reg * 1.06, idx, f"{reg:.2f}x", va="center", fontsize=8.5)
    ax2.set_xscale("log")
    ax2.set_xlim(0.9, 60.0)
    ax2.set_xlabel("Mean Quality-Aware Regret (log scale, 1.0 = Oracle)")
    ax2.set_title("Mean Regret (Lower is Better)")
    ax2.legend(loc="lower right", fontsize=8.5)

    fig.suptitle("Policy Recall@10 vs Quality-Aware Regret Across 30 Workloads", fontsize=11.5, y=0.99)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "policy_recall_and_regret.svg", format="svg")
    plt.close(fig)


def chart_latency_vs_scale() -> None:
    raw_path = RESULTS_DIR / "optimizer_policy_raw.csv"
    buckets: dict[str, dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
    with raw_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            buckets[row["planner"]][int(row["n"])].append(float(row["total_ms"]))

    tracked = [
        ("B6_alqp_v1", "ALQP v1 (Default)", "#dc2626", "o"),
        ("B1_static_5pct", "Static 5% Rule", "#64748b", "s"),
        ("B2_always_A", "Always A (Exact)", "#0284c7", "^"),
        ("B7_alqp_v2_synth", "ALQP v2", "#7c3aed", "D"),
        ("B8_cost_v2_gated", "Gated Cost v2", "#0f766e", "v"),
    ]
    sizes = sorted({n for p, _, _, _ in tracked for n in buckets[p].keys()})

    fig, ax = plt.subplots(figsize=(8.8, 4.5))
    for key, label, color, marker in tracked:
        ys = [float(np.mean(buckets[key][n])) for n in sizes]
        ax.plot(sizes, ys, marker=marker, color=color, linewidth=2.0, markersize=6, label=label)

    ax.set_xscale("log")
    ax.set_xticks(sizes)
    ax.set_xticklabels([f"{n:,}" for n in sizes])
    ax.set_ylim(0, None)
    ax.set_xlabel("Dataset Size N (rows, log scale)")
    ax.set_ylabel("Mean Total Latency (ms)")
    ax.set_title("Mean Query Latency vs Dataset Size (N = 500 to 25,000)")
    ax.legend(loc="upper left", frameon=True, facecolor="#ffffff", edgecolor="#cbd5e1")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "latency_vs_dataset_size.svg", format="svg")
    plt.close(fig)


def chart_lsm_compaction() -> None:
    rq3 = json.loads((RESULTS_DIR / "rq3_hnsw_lsm_streaming.json").read_text(encoding="utf-8"))["timeline"]
    stages = [r["stage"] for r in rq3]
    p50 = [r["p50_latency_ms"] for r in rq3]
    p95 = [r["p95_latency_ms"] for r in rq3]
    segments = [r["segments_count"] for r in rq3]

    x = np.arange(len(stages))
    width = 0.36
    fig, ax1 = plt.subplots(figsize=(9.2, 4.4))
    ax1.bar(x - width / 2, p50, width, color="#0f766e", label="p50 Latency (ms)")
    ax1.bar(x + width / 2, p95, width, color="#0284c7", label="p95 Latency (ms)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(stages, rotation=15, ha="right")
    ax1.set_ylim(0, max(p95) * 1.2)
    ax1.set_ylabel("Search Latency (ms)")

    ax2 = ax1.twinx()
    ax2.plot(x, segments, color="#dc2626", marker="o", linewidth=2.0, label="Active Segments")
    ax2.set_ylim(0, max(segments) + 2)
    ax2.set_ylabel("Active LSM Segments", color="#dc2626")
    ax2.tick_params(axis="y", labelcolor="#dc2626")
    ax2.grid(False)

    ax1.set_title("Historical LSM Ingestion & Compaction Dynamics (p50 reduced 51.0%, p95 reduced 51.4%, Recall=0.995)")
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", frameon=True, facecolor="#ffffff")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "lsm_compaction_historical.svg", format="svg")
    plt.close(fig)


def main() -> None:
    _setup_style()
    summary = json.loads((RESULTS_DIR / "optimizer_policy_summary.json").read_text(encoding="utf-8"))
    chart_policy_latency(summary)
    chart_recall_and_regret(summary)
    chart_latency_vs_scale()
    chart_lsm_compaction()
    print(f"[OK] Generated SVG charts in {OUT_DIR}")


if __name__ == "__main__":
    main()
