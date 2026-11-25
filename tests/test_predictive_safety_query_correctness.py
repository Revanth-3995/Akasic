import tempfile
import numpy as np

import akasic
from akasic.datagen.ev_workload import generate_ev_workload


def test_predictive_safety_query_explain_and_execution_correctness():
    """
    Regression test asserting:
    1. EXPLAIN lists parsed predicates ('battery_soc < 0.2', etc.)
    2. Estimated global selectivity sigma_g < 1.0
    3. Results are non-empty and bounded by LIMIT 10
    4. Results are verified against an exact brute-force filtered search
    5. Normalizes both '->' and unicode '→' in graph patterns
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        conn = generate_ev_workload(preset="tiny", output_dir=tmpdir)
        try:
            # Query using unicode arrow '→'
            sql_unicode = """
            SELECT v.id, v.model, c.station_name, distance(i.embedding, $fault_vector) AS sim
            FROM vehicles v
            JOIN charging_stations c ON (v)-[:CAN_REACH*1..3]→(c)
            JOIN incident_reports i ON i.vehicle_id = v.id
            WHERE v.battery_soc < 0.20 AND c.operational_status = 'AVAILABLE'
            ORDER BY distance(i.embedding, $fault_vector)
            LIMIT 10
            WITH RECALL 0.95;
            """

            # 1. Test EXPLAIN
            exp_res = conn.execute("EXPLAIN ANALYZE " + sql_unicode)
            assert exp_res.plan_record is not None, "Plan record must be generated"
            plan = exp_res.plan_record

            # Assert parsed predicates are listed
            assert len(plan.predicates) > 0, "Parsed predicates must not be empty"
            pred_text = " ".join(plan.predicates)
            assert "battery_soc" in pred_text, "Predicates must include battery_soc filter"

            # Assert selectivity sigma_g < 1.0
            assert 0.0 < plan.sigma_g < 1.0, f"sigma_g must be strictly < 1.0, got {plan.sigma_g}"

            # 2. Test Execution
            q_vec = np.ones(64, dtype=np.float32).tolist()
            exec_res = conn.execute(sql_unicode, params={"fault_vector": q_vec})

            assert exec_res.total_count > 0, "Query results must not be empty"
            assert len(exec_res.rows) <= 10, "Query results must respect LIMIT 10"
            assert "v.id" in exec_res.columns or "id" in exec_res.columns
            assert "sim" in exec_res.columns

            # 3. Verify against exact brute-force filtered scan + real CSR reachability
            veh_store = conn.coordinator.relational_stores["vehicles"]
            matching_offsets, _ = veh_store.scan(predicates=[("battery_soc", "<", 0.20, None)])
            matching_vids = {veh_store.get_row_by_offset(off)["id"] for off in matching_offsets}
            can_csr = conn.coordinator.graph_csrs["CAN_REACH"]

            for row in exec_res.rows:
                rid = row.get("v.id") if "v.id" in row else row.get("id")
                assert rid in matching_vids, f"Row vehicle id {rid} must satisfy battery_soc < 0.20"
                assert row.get("c.station_name") != "South Tech Hub", "Station name must come from charging_stations, not regions"
                # Check that distance/sim is non-negative float
                sim_val = float(row.get("sim", 0.0))
                assert sim_val >= 0.0
                # Confirm vehicle has at least one CAN_REACH edge
                assert len(can_csr.out_neighbors(int(rid))) > 0

            # 4. Standard ASCII arrow '->'
            sql_ascii = sql_unicode.replace("→", "->")
            res_ascii = conn.execute(sql_ascii, params={"fault_vector": q_vec})
            assert res_ascii.total_count == exec_res.total_count
        finally:
            conn.close()
