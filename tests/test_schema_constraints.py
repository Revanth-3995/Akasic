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


def test_relational_store_integrity_constraints():
    from akasic.catalog.schema import TableDef, ColumnDef
    from akasic.storage.relational.store import RelationalTableStore, IntegrityError

    cols = {
        "id": ColumnDef(name="id", data_type="int64", is_pk=True),
        "username": ColumnDef(name="username", data_type="string", nullable=False, is_unique=True),
        "battery_soc": ColumnDef(
            name="battery_soc",
            data_type="float32",
            nullable=False,
            check_expr="battery_soc >= 0.0 AND battery_soc <= 1.0",
        ),
    }
    t_def = TableDef(table_id=10, name="users_test", columns=cols, primary_key=["id"])
    store = RelationalTableStore(t_def)

    # Valid insert
    store.insert({"id": 1, "username": "alice", "battery_soc": 0.85})
    assert store.total_rows == 1

    # Invariant 1: Duplicate primary key must raise IntegrityError
    with pytest.raises(IntegrityError, match="PRIMARY KEY constraint failed"):
        store.insert({"id": 1, "username": "bob", "battery_soc": 0.50})

    # Invariant 2: NOT NULL column missing / None must raise IntegrityError
    with pytest.raises(IntegrityError, match="NOT NULL constraint failed"):
        store.insert({"id": 2, "username": None, "battery_soc": 0.50})

    # Invariant 3: UNIQUE column duplicate must raise IntegrityError
    with pytest.raises(IntegrityError, match="UNIQUE constraint failed"):
        store.insert({"id": 3, "username": "alice", "battery_soc": 0.50})

    # Invariant 4: CHECK constraint violated (battery_soc > 1.0) must raise IntegrityError
    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
        store.insert({"id": 4, "username": "charlie", "battery_soc": 1.50})

    # Invariant 5: CHECK constraint violated (battery_soc < 0.0) must raise IntegrityError
    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
        store.insert({"id": 5, "username": "david", "battery_soc": -0.20})

    # Valid insert should succeed
    store.insert({"id": 6, "username": "eve", "battery_soc": 0.0})
    assert store.total_rows == 2

