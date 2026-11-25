import tempfile
import akasic.api.server.app as server_app


def test_server_api_endpoints(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        monkeypatch.setattr(server_app, "DB_DIR", server_app.Path(tmpdir))
        monkeypatch.setattr(server_app, "_conn", None)
        try:
            # 1. GET /stats
            data_stats = server_app.get_engine_stats()
            assert data_stats["status"] == "online"
            assert "buffer_manager" in data_stats

            # 2. GET /schema
            data_schema = server_app.get_schema()
            assert isinstance(data_schema, dict)

            # 3. POST /checkpoint
            data_ckpt = server_app.trigger_checkpoint()
            assert data_ckpt["status"] == "checkpoint_flushed"
            assert "checkpoint_lsn" in data_ckpt

            # 4. GET /telemetry
            data_telem = server_app.get_telemetry()
            assert "recent_plans" in data_telem

            # 5. POST /query (DDL and DML)
            res_ddl = server_app.execute_query(server_app.QueryRequest(
                sql="CREATE NODE TABLE test_api_vehicles (id INT64 PRIMARY KEY, model STRING, battery_health_pct FLOAT32);"
            ))
            assert res_ddl["status"] == "success"

            res_dml = server_app.execute_query(server_app.QueryRequest(
                sql="INSERT INTO test_api_vehicles (id, model, battery_health_pct) VALUES (101, 'Model Y', 95.0);"
            ))
            assert res_dml["status"] == "success"

            # 6. POST /explain
            res_exp = server_app.explain_query(server_app.QueryRequest(
                sql="SELECT v.id FROM test_api_vehicles v WHERE v.battery_health_pct > 80.0 LIMIT 5;"
            ))
            assert res_exp["status"] == "success"
            assert "explain_text" in res_exp
            assert "AKASIC-HYBRID QUERY PLAN REPORT" in res_exp["explain_text"]

            # 7. POST /api/planner/simulate
            p_res = server_app.simulate_planner(server_app.PlannerSimulateRequest(sigma_g=0.05, gls=1.5, cache_saturation=0.3))
            assert p_res["status"] == "success"
            assert p_res["strategy"] in ["PRE_FILTER", "INLINE", "ADAPTIVE"]
            assert p_res["recommended_ef"] >= 10
            assert "predicted_costs" in p_res
        finally:
            if server_app._conn is not None:
                server_app._conn.close()
                server_app._conn = None
