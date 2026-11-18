import pytest
import tempfile
import numpy as np
from pathlib import Path

from akasic.catalog.entity_id import pack_entity_id
from akasic.catalog.schema import Catalog, ColumnDef, VectorIndexDef
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.graph.delta import EdgeDeltaBuffer
from akasic.storage.graph.csr import CSRGraph
from akasic.storage.vector.lsm import HNSWLSMTree
from akasic.storage.wal.wal import WALManager
from akasic.storage.wal.recovery import RecoveryManager


def test_wal_crc32_and_truncation():
    with tempfile.TemporaryDirectory() as tmpdir:
        wal_file = Path(tmpdir) / "test.wal"
        wal = WALManager(wal_file)

        # Append 3 records
        r1 = wal.append(txn_id=1, op_type="BEGIN", entity_id=0, store_tag="SYS", payload={})
        r2 = wal.append(txn_id=1, op_type="INSERT_REL", entity_id=pack_entity_id(1, 0), store_tag="REL", payload={"row": {"id": 1, "val": 42}})
        r3 = wal.append(txn_id=1, op_type="COMMIT", entity_id=0, store_tag="SYS", payload={}, commit_ts=105)
        wal.close()

        # Re-open and verify
        wal_reader = WALManager(wal_file)
        recs = list(wal_reader.read_all_records())
        assert len(recs) == 3
        assert recs[0].op_type == "BEGIN"
        assert recs[1].op_type == "INSERT_REL"
        assert recs[2].op_type == "COMMIT"
        wal_reader.close()

        # Corrupt file by appending partial byte header
        with open(wal_file, "ab") as f:
            f.write(b"\x00\x00\x00\x10junk")

        wal_reader2 = WALManager(wal_file)
        recs2 = list(wal_reader2.read_all_records())
        # Truncated record is safely skipped
        assert len(recs2) == 3
        wal_reader2.close()


def test_crash_recovery_atomic_cross_store():
    with tempfile.TemporaryDirectory() as tmpdir:
        wal_file = Path(tmpdir) / "engine.wal"
        wal = WALManager(wal_file)

        # Catalog setup
        cat = Catalog()
        cols = [ColumnDef(name="id", data_type="int64", is_pk=True), ColumnDef(name="name", data_type="string")]
        cat.create_node_table("vehicles", cols, table_id=1)
        cat.create_relationship_table("road_edges", "road_nodes", "road_nodes", "src", "dst", [ColumnDef(name="len", data_type="float32")], table_id=2)
        cat.create_vector_index("v_idx", "vehicles", "embedding", dim=4)

        # Transaction 1 (Committed): Atomic insert of relational row + graph edge + vector embedding
        t1_eid = pack_entity_id(1, 0)
        wal.append(txn_id=1, op_type="BEGIN", entity_id=0, store_tag="SYS", payload={})
        wal.append(txn_id=1, op_type="INSERT_REL", entity_id=t1_eid, store_tag="REL", payload={"row": {"id": 100, "name": "Tesla"}})
        wal.append(txn_id=1, op_type="INSERT_EDGE", entity_id=pack_entity_id(2, 0), store_tag="GRAPH", payload={"edge_id": 1, "src": 0, "dst": 1, "props": {"len": 50.0}})
        wal.append(txn_id=1, op_type="INSERT_VEC", entity_id=t1_eid, store_tag="VEC", payload={"index_name": "v_idx", "vector": [1.0, 0.0, 0.0, 0.0]})
        wal.append(txn_id=1, op_type="COMMIT", entity_id=0, store_tag="SYS", payload={}, commit_ts=200)

        # Transaction 2 (Uncommitted / Crashed in flight)
        t2_eid = pack_entity_id(1, 1)
        wal.append(txn_id=2, op_type="BEGIN", entity_id=0, store_tag="SYS", payload={})
        wal.append(txn_id=2, op_type="INSERT_REL", entity_id=t2_eid, store_tag="REL", payload={"row": {"id": 101, "name": "Rivian"}})
        # No COMMIT written for txn 2
        wal.close()

        # Crash restart: Fresh in-memory stores
        rel_store = RelationalTableStore(cat.get_table("vehicles"))
        delta_buffer = EdgeDeltaBuffer()
        vec_tree = HNSWLSMTree(dim=4, metric="cosine")

        rec_wal = WALManager(wal_file)
        recovery = RecoveryManager(rec_wal, cat)
        stats = recovery.recover(
            relational_stores={"vehicles": rel_store},
            graph_deltas={"road_edges": delta_buffer},
            vector_trees={"v_idx": vec_tree},
        )
        rec_wal.close()

        assert stats.committed_txns == 1
        assert stats.aborted_txns == 1
        assert stats.records_replayed == 3

        # Verify stores have T1 committed data
        assert rel_store.total_rows == 1
        row = rel_store.get_row_by_offset(0, snapshot_ts=250)
        assert row["name"] == "Tesla"
        assert rel_store.get_row_by_offset(1, snapshot_ts=250) is None  # T2 discarded

        assert len(delta_buffer) == 1
        assert len(vec_tree.memtable) == 1
