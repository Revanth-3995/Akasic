import pytest
import numpy as np

from akasic.catalog.schema import TableDef, ColumnDef
from akasic.storage.relational.store import (
    ColumnChunk,
    ZoneMap,
    RelationalTableStore,
    INF_TS,
)


def test_zone_map_pruning():
    zm = ZoneMap(min_val=10, max_val=50, has_nulls=False)

    # = operator
    assert zm.can_prune("=", 5) is True
    assert zm.can_prune("=", 60) is True
    assert zm.can_prune("=", 25) is False

    # < and <= operator
    assert zm.can_prune("<", 10) is True
    assert zm.can_prune("<", 5) is True
    assert zm.can_prune("<", 20) is False

    # > and >= operator
    assert zm.can_prune(">", 50) is True
    assert zm.can_prune(">", 60) is True
    assert zm.can_prune(">", 30) is False

    # BETWEEN operator
    assert zm.can_prune("BETWEEN", 1, 5) is True
    assert zm.can_prune("BETWEEN", 60, 80) is True
    assert zm.can_prune("BETWEEN", 20, 30) is False


def test_column_chunk_encodings():
    # Test dictionary encoding on repetitive strings
    col_def = ColumnDef(name="status", data_type="string")
    values = ["available"] * 50 + ["charging"] * 50
    chunk = ColumnChunk.from_array("status", values, col_def)
    assert chunk.encoding == "DICTIONARY"
    decomp = chunk.get_decompressed_data()
    assert len(decomp) == 100
    assert decomp[0] == "available"
    assert decomp[75] == "charging"


def test_relational_table_store_scan_and_pruning():
    cols = {
        "id": ColumnDef(name="id", data_type="int64", is_pk=True),
        "status": ColumnDef(name="status", data_type="string"),
        "battery_health_pct": ColumnDef(name="battery_health_pct", data_type="float32"),
    }
    table_def = TableDef(table_id=1, name="vehicles", columns=cols)
    store = RelationalTableStore(table_def=table_def, row_group_size=50)

    # Insert 150 rows (will create 3 row groups when flushed)
    for i in range(150):
        store.insert({
            "id": i,
            "status": "available" if i % 2 == 0 else "charging",
            "battery_health_pct": float(i % 100),
        }, commit_ts=100)
    store.flush()

    assert len(store.row_groups) == 3
    assert store.total_rows == 150

    # Point lookup by offset
    row_42 = store.get_row_by_offset(42, snapshot_ts=150)
    assert row_42 is not None
    assert row_42["id"] == 42
    assert row_42["status"] == "available"

    # Vectorized scan with predicate: status = 'available' AND battery_health_pct > 85
    predicates = [
        ("status", "=", "available", None),
        ("battery_health_pct", ">", 85.0, None),
    ]
    offsets, cols_data = store.scan(predicates=predicates, snapshot_ts=150)
    assert len(offsets) > 0
    for stat, bat in zip(cols_data["status"], cols_data["battery_health_pct"]):
        assert stat == "available"
        assert bat > 85.0


def test_mvcc_visibility():
    cols = {
        "id": ColumnDef(name="id", data_type="int64", is_pk=True),
        "val": ColumnDef(name="val", data_type="int32"),
    }
    table_def = TableDef(table_id=2, name="t_mvcc", columns=cols)
    store = RelationalTableStore(table_def=table_def, row_group_size=10)

    # Insert row committed at ts=200
    off = store.insert({"id": 1, "val": 100}, commit_ts=200)
    store.flush()

    # Query before commit ts
    assert store.get_row_by_offset(off, snapshot_ts=150) is None
    # Query at or after commit ts
    assert store.get_row_by_offset(off, snapshot_ts=250) is not None

    # Tombstone row at ts=300
    store.row_groups[0].end_ts[0] = 300
    assert store.get_row_by_offset(off, snapshot_ts=250) is not None
    assert store.get_row_by_offset(off, snapshot_ts=350) is None

