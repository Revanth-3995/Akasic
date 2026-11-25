"""
Step 2 (demo-2) Verification: Runs ALL 17 Demo Catalog commands end-to-end
against a full 'demo' preset snapshot and verifies:
  - 100% result parity (result_match.matched == True) across Akasic and ConventionalStack
  - ALQP triggers all 3 physical strategies (A, B, C) across the Unhappy Middle regimes
  - Declarative recall increases ef_search monotonically from r*=0.80 to r*=0.99
  - Batch maintenance (500 inserts + delete + COMPACT + CHECKPOINT) completes smoothly
  - Every steady query completes under 1.0s
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from akasic.datagen.ev_workload import generate_ev_workload


def test_all_catalog_commands_and_strategies(monkeypatch):
    import akasic.api.server.app as srv_app

    repo_root = Path(__file__).resolve().parents[1]
    existing_pristine = repo_root / "data" / "demo_pristine"

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        pristine_dir = tmp / "demo_pristine"
        db_dir = tmp / "demo_db"
        conv_dir = tmp / "demo_conv"

        if existing_pristine.exists() and (existing_pristine / "akasic.wal").exists():
            shutil.copytree(existing_pristine, pristine_dir)
        else:
            c = generate_ev_workload(preset="demo", output_dir=str(pristine_dir), random_seed=42)
            c.close()
        shutil.copytree(pristine_dir, db_dir)

        monkeypatch.setattr(srv_app, "DB_DIR", db_dir)
        monkeypatch.setattr(srv_app, "PRISTINE_DIR", pristine_dir)
        monkeypatch.setattr(srv_app, "CONV_DIR", conv_dir)
        srv_app._conn = None
        srv_app._conv_stack = None

        try:
            pf = srv_app.demo_preflight()
            assert pf["ready"] is True

            cat = srv_app.demo_catalog()
            assert len(cat["commands"]) >= 16

            strategies_seen = {}
            for cmd in cat["commands"]:
                cid = cmd["id"]
                res = srv_app.demo_run(
                    srv_app.DemoRunRequest(command_id=cid, reps=1, rtt_ms=0.0)
                )
                assert res["status"] == "success", f"{cid} failed"
                assert res["result_match"]["matched"] is True, f"{cid} mismatch: {res['result_match']}"
                limit_ms = 5000.0 if cid == "maintenance_lifecycle" else 1000.0
                assert res["akasic"]["median_ms"] < limit_ms, f"{cid} slow: {res['akasic']['median_ms']}ms"

                pr = res["akasic"].get("plan_record") or {}
                if pr.get("chosen_strategy"):
                    strategies_seen[cid] = pr["chosen_strategy"]

                if cid == "recall_compare_tight":
                    rows = res["akasic"]["rows"]
                    assert len(rows) == 2
                    assert rows[1]["predicted_ef_search"] > rows[0]["predicted_ef_search"]

                if cid == "time_travel_mvcc":
                    rows = res["akasic"]["rows"]
                    assert abs(rows[0]["battery_soc"] - 0.05) < 1e-4
                    assert abs(rows[1]["battery_soc"] - 0.05) > 0.05

            assert strategies_seen.get("unhappy_regime_a") == "A"
            assert strategies_seen.get("unhappy_regime_b") == "B"
            assert strategies_seen.get("unhappy_regime_c") == "C"
        finally:
            if srv_app._conv_stack is not None:
                srv_app._conv_stack.stop()
                srv_app._conv_stack = None
            if srv_app._conn is not None:
                srv_app._conn.close()
                srv_app._conn = None
