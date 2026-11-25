"""
Integration tests for Part 2 Steps 7-10 (conn-1..conn-4):
  - Real PostgreSQL, Neo4j, and Qdrant connectors + password masking
  - Dry-run plan + batched WAL-logged import into isolated Workspace DB + query verification
  - Live three-way head-to-head (Akasic vs Simulated vs Real PostgreSQL+Neo4j+Qdrant)
  - Real crash test mid-write against PostgreSQL

Skips cleanly ONLY if the optional local servers (scripts/real_stack.py) are not running.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import pytest


def test_real_connectors_import_and_three_way(monkeypatch):
    import akasic.api.server.app as srv_app
    from akasic.demo.real_stack_adapter import RealConventionalStack

    rs = RealConventionalStack()
    if not rs.is_ready():
        pytest.skip("Managed local real stack (PostgreSQL+Neo4j+Qdrant) is not running/seeded.")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        ws_dir = tmp / "workspace_db"
        cfg_path = tmp / "connections.local.json"
        conv_dir = tmp / "demo_conv"

        monkeypatch.setattr(srv_app, "WORKSPACE_DIR", ws_dir)
        monkeypatch.setattr(srv_app, "CONNECTIONS_CFG_PATH", cfg_path)
        monkeypatch.setattr(srv_app, "CONV_DIR", conv_dir)
        srv_app._ws_conn = None
        srv_app._conn_mgr = None
        srv_app._conv_stack = None
        srv_app._real_stack_exec = None

        try:
            # 1. List connectors + check password masking on custom profile
            saved = srv_app.upsert_connector(srv_app.ConnectorUpsertRequest(
                kind="postgres",
                name="Custom PG Profile",
                config={"host": "127.0.0.1", "port": 15432, "dbname": "akasic_demo", "user": "postgres", "password": "supersecret_pw"},
            ))
            assert saved["profile"]["config"]["password"] == "********"
            assert saved["profile"]["has_secret"] is True

            conns = srv_app.list_connectors()
            assert conns["real_stack_ready"] is True
            assert len(conns["profiles"]) >= 4

            # 2. Test & introspect all 3 live servers
            for cid in ("local-postgres", "local-neo4j", "local-qdrant"):
                t_res = srv_app.test_connector(cid)
                assert t_res["connected"] is True, f"{cid} failed: {t_res}"
                intro = srv_app.introspect_connector(cid)
                assert intro["provenance"] == "LIVE"

            # 3. Import wizard: dry run + execute from PostgreSQL, Neo4j, and Qdrant into Workspace DB
            plan_pg = srv_app.api_import_plan(srv_app.ImportRequest(connector_id="local-postgres", selections={"tables": ["vehicles", "charging_stations"]}))
            assert plan_pg["total_objects"] == 315

            imp_pg = srv_app.api_import_execute(srv_app.ImportRequest(connector_id="local-postgres", selections={"tables": ["vehicles", "charging_stations"]}))
            assert imp_pg["all_verified"] is True

            imp_n4j = srv_app.api_import_execute(srv_app.ImportRequest(connector_id="local-neo4j", selections={"labels": ["Vehicle"], "relationship_types": ["CAN_REACH"]}))
            assert imp_n4j["all_verified"] is True

            imp_qd = srv_app.api_import_execute(srv_app.ImportRequest(connector_id="local-qdrant", selections={"collections": ["report_embeddings"]}))
            assert imp_qd["all_verified"] is True

            ws_schema = srv_app.workspace_schema()
            tbl_names = {r["table_name"] for r in ws_schema["tables"]}
            assert {"vehicles", "charging_stations", "CAN_REACH", "vec_report_embeddings"}.issubset(tbl_names)

            ws_q = srv_app.workspace_query(srv_app.QueryRequest(sql="SELECT v.id, v.model FROM vehicles v WHERE v.battery_soc < 0.20 LIMIT 5;"))
            assert ws_q["status"] == "success" and ws_q["total_count"] == 5

            # 4. Three-way head-to-head execution on Demo Mode (Akasic vs Sim vs Real PG+Neo4j+Qdrant)
            three = srv_app.demo_run(srv_app.DemoRunRequest(
                command_id="hybrid_predictive_safety",
                reps=2,
                baseline_mode="three_way",
            ))
            assert three["status"] == "success"
            assert three["conventional"]["supported"] is True
            assert three["real_stack"]["supported"] is True
            assert three["real_stack"]["label"] == "PostgreSQL + Neo4j + Qdrant (real, localhost)"
            assert len(three["real_stack"]["rows"]) == 5

            # 5. Real crash test against PostgreSQL + Neo4j + Qdrant
            rcr = srv_app.demo_crash(srv_app.DemoCrashRequest(mode="real"))
            assert rcr["entry"]["akasic"]["orphans_found"] == 0
            assert rcr["entry"]["conventional"]["postgres_rows_committed"] == 1
            assert rcr["entry"]["conventional"]["orphans_found"] == 1
        finally:
            if srv_app._ws_conn is not None:
                srv_app._ws_conn.close()
                srv_app._ws_conn = None
            if srv_app._conv_stack is not None:
                srv_app._conv_stack.stop()
                srv_app._conv_stack = None
            if srv_app._conn is not None:
                srv_app._conn.close()
                srv_app._conn = None
