"""
Generate editable Mermaid (.mmd) definitions and clean publication-ready PNGs
for all required Phase 6 diagrams inside AKASIC_PHASE_6/diagrams/.
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

DIAG_DIR = Path("AKASIC_PHASE_6/diagrams")
DIAG_DIR.mkdir(parents=True, exist_ok=True)


MERMAID_DEFS = {
    "01_conceptual_er_chen.mmd": """erDiagram
    REGIONS ||--o{ ROAD_NODES : contains
    REGIONS ||--o{ FLEETS : operates_in
    REGIONS ||--o{ WEATHER_EVENTS : experiences
    ROAD_NODES ||--o{ ROAD_NODES : road_edges_directed
    ROAD_NODES ||--o{ VEHICLES : located_near
    ROAD_NODES ||--o{ CHARGING_STATIONS : hosts
    FLEETS ||--o{ VEHICLES : owns
    VEHICLES ||--o{ TELEMETRY_READINGS : emits
    VEHICLES ||--o{ INCIDENT_REPORTS : logs
    VEHICLES ||--o{ MAINTENANCE_REPORTS : subject_of
    CHARGING_STATIONS ||--o{ MAINTENANCE_REPORTS : serviced_at
    WEATHER_EVENTS ||--o{ MAINTENANCE_REPORTS : occurred_during
    VEHICLES }o--o{ CHARGING_STATIONS : CAN_REACH
""",
    "02_physical_er.mmd": """erDiagram
    regions {
        INT64 id PK
        STRING name
        STRING boundary_geojson
        STRING zone_type
    }
    road_nodes {
        INT64 id PK
        FLOAT64 latitude
        FLOAT64 longitude
        STRING pos_enc_3d
        INT64 region_id "Logical -> regions.id"
    }
    fleets {
        INT64 id PK
        STRING name
        STRING operator
        INT64 region_id "Logical -> regions.id"
    }
    vehicles {
        INT64 id PK
        STRING vin
        STRING model
        STRING status
        FLOAT32 battery_soc
        FLOAT32 battery_health_pct
        INT64 fleet_id "Logical -> fleets.id"
        INT64 road_node_id "Logical -> road_nodes.id"
        FLOAT64 latitude
        FLOAT64 longitude
        VECTOR_64 embedding "vehicle_embeddings (HNSW cosine)"
    }
    charging_stations {
        INT64 id PK
        STRING name
        STRING station_name
        FLOAT32 capacity_kw
        STRING operational_status
        BOOL is_emergency_hub
        INT64 node_id "Logical -> road_nodes.id"
        FLOAT64 latitude
        FLOAT64 longitude
    }
    weather_events {
        INT64 id PK
        STRING event_type
        INT32 severity
        INT64 start_ts
        INT64 end_ts
        INT64 region_id "Logical -> regions.id"
    }
    telemetry_readings {
        INT64 id PK
        INT64 ts
        FLOAT32 soc_pct
        FLOAT32 velocity_kmh
        FLOAT32 battery_temp_c
        INT64 vehicle_id "Logical -> vehicles.id"
    }
    incident_reports {
        INT64 id PK
        INT64 vehicle_id "Logical -> vehicles.id"
        STRING fault_code
        STRING narrative
        VECTOR_64 embedding "incident_reports_embedding (HNSW cosine)"
    }
    maintenance_reports {
        INT64 id PK
        STRING report_text
        INT64 vehicle_id "Logical -> vehicles.id"
        INT64 station_id "Logical -> charging_stations.id"
        INT64 weather_event_id "Logical -> weather_events.id"
        VECTOR_64 embedding "report_embeddings (HNSW cosine)"
    }
    road_edges_CSR {
        INT64 id PK
        INT64 src "road_nodes.id"
        INT64 dst "road_nodes.id"
        FLOAT32 length_m
        INT32 speed_limit_kmh
    }
    CAN_REACH_CSR {
        INT64 id PK
        INT64 src "vehicles.id"
        INT64 dst "charging_stations.id"
        INT32 hops
        FLOAT32 energy_cost
    }
""",
    "03_dfd_level0.mmd": """flowchart LR
    U["Interactive User / API Client"] -->|Query, Params, Txn Cmd| P0(("0. Akasic-Hybrid Engine"))
    I["Workload Importer / Seed Generator"] -->|DDL, Batch Rows, CSR Edges| P0
    T["Offline Benchmark / Trainer"] -->|Training Config & Queries| P0
    P0 -->|Rows, Plan Telemetry, Status| U
    P0 -->|Load Counts & Catalog| I
    P0 -->|Metrics & Model Artifacts| T
""",
    "04_dfd_level1.mmd": """flowchart TD
    U["User / API Client"] -->|SQL+Cypher+Vector Query| P1["1. Parser & Semantic Binder"]
    P1 -->|Validated AST + Bound Refs| P2["2. Adaptive Query Planner (v1 / v2)"]
    P2 -->|Physical Plan (A/B/C) + ef| P3["3. Multi-Model Execution Engine"]
    D1[(Catalog & Schema Store)] <--> P1
    D2[(Columnar Relational + 8KB Buffer Pool)] <--> P3
    D3[(CSR Graph + EdgeDeltaBuffer)] <--> P3
    D4[(HNSW-LSM MemTable & Segments)] <--> P3
    P2 <-->|Micro-Probe Samples| D4
    P2 <-->|Candidate Offsets| D2
    U -->|BEGIN / COMMIT / ROLLBACK / DML| P4["4. Txn, MVCC & Lock Coordinator"]
    P4 <-->|Write/Ref Sets & Commit TS| P3
    P4 -->|Log Records| P5["5. WAL & Crash Recovery Manager"]
    P5 <--> D5[(WAL File & Checkpoints)]
    P3 -->|Rows & Timing| P6["6. Result & Telemetry Formatter"]
    P6 -->|JSON / UI Rows + EXPLAIN| U
""",
    "05_dfd_level2_p2.mmd": """flowchart TD
    AST["Validated Hybrid AST"] --> P2_1["2.1 Global Selectivity & Candidate Filter"]
    D2[(Relational Store)] --> P2_1
    P2_1 -->|"sigma_g, candidate_offsets"| P2_2["2.2 Probe Gate & Cache Lookup (v2)"]
    P2_2 -->|Cache Hit| P2_4["2.4 Cost Model (v1 / ScaleAware v2)"]
    P2_2 -->|Probe Triggered| P2_3["2.3 ECQO / Progressive Wilson Prober"]
    D4[(HNSW-LSM Tree)] -->|Sampled Neighbors| P2_3
    P2_3 -->|"sigma_l_hat, ci_width, GLS"| P2_4
    P2_4 -->|Cost Estimates A/B/C| P2_5["2.5 Strategy Router (Tree / GBDT / Fallback)"]
    P2_5 -->|Chosen Strategy + ef_search| EXEC["To Process 3 Execution"]
    EXEC -.->|Actual Latency Feedback| P2_4
""",
    "06_dfd_level2_p5.mmd": """flowchart TD
    TXN["Committed/Active Txn Mutations"] --> P5_1["5.1 LSN & Checksum Frame Builder"]
    P5_1 -->|WALRecord| P5_2["5.2 Sequential Log Appender & Flush"]
    P5_2 -->|Bytes| D5[(akasic.wal)]
    D5 -->|Recovery Scan on Connect| P5_3["5.3 Redo Replay & Dirty-Page Recovery"]
    P5_3 -->|Replay INSERT/UPDATE/DELETE/EDGE| STORES["Relational / Graph / Vector Stores"]
    P5_2 -->|Checkpoint Trigger| P5_4["5.4 Checkpoint & LSN Marker"]
    P5_4 --> D5
""",
    "07_system_architecture.mmd": """flowchart TB
    subgraph Interface["API & Studio Layer"]
        WEB["FastAPI Web Dashboard (8 Tabs)"]
        PYAPI["Python API (akasic.connect / session)"]
        CLI["CLI (run.py demo / test / verify)"]
    end
    subgraph Query["Query & Optimization Layer"]
        PARSE["Parser & Binder (validator.py)"]
        V1["ALQP v1 (ECQO + AnalyticalCostModel + GBDT)"]
        V2["ALQP v2 (AdaptiveProberV2 + ScaleAwareCostModel + CostSensitiveRouterV2)"]
        EXEC["Execution Bridge (bridge.py)"]
    end
    subgraph Txn["Transaction & Durability Layer"]
        MVCC["TxnManager + Snapshot Visibility + Commit Lock"]
        WAL["WALManager (LSN, CRC32, Redo Recovery)"]
    end
    subgraph Storage["Multi-Model Storage Layer"]
        REL["Columnar Relational Store + 8KB Buffer Pool (RAW numeric chunks)"]
        GRAPH["CSRGraph + EdgeDeltaBuffer"]
        VEC["HNSW-LSM Tree (MemTable + Immutable Segments + Tombstones)"]
    end
    WEB --> EXEC
    PYAPI --> EXEC
    CLI --> PYAPI
    EXEC --> PARSE --> V1
    PARSE --> V2
    V1 --> EXEC
    V2 --> EXEC
    EXEC <--> MVCC
    MVCC --> WAL
    EXEC <--> REL
    EXEC <--> GRAPH
    EXEC <--> VEC
""",
    "08_alqp_flow.mmd": """flowchart TD
    Q["Hybrid Query + WITH RECALL r*"] --> MODE{"planner_mode?"}
    MODE -->|"alqp_v1 (default)"| V1P["ECQOMicroProber: fixed budget probe"]
    V1P --> V1C["AnalyticalCostModel (DCE units)"]
    V1C --> V1R["GBDTStrategyRouter -> Strategy A / B / C"]
    MODE -->|"alqp_v2 (selectable)"| V2G["AdaptiveProberV2: Cache + EVOI Gate"]
    V2G -->|Skip or Cache Hit| V2C["ScaleAwareCostModel (ms-proxy + feedback)"]
    V2G -->|Probe| V2W["Progressive Wilson CI (8->16->32->64)"]
    V2W --> V2C
    V2C --> V2R["CostSensitiveRouterV2 (DecisionTree + OOD Margin Fallback)"]
    V2R --> REC["DeclarativeRecallPredictor: initial ef + early stop"]
    V1R --> RUN["Execute Strategy A (Prefilter) / B (Filtered HNSW) / C (Graph-Nav)"]
    REC --> RUN
    RUN -.->|"Actual ms (v2 only)"| V2C
"""
}


def render_box_diagram(filename: str, title: str, boxes: list[tuple], arrows: list[tuple], figsize=(12, 7)):
    fig, ax = plt.subplots(figsize=figsize, dpi=180)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    ax.set_title(title, fontsize=13, fontweight="bold", pad=10)

    for (x, y, w, h, label, color) in boxes:
        rect = patches.FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0.6,rounding_size=1.2",
            linewidth=1.4, edgecolor="#1e293b", facecolor=color
        )
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h / 2, label, ha="center", va="center", fontsize=8.5, fontweight="bold", color="#0f172a")

    for (x1, y1, x2, y2, lbl) in arrows:
        ax.annotate(
            "", xy=(x2, y2), xytext=(x1, y1),
            arrowprops=dict(arrowstyle="->", color="#334155", lw=1.3)
        )
        if lbl:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            ax.text(mx, my + 1.5, lbl, ha="center", va="center", fontsize=7.5, color="#334155",
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.85))

    out_path = DIAG_DIR / filename
    fig.tight_layout()
    fig.savefig(out_path, dpi=180)
    plt.close(fig)


def main():
    for fname, content in MERMAID_DEFS.items():
        (DIAG_DIR / fname).write_text(content, encoding="utf-8")

    # Render clean PNGs for each diagram
    render_box_diagram(
        "01_conceptual_er_chen.png",
        "Akasic-Hybrid EV Conceptual ER Model (Verified 9 Node Tables + 2 CSR Relationships)",
        [
            (3, 72, 18, 12, "REGIONS\n(PK: id)", "#dbeafe"),
            (30, 72, 20, 12, "ROAD_NODES\n(PK: id)", "#dbeafe"),
            (3, 42, 18, 12, "FLEETS\n(PK: id)", "#dbeafe"),
            (3, 12, 20, 12, "WEATHER_EVENTS\n(PK: id)", "#dbeafe"),
            (32, 42, 22, 14, "VEHICLES\n(PK: id, Vec64)", "#dcfce7"),
            (68, 72, 24, 12, "CHARGING_STATIONS\n(PK: id)", "#dcfce7"),
            (32, 12, 22, 12, "TELEMETRY_READINGS\n(PK: id)", "#fef9c3"),
            (68, 42, 24, 12, "INCIDENT_REPORTS\n(PK: id, Vec64)", "#fef9c3"),
            (68, 12, 24, 14, "MAINTENANCE_REPORTS\n(PK: id, Vec64)", "#fef9c3"),
        ],
        [
            (21, 78, 30, 78, "contains"),
            (12, 72, 12, 54, "operates_in"),
            (40, 72, 40, 56, "located_near"),
            (50, 78, 68, 78, "hosts"),
            (21, 48, 32, 48, "owns"),
            (54, 52, 68, 74, "CAN_REACH (CSR)"),
            (43, 42, 43, 24, "emits"),
            (54, 48, 68, 48, "logs"),
            (54, 44, 68, 22, "subject_of"),
            (80, 72, 80, 26, "serviced_at"),
            (23, 18, 68, 18, "weather_event"),
        ],
    )

    render_box_diagram(
        "02_physical_er.png",
        "Akasic-Hybrid EV Physical Schema (DDL + CSR Graphs + 3 HNSW Vector Indexes)",
        [
            (3, 74, 22, 16, "regions\nid (PK), name,\nboundary_geojson, zone_type", "#e0f2fe"),
            (30, 74, 24, 16, "road_nodes\nid (PK), lat, lon,\npos_enc_3d, region_id*", "#e0f2fe"),
            (62, 74, 32, 16, "road_edges [CSR]\nsrc, dst -> road_nodes.id\nid, length_m, speed_limit_kmh", "#fce7f3"),
            (3, 46, 22, 16, "fleets\nid (PK), name,\noperator, region_id*", "#e0f2fe"),
            (30, 44, 28, 20, "vehicles [HNSW: vehicle_embeddings]\nid (PK), vin, model, status,\nbattery_soc, health, fleet_id*,\nroad_node_id*, lat, lon", "#dcfce7"),
            (64, 46, 32, 18, "charging_stations\nid (PK), name, station_name,\ncapacity_kw, operational_status,\nis_emergency_hub, node_id*", "#dcfce7"),
            (3, 14, 24, 18, "weather_events\nid (PK), event_type,\nseverity, start_ts,\nend_ts, region_id*", "#fef9c3"),
            (30, 14, 24, 18, "telemetry_readings\nid (PK), ts, soc_pct,\nvelocity_kmh, temp_c,\nvehicle_id*", "#fef9c3"),
            (58, 24, 38, 14, "incident_reports [HNSW: incident_reports_embedding]\nid (PK), vehicle_id*, fault_code, narrative", "#fef9c3"),
            (58, 4, 38, 16, "maintenance_reports [HNSW: report_embeddings]\nid (PK), report_text, vehicle_id*,\nstation_id*, weather_event_id*", "#fef9c3"),
        ],
        [
            (25, 82, 30, 82, "logical"),
            (54, 82, 62, 82, "CSR"),
            (14, 74, 14, 62, "logical"),
            (25, 54, 30, 54, "logical"),
            (44, 74, 44, 64, "logical"),
            (54, 76, 68, 64, "logical"),
            (58, 55, 64, 55, "CAN_REACH CSR"),
            (42, 44, 42, 32, "logical"),
            (56, 44, 64, 38, "logical"),
        ],
    )

    render_box_diagram(
        "03_dfd_level0.png",
        "Akasic-Hybrid DFD Level 0 (Context Diagram)",
        [
            (5, 62, 24, 18, "Interactive User /\nAPI Client", "#dbeafe"),
            (5, 34, 24, 18, "Workload Importer /\nEV Generator", "#dbeafe"),
            (5, 8, 24, 18, "Offline Benchmark &\nTrainer", "#dbeafe"),
            (42, 32, 30, 32, "0.0\nAkasic-Hybrid\nMulti-Model Engine", "#dcfce7"),
        ],
        [
            (29, 73, 42, 58, "Query, Params, Txn Cmd"),
            (42, 52, 29, 67, "Rows, Plan, Status"),
            (29, 43, 42, 46, "DDL, Batch Rows, CSR"),
            (42, 40, 29, 38, "Load Counts & Catalog"),
            (29, 17, 42, 35, "Bench Config & Queries"),
            (42, 32, 29, 12, "Metrics & Model"),
        ],
    )

    render_box_diagram(
        "04_dfd_level1.png",
        "Akasic-Hybrid DFD Level 1 (Engine Subsystems & Data Stores)",
        [
            (4, 76, 20, 14, "User / API Client", "#dbeafe"),
            (32, 76, 22, 14, "1. Parser &\nSemantic Binder", "#e0e7ff"),
            (62, 76, 24, 14, "2. Adaptive Planner\n(ALQP v1 / v2)", "#e0e7ff"),
            (32, 44, 24, 16, "3. Multi-Model\nExecution Engine", "#dcfce7"),
            (66, 44, 24, 16, "4. Txn, MVCC &\nLock Coordinator", "#fef3c7"),
            (66, 14, 24, 14, "5. WAL & Crash\nRecovery Manager", "#fee2e2"),
            (4, 44, 20, 14, "6. Result &\nTelemetry Formatter", "#e0f2fe"),
            (4, 14, 18, 12, "D1: Catalog", "#f1f5f9"),
            (24, 14, 18, 12, "D2: Columnar\n+ 8KB Buffer", "#f1f5f9"),
            (44, 14, 18, 12, "D3: CSR Graph\n+ EdgeDelta", "#f1f5f9"),
            (44, 30, 18, 10, "D4: HNSW-LSM", "#f1f5f9"),
            (4, 2, 20, 9, "D5: akasic.wal", "#f1f5f9"),
        ],
        [
            (24, 83, 32, 83, "SQL/Cypher/Vec"),
            (54, 83, 62, 83, "Bound AST"),
            (74, 76, 48, 60, "Plan A/B/C"),
            (32, 52, 24, 52, "Rows & Stats"),
            (14, 58, 14, 76, "JSON/UI"),
            (56, 52, 66, 52, "Write/Ref Sets"),
            (78, 44, 78, 28, "WALRecord"),
            (66, 19, 24, 6, "Flush/Replay"),
        ],
    )

    render_box_diagram(
        "05_dfd_level2_p2.png",
        "Akasic-Hybrid DFD Level 2 — Process 2 (Adaptive Query Planning)",
        [
            (4, 72, 22, 14, "2.1 Global Selectivity\n& Candidate Filter", "#e0e7ff"),
            (34, 72, 24, 14, "2.2 Probe Gate &\nLRU Cache Lookup", "#e0e7ff"),
            (66, 72, 26, 14, "2.3 ECQO / Progressive\nWilson Prober", "#fef3c7"),
            (34, 38, 26, 14, "2.4 Cost Model\n(v1 DCE / v2 ms)", "#dcfce7"),
            (66, 38, 26, 14, "2.5 Strategy Router\n(Tree/GBDT/Fallback)", "#dcfce7"),
            (34, 10, 26, 12, "D2: Relational\nD4: HNSW-LSM", "#f1f5f9"),
        ],
        [
            (26, 79, 34, 79, "sigma_g, cand"),
            (58, 79, 66, 79, "probe"),
            (79, 72, 52, 52, "sigma_l_hat, GLS"),
            (46, 72, 46, 52, "cache hit/skip"),
            (60, 45, 66, 45, "Cost A/B/C"),
            (46, 22, 46, 38, "offsets/samples"),
        ],
    )

    render_box_diagram(
        "06_dfd_level2_p5.png",
        "Akasic-Hybrid DFD Level 2 — Process 5 (WAL & Crash Recovery)",
        [
            (6, 68, 24, 14, "5.1 LSN & CRC32\nRecord Builder", "#fee2e2"),
            (38, 68, 24, 14, "5.2 Sequential Log\nAppender & Flush", "#fee2e2"),
            (70, 68, 24, 14, "5.3 Redo Replay\non Connect", "#fef3c7"),
            (38, 24, 24, 14, "D5: akasic.wal\n(Binary Frames)", "#f1f5f9"),
            (70, 24, 24, 14, "5.4 Checkpoint &\nLSN Marker", "#e0f2fe"),
        ],
        [
            (30, 75, 38, 75, "WALRecord"),
            (50, 68, 50, 38, "append/fsync"),
            (62, 31, 70, 31, "ckpt"),
            (56, 38, 76, 68, "read records"),
        ],
    )

    render_box_diagram(
        "07_system_architecture.png",
        "Akasic-Hybrid Single-Node Multi-Model System Architecture",
        [
            (6, 78, 26, 12, "Web Studio (FastAPI)\n8 Tabs", "#dbeafe"),
            (37, 78, 26, 12, "Python API\n(connect / session)", "#dbeafe"),
            (68, 78, 26, 12, "CLI Runner\n(run.py)", "#dbeafe"),
            (6, 52, 26, 14, "Parser & Semantic Binder\n(validator.py)", "#e0e7ff"),
            (37, 52, 26, 14, "ALQP v1 (Default)\n& ALQP v2 (Selectable)", "#e0e7ff"),
            (68, 52, 26, 14, "Execution Bridge\n(bridge.py)", "#dcfce7"),
            (18, 28, 28, 12, "MVCC TxnManager\n+ Commit Lock", "#fef3c7"),
            (54, 28, 28, 12, "WALManager\n(LSN, CRC32, Redo)", "#fee2e2"),
            (6, 6, 28, 14, "Columnar Relational\n+ 8KB Buffer (RAW)", "#f1f5f9"),
            (36, 6, 28, 14, "CSRGraph\n+ EdgeDeltaBuffer", "#f1f5f9"),
            (66, 6, 28, 14, "HNSW-LSM Tree\n(MemTable + Segments)", "#f1f5f9"),
        ],
        [
            (19, 78, 81, 66, ""),
            (50, 78, 81, 66, ""),
            (32, 59, 37, 59, ""),
            (63, 59, 68, 59, ""),
            (75, 52, 32, 40, ""),
            (46, 34, 54, 34, ""),
            (68, 52, 20, 20, ""),
            (76, 52, 50, 20, ""),
            (84, 52, 80, 20, ""),
        ],
    )

    render_box_diagram(
        "08_alqp_flow.png",
        "ALQP v1 (Default) vs ALQP v2 (Selectable) Query Planning Flow",
        [
            (35, 82, 30, 10, "Hybrid Query + WITH RECALL r*", "#dbeafe"),
            (10, 60, 32, 12, "ALQP v1 (Default)\nECQO Fixed Probe + DCE Cost", "#fef3c7"),
            (58, 60, 32, 12, "ALQP v2 (Selectable)\nEVOI Gate + Cache + Wilson CI", "#dcfce7"),
            (10, 36, 32, 12, "GBDTStrategyRouter\n(Bootstrap Tree/GBDT)", "#fef3c7"),
            (58, 36, 32, 12, "CostSensitiveRouterV2\n+ OOD Margin Fallback", "#dcfce7"),
            (58, 14, 32, 12, "DeclarativeRecallPredictor\n(Initial ef + Early Stop)", "#e0f2fe"),
            (10, 14, 32, 12, "Execute Strategy A / B / C\n(Prefilter / HNSW / Graph)", "#e0e7ff"),
        ],
        [
            (42, 82, 26, 72, "v1"),
            (58, 82, 74, 72, "v2"),
            (26, 60, 26, 48, ""),
            (74, 60, 74, 48, ""),
            (74, 36, 74, 26, ""),
            (26, 36, 26, 26, ""),
            (58, 20, 42, 20, ""),
        ],
    )
    print(f"Generated {len(MERMAID_DEFS)} .mmd and 8 .png diagrams in {DIAG_DIR}")


if __name__ == "__main__":
    main()
