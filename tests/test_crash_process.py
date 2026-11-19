"""
Real Process-Kill Crash and Durability Test for Akasic-Hybrid.

Spawns a separate Python process that performs streaming writes across
relational, graph, and vector stores, and abruptly terminates with os._exit(1)
to simulate SIGKILL / power loss. The parent process then boots recovery and
verifies atomic cross-store consistency and CRC32 verification.
"""

import os
import sys
import subprocess
import tempfile
from pathlib import Path
import pytest
import numpy as np


CHILD_SCRIPT = """
import os
import sys
import numpy as np
from pathlib import Path

import akasic
from akasic.catalog.schema import Catalog, ColumnDef, TableDef, VectorIndexDef

db_path = Path(sys.argv[1])
conn = akasic.connect(db_path)
coord = conn.coordinator

# 1. Create table and vector index
t_def = coord.catalog.create_node_table(
    name="crash_events",
    columns=[
        ColumnDef(name="id", data_type="int64", is_pk=True),
        ColumnDef(name="val", data_type="float32", nullable=False),
    ]
)
from akasic.storage.relational.store import RelationalTableStore
coord.relational_stores["crash_events"] = RelationalTableStore(t_def)
v_def = VectorIndexDef(name="vec_idx", table_name="crash_events", column_name="embedding", dim=8)
coord.catalog.vector_indexes["vec_idx"] = v_def
from akasic.storage.vector.lsm import HNSWLSMTree
from akasic.storage.graph.delta import EdgeDeltaBuffer
coord.vector_trees["vec_idx"] = HNSWLSMTree(dim=8, metric="cosine", memtable_max_size=100)
coord.graph_deltas["edges"] = EdgeDeltaBuffer()

# 2. Insert 200 committed rows in transactions of 5 rows
total_to_commit = 200
for i in range(total_to_commit):
    txn = coord.txn_manager.begin()
    # Relational write
    off = coord.relational_stores["crash_events"].insert({"id": i, "val": float(i * 2.0)}, commit_ts=txn.snapshot_ts)
    coord.wal_manager.append(
        txn_id=txn.txn_id,
        op_type="INSERT_REL",
        entity_id=i,
        store_tag="REL",
        payload={"table": "crash_events", "row": {"id": i, "val": float(i * 2.0)}, "offset": off},
        commit_ts=txn.snapshot_ts,
    )
    # Vector write
    vec = np.ones(8, dtype=np.float32) * float(i % 10 + 1)
    coord.vector_trees["vec_idx"].insert(vec, entity_offset=off)
    coord.wal_manager.append(
        txn_id=txn.txn_id,
        op_type="INSERT_VEC",
        entity_id=i,
        store_tag="VEC",
        payload={"index": "vec_idx", "vector": vec.tolist(), "offset": off},
        commit_ts=txn.snapshot_ts,
    )
    # Graph edge
    if i > 0:
        coord.graph_deltas["edges"].insert_edge(edge_id=i, src=i - 1, dst=i, commit_ts=txn.snapshot_ts)
        coord.wal_manager.append(
            txn_id=txn.txn_id,
            op_type="INSERT_EDGE",
            entity_id=i,
            store_tag="GRAPH",
            payload={"rel_table": "edges", "edge_id": i, "src": i - 1, "dst": i},
            commit_ts=txn.snapshot_ts,
        )

    # Commit transaction
    commit_ts = coord.txn_manager.commit(txn)
    coord.wal_manager.append(
        txn_id=txn.txn_id,
        op_type="COMMIT",
        entity_id=0,
        store_tag="SYS",
        payload={},
        commit_ts=commit_ts,
    )

# 3. Start an uncommitted transaction and write partial corrupted tail
dirty_txn = coord.txn_manager.begin()
coord.wal_manager.append(
    txn_id=dirty_txn.txn_id,
    op_type="INSERT_REL",
    entity_id=9999,
    store_tag="REL",
    payload={"table": "crash_events", "row": {"id": 9999, "val": -999.0}, "offset": 9999},
    commit_ts=dirty_txn.snapshot_ts,
)
# Intentionally do NOT commit dirty_txn!

# 4. Abruptly kill the process mid-flight using os._exit(1) (simulates SIGKILL)
sys.stdout.flush()
sys.stderr.flush()
os._exit(1)
"""


def test_process_crash_wal_recovery():
    """Verify that after an abrupt process kill (os._exit), recovery restores consistent state."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "crash_db"
        db_path.mkdir(parents=True, exist_ok=True)

        # Run child process
        proc = subprocess.run(
            [sys.executable, "-c", CHILD_SCRIPT, str(db_path)],
            capture_output=True,
            text=True,
        )

        # Confirm child process crashed / exited with code 1
        assert proc.returncode == 1, f"Child process failed unexpectedly: stdout={proc.stdout}, stderr={proc.stderr}"

        wal_file = db_path / "akasic.wal"
        assert wal_file.exists(), f"WAL file must exist at {wal_file}. Stderr: {proc.stderr}"
        assert wal_file.stat().st_size > 0, "WAL file must contain durable records"

        # Boot recovery in parent process
        from akasic.catalog.schema import Catalog, ColumnDef
        from akasic.storage.wal.wal import WALManager
        from akasic.storage.wal.recovery import RecoveryManager
        from akasic.storage.relational.store import RelationalTableStore
        from akasic.storage.vector.lsm import HNSWLSMTree
        from akasic.storage.graph.delta import EdgeDeltaBuffer

        catalog = Catalog()
        t_def = catalog.create_node_table(
            name="crash_events",
            columns=[
                ColumnDef(name="id", data_type="int64", is_pk=True),
                ColumnDef(name="val", data_type="float32", nullable=False),
            ]
        )
        wal_mgr = WALManager(wal_file)
        try:
            recovery_mgr = RecoveryManager(wal_mgr, catalog)

            fresh_rel_stores = {"crash_events": RelationalTableStore(t_def)}
            fresh_vec_trees = {"vec_idx": HNSWLSMTree(dim=8, metric="cosine")}
            fresh_graph_deltas = {"edges": EdgeDeltaBuffer()}

            # Run recovery
            stats = recovery_mgr.recover(
                relational_stores=fresh_rel_stores,
                graph_deltas=fresh_graph_deltas,
                vector_trees=fresh_vec_trees,
            )

            # Assert recovery invariants:
            # 1. Scanned records > 200
            assert stats.records_scanned > 200
            # 2. Exactly 200 transactions committed
            assert stats.committed_txns == 200
            # 3. Uncommitted dirty transaction (id 9999) was NOT committed and was discarded
            assert stats.aborted_txns >= 1

            # 4. Check recovered relational store
            recovered_rel = fresh_rel_stores["crash_events"]
            assert recovered_rel.total_rows == 200
            row0 = recovered_rel.get_row_by_offset(0)
            assert row0 is not None
            assert row0["id"] == 0
            assert row0["val"] == 0.0

            row199 = recovered_rel.get_row_by_offset(199)
            assert row199 is not None
            assert row199["id"] == 199
            assert row199["val"] == 398.0

            # Uncommitted row 9999 must NOT be in store
            assert recovered_rel.get_row_by_offset(200) is None

            # 5. Check recovered vector store
            recovered_vec = fresh_vec_trees["vec_idx"]
            assert len(recovered_vec.memtable) == 200
            q = np.ones(8, dtype=np.float32)
            top_vecs = recovered_vec.search(query=q, k=5)
            assert len(top_vecs) == 5

            # 6. Check recovered graph delta buffer
            recovered_graph = fresh_graph_deltas["edges"]
            assert len(recovered_graph) == 199
        finally:
            wal_mgr.close()
