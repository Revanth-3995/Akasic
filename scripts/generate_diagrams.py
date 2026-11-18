"""
Architectural and ER Diagram Generator for Akasic-Hybrid.
Renders clean, publication-grade PNG diagrams in docs/figures/ using Matplotlib.
"""

from __future__ import annotations
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

OUT_DIR = Path("docs/figures")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def draw_architecture_diagram():
    fig, ax = plt.subplots(figsize=(13, 10))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    # Background color & Title
    fig.patch.set_facecolor("#f8f9fa")
    ax.set_facecolor("#f8f9fa")

    ax.text(
        50, 96, "Akasic-Hybrid Unified System Architecture",
        ha="center", va="center", fontsize=18, fontweight="bold", color="#1a252f"
    )
    ax.text(
        50, 93, "Native Vector-Relational-Graph Engine with Adaptive Learned Query Planner (ALQP)",
        ha="center", va="center", fontsize=11, color="#555555"
    )

    layers = [
        # (title, color, y_start, height, sub_boxes)
        (
            "Client & API Layer",
            "#e8f4f8", 81, 9,
            [
                ("Python DBAPI (akasic.connect)", 5, 20),
                ("Interactive CLI REPL", 28, 20),
                ("FastAPI REST Server (/v1/query)", 51, 20),
                ("8-Tab Offline Dashboard (HTML5/SVG)", 74, 21),
            ],
        ),
        (
            "Unified Query Layer & ALQP Optimizer",
            "#eef7ea", 58, 20,
            [
                ("Hybrid SQL/Cypher Parser\n(AST & Grammar)", 5, 20),
                ("Catalog & Binder\n(64-bit Entity Resolution)", 28, 20),
                ("Analytical Cost Model\n(Hardware Calibrated c_scan, c_dist)", 51, 20),
                ("ECQO Online Micro-Prober\n(Beta Prior & Momentum)", 74, 21),
                ("GBDT Strategy Router\n(< 2ms Sub-Decision Routing)", 28, 20),
                ("Declarative Recall Predictor\n(Adaptive Early Stop efSearch)", 51, 20),
                ("Telemetry & EXPLAIN ANALYZE\n(Divergence Logging)", 74, 21),
            ],
        ),
        (
            "Vectorized Execution Engine (Factorized Traversal-Join)",
            "#fdf6e7", 37, 18,
            [
                ("Vectorized Operator Pipeline\n(Scan, Filter, HashJoin, TopK)", 5, 27),
                ("Worst-Case Optimal (WCO) Join\n(Leapfrog Triejoin O(|E|^1.5))", 35, 29),
                ("Sideways Information Passing (SIP)\n(Candidate Bitmask Filters)", 67, 28),
                ("Factorized Tree Representation (Zero-Copy Cartesian Elimination)", 5, 90),
            ],
        ),
        (
            "Tripartite Storage Substrate (Shared Entity ID Space)",
            "#fbeeed", 19, 15,
            [
                ("Relational Columnar Store\n(Row Groups, Zone Maps, RLE)", 5, 28),
                ("Graph Property Store\n(Forward/Backward CSR + Delta)", 36, 28),
                ("Vector Storage Engine\n(HNSW-LSM Tree + Compactor)", 67, 28),
            ],
        ),
        (
            "Unified Kernel Foundation",
            "#ede7f6", 3, 13,
            [
                ("Unified 8KB Page Buffer Pool (Clock-Sweep Eviction & Direct np.frombuffer Zero-Copy)", 5, 43),
                ("Shared Write-Ahead Log (Single LSN Stream & CRC32 Idempotent Crash Recovery)", 51, 44),
            ],
        ),
    ]

    for title, bg_color, y, h, sub_boxes in layers:
        # Layer bounding box
        rect = patches.FancyBboxPatch(
            (3, y), 94, h,
            boxstyle="round,pad=0.5",
            facecolor=bg_color,
            edgecolor="#bdc3c7",
            linewidth=1.5,
        )
        ax.add_patch(rect)
        ax.text(5, y + h - 2.0, title, fontsize=11, fontweight="bold", color="#2c3e50")

        # Sub boxes
        sub_y = y + 1.2
        sub_h = h - 3.8
        for b_name, b_x, b_w in sub_boxes:
            b_rect = patches.FancyBboxPatch(
                (b_x, sub_y),
                b_w, sub_h,
                boxstyle="round,pad=0.3",
                facecolor="#ffffff",
                edgecolor="#7f8c8d",
                linewidth=1,
            )
            ax.add_patch(b_rect)
            ax.text(
                b_x + b_w / 2, sub_y + sub_h / 2, b_name,
                ha="center", va="center", fontsize=8.5, color="#34495e"
            )

    plt.tight_layout()
    out = OUT_DIR / "architecture.png"
    plt.savefig(out, dpi=300, facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close()
    print(f"Generated {out}")


def draw_er_diagram():
    fig, ax = plt.subplots(figsize=(14, 9))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    fig.patch.set_facecolor("#ffffff")
    ax.set_facecolor("#ffffff")

    ax.text(
        50, 96, "Akasic-Hybrid Relational-Graph Entity Schema (3NF/BCNF)",
        ha="center", va="center", fontsize=16, fontweight="bold", color="#1a252f"
    )
    ax.text(
        50, 93, "Unified 64-bit Entity Model with ISA Specialization and Foreign Key Adjacency",
        ha="center", va="center", fontsize=10, color="#666666"
    )

    # Root Entity
    root = patches.FancyBboxPatch(
        (38, 77), 24, 11, boxstyle="round,pad=0.4",
        facecolor="#ffeaa7", edgecolor="#d63031", linewidth=2
    )
    ax.add_patch(root)
    ax.text(50, 85, "entities (ISA Identity Root)", ha="center", fontsize=10, fontweight="bold")
    ax.text(50, 80.5, "PK: id (entity_id_t)\nentity_type, created_at, status", ha="center", fontsize=8)

    # Entity Subtypes
    subtypes = [
        ("vehicles", 6, 56, 18, 14, "PK: id (FK entities.id)\nmodel, battery_kwh\nbattery_soc, status\nroad_node_id (FK)"),
        ("road_nodes", 28, 56, 18, 14, "PK: id (FK entities.id)\nlatitude, longitude\nelevation_m, zone_name\nis_intersection"),
        ("charging_stations", 50, 56, 20, 14, "PK: id (FK entities.id)\nstation_name, max_power_kw\nnum_ports, operational_status\nroad_node_id, transformer_id"),
        ("dist_transformers", 74, 56, 20, 14, "PK: id (FK entities.id)\nrated_capacity_kva\nvoltage_kv, load_margin_pct\nsubstation_id (FK)"),
    ]

    for name, x, y, w, h, details in subtypes:
        p = patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.4",
            facecolor="#dfe6e9", edgecolor="#2d3436", linewidth=1.2
        )
        ax.add_patch(p)
        ax.text(x + w/2, y + h - 2.5, name, ha="center", fontsize=9.5, fontweight="bold")
        ax.text(x + w/2, y + (h - 3)/2, details, ha="center", va="center", fontsize=7.5)

        # Draw line from root
        ax.plot([50, x + w/2], [77, y + h], "k-", linewidth=1.2)

    # Secondary & Temporal Relations
    secondaries = [
        ("charging_points", 50, 32, 20, 12, "PK: id (FK entities.id)\nstation_id (FK)\nconnector_type, power_kw\ncurrent_session_id"),
        ("vehicle_telemetry", 6, 32, 18, 12, "PK: id\nvehicle_id (FK)\ntimestamp, battery_temp_c\nvoltage_v, current_a, soc"),
        ("incident_reports", 6, 8, 22, 14, "PK: id (FK entities.id)\nvehicle_id (FK), timestamp\nseverity, fault_code\nnarrative, embedding (vec[32])"),
        ("road_segments (CSR)", 28, 32, 18, 12, "Edge Table\nsrc_node_id (FK)\ndst_node_id (FK)\nlength_km, speed_limit_kmh"),
        ("transformer_load_log", 74, 32, 20, 12, "Time-Series Patch\nPK: id\ntransformer_id (FK)\ntimestamp, active_power_kw\nload_margin_pct"),
    ]

    for name, x, y, w, h, details in secondaries:
        p = patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.4",
            facecolor="#e8f8f5", edgecolor="#16a085", linewidth=1.2
        )
        ax.add_patch(p)
        ax.text(x + w/2, y + h - 2.5, name, ha="center", fontsize=9.5, fontweight="bold")
        ax.text(x + w/2, y + (h - 3)/2, details, ha="center", va="center", fontsize=7.5)

    # Connections
    ax.plot([15, 15], [56, 44], "b--", linewidth=1)
    ax.plot([15, 15], [32, 22], "b--", linewidth=1)
    ax.plot([37, 37], [56, 44], "g--", linewidth=1)
    ax.plot([60, 60], [56, 44], "m--", linewidth=1)
    ax.plot([84, 84], [56, 44], "c--", linewidth=1)

    plt.tight_layout()
    out = OUT_DIR / "er_diagram.png"
    plt.savefig(out, dpi=300, facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close()
    print(f"Generated {out}")


if __name__ == "__main__":
    draw_architecture_diagram()
    draw_er_diagram()
