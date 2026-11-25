"""API and simulator tests for Step 1 (demo-1): ConventionalStack & /api/demo/* routes."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from akasic.datagen.ev_workload import generate_ev_workload


def test_demo_api_and_conventional_stack(monkeypatch):
    import akasic.api.server.app as srv_app

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        pristine_dir = tmp / "demo_pristine"
        db_dir = tmp / "demo_db"
        conv_dir = tmp / "demo_conventional"

        c = generate_ev_workload(preset="tiny", output_dir=str(pristine_dir), random_seed=42)
        c.close()
        shutil.copytree(pristine_dir, db_dir)

        monkeypatch.setattr(srv_app, "DB_DIR", db_dir)
        monkeypatch.setattr(srv_app, "PRISTINE_DIR", pristine_dir)
        monkeypatch.setattr(srv_app, "CONV_DIR", conv_dir)
        srv_app._conn = None
        srv_app._conv_stack = None

        try:
            # 1. Preflight check
            pf = srv_app.demo_preflight()
            assert pf["ready"] is True
            assert pf["conventional"]["graph_worker"]["connected"] is True
            assert pf["conventional"]["vector_worker"]["connected"] is True
            assert pf["conventional"]["graph_worker"]["pid"] is not None
            assert pf["conventional"]["vector_worker"]["pid"] is not None

            # 2. Catalog + tours check
            cat = srv_app.demo_catalog()
            assert len(cat["commands"]) >= 16
            assert "tour_8min" in cat["tours"] and "tour_3min" in cat["tours"]

            # 3. Run flagship hybrid query head-to-head with RTT projection check
            hyb = srv_app.demo_run(
                srv_app.DemoRunRequest(command_id="hybrid_predictive_safety", reps=3, rtt_ms=2.0)
            )
            assert hyb["status"] == "success"
            assert hyb["result_match"]["matched"] is True
            assert hyb["akasic"]["bytes_transferred"] == 0
            assert hyb["akasic"]["ipc_round_trips"] == 0
            assert hyb["conventional"]["bytes_transferred"] > 0
            assert hyb["conventional"]["ipc_round_trips"] >= 2
            assert hyb["conventional"]["provenance"] == "LIVE"
            assert hyb["projection"]["enabled"] is True
            assert hyb["projection"]["provenance"] == "PROJECTION"
            assert hyb["projection"]["conv_projected_total_ms"] > hyb["conventional"]["median_ms"]

            # 4. Run real OS child-process crash test
            cr = srv_app.demo_crash()
            assert cr["entry"]["akasic"]["exit_code"] != 0
            assert cr["entry"]["akasic"]["orphans_found"] == 0
            assert cr["entry"]["conventional"]["exit_code"] != 0
            assert cr["entry"]["conventional"]["sqlite_rows_committed"] == 1
            assert cr["entry"]["conventional"]["orphans_found"] == 1

            # 5. Live state HUD check
            st = srv_app.demo_state()
            assert st["wal_lsn"] > 0

            # 6. Planner simulation check
            pl = srv_app.simulate_planner(srv_app.PlannerSimulateRequest(sigma_g=0.10, gls=2.0))
            assert pl["strategy_code"] in ("A", "B", "C")

            # 7. Full pristine reset under 10 seconds
            rs = srv_app.demo_reset()
            assert rs["within_10s"] is True
            assert rs["status"] == "reset_complete"
        finally:
            if srv_app._conv_stack is not None:
                srv_app._conv_stack.stop()
                srv_app._conv_stack = None
            if srv_app._conn is not None:
                srv_app._conn.close()
                srv_app._conn = None
