"""
Measured 3-Way Real-Stack Benchmark:
Akasic-Hybrid (in-process unified engine)
  vs Conventional Simulated Stack (SQLite + TCP graph/vector workers)
  vs Real Separate Server Stack (PostgreSQL 17.4 + Neo4j 5.26 Bolt + Qdrant 1.20 HTTP)

Dataset: Demo EV Fleet & Smart-Grid snapshot (N=300 vehicles, 15 charging stations,
80 road nodes, 1,200 CAN_REACH edges, 366 ROAD_EDGE edges, 180 incident_reports 64-D embeddings).
Outputs:
  results/rq4_real_stack.csv
  results/rq4_real_stack.json
"""

from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import akasic.api.server.app as srv_app


from akasic.demo.catalog import compare_results

BENCH_COMMANDS = [
    "rel_low_battery",
    "graph_can_reach",
    "graph_shortest_path",
    "vector_semantic_reports",
    "hybrid_predictive_safety",
]


def main() -> int:
    conns = srv_app.list_connectors()
    if not conns["real_stack_ready"]:
        print("[ERROR] Real PG+Neo4j+Qdrant servers are not ready.")
        return 1

    # Warmup once on each path
    for cmd_id in BENCH_COMMANDS:
        srv_app.demo_run(srv_app.DemoRunRequest(command_id=cmd_id, reps=1, baseline_mode="three_way"))

    rows: list[dict] = []
    reps = 7
    for cmd_id in BENCH_COMMANDS:
        res = srv_app.demo_run(srv_app.DemoRunRequest(
            command_id=cmd_id,
            reps=reps,
            baseline_mode="three_way",
        ))
        aka = res["akasic"]
        sim = res["conventional"]
        real = res["real_stack"]

        aka_med = float(aka["median_ms"])
        sim_med = float(sim["median_ms"])
        real_med = float(real["median_ms"])

        rows.append({
            "command_id": cmd_id,
            "category": res["category"],
            "reps": reps,
            "akasic_median_ms": round(aka_med, 3),
            "akasic_p95_ms": round(float(aka["p95_ms"]), 3),
            "simulated_median_ms": round(sim_med, 3),
            "simulated_bytes": int(sim["bytes_transferred"]),
            "simulated_ipc_hops": int(sim["ipc_round_trips"]),
            "real_pg_neo4j_qdrant_median_ms": round(real_med, 3),
            "real_pg_neo4j_qdrant_p95_ms": round(float(real["p95_ms"]), 3),
            "real_wire_bytes": int(real["bytes_transferred"]),
            "real_ipc_hops": int(real["ipc_round_trips"]),
            "speedup_akasic_vs_real": round(real_med / max(aka_med, 0.001), 2),
            "speedup_akasic_vs_sim": round(sim_med / max(aka_med, 0.001), 2),
            "sim_matched": bool(res["result_match"]["matched"]),
            "real_matched": bool(compare_results(aka["rows"], real["rows"], res["category"])["matched"]),
        })

    out_dir = ROOT / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "rq4_real_stack.csv"
    json_path = out_dir / "rq4_real_stack.json"

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    payload = {
        "dataset": "demo_pristine (seed=42, 300 vehicles, 180 incident_reports, 15 charging_stations, 80 road_nodes, 1566 graph edges)",
        "servers": {
            "postgres": "PostgreSQL 17.4 on 127.0.0.1:15432",
            "neo4j": "Neo4j 5.26.0 Community on bolt://127.0.0.1:17687",
            "qdrant": "Qdrant 1.20.2 on 127.0.0.1:16333",
        },
        "measured_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "reps_per_query": reps,
        "rows": rows,
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
