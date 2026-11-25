import heapq
import tempfile
import numpy as np

import akasic
from akasic.datagen.ev_workload import embed_text_deterministic, generate_ev_workload


def _brute_force_dijkstra(csr, src: int, dst: int, weight_prop: str = "length_m") -> float:
    pq = [(0.0, src)]
    dists = {src: 0.0}
    while pq:
        d, u = heapq.heappop(pq)
        if d > dists[u]:
            continue
        if u == dst:
            return d
        start = csr.fwd_indptr[u]
        end = csr.fwd_indptr[u + 1]
        for idx in range(start, end):
            v = int(csr.fwd_indices[idx])
            w = float(csr.edge_properties[weight_prop][idx]) if weight_prop in csr.edge_properties else 1.0
            nd = d + w
            if nd < dists.get(v, float("inf")):
                dists[v] = nd
                heapq.heappush(pq, (nd, v))
    return float("inf")


def _cosine_dist(a: np.ndarray, b: np.ndarray) -> float:
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na < 1e-12 or nb < 1e-12:
        return 1.0
    return float(1.0 - np.dot(a, b) / (na * nb))


def test_step0_all_catalog_commands_against_bruteforce():
    """
    Step 0.2 Comprehensive Bug-Hunt & Ground-Truth Verification:
    Exercises every Demo Catalog category through the real engine and compares
    with independent Python brute-force calculations.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        conn = generate_ev_workload(preset="tiny", output_dir=tmpdir, random_seed=42)
        conn.close()

        # Re-open from disk to prove persistence (including telemetry_readings & embeddings!)
        conn = akasic.connect(tmpdir)
        try:
            coord = conn.coordinator

            # 1. EXPLORE: SHOW TABLES, DESCRIBE, STATS
            res_tables = conn.execute("SHOW TABLES;")
            tbl_map = {r["table_name"]: r for r in res_tables.rows}
            assert "vehicles" in tbl_map
            assert tbl_map["vehicles"]["row_count"] == 50
            assert tbl_map["telemetry_readings"]["row_count"] == 100, "Telemetry must persist via WAL across reopen"
            assert tbl_map["maintenance_reports"]["row_count"] == 60

            res_desc = conn.execute("DESCRIBE vehicles;")
            col_names = {r["column"] for r in res_desc.rows}
            assert {"id", "battery_soc", "status", "road_node_id", "latitude", "longitude"}.issubset(col_names)

            res_stats = conn.execute("STATS;")
            assert any(r["metric"] == "current_lsn" and r["value"] > 0 for r in res_stats.rows)

            # 2. RELATIONAL: Exact filter (no random vector truncation!)
            res_rel = conn.execute(
                "SELECT v.id, v.model, v.battery_soc, v.status FROM vehicles v "
                "WHERE v.battery_soc < 0.20 AND v.status = 'available';"
            )
            veh_store = coord.relational_stores["vehicles"]
            expected_ids = set()
            for off in range(veh_store.total_rows):
                r = veh_store.get_row_by_offset(off)
                if r and float(r["battery_soc"]) < 0.20 and r["status"] == "available":
                    expected_ids.add(int(r["id"]))
            actual_ids = {int(r["v.id"]) for r in res_rel.rows}
            assert actual_ids == expected_ids
            assert len(actual_ids) > 0

            # 3. RELATIONAL: GROUP BY + COUNT + AVG
            res_grp = conn.execute(
                "SELECT v.status, COUNT(*) AS vehicle_count, AVG(v.battery_soc) AS avg_soc "
                "FROM vehicles v GROUP BY v.status ORDER BY vehicle_count DESC;"
            )
            bf_groups: dict[str, list[float]] = {}
            for off in range(veh_store.total_rows):
                r = veh_store.get_row_by_offset(off)
                if r:
                    bf_groups.setdefault(str(r["status"]), []).append(float(r["battery_soc"]))
            assert len(res_grp.rows) == len(bf_groups)
            for row in res_grp.rows:
                st = row["v.status"]
                assert row["vehicle_count"] == len(bf_groups[st])
                assert abs(row["avg_soc"] - float(np.mean(bf_groups[st]))) < 1e-3

            # 4. GRAPH: Reachability (CAN_REACH) & Shortest Path (Dijkstra over road_edges)
            res_can = conn.execute(
                "SELECT c.id, c.station_name, c.operational_status "
                "FROM vehicles v JOIN charging_stations c ON (v)-[:CAN_REACH*1..3]->(c) "
                "WHERE v.id = 0 AND c.operational_status = 'AVAILABLE';"
            )
            can_csr = coord.graph_csrs["CAN_REACH"]
            chg_store = coord.relational_stores["charging_stations"]
            bf_reachable_avail = {
                int(nbr) for nbr in can_csr.out_neighbors(0)
                if chg_store.get_row_by_offset(int(nbr))["operational_status"] == "AVAILABLE"
            }
            assert {int(r["c.id"]) for r in res_can.rows} == bf_reachable_avail
            assert all(r["c.operational_status"] == "AVAILABLE" for r in res_can.rows)

            res_dijk = conn.execute(
                "SELECT src.id AS from_node, c.id AS station_id, c.station_name, "
                "dijkstra_distance('road_edges', src.id, c.node_id, 'length_m') AS distance_m "
                "FROM road_nodes src JOIN charging_stations c ON c.operational_status = 'AVAILABLE' "
                "WHERE src.id = 1 ORDER BY distance_m ASC LIMIT 5;"
            )
            road_csr = coord.graph_csrs["road_edges"]
            assert len(res_dijk.rows) > 0
            for r in res_dijk.rows:
                c_row = chg_store.get_row_by_offset(int(r["station_id"]))
                bf_d = _brute_force_dijkstra(road_csr, 1, int(c_row["node_id"]), "length_m")
                assert abs(r["distance_m"] - bf_d) < 0.05

            # 5. VECTOR: Top-5 semantic similarity on maintenance_reports
            q_fault = embed_text_deterministic("High battery cell temperature anomaly monsoon rain", dim=64, seed=42)
            res_vec = conn.execute(
                "SELECT m.id, m.report_text, distance(m.embedding, $q) AS dist "
                "FROM maintenance_reports m ORDER BY distance(m.embedding, $q) LIMIT 5 WITH RECALL 0.95;",
                params={"q": q_fault.tolist()},
            )
            assert len(res_vec.rows) == 5
            assert all("temperature anomaly" in r["m.report_text"].lower() for r in res_vec.rows)
            # Brute-force cosine top-10 check
            rep_tree = coord.vector_trees["report_embeddings"]
            bf_dists = []
            for off in range(coord.relational_stores["maintenance_reports"].total_rows):
                v = coord._find_vector_for_offset(rep_tree, off)
                bf_dists.append((_cosine_dist(q_fault, v), off))
            bf_dists.sort()
            bf_top10 = {off for _, off in bf_dists[:10]}
            hit_top5 = {int(r["m.id"]) for r in res_vec.rows}
            assert len(hit_top5 & bf_top10) >= 4

            # 6. HYBRID & EXPLAIN ANALYZE
            hybrid_sql = """
            EXPLAIN ANALYZE
            SELECT v.id, v.model, c.station_name, c.operational_status, distance(i.embedding, $fault) AS sim
            FROM vehicles v
            JOIN charging_stations c ON (v)-[:CAN_REACH*1..3]->(c)
            JOIN incident_reports i ON i.vehicle_id = v.id
            WHERE v.battery_soc < 0.20 AND v.status = 'available' AND c.operational_status = 'AVAILABLE'
            ORDER BY distance(i.embedding, $fault)
            LIMIT 5
            WITH RECALL 0.95;
            """
            res_hyb = conn.execute(hybrid_sql, params={"fault": q_fault.tolist()})
            assert res_hyb.plan_record is not None
            assert len(res_hyb.plan_record.predicates) == 3
            assert res_hyb.plan_record.sigma_g < 1.0
            assert len(res_hyb.rows) > 0
            for r in res_hyb.rows:
                vid = int(r["v.id"])
                vr = veh_store.get_row_by_offset(vid)
                assert vr["battery_soc"] < 0.20
                assert vr["status"] == "available"
                assert r["c.operational_status"] == "AVAILABLE"
                assert r["c.station_name"] != "South Tech Hub"

            # 7. DECLARATIVE RECALL (WITH RECALL 0.80 vs 0.99)
            r80 = conn.execute(
                "SELECT v.id, distance(v.embedding, $q) AS d FROM vehicles v WHERE v.status = 'available' "
                "ORDER BY distance(v.embedding, $q) LIMIT 5 WITH RECALL 0.80;",
                params={"q": q_fault.tolist()},
            )
            r99 = conn.execute(
                "SELECT v.id, distance(v.embedding, $q) AS d FROM vehicles v WHERE v.status = 'available' "
                "ORDER BY distance(v.embedding, $q) LIMIT 5 WITH RECALL 0.99;",
                params={"q": q_fault.tolist()},
            )
            assert r99.metadata["ef_search"] > r80.metadata["ef_search"]

            # 8. TRANSACTIONS: BEGIN / ROLLBACK and BEGIN / COMMIT
            conn.execute("BEGIN;")
            conn.execute("INSERT INTO vehicles (id, vin, model, status, battery_soc, battery_health_pct, fleet_id, road_node_id, latitude, longitude) VALUES (9001, 'TMP-9001', 'TestEV', 'available', 0.50, 95.0, 1, 0, 12.97, 77.59);")
            conn.execute("ROLLBACK;")
            res_rb = conn.execute("SELECT id FROM vehicles WHERE id = 9001;")
            assert res_rb.total_count == 0

            # 9. TIME TRAVEL: AS OF SNAPSHOT + UPDATE
            ts_before = coord.txn_manager.get_timestamp()
            res_orig = conn.execute("SELECT v.id, v.battery_soc, v.status FROM vehicles v WHERE v.id = 10;")
            orig_soc = res_orig.rows[0]["v.battery_soc"]
            orig_status = res_orig.rows[0]["v.status"]

            conn.execute("UPDATE vehicles SET battery_soc = 0.05, status = 'maintenance' WHERE id = 10;")
            res_now = conn.execute("SELECT v.id, v.battery_soc, v.status FROM vehicles v WHERE v.id = 10;")
            assert abs(res_now.rows[0]["v.battery_soc"] - 0.05) < 1e-4
            assert res_now.rows[0]["v.status"] == "maintenance"

            res_past = conn.execute(f"SELECT v.id, v.battery_soc, v.status FROM vehicles v AS OF SNAPSHOT {ts_before} WHERE v.id = 10;")
            assert res_past.total_count == 1
            assert abs(res_past.rows[0]["v.battery_soc"] - orig_soc) < 1e-4
            assert res_past.rows[0]["v.status"] == orig_status

            # 10. MAINTENANCE: DELETE + COMPACT + CHECKPOINT + SHOW WAL/SEGMENTS/BUFFER
            conn.execute("INSERT INTO vehicles (id, vin, model, status, battery_soc, battery_health_pct, fleet_id, road_node_id, latitude, longitude) VALUES (9002, 'TMP-9002', 'TestEV', 'available', 0.80, 99.0, 1, 0, 12.97, 77.59);")
            conn.execute("DELETE FROM vehicles WHERE id = 9002;")
            assert conn.execute("SELECT id FROM vehicles WHERE id = 9002;").total_count == 0
            assert conn.execute("COMPACT;").total_count >= 1
            assert conn.execute("CHECKPOINT;").rows[0]["status"] == "CHECKPOINT FLUSHED"
            assert conn.execute("SHOW WAL TAIL 5;").total_count == 5
            assert conn.execute("SHOW SEGMENTS;").total_count >= 1
            assert conn.execute("SHOW BUFFER;").total_count >= 1
        finally:
            conn.close()
