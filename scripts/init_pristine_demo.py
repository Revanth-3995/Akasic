"""
Generate the deterministic pristine demo snapshot (data/demo_pristine/)
and initialize data/demo_db/ from it, verifying reopen & query timings.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path

import akasic
from akasic.datagen.ev_workload import embed_text_deterministic, generate_ev_workload


def init_pristine_demo(root_dir: Path | None = None) -> dict[str, float]:
    root = Path(root_dir) if root_dir else Path(__file__).resolve().parents[1]
    pristine_dir = root / "data" / "demo_pristine"
    demo_dir = root / "data" / "demo_db"

    if pristine_dir.exists():
        shutil.rmtree(pristine_dir)
    if demo_dir.exists():
        shutil.rmtree(demo_dir)

    t0 = time.perf_counter()
    conn = generate_ev_workload(preset="demo", output_dir=str(pristine_dir), random_seed=42)
    conn.close()
    gen_s = time.perf_counter() - t0

    t_cp0 = time.perf_counter()
    shutil.copytree(pristine_dir, demo_dir)
    copy_s = time.perf_counter() - t_cp0

    t_open0 = time.perf_counter()
    conn2 = akasic.connect(str(demo_dir))
    reopen_s = time.perf_counter() - t_open0

    try:
        q_vec = embed_text_deterministic("High battery cell temperature anomaly monsoon rain", dim=64, seed=42).tolist()
        checks = [
            ("SHOW TABLES;", {}),
            ("SELECT v.id, v.battery_soc, v.status FROM vehicles v WHERE v.battery_soc < 0.20 AND v.status = 'available';", {}),
            (
                "SELECT src.id AS from_node, c.id AS station_id, c.station_name, "
                "dijkstra_distance('road_edges', src.id, c.node_id, 'length_m') AS distance_m "
                "FROM road_nodes src JOIN charging_stations c ON c.operational_status = 'AVAILABLE' "
                "WHERE src.id = 1 ORDER BY distance_m ASC LIMIT 5;",
                {},
            ),
            (
                "SELECT m.id, m.report_text, distance(m.embedding, $q) AS dist "
                "FROM maintenance_reports m ORDER BY distance(m.embedding, $q) LIMIT 5 WITH RECALL 0.95;",
                {"q": q_vec},
            ),
            (
                "SELECT v.id, v.model, c.station_name, distance(i.embedding, $fault) AS sim "
                "FROM vehicles v JOIN charging_stations c ON (v)-[:CAN_REACH*1..3]->(c) "
                "JOIN incident_reports i ON i.vehicle_id = v.id "
                "WHERE v.battery_soc < 0.20 AND v.status = 'available' AND c.operational_status = 'AVAILABLE' "
                "ORDER BY distance(i.embedding, $fault) LIMIT 5 WITH RECALL 0.95;",
                {"fault": q_vec},
            ),
        ]
        # Run twice: first warms up Numba/GBDT, second measures steady-state
        for sql, params in checks:
            conn2.execute(sql, params=params)

        timings = {}
        for idx, (sql, params) in enumerate(checks):
            res = conn2.execute(sql, params=params)
            timings[f"q{idx + 1}_ms"] = round(res.execution_time_ms, 2)
            if res.execution_time_ms >= 1000.0:
                raise RuntimeError(f"Query {idx + 1} exceeded 1s threshold: {res.execution_time_ms:.2f}ms")

        print(
            f"[OK] Pristine snapshot created in {gen_s:.2f}s | copy={copy_s:.2f}s | "
            f"reopen={reopen_s:.2f}s | steady queries(ms)={timings}"
        )
        return {"gen_s": gen_s, "copy_s": copy_s, "reopen_s": reopen_s, **timings}
    finally:
        conn2.close()


if __name__ == "__main__":
    init_pristine_demo()
