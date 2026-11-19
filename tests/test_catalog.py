import tempfile
from pathlib import Path

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from akasic.catalog.entity_id import (
    MAX_OFFSET,
    MAX_TABLE_ID,
    entity_offset,
    entity_table_id,
    pack_entity_id,
    pack_entity_ids_vectorized,
    unpack_entity_id,
    unpack_entity_ids_vectorized,
)
from akasic.catalog.schema import Catalog, ColumnDef


def test_entity_id_pack_unpack_scalar():
    table_id = 42
    offset = 123456789
    eid = pack_entity_id(table_id, offset)
    
    assert entity_table_id(eid) == table_id
    assert entity_offset(eid) == offset
    
    t_out, o_out = unpack_entity_id(eid)
    assert t_out == table_id
    assert o_out == offset


def test_entity_id_boundaries():
    eid_min = pack_entity_id(0, 0)
    assert unpack_entity_id(eid_min) == (0, 0)

    eid_max = pack_entity_id(MAX_TABLE_ID, MAX_OFFSET)
    assert unpack_entity_id(eid_max) == (MAX_TABLE_ID, MAX_OFFSET)

    with pytest.raises(ValueError):
        pack_entity_id(MAX_TABLE_ID + 1, 0)

    with pytest.raises(ValueError):
        pack_entity_id(0, MAX_OFFSET + 1)


def test_entity_id_vectorized():
    table_ids = np.array([1, 2, 42, 65535], dtype=np.uint64)
    offsets = np.array([100, 200, 9999999, MAX_OFFSET], dtype=np.uint64)

    eids = pack_entity_ids_vectorized(table_ids, offsets)
    assert len(eids) == 4
    
    t_out, o_out = unpack_entity_ids_vectorized(eids)
    np.testing.assert_array_equal(t_out, table_ids)
    np.testing.assert_array_equal(o_out, offsets)


def test_catalog_lifecycle():
    cat = Catalog()
    # Create node table
    cols = [
        ColumnDef(name="id", data_type="int64", is_pk=True),
        ColumnDef(name="model", data_type="string", nullable=False),
        ColumnDef(name="battery_health_pct", data_type="float32", check_expr="battery_health_pct >= 0"),
    ]
    t1 = cat.create_node_table("vehicles", cols, table_id=1)
    assert t1.name == "vehicles"
    assert t1.table_id == 1
    assert "battery_health_pct" in t1.columns

    # Create vector index
    v1 = cat.create_vector_index(
        name="vehicle_embeddings",
        table_name="vehicles",
        column_name="embedding",
        dim=64,
        metric="cosine",
        M=16,
        ef_construction=100
    )
    assert v1.dim == 64
    assert "embedding" in t1.columns

    # Create relationship table
    rel_cols = [
        ColumnDef(name="length_m", data_type="float32"),
        ColumnDef(name="speed_limit_kmh", data_type="int32"),
    ]
    t2 = cat.create_relationship_table(
        name="road_edges",
        src_table="road_nodes",
        dst_table="road_nodes",
        src_col="src_node_id",
        dst_col="dst_node_id",
        columns=rel_cols,
        table_id=2
    )
    assert t2.is_relationship
    assert t2.src_table == "road_nodes"

    # Test serialization to JSON and reload
    with tempfile.TemporaryDirectory() as tmpdir:
        cat_file = Path(tmpdir) / "catalog.json"
        cat.save(cat_file)
        assert cat_file.exists()

        cat_loaded = Catalog.load(cat_file)
        assert cat_loaded.get_table("vehicles") is not None
        assert cat_loaded.get_table(1).name == "vehicles"
        assert cat_loaded.get_table("road_edges").is_relationship
        assert "vehicle_embeddings" in cat_loaded.vector_indexes


@settings(max_examples=100, deadline=None)
@given(
    t_id=st.integers(min_value=0, max_value=MAX_TABLE_ID),
    offset=st.integers(min_value=0, max_value=MAX_OFFSET),
)
def test_entity_id_hypothesis_roundtrip(t_id, offset):
    eid = pack_entity_id(t_id, offset)
    assert entity_table_id(eid) == t_id
    assert entity_offset(eid) == offset
    assert unpack_entity_id(eid) == (t_id, offset)


