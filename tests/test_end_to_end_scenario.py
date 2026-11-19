"""
End-to-End Scenario Verification for Akasic-Hybrid.

Executes the Part A11 Predictive-Safety and Emergency-Reroute Pipeline
across relational filters, road-graph BFS, transformer sliding windows,
and semantic vector search with declarative recall bounds.
"""

import tempfile

from akasic.api.scenarios.predictive_safety import execute_predictive_safety_pipeline
from akasic.datagen.ev_workload import generate_ev_workload


def test_predictive_safety_scenario_end_to_end():
    with tempfile.TemporaryDirectory() as tmpdir:
        # Generate seeded dataset
        conn = generate_ev_workload(preset="tiny", output_dir=tmpdir)
        try:
            res = execute_predictive_safety_pipeline(conn)
            assert res["status"] == "success"
            assert res["scenario"] == "predictive_safety_emergency_reroute"
            assert "recommendations" in res

            recs = res["recommendations"]
            assert len(recs) > 0, "Pipeline must return at least one viable emergency station"

            top_rec = recs[0]
            assert "target_charger_id" in top_rec
            assert "charger_name" in top_rec
            assert "distance_km" in top_rec
            assert top_rec["distance_km"] >= 0.0
            assert "grid_load_margin_pct" in top_rec
            assert top_rec["grid_load_margin_pct"] >= 15.0  # Constraint enforced in pipeline
            assert "similar_incident_title" in top_rec
            assert "combined_safety_score" in top_rec
            assert top_rec["execution_time_ms"] > 0.0
            assert "pipeline_breakdown_ms" in top_rec
        finally:
            conn.close()
