import pytest
import tempfile
from pathlib import Path

import akasic
from akasic.datagen.ev_workload import generate_ev_workload


def test_ev_schema_invariants():
    with tempfile.TemporaryDirectory() as tmpdir:
        conn = generate_ev_workload(preset="tiny", output_dir=tmpdir)
        try:
            coord = conn.coordinator

            # Invariant 1: Vehicle status must belong to valid enumeration
            valid_statuses = {"available", "charging", "in_service", "maintenance", "offline"}
            veh_store = coord.relational_stores["vehicles"]
            for i in range(veh_store.total_rows):
                row = veh_store.get_row_by_offset(i)
                assert row is not None
                assert row["status"] in valid_statuses
                assert 0.0 <= row["battery_health_pct"] <= 100.0

            # Invariant 2: Road graph connectivity
            csr = coord.graph_csrs["road_edges"]
            assert csr.num_nodes > 0
            total_edges = sum(csr.out_degree(u) for u in range(csr.num_nodes))
            assert total_edges > 0

            # Invariant 3: Maintenance report embeddings match entities
            rep_store = coord.relational_stores["maintenance_reports"]
            rep_tree = coord.vector_trees["report_embeddings"]
            assert rep_store.total_rows > 0
            # Check that reports have corresponding vector embeddings
            total_vecs = len(rep_tree.memtable) + sum(s.num_vectors for s in rep_tree.segments)
            assert total_vecs == rep_store.total_rows
        finally:
            conn.close()
