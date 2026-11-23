
from akasic.api.server.app import (
    QueryRequest,
    execute_query,
    explain_query,
    get_engine_stats,
    get_schema,
    get_telemetry,
    trigger_checkpoint,
    simulate_planner,
    compare_run,
    compare_crash,
    PlannerSimulateRequest,
    CompareRunRequest,
)


def test_server_api_endpoints():
    # 1. GET /stats
    data_stats = get_engine_stats()
    assert data_stats["status"] == "online"
    assert "buffer_manager" in data_stats

    # 2. GET /schema
    data_schema = get_schema()
    assert isinstance(data_schema, dict)

    # 3. POST /checkpoint
    data_ckpt = trigger_checkpoint()
    assert data_ckpt["status"] == "checkpoint_flushed"
    assert "checkpoint_lsn" in data_ckpt

    # 4. GET /telemetry
    data_telem = get_telemetry()
    assert "recent_plans" in data_telem

    # 5. POST /query (DDL and DML)
    res_ddl = execute_query(QueryRequest(
        sql="CREATE NODE TABLE test_api_vehicles (id INT64 PRIMARY KEY, model STRING, battery_health_pct FLOAT32);"
    ))
    assert res_ddl["status"] == "success"

    import random
    vid = random.randint(1, 1000000000)
    res_dml = execute_query(QueryRequest(
        sql=f"INSERT INTO test_api_vehicles (id, model, battery_health_pct) VALUES ({vid}, 'Model Y', 95.0);"
    ))
    assert res_dml["status"] == "success"

    # 6. POST /explain
    res_exp = explain_query(QueryRequest(
        sql="SELECT v.id FROM test_api_vehicles v WHERE v.battery_health_pct > 80.0 LIMIT 5;"
    ))
    assert res_exp["status"] == "success"
    assert "explain_text" in res_exp

    # 7. POST /api/planner/simulate
    p_res = simulate_planner(PlannerSimulateRequest(sigma_g=0.05, gls=1.5, cache_saturation=0.3))
    assert p_res["status"] == "success"
    assert p_res["strategy"] in ["PRE_FILTER", "INLINE", "ADAPTIVE"]
    assert p_res["recommended_ef"] >= 10
    assert "predicted_costs" in p_res

    # 8. POST /api/compare/run
    c_res = compare_run(CompareRunRequest(n_entities=3000))
    assert c_res["status"] == "success"
    assert c_res["scoreboard"]["speed"]["winner"] in ["Akasic", "Decoupled baseline"]
    assert c_res["unified"]["bytes_transferred"] == 0
    assert c_res["decoupled"]["bytes_transferred"] > 0

    # 9. POST /api/compare/crash
    crash_res = compare_crash()
    assert crash_res["status"] == "success"
    assert crash_res["akasic"]["result"] == "CONSISTENT"
    assert crash_res["decoupled"]["result"] == "INCONSISTENT / CORRUPTED"
    assert "AKASIC-HYBRID QUERY PLAN REPORT" in res_exp["explain_text"]
