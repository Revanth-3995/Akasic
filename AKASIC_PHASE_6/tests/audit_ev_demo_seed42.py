"""Audit EV demo workload with random_seed=42, reopen, and run public API queries."""
import json
import tempfile
from pathlib import Path
import akasic
from akasic.datagen.ev_workload import generate_ev_workload

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    res_gen = generate_ev_workload("demo", tmp, random_seed=42)
    conn = akasic.connect(tmp)
    try:
        before_counts = {}
        schema_dump = {}
        for tname, tdef in conn.coordinator.catalog.tables_by_name.items():
            if tdef.is_relationship:
                csr = conn.coordinator.graph_csrs.get(tname)
                delta = conn.coordinator.graph_deltas.get(tname)
                before_counts[tname] = (len(csr.edge_ids) if csr else 0) + (len(delta) if delta else 0)
                schema_dump[tname] = {
                    "is_relationship": True,
                    "src_table": tdef.src_table,
                    "dst_table": tdef.dst_table,
                    "src_col": tdef.src_col,
                    "dst_col": tdef.dst_col,
                    "columns": {
                        k: {"type": c.data_type, "nullable": c.nullable, "is_pk": c.is_pk, "references": c.references}
                        for k, c in tdef.columns.items()
                    },
                }
            else:
                st = conn.coordinator.relational_stores.get(tname)
                before_counts[tname] = st.active_row_count() if st else 0
                schema_dump[tname] = {
                    "is_relationship": False,
                    "primary_key": tdef.primary_key,
                    "unique_constraints": tdef.unique_constraints,
                    "vector_indexes": {
                        vn: {
                            "col": vd.column_name,
                            "dim": vd.dim,
                            "metric": vd.metric,
                            "M": vd.M,
                            "ef_construction": vd.ef_construction,
                        }
                        for vn, vd in tdef.vector_indexes.items()
                    },
                    "columns": {
                        k: {
                            "type": c.data_type,
                            "nullable": c.nullable,
                            "is_pk": c.is_pk,
                            "is_unique": c.is_unique,
                            "references": c.references,
                            "check_expr": c.check_expr,
                        }
                        for k, c in tdef.columns.items()
                    },
                }

        re_csr = conn.coordinator.graph_csrs["road_edges"]
        dir_pairs = set()
        undir_pairs = set()
        for u in range(re_csr.num_nodes):
            for v in re_csr.out_neighbors(u):
                dir_pairs.add((int(u), int(v)))
                undir_pairs.add((min(int(u), int(v)), max(int(u), int(v))))

        cs_rows = conn.execute("SELECT id, name, station_name, node_id, latitude, longitude FROM charging_stations;").rows
        name_matches = sum(1 for r in cs_rows if r["name"] == r["station_name"])
        rn_rows = {r["id"]: r for r in conn.execute("SELECT id, latitude, longitude FROM road_nodes;").rows}
        v_rows = conn.execute("SELECT id, road_node_id, latitude, longitude FROM vehicles;").rows
        coord_exact = sum(
            1
            for v in v_rows
            if v["road_node_id"] in rn_rows
            and abs(v["latitude"] - rn_rows[v["road_node_id"]]["latitude"]) < 1e-9
            and abs(v["longitude"] - rn_rows[v["road_node_id"]]["longitude"]) < 1e-9
        )

        # Check ID references resolve cleanly across logical links
        reg_ids = {r["id"] for r in conn.execute("SELECT id FROM regions;").rows}
        fl_rows = conn.execute("SELECT id, region_id FROM fleets;").rows
        fl_ids = {r["id"] for r in fl_rows}
        we_rows = conn.execute("SELECT id, region_id FROM weather_events;").rows
        we_ids = {r["id"] for r in we_rows}
        rn_all = conn.execute("SELECT id, region_id FROM road_nodes;").rows
        v_all = conn.execute("SELECT id, fleet_id, road_node_id FROM vehicles;").rows
        v_ids = {r["id"] for r in v_all}
        cs_ids = {r["id"] for r in cs_rows}
        tr_rows = conn.execute("SELECT id, vehicle_id FROM telemetry_readings;").rows
        ir_rows = conn.execute("SELECT id, vehicle_id FROM incident_reports;").rows
        mr_rows = conn.execute("SELECT id, vehicle_id, station_id, weather_event_id FROM maintenance_reports;").rows

        ref_resolution = {
            "road_nodes.region_id": all(r["region_id"] in reg_ids for r in rn_all),
            "fleets.region_id": all(r["region_id"] in reg_ids for r in fl_rows),
            "weather_events.region_id": all(r["region_id"] in reg_ids for r in we_rows),
            "vehicles.fleet_id": all(r["fleet_id"] in fl_ids for r in v_all),
            "vehicles.road_node_id": all(r["road_node_id"] in rn_rows for r in v_all),
            "charging_stations.node_id": all(r["node_id"] in rn_rows for r in cs_rows),
            "telemetry_readings.vehicle_id": all(r["vehicle_id"] in v_ids for r in tr_rows),
            "incident_reports.vehicle_id": all(r["vehicle_id"] in v_ids for r in ir_rows),
            "maintenance_reports.vehicle_id": all(r["vehicle_id"] in v_ids for r in mr_rows),
            "maintenance_reports.station_id": all(r["station_id"] in cs_ids for r in mr_rows),
            "maintenance_reports.weather_event_id": all(r["weather_event_id"] in we_ids for r in mr_rows),
        }
    finally:
        conn.close()

    # Reopen
    conn2 = akasic.connect(tmp)
    try:
        after_counts = {}
        for tname, tdef in conn2.coordinator.catalog.tables_by_name.items():
            if tdef.is_relationship:
                csr = conn2.coordinator.graph_csrs.get(tname)
                delta = conn2.coordinator.graph_deltas.get(tname)
                after_counts[tname] = (len(csr.edge_ids) if csr else 0) + (len(delta) if delta else 0)
            else:
                st = conn2.coordinator.relational_stores.get(tname)
                after_counts[tname] = st.active_row_count() if st else 0

        q1 = (
            "SELECT v.id, s.name, distance(v.embedding, $q) AS dist "
            "FROM vehicles v JOIN charging_stations s "
            "ON (v)-[:CAN_REACH*1..1]->(s:charging_stations) "
            "WHERE v.battery_soc < 0.20 "
            "ORDER BY distance(v.embedding, $q) ASC WITH RECALL 0.95 LIMIT 5;"
        )
        q2 = (
            "SELECT r.id, r.report_text FROM maintenance_reports r "
            "ORDER BY distance(r.embedding, $q) ASC WITH RECALL 0.95 LIMIT 5;"
        )
        q_pred = (
            "SELECT v.id, v.model, v.battery_soc, s.name AS station_name, "
            "s.operational_status, distance(v.embedding, $q) AS fault_dist "
            "FROM vehicles v "
            "JOIN charging_stations s ON (v)-[:CAN_REACH*1..2]->(s:charging_stations) "
            "WHERE v.battery_soc < 0.20 AND s.operational_status = 'AVAILABLE' "
            "ORDER BY distance(v.embedding, $q) ASC WITH RECALL 0.95 LIMIT 5;"
        )
        qvec = [0.125] * 64
        r1 = conn2.execute(q1, {"q": qvec})
        r2 = conn2.execute(q2, {"q": qvec})
        r_pred = conn2.execute(q_pred, {"q": qvec})
        r1_exp = conn2.execute("EXPLAIN ANALYZE " + q1, {"q": qvec})
    finally:
        conn2.close()

out = {
    "before_counts": before_counts,
    "after_counts": after_counts,
    "road_edges_total": len(re_csr.edge_ids),
    "road_edges_directed_unique": len(dir_pairs),
    "road_edges_undirected_unique": len(undir_pairs),
    "station_name_eq_name": f"{name_matches}/{len(cs_rows)}",
    "vehicle_coord_eq_road_node": f"{coord_exact}/{len(v_rows)}",
    "ref_resolution": ref_resolution,
    "schema_dump": schema_dump,
    "q1_rows": r1.rows,
    "q1_tel": r1.metadata.get("telemetry", {}),
    "q1_explain": r1_exp.explain_output,
    "q2_rows": r2.rows,
    "q2_tel": r2.metadata.get("telemetry", {}),
    "q_pred_rows": r_pred.rows,
    "q_pred_tel": r_pred.metadata.get("telemetry", {}),
}
Path("AKASIC_PHASE_6/evidence/ev_demo_seed42_audit.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
print("BEFORE:", before_counts)
print("AFTER:", after_counts)
print("ROAD_EDGES:", out["road_edges_total"], "directed:", out["road_edges_directed_unique"], "undirected:", out["road_edges_undirected_unique"])
print("STATION_NAME_MATCH:", out["station_name_eq_name"], "COORD_MATCH:", out["vehicle_coord_eq_road_node"])
print("REF_RES:", ref_resolution)
print("Q1_ROWS:", r1.rows)
print("Q2_ROWS:", r2.rows)
print("Q_PRED_ROWS:", r_pred.rows)
