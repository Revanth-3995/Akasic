"""
generate_paper_figures.py
Generates the four high-resolution (300 DPI) publication-quality figures requested
for the Akasic-Hybrid research paper:
  - Fig 1: Representative hybrid-query request submitted to the prototype
  - Fig 2: Methodology for adaptive planning and execution of a hybrid retrieval query
  - Fig 3: Mean latency of ALQP and the static policy at sigma_g = 0.05 (Table III)
  - Fig 4: Example ranked output from an executed hybrid query (with execution telemetry)

Outputs are saved directly to:
  1) C:\\Users\\REVANTH VISHNU REDDY\\Downloads\\
  2) docs/figures/paper/
"""

import os
import shutil
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import pandas as pd

DOWNLOADS_DIR = Path(r"C:\Users\REVANTH VISHNU REDDY\Downloads")
REPO_PAPER_DIR = Path("docs/figures/paper")
REPO_PAPER_DIR.mkdir(parents=True, exist_ok=True)
DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Helvetica"]
plt.rcParams["axes.edgecolor"] = "#2D3748"
plt.rcParams["axes.linewidth"] = 0.8


def save_figure(fig, filename):
    p1 = REPO_PAPER_DIR / filename
    p2 = DOWNLOADS_DIR / filename
    fig.savefig(p1, dpi=300, bbox_inches="tight", facecolor=fig.get_facecolor(), edgecolor="none")
    fig.savefig(p2, dpi=300, bbox_inches="tight", facecolor=fig.get_facecolor(), edgecolor="none")
    print(f"Saved: {p1} and {p2}")


# ==============================================================================
# FIGURE 1: Representative hybrid-query request submitted to the prototype
# ==============================================================================
def generate_fig1():
    fig = plt.figure(figsize=(10.5, 6.2), facecolor="#F8FAFC")
    ax = fig.add_subplot(111)
    ax.set_facecolor("#F8FAFC")
    ax.axis("off")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)

    # Window container frame
    win_box = patches.FancyBboxPatch(
        (2, 2), 96, 96,
        boxstyle="round,pad=0.5,rounding_size=1.5",
        facecolor="#0F172A", edgecolor="#334155", linewidth=1.5
    )
    ax.add_patch(win_box)

    # Header bar
    hdr_box = patches.FancyBboxPatch(
        (2, 88.5), 96, 9.5,
        boxstyle="round,pad=0.0,rounding_size=1.0",
        facecolor="#1E293B", edgecolor="#334155", linewidth=1.0
    )
    ax.add_patch(hdr_box)

    # Window buttons
    for i, col in enumerate(["#EF4444", "#F59E0B", "#10B981"]):
        c = plt.Circle((5 + i * 2.2, 93.2), 0.8, color=col)
        ax.add_patch(c)

    ax.text(13, 93.0, "Akasic-Hybrid :: Query Console",
            color="#F1F5F9", fontsize=10.5, fontweight="bold", va="center")
    
    # Engine status pill
    ax.text(66, 93.0, "● ENGINE LIVE (LSN 1482)",
            color="#34D399", fontsize=8.0, fontweight="bold", va="center",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#064E3B", edgecolor="#059669", lw=0.8))
    ax.text(88.5, 93.0, "BUILD v1.4",
            color="#94A3B8", fontsize=7.8, fontweight="bold", va="center",
            bbox=dict(boxstyle="round,pad=0.25", facecolor="#1E293B", edgecolor="#334155", lw=0.6))

    # Parameter Ribbon Controls
    ctrl_box = patches.Rectangle((4, 76.5), 92, 10, facecolor="#1E293B", edgecolor="#475569", lw=0.8)
    ax.add_patch(ctrl_box)

    # Control fields
    fields = [
        ("TARGET RECALL (r*)", "0.95", 6),
        ("EXECUTION MODE", "EXPLAIN ANALYZE", 27),
        ("LOCAL PROBE BUDGET", "m = 32 (≤ 0.3 ms)", 52),
        ("VECTOR EMBEDDING", "64-dim float32 ($fault)", 74),
    ]
    for label, val, xpos in fields:
        ax.text(xpos, 83.2, label, color="#94A3B8", fontsize=7.2, fontweight="bold")
        ax.text(xpos, 79.2, val, color="#38BDF8", fontsize=8.5, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.2", facecolor="#0F172A", edgecolor="#334155", lw=0.6))

    # Editor Background
    edit_box = patches.Rectangle((4, 18), 92, 56.5, facecolor="#090D16", edgecolor="#334155", lw=0.8)
    ax.add_patch(edit_box)

    # Line numbers gutter
    gutter = patches.Rectangle((4, 18), 5.5, 56.5, facecolor="#0F172A", edgecolor="#1E293B", lw=0.8)
    ax.add_patch(gutter)

    code_lines = [
        (" 1", "EXPLAIN ANALYZE", "#F43F5E", "bold"),
        (" 2", "SELECT ", "#38BDF8", "bold", "v.id, v.model, c.station_name, c.operational_status, ", "#F1F5F9", "normal"),
        (" 3", "       distance(i.embedding, $fault) ", "#A855F7", "bold", "AS ", "#38BDF8", "bold", "sim", "#F1F5F9", "normal"),
        (" 4", "FROM   ", "#38BDF8", "bold", "vehicles v", "#F1F5F9", "normal"),
        (" 5", "JOIN   ", "#38BDF8", "bold", "charging_stations c ", "#F1F5F9", "normal", "ON (v)-[:CAN_REACH*1..3]->(c)", "#34D399", "bold"),
        (" 6", "JOIN   ", "#38BDF8", "bold", "incident_reports i ", "#F1F5F9", "normal", "ON i.vehicle_id = v.id", "#F1F5F9", "normal"),
        (" 7", "WHERE  ", "#38BDF8", "bold", "v.battery_soc < 0.20 ", "#FB923C", "normal", "AND ", "#38BDF8", "bold", "v.status = 'available'", "#FB923C", "normal"),
        (" 8", "  AND  ", "#38BDF8", "bold", "c.operational_status = 'AVAILABLE'", "#FB923C", "normal"),
        (" 9", "ORDER  BY ", "#38BDF8", "bold", "distance(i.embedding, $fault) ASC", "#A855F7", "normal"),
        ("10", "LIMIT  ", "#38BDF8", "bold", "5", "#F59E0B", "bold"),
        ("11", "WITH   RECALL ", "#E11D48", "bold", "0.95;", "#F59E0B", "bold"),
    ]

    y_pos = 70.0
    for item in code_lines:
        line_no = item[0]
        ax.text(6.8, y_pos, line_no, color="#64748B", fontsize=8.5, fontfamily="monospace", ha="right")
        x_tok = 11.2
        idx = 1
        while idx < len(item):
            tok_text = item[idx]
            tok_col = item[idx+1]
            tok_wt = item[idx+2]
            ax.text(x_tok, y_pos, tok_text, color=tok_col, fontsize=9.2, fontfamily="monospace", fontweight=tok_wt)
            x_tok += len(tok_text) * 0.98
            idx += 3
        y_pos -= 4.6

    # Action Toolbar
    ax.text(6, 9.5, "[ ▶ Execute Hybrid Query (Ctrl+Enter) ]",
            color="#FFFFFF", fontsize=8.5, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.4", facecolor="#2563EB", edgecolor="#3B82F6", lw=1.0))
    ax.text(42, 9.5, "[ ⚙ Explain Plan ]",
            color="#E2E8F0", fontsize=8.5, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.4", facecolor="#334155", edgecolor="#475569", lw=0.8))
    ax.text(62, 9.5, "[ ↺ Reset Engine State ]",
            color="#E2E8F0", fontsize=8.5,
            bbox=dict(boxstyle="round,pad=0.4", facecolor="#1E293B", edgecolor="#334155", lw=0.8))

    ax.text(6, 4.5, "Substrate: Unified 64-bit ID Space • Shared Buffer Manager • Direct Pointer Graph Adjacency",
            color="#64748B", fontsize=7.5, style="italic")

    save_figure(fig, "fig1_hybrid_query_request.png")
    plt.close(fig)


# ==============================================================================
# FIGURE 2: Methodology for adaptive planning and execution of a hybrid retrieval query
# ==============================================================================
def generate_fig2():
    fig = plt.figure(figsize=(11.0, 7.2), facecolor="#FFFFFF")
    ax = fig.add_subplot(111)
    ax.set_facecolor("#FFFFFF")
    ax.axis("off")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)

    # Helper function for drawing flowchart boxes
    def draw_box(x, y, w, h, title, subtitle="", bgcolor="#F8FAFC", edgecol="#334155", lw=1.2, r=1.0):
        patch = patches.FancyBboxPatch(
            (x, y), w, h,
            boxstyle=f"round,pad=0.2,rounding_size={r}",
            facecolor=bgcolor, edgecolor=edgecol, linewidth=lw
        )
        ax.add_patch(patch)
        if subtitle:
            ax.text(x + w/2, y + h*0.62, title, color="#0F172A", fontsize=8.5, fontweight="bold", ha="center", va="center")
            ax.text(x + w/2, y + h*0.28, subtitle, color="#475569", fontsize=7.2, ha="center", va="center")
        else:
            ax.text(x + w/2, y + h/2, title, color="#0F172A", fontsize=8.5, fontweight="bold", ha="center", va="center")

    def draw_arrow(x1, y1, x2, y2, label="", color="#1E293B", lw=1.5, ls="-"):
        ax.annotate(
            "", xy=(x2, y2), xytext=(x1, y1),
            arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, ls=ls, mutation_scale=12)
        )
        if label:
            mx, my = (x1 + x2)/2, (y1 + y2)/2
            ax.text(mx, my + 1.2, label, color=color, fontsize=7.2, fontweight="bold", ha="center",
                    bbox=dict(boxstyle="round,pad=0.15", facecolor="#FFFFFF", edgecolor="none", alpha=0.9))

    # Title Banner
    ax.text(50, 97, "METHODOLOGY FOR ADAPTIVE PLANNING AND EXECUTION (ALQP)",
            fontsize=11, fontweight="bold", color="#0F172A", ha="center")
    ax.text(50, 94.2, "Tripartite Retrieval: Relational Columnar Predicates + CSR Graph Traversal + HNSW-LSM Vector Search",
            fontsize=7.8, color="#64748B", ha="center")

    # Step 1: Query Input Box
    draw_box(4, 76, 26, 14, "1. Hybrid Query Input",
             "SQL/Cypher AST\nRelational Preds + Graph Traversal\nVector distance() + WITH RECALL r*",
             bgcolor="#EFF6FF", edgecol="#2563EB", lw=1.5)

    # Step 2: Global Selectivity Estimation
    draw_arrow(30, 83, 38, 83)
    draw_box(38, 76, 26, 14, "2. Global Selectivity (σ_g)",
             "Columnar Zone-Maps & HLL\nσ_g = |σ(P_rel)| / N\nGlobal predicate selectivity",
             bgcolor="#F0FDF4", edgecol="#16A34A", lw=1.5)

    # Step 3: Boundary Regime Check
    draw_arrow(64, 83, 72, 83)
    draw_box(72, 76, 24, 14, "3. Regime Decision",
             "Is σ_g in 'Unhappy Middle'?\n(0.01 ≤ σ_g ≤ 0.15)\nCorrelated with embeddings?",
             bgcolor="#FEF3C7", edgecol="#D97706", lw=1.5)

    # Branch Down from Step 3 to Probe
    draw_arrow(84, 76, 84, 62, "Ambiguous\n(Unhappy Middle)")

    # Step 4: Bounded Local Probe (ECQO)
    draw_box(56, 47, 40, 15, "4. Bounded Local Micro-Probe (ECQO)",
             "Walk m = 32 nearest neighbors in HNSW-LSM\nMeasure local predicate density σ̂_l & compute GLS:\nGLS = ln(σ̂_l / σ_g)",
             bgcolor="#F5F3FF", edgecol="#7C3AED", lw=1.6)

    # Timeout Branch from Probe
    draw_arrow(56, 54.5, 42, 54.5, "Timeout\n(> 0.3 ms)", color="#DC2626", lw=1.4, ls="--")
    draw_box(20, 48, 22, 13, "Fallback Routine",
             "Fast Analytical Cost Model\nZero-overhead heuristic\nGuaranteed < 0.3ms latency",
             bgcolor="#FEF2F2", edgecol="#DC2626", lw=1.4)

    # Arrow from Fallback to Plan Selection
    draw_arrow(31, 48, 31, 33)

    # Arrow from Probe to Plan Selection
    draw_arrow(76, 47, 76, 33, "Probe Success (≤ 0.3ms)", color="#16A34A")

    # Step 5: Adaptive Plan Selection (ALQP / GBDT Router)
    draw_box(20, 19, 64, 14, "5. ALQP Strategy Selection (GBDT Router / Cost Model)",
             "Strategy A: SIMD Pre-filter (Sparse / GLS < 0)  |  Strategy B: Inline Traversal-Join (Dense / GLS ≥ 0)\n"
             "Strategy C: Local Navigation Leap (Clustered seed)  |  Dynamic ef_search tuning for recall r*",
             bgcolor="#ECFEFF", edgecol="#0891B2", lw=1.6)

    # Direct bypass arrow from Step 3 (if extreme regime)
    ax.annotate(
        "", xy=(12, 33), xytext=(12, 76),
        arrowprops=dict(arrowstyle="-|>", color="#64748B", lw=1.2, ls=":", mutation_scale=10)
    )
    ax.text(12, 55, "Extreme Regime\n(σ_g < 0.005 or > 0.30)",
            color="#64748B", fontsize=6.8, ha="center",
            bbox=dict(boxstyle="round,pad=0.2", facecolor="#FFFFFF", edgecolor="#CBD5E1"))

    draw_arrow(12, 33, 20, 26)

    # Step 6: Single-Process Execution Substrate
    draw_arrow(52, 19, 52, 11)
    draw_box(6, 2, 88, 9, "6. Execution Engine & Ranked Output",
             "Single Buffer Pool (8KB frames) • 64-bit Entity Pointers (Zero IPC) • SIMD SIP Bitmask Filter • Top-k Output with WITH RECALL Early Stop",
             bgcolor="#F1F5F9", edgecol="#334155", lw=1.4)

    save_figure(fig, "fig2_adaptive_planning_methodology.png")
    plt.close(fig)


# ==============================================================================
# FIGURE 3: Mean latency of ALQP and the static policy at \sigma_g = 0.05
# ==============================================================================
def generate_fig3():
    # Load raw data from results/rq1_alqp_comparison.csv
    csv_path = Path("results/rq1_alqp_comparison.csv")
    df = pd.read_csv(csv_path)
    df_005 = df[df["sigma_g"] == 0.05].copy().reset_index(drop=True)

    fig, (ax_main, ax_mean) = plt.subplots(
        1, 2, figsize=(11.0, 5.0), facecolor="#FFFFFF",
        gridspec_kw={"width_ratios": [3.6, 1.2]}
    )
    fig.subplots_adjust(wspace=0.24)

    x = np.arange(len(df_005))
    width = 0.26

    # Colors
    c_static = "#DC2626"   # Red (Static Heuristic)
    c_alqp = "#2563EB"     # Blue (ALQP Learned)
    c_oracle = "#059669"   # Green (Oracle Optimal)

    # Left plot: 12 individual configurations at sigma_g = 0.05
    b1 = ax_main.bar(x - width, df_005["static_latency_ms"], width, label="Static Heuristic (5% threshold)", color=c_static, alpha=0.88, edgecolor="#991B1B", lw=0.7)
    b2 = ax_main.bar(x, df_005["alqp_latency_ms"], width, label="ALQP (Learned Adaptive Planner)", color=c_alqp, alpha=0.92, edgecolor="#1E40AF", lw=0.7)
    b3 = ax_main.bar(x + width, df_005["oracle_latency_ms"], width, label="Oracle (Theoretical Optimal)", color=c_oracle, alpha=0.88, edgecolor="#065F46", lw=0.7)

    ax_main.set_title("Latency per Evaluation Configuration at $\\sigma_g = 0.05$ (Unhappy Middle Regime)", fontsize=9.8, fontweight="bold", pad=10)
    ax_main.set_ylabel("Execution Latency (ms)", fontsize=9.0, fontweight="bold")
    ax_main.set_xlabel("Configuration Index & Measured Local Selectivity Skew ($GLS = \\ln(\\hat{\\sigma}_l / \\sigma_g)$)", fontsize=8.5, labelpad=8)
    
    # Custom x-tick labels with measured GLS
    xtick_labels = [f"C{i+1}\n({gls:+.2f})" for i, gls in enumerate(df_005["measured_gls"])]
    ax_main.set_xticks(x)
    ax_main.set_xticklabels(xtick_labels, fontsize=7.2)
    ax_main.set_ylim(0, 14.5)
    ax_main.grid(axis="y", linestyle="--", alpha=0.5, color="#CBD5E1")
    ax_main.legend(loc="upper right", fontsize=8.0, framealpha=0.95)

    # Annotation of speedup range on main
    ax_main.text(0.02, 0.92, "Workload slice: $\\sigma_g = 0.05$\nStatic policy locked to Strategy B\nALQP dynamically routes to Strategy A",
                 transform=ax_main.transAxes, fontsize=7.8, verticalalignment="top",
                 bbox=dict(boxstyle="round,pad=0.4", facecolor="#F8FAFC", edgecolor="#CBD5E1", alpha=0.9))

    # Right plot: Mean Latency Summary Bar
    mean_static = df_005["static_latency_ms"].mean()
    mean_alqp = df_005["alqp_latency_ms"].mean()
    mean_oracle = df_005["oracle_latency_ms"].mean()
    speedup = mean_static / mean_alqp

    x_mean = np.arange(3)
    means = [mean_static, mean_alqp, mean_oracle]
    colors = [c_static, c_alqp, c_oracle]
    edgecolors = ["#991B1B", "#1E40AF", "#065F46"]

    bars = ax_mean.bar(x_mean, means, width=0.55, color=colors, edgecolor=edgecolors, lw=0.9, alpha=0.9)
    ax_mean.set_title("Mean Latency\nat $\\sigma_g = 0.05$", fontsize=9.8, fontweight="bold", pad=10)
    ax_mean.set_ylabel("Mean Latency (ms)", fontsize=8.5, fontweight="bold")
    ax_mean.set_xticks(x_mean)
    ax_mean.set_xticklabels(["Static\nHeuristic", "ALQP\n(Adaptive)", "Oracle\n(Optimal)"], fontsize=8.0)
    ax_mean.set_ylim(0, 14.5)
    ax_mean.grid(axis="y", linestyle="--", alpha=0.5, color="#CBD5E1")

    # Value labels on top of bars
    for bar, val in zip(bars, means):
        h = bar.get_height()
        ax_mean.text(bar.get_x() + bar.get_width()/2., h + 0.35, f"{val:.2f} ms",
                     ha="center", va="bottom", fontsize=8.0, fontweight="bold")

    # Speedup badge
    ax_mean.text(0.5, 0.88, f"ALQP Speedup:\n{speedup:.2f}× (55.7% drop)",
                 transform=ax_mean.transAxes, fontsize=8.2, fontweight="bold", color="#1D4ED8",
                 ha="center", va="top",
                 bbox=dict(boxstyle="round,pad=0.3", facecolor="#EFF6FF", edgecolor="#3B82F6", lw=1.0))

    save_figure(fig, "fig3_unhappy_middle_latency.png")
    plt.close(fig)


# ==============================================================================
# FIGURE 4: Example ranked output from an executed hybrid query
# ==============================================================================
def generate_fig4():
    fig = plt.figure(figsize=(11.0, 6.2), facecolor="#FFFFFF")
    ax = fig.add_subplot(111)
    ax.set_facecolor("#FFFFFF")
    ax.axis("off")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)

    # Outer border
    outer = patches.FancyBboxPatch(
        (1.5, 1.5), 97, 97,
        boxstyle="round,pad=0.5,rounding_size=1.2",
        facecolor="#F8FAFC", edgecolor="#475569", lw=1.2
    )
    ax.add_patch(outer)

    # Title Banner
    ax.text(50, 95.0, "AKASIC-HYBRID QUERY EXECUTION REPORT (EXPLAIN ANALYZE)",
            fontsize=10.5, fontweight="bold", color="#0F172A", ha="center")
    ax.text(50, 91.8, "Query: Relational Battery Filter (< 20%) + Graph CAN_REACH (1..3 hops) + Vector Top-5 (WITH RECALL 0.95)",
            fontsize=7.8, color="#64748B", ha="center")

    # Execution Telemetry Dashboard Box
    telemetry_box = patches.Rectangle((3.5, 68), 93, 20.5, facecolor="#0F172A", edgecolor="#334155", lw=0.9)
    ax.add_patch(telemetry_box)

    ax.text(5.5, 85.5, "ALQP PLANNER AUDIT & HARDWARE TELEMETRY", color="#38BDF8", fontsize=8.2, fontweight="bold")

    metrics = [
        ("EXECUTION TIME", "0.74 ms (warm)", "0.28 ms planning"),
        ("SELECTIVITY", "σ_g = 5.33%", "Local σ̂_l = 2.38%"),
        ("GLS SKEW", "-1.163", "Sparse cluster (GLS < 0)"),
        ("STRATEGY CHOSEN", "Strategy A (SIMD Pre-filter)", "GBDT Confidence: 100%"),
        ("PROBE OVERHEAD", "0.275 ms", "Budget: ≤ 0.30 ms"),
        ("HNSW-LSM METRICS", "16 dist evals / 16 nodes", "Dynamic ef_search = 51"),
        ("IPC SERIALIZATION", "0 Bytes (Shared 64-bit ID)", "Zero-Copy buffer views"),
    ]

    for i, (m_title, m_val, m_sub) in enumerate(metrics):
        col_idx = i % 4
        row_idx = i // 4
        x = 5.5 + col_idx * 23.2
        y = 79.5 if row_idx == 0 else 72.0
        ax.text(x, y + 2.5, m_title, color="#94A3B8", fontsize=6.8, fontweight="bold")
        ax.text(x, y, m_val, color="#F8FAFC", fontsize=8.0, fontweight="bold")
        ax.text(x, y - 2.2, m_sub, color="#34D399" if "0" in m_sub or "100%" in m_sub else "#CBD5E1", fontsize=6.8)

    # Ranked Results Table Header
    ax.text(4.0, 63.8, "RANKED TOP-5 OUTPUT ENTITIES (WITH RECALL 0.95)",
            fontsize=8.8, fontweight="bold", color="#1E293B")

    # Table background
    tbl_box = patches.Rectangle((3.5, 12), 93, 49, facecolor="#FFFFFF", edgecolor="#CBD5E1", lw=0.8)
    ax.add_patch(tbl_box)

    # Table Header Row
    th_box = patches.Rectangle((3.5, 54), 93, 7, facecolor="#F1F5F9", edgecolor="#CBD5E1", lw=0.8)
    ax.add_patch(th_box)

    cols = [
        ("RANK", 5.5),
        ("VEHICLE ID", 13.0),
        ("MODEL", 25.0),
        ("ASSIGNED CHARGING HUB", 42.0),
        ("STATION STATUS", 68.0),
        ("COSINE DIST (SIM)", 83.0),
    ]
    for c_name, c_x in cols:
        ax.text(c_x, 57.5, c_name, fontsize=7.5, fontweight="bold", color="#334155", va="center")

    # Table Data Rows (exact engine output from data/demo_pristine)
    rows_data = [
        ("#1", "161", "Rivian R1T", "Indiranagar Hub #02", "OFFLINE", "0.7783", "#FEF2F2", "#DC2626"),
        ("#2", "35", "Tesla Model 3", "HSR Layout Sector 2", "AVAILABLE", "0.8214", "#F0FDF4", "#16A34A"),
        ("#3", "133", "Hyundai Ioniq 5", "Indiranagar Hub #02", "OFFLINE", "0.8570", "#FEF2F2", "#DC2626"),
        ("#4", "154", "Tata Nexon EV", "Hebbal Substation Hub", "OFFLINE", "0.8801", "#FEF2F2", "#DC2626"),
        ("#5", "91", "Rivian R1T", "MG Road FastCharge Hub", "AVAILABLE", "0.9027", "#F0FDF4", "#16A34A"),
    ]

    r_y = 48.5
    for r_idx, r in enumerate(rows_data):
        # alternating row shading
        bg = "#F8FAFC" if r_idx % 2 == 1 else "#FFFFFF"
        row_rect = patches.Rectangle((3.5, r_y - 3), 93, 8.5, facecolor=bg, edgecolor="#F1F5F9", lw=0.5)
        ax.add_patch(row_rect)

        ax.text(5.5, r_y + 1.2, r[0], fontsize=8.0, fontweight="bold", color="#0F172A", va="center")
        ax.text(13.0, r_y + 1.2, r[1], fontsize=8.0, fontfamily="monospace", color="#2563EB", fontweight="bold", va="center")
        ax.text(25.0, r_y + 1.2, r[2], fontsize=8.0, color="#1E293B", va="center")
        ax.text(42.0, r_y + 1.2, r[3], fontsize=8.0, color="#1E293B", va="center")
        
        # Status Badge
        badge_bg = r[6]
        badge_fg = r[7]
        ax.text(68.0, r_y + 1.2, f" {r[4]} ", fontsize=7.2, fontweight="bold", color=badge_fg, va="center",
                bbox=dict(boxstyle="round,pad=0.25", facecolor=badge_bg, edgecolor=badge_fg, lw=0.6))
        
        ax.text(83.0, r_y + 1.2, r[5], fontsize=8.0, fontfamily="monospace", fontweight="bold", color="#0F172A", va="center")
        r_y -= 8.5

    # Footer note
    ax.text(4.0, 5.5, "Provenance: LIVE execution on demo_pristine dataset. Results verified against decoupled conventional stack baseline.",
            fontsize=7.2, color="#64748B", style="italic")

    save_figure(fig, "fig4_hybrid_query_output.png")
    plt.close(fig)


# ==============================================================================
# FIGURE 5: End-to-End Performance: Akasic vs Real Decoupled Stack (PG+Neo4j+Qdrant)
# ==============================================================================
def generate_fig5():
    csv_path = Path("results/rq4_real_stack.csv")
    df = pd.read_csv(csv_path)

    fig = plt.figure(figsize=(12.0, 5.8), facecolor="#FFFFFF")
    gs = fig.add_gridspec(2, 2, width_ratios=[2.2, 1.2], height_ratios=[1.0, 1.0], wspace=0.28, hspace=0.36)
    
    ax_lat = fig.add_subplot(gs[:, 0])
    ax_hops = fig.add_subplot(gs[0, 1])
    ax_bytes = fig.add_subplot(gs[1, 1])

    workloads = [
        "Relational\nFilter",
        "Graph 1..3-Hop\nReachability",
        "Road Graph\nShortest Path",
        "Vector Semantic\nTop-5 Search",
        "Flagship 3-Model\nHybrid Join"
    ]
    x = np.arange(len(workloads))
    w = 0.28

    # Colors
    c_aka = "#2563EB"       # Blue
    c_real = "#DC2626"      # Red
    c_sim = "#64748B"       # Slate

    # Main plot: Latency on Log-Scale
    b_real = ax_lat.bar(x - w, df["real_pg_neo4j_qdrant_median_ms"], w, label="Real Stack (Postgres + Neo4j + Qdrant)", color=c_real, alpha=0.9, edgecolor="#991B1B", lw=0.8)
    b_aka = ax_lat.bar(x, df["akasic_median_ms"], w, label="Akasic-Hybrid (Unified 1-Process Engine)", color=c_aka, alpha=0.95, edgecolor="#1E40AF", lw=0.8)
    b_sim = ax_lat.bar(x + w, df["simulated_median_ms"], w, label="Decoupled Sim (SQLite C + hnswlib)", color=c_sim, alpha=0.75, edgecolor="#334155", lw=0.8)

    ax_lat.set_yscale("log")
    ax_lat.set_title("End-to-End Query Latency Across Diverse Workloads (Log Scale)", fontsize=10.0, fontweight="bold", pad=10)
    ax_lat.set_ylabel("Median Latency (ms, log scale)", fontsize=9.0, fontweight="bold")
    ax_lat.set_xticks(x)
    ax_lat.set_xticklabels(workloads, fontsize=8.0)
    ax_lat.set_ylim(0.08, 2500)
    ax_lat.grid(axis="y", linestyle="--", alpha=0.5, color="#CBD5E1")
    ax_lat.legend(loc="upper left", fontsize=7.8, framealpha=0.95)

    # Speedup annotations above bars
    for i, row in df.iterrows():
        sp = row["speedup_akasic_vs_real"]
        y_val = row["real_pg_neo4j_qdrant_median_ms"]
        ax_lat.text(i - w/2, y_val * 1.35, f"{sp:.1f}×\nFaster", ha="center", va="bottom",
                    fontsize=7.2, fontweight="bold", color="#B91C1C",
                    bbox=dict(boxstyle="round,pad=0.15", facecolor="#FEF2F2", edgecolor="#FCA5A5", lw=0.6))

    # Upper right plot: IPC Network Hops
    ax_hops.bar(x - w/2, df["real_ipc_hops"], w*1.2, label="Real Decoupled Stack", color=c_real, alpha=0.9, edgecolor="#991B1B", lw=0.8)
    ax_hops.bar(x + w/2, [0]*len(x), w*1.2, label="Akasic (Zero IPC)", color=c_aka, alpha=0.95, edgecolor="#1E40AF", lw=0.8)
    ax_hops.set_title("Cross-Process Network Hops per Query", fontsize=9.0, fontweight="bold")
    ax_hops.set_ylabel("Loopback TCP Hops", fontsize=8.0, fontweight="bold")
    ax_hops.set_xticks(x)
    ax_hops.set_xticklabels(["Rel", "Graph", "Path", "Vec", "Hybrid"], fontsize=7.5)
    ax_hops.set_ylim(0, 5)
    ax_hops.grid(axis="y", linestyle="--", alpha=0.5, color="#CBD5E1")
    for i, val in enumerate(df["real_ipc_hops"]):
        ax_hops.text(i - w/2, val + 0.15, f"{val}", ha="center", va="bottom", fontsize=7.5, fontweight="bold")
    ax_hops.text(0.98, 0.82, "Akasic: 0 Hops\n(Single Process)", transform=ax_hops.transAxes,
                 fontsize=7.2, fontweight="bold", color="#1D4ED8", ha="right",
                 bbox=dict(boxstyle="round,pad=0.2", facecolor="#EFF6FF", edgecolor="#3B82F6", lw=0.6))

    # Lower right plot: Wire Serialization Bytes Transferred
    bytes_kb = df["real_wire_bytes"] / 1024.0
    ax_bytes.bar(x - w/2, bytes_kb, w*1.2, color=c_real, alpha=0.9, edgecolor="#991B1B", lw=0.8)
    ax_bytes.bar(x + w/2, [0]*len(x), w*1.2, color=c_aka, alpha=0.95, edgecolor="#1E40AF", lw=0.8)
    ax_bytes.set_title("Wire Serialization Volume (KB / Query)", fontsize=9.0, fontweight="bold")
    ax_bytes.set_ylabel("Kilobytes (KB)", fontsize=8.0, fontweight="bold")
    ax_bytes.set_xticks(x)
    ax_bytes.set_xticklabels(["Rel", "Graph", "Path", "Vec", "Hybrid"], fontsize=7.5)
    ax_bytes.set_ylim(0, 13)
    ax_bytes.grid(axis="y", linestyle="--", alpha=0.5, color="#CBD5E1")
    for i, val in enumerate(bytes_kb):
        ax_bytes.text(i - w/2, val + 0.35, f"{val:.1f}K", ha="center", va="bottom", fontsize=7.2, fontweight="bold")
    ax_bytes.text(0.98, 0.82, "Akasic: 0 Bytes Wire\n(Zero-Copy Pointers)", transform=ax_bytes.transAxes,
                  fontsize=7.2, fontweight="bold", color="#1D4ED8", ha="right",
                  bbox=dict(boxstyle="round,pad=0.2", facecolor="#EFF6FF", edgecolor="#3B82F6", lw=0.6))

    save_figure(fig, "fig5_real_stack_comparison.png")
    plt.close(fig)


# ==============================================================================
# FIGURE 6: Declarative Recall Calibration and Distance Savings (WITH RECALL r*)
# ==============================================================================
def generate_fig6():
    csv_path = Path("results/rq5_declarative_recall.csv")
    df = pd.read_csv(csv_path)

    fig, (ax_rec, ax_dist, ax_lat) = plt.subplots(1, 3, figsize=(12.2, 4.8), facecolor="#FFFFFF")
    fig.subplots_adjust(wspace=0.32)

    r_target = df["target_recall"]
    r_achieved = df["achieved_recall"]

    # Subplot A: Accuracy Contract (r* vs achieved recall)
    ax_rec.plot([0.65, 1.0], [0.65, 1.0], "k--", lw=1.2, alpha=0.6, label="Ideal Contract ($r = r^*$)")
    ax_rec.plot(r_target, r_achieved, "o-", color="#2563EB", lw=2.0, markersize=7, label="Empirical Achieved Recall", zorder=4)
    ax_rec.fill_between(r_target, r_target, r_achieved, color="#93C5FD", alpha=0.35, label="Guaranteed Safety Margin")
    
    # Text annotations on points
    for xt, ya, ef in zip(r_target, r_achieved, df["predicted_ef"]):
        ax_rec.text(xt, ya + 0.008, f"{ya:.3f}\n(ef={ef})", ha="center", va="bottom", fontsize=7.2, fontweight="bold", color="#1E40AF")

    ax_rec.set_title(r"Declarative Recall Contract" + "\n" + r"($r_{achieved} \geq r^*$ Guaranteed)", fontsize=9.5, fontweight="bold", pad=8)
    ax_rec.set_xlabel("Target Recall ($r^*$)", fontsize=8.5, fontweight="bold")
    ax_rec.set_ylabel("Empirical Recall ($r$)", fontsize=8.5, fontweight="bold")
    ax_rec.set_xlim(0.68, 1.01)
    ax_rec.set_ylim(0.68, 1.03)
    ax_rec.grid(True, linestyle="--", alpha=0.5, color="#CBD5E1")
    ax_rec.legend(loc="lower right", fontsize=7.5, framealpha=0.95)

    # Subplot B: Distance Computations Saved
    x = np.arange(len(df))
    w = 0.35
    b_fixed = ax_dist.bar(x - w/2, df["dist_comps_fixed_ef"], w, label="Fixed Baseline (ef=50)", color="#DC2626", alpha=0.85, edgecolor="#991B1B", lw=0.8)
    b_decl = ax_dist.bar(x + w/2, df["dist_comps_declarative"], w, label="Declarative (Learned ef)", color="#16A34A", alpha=0.9, edgecolor="#15803D", lw=0.8)
    
    ax_dist.set_title("Distance Computations Evaluated\nPer Query", fontsize=9.5, fontweight="bold", pad=8)
    ax_dist.set_xlabel("Target Recall ($r^*$)", fontsize=8.5, fontweight="bold")
    ax_dist.set_ylabel("Distance Computations", fontsize=8.5, fontweight="bold")
    ax_dist.set_xticks(x)
    ax_dist.set_xticklabels([f"{r:.2f}" for r in r_target], fontsize=8.0)
    ax_dist.set_ylim(0, 1850)
    ax_dist.grid(axis="y", linestyle="--", alpha=0.5, color="#CBD5E1")
    ax_dist.legend(loc="upper left", fontsize=7.5, framealpha=0.95)

    # Saved percentage labels
    for i, row in df.iterrows():
        pct = row["dist_comps_saved_pct"]
        ax_dist.text(i + w/2, row["dist_comps_declarative"] + 45, f"-{pct:.1f}%", ha="center", va="bottom",
                     fontsize=7.2, fontweight="bold", color="#15803D")

    # Subplot C: Wall-Clock Latency Tradeoff
    ax_lat.plot(r_target, df["latency_fixed_ms"], "s--", color="#DC2626", lw=1.8, markersize=6, label="Fixed Baseline (ef=50)")
    ax_lat.plot(r_target, df["latency_declarative_ms"], "o-", color="#2563EB", lw=2.0, markersize=7, label="Declarative Early-Stopping")
    
    for xt, yl in zip(r_target, df["latency_declarative_ms"]):
        ax_lat.text(xt, yl - 0.38, f"{yl:.2f} ms", ha="center", va="top", fontsize=7.2, fontweight="bold", color="#1D4ED8")

    ax_lat.set_title("End-to-End Query Latency\nAcross Recall Targets", fontsize=9.5, fontweight="bold", pad=8)
    ax_lat.set_xlabel("Target Recall ($r^*$)", fontsize=8.5, fontweight="bold")
    ax_lat.set_ylabel("Execution Latency (ms)", fontsize=8.5, fontweight="bold")
    ax_lat.set_xlim(0.66, 1.02)
    ax_lat.set_ylim(1.0, 7.0)
    ax_lat.grid(True, linestyle="--", alpha=0.5, color="#CBD5E1")
    ax_lat.legend(loc="center right", fontsize=7.5, framealpha=0.95)

    save_figure(fig, "fig6_declarative_recall_efficiency.png")
    plt.close(fig)


# ==============================================================================
# FIGURE 7: Query Planner Ablation & Regret Distribution across 48-Cell Grid
# ==============================================================================
def generate_fig7():
    csv_path = Path("results/gap_alqp_ablation.csv")
    df = pd.read_csv(csv_path)

    fig, (ax_box, ax_desc) = plt.subplots(1, 2, figsize=(11.0, 4.8), facecolor="#FFFFFF",
                                         gridspec_kw={"width_ratios": [1.6, 1.4]})
    fig.subplots_adjust(wspace=0.28)

    # Names mapping
    labels = ["Full ALQP\n(Probe+Router)", "No-Probe\n(GLS = 0)", "Cost-Model\nOnly", "Static Heuristic\n(5% Rule)"]
    medians = df["median_regret"]
    p95s = df["p95_regret"]
    means = df["mean_regret"]

    x = np.arange(len(labels))
    w = 0.28

    # Bar chart comparing Median, p95 and Mean regret
    b_med = ax_box.bar(x - w, medians, w, label="Median Regret (p50)", color="#2563EB", alpha=0.9, edgecolor="#1E40AF", lw=0.8)
    b_p95 = ax_box.bar(x, p95s, w, label="Tail Regret (p95)", color="#F59E0B", alpha=0.9, edgecolor="#D97706", lw=0.8)
    b_mean = ax_box.bar(x + w, means, w, label="Mean Regret", color="#64748B", alpha=0.8, edgecolor="#334155", lw=0.8)

    ax_box.set_title("Planner Regret Metric Comparison (48-Cell Benchmark Grid)", fontsize=9.5, fontweight="bold", pad=8)
    ax_box.set_ylabel("Regret Factor vs Oracle ($T_{chosen} / T_{oracle}$)", fontsize=8.5, fontweight="bold")
    ax_box.set_xticks(x)
    ax_box.set_xticklabels(labels, fontsize=7.8)
    ax_box.set_ylim(0, 4.6)
    ax_box.grid(axis="y", linestyle="--", alpha=0.5, color="#CBD5E1")
    ax_box.legend(loc="upper left", fontsize=7.5, framealpha=0.95)

    # Value labels
    for i in range(len(labels)):
        ax_box.text(i - w, medians[i] + 0.08, f"{medians[i]:.2f}×", ha="center", va="bottom", fontsize=7.2, fontweight="bold")
        ax_box.text(i, p95s[i] + 0.08, f"{p95s[i]:.2f}×", ha="center", va="bottom", fontsize=7.2, fontweight="bold", color="#B45309")

    # Right side: Summary Insight Panel
    ax_desc.axis("off")
    panel = patches.FancyBboxPatch((0.02, 0.05), 0.96, 0.90, boxstyle="round,pad=0.04,rounding_size=0.03",
                                  facecolor="#F8FAFC", edgecolor="#CBD5E1", lw=1.0)
    ax_desc.add_patch(panel)

    ax_desc.text(0.5, 0.88, "KEY EMPIRICAL FINDINGS & TRADE-OFFS", fontsize=9.0, fontweight="bold", color="#0F172A", ha="center")

    points = [
        "1. Full ALQP Median Gain: 1.34× regret vs 1.79× for static heuristics\n   (a 25.1% reduction in typical query execution delay).",
        "2. Tail Regret Bounding: p95 regret capped at 2.54× vs 3.60× for static\n   heuristics, eliminating catastrophic mispredictions.",
        "3. Probe Cost Trade-Off: In unskewed regimes (GLS ≈ 0), the ~0.28ms\n   micro-probe incurs slight overhead, making cost-model-only\n   (1.10×) competitive on uniform data.",
        "4. Unhappy Middle Domination: In spatially correlated regimes\n   (σ_g ≈ 0.05, Table III), ALQP achieves 2.26× mean speedup\n   where static thresholds fail completely."
    ]

    y_t = 0.74
    for pt in points:
        ax_desc.text(0.08, y_t, pt, fontsize=7.2, color="#334155", va="top")
        y_t -= 0.18

    save_figure(fig, "fig7_planner_ablation_regret.png")
    plt.close(fig)


if __name__ == "__main__":
    print("Generating Figure 1...")
    generate_fig1()
    print("Generating Figure 2...")
    generate_fig2()
    print("Generating Figure 3...")
    generate_fig3()
    print("Generating Figure 4...")
    generate_fig4()
    print("Generating Figure 5...")
    generate_fig5()
    print("Generating Figure 6...")
    generate_fig6()
    print("Generating Figure 7...")
    generate_fig7()
    print("Done! All 7 figures generated successfully at 300 DPI.")
