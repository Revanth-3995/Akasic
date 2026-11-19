
from akasic.api.server.app import (
    QueryRequest,
    execute_query,
    explain_query,
    get_engine_stats,
    get_schema,
    get_telemetry,
    trigger_checkpoint,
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
    assert "AKASIC-HYBRID QUERY PLAN REPORT" in res_exp["explain_text"]
