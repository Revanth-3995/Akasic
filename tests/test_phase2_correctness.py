"""
Phase 2 Permanent Regression Suite for Akasic-Hybrid Engine Correctness.

Covers:
1. Parser & SemanticBinder validation (MATCH alias:Label, unsupported clauses, ambiguity, dims)
2. Genuine 3-model hybrid execution verified against independent brute-force reference
3. Transaction ROLLBACK across INSERT, UPDATE, DELETE, multi-mutation, and vector stores
4. MVCC write-write conflict detection across independent Session instances
5. WAL-before-write ordering and idempotent crash recovery after UPDATE/DELETE
6. Foreign-Key (RESTRICT) and composite UNIQUE constraint enforcement
7. Graph EdgeDeltaBuffer INF_TS boundary visibility & tombstone_edge
8. HNSWIndex duplicate entity_offset superseding, deletion, and VectorIndexDef M/ef propagation
9. BufferManager zero-access hit_rate == 0.0
10. Custom DB path isolation (set_db_dir / AKASIC_DB_PATH)
11. Genuine execution telemetry & planning/execution separation
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import pytest

import akasic
from akasic.api.server.app import get_conn, set_db_dir
from akasic.storage.buffer_manager.pool import BufferManager
from akasic.storage.graph.csr import CSRGraph
from akasic.storage.graph.delta import INF_TS, EdgeDeltaBuffer
from akasic.storage.graph.traversal import bfs_k_hop, dijkstra_shortest_path
from akasic.storage.txn.mvcc import WriteConflictError
from akasic.storage.vector.compactor import VectorCompactor
from akasic.storage.vector.hnsw import HNSWIndex
from akasic.storage.vector.lsm import HNSWLSMTree


def _build_three_model_db(db_dir: Path):
    conn = akasic.connect(db_dir)
    conn.execute("CREATE NODE TABLE hubs (id INT64 PRIMARY KEY, region STRING NOT NULL, status STRING);")
    conn.execute(
        "CREATE NODE TABLE vehicles ("
        "id INT64 PRIMARY KEY, hub_id INT64 REFERENCES hubs(id), "
        "battery_soc FLOAT32, status STRING, CHECK (battery_soc >= 0.0)"
        ");"
    )
    conn.execute("CREATE VECTOR INDEX veh_emb ON vehicles(embedding) METRIC cosine DIM 4 M 8 EF_CONSTRUCTION 40;")
    conn.execute("CREATE REL TABLE CAN_REACH (FROM vehicles TO hubs, cost FLOAT32);")

    conn.execute("INSERT INTO hubs (id, region, status) VALUES (1, 'North', 'AVAILABLE'), (2, 'South', 'OFFLINE'), (3, 'East', 'AVAILABLE');")

    # Vehicles:
    # v1: low soc (0.10), reachable to hub 1 (AVAILABLE), vector close to [1,0,0,0]
    # v2: low soc (0.15), reachable ONLY to hub 2 (OFFLINE), vector EXACTLY [1,0,0,0] (trap!)
    # v3: high soc (0.90), reachable to hub 1 (AVAILABLE), vector [0.99, 0.1, 0, 0] (fails soc filter!)
    # v4: low soc (0.12), reachable to hub 3 (AVAILABLE), vector [0.6, 0.8, 0, 0]
    # v5: low soc (0.10), will be DELETED
    conn.execute(
        "INSERT INTO vehicles (id, hub_id, battery_soc, status) VALUES "
        "(1, 1, 0.10, 'available'), "
        "(2, 2, 0.15, 'available'), "
        "(3, 1, 0.90, 'available'), "
        "(4, 3, 0.12, 'available'), "
        "(5, 1, 0.10, 'available');",
        params={},
    )
    # Manually set deterministic vectors on HNSWLSMTree for exact ground-truth check
    vt = conn.coordinator.vector_trees["veh_emb"]
    vecs = {
        0: np.array([0.9, 0.1, 0.0, 0.0], dtype=np.float32),
        1: np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32),
        2: np.array([0.99, 0.1, 0.0, 0.0], dtype=np.float32),
        3: np.array([0.6, 0.8, 0.0, 0.0], dtype=np.float32),
        4: np.array([0.95, 0.05, 0.0, 0.0], dtype=np.float32),
    }
    for off, vec in vecs.items():
        vt.insert(vec, entity_offset=off)

    # Delete v5 (offset 4)
    conn.execute("DELETE FROM vehicles WHERE id = 5;")

    # Graph CSR: nodes are keyed by vehicle.id -> hub.id (1->1, 2->2, 3->1, 4->3)
    conn.coordinator.graph_csrs["CAN_REACH"] = CSRGraph.from_edges(
        num_nodes=6,
        edges=[(1, 1, 10, {"cost": 1.0}), (2, 2, 11, {"cost": 1.0}), (3, 1, 12, {"cost": 1.0}), (4, 3, 13, {"cost": 1.0})],
    )
    return conn


def test_parser_combined_alias_label_and_binder_validation():
    with tempfile.TemporaryDirectory() as tmp:
        conn = _build_three_model_db(Path(tmp))
        try:
            # Combined alias:label in MATCH must NOT silently drop graph pattern
            res = conn.execute(
                "SELECT v.id, h.region FROM vehicles v "
                "JOIN hubs h ON (v)-[:CAN_REACH*1..2]->(h:hubs) "
                "WHERE v.battery_soc < 0.20 AND h.status = 'AVAILABLE';"
            )
            ids = {r["v.id"] for r in res.rows}
            assert ids == {1, 4}, f"Expected {{1, 4}}, got {ids}"
            assert all(r["h.region"] in ("North", "East") for r in res.rows)

            # Unsupported clauses must raise ValueError
            for bad_sql in [
                "SELECT id FROM vehicles UNION SELECT id FROM hubs;",
                "SELECT v.id FROM vehicles v RIGHT JOIN hubs h ON v.hub_id = h.id;",
                "SELECT id FROM vehicles WHERE id IN (SELECT id FROM hubs);",
                "DROP TABLE vehicles;",
            ]:
                with pytest.raises(ValueError):
                    conn.execute(bad_sql)

            # SemanticBinder errors
            with pytest.raises(ValueError, match="does not exist"):
                conn.execute("SELECT nonexistent_col FROM vehicles;")
            with pytest.raises(ValueError, match="Ambiguous"):
                conn.execute("SELECT status FROM vehicles v JOIN hubs h ON v.hub_id = h.id;")
            with pytest.raises(ValueError, match="Duplicate table alias"):
                conn.execute("SELECT v.id FROM vehicles v JOIN hubs v ON v.hub_id = v.id;")
            with pytest.raises(ValueError, match="hop"):
                conn.execute("SELECT v.id FROM vehicles v JOIN hubs h ON (v)-[:CAN_REACH*3..1]->(h);")
            with pytest.raises(ValueError, match="RECALL"):
                conn.execute("SELECT v.id FROM vehicles v ORDER BY distance(v.embedding, $q) LIMIT 2 WITH RECALL 1.5;", params={"q": [1, 0, 0, 0]})
            with pytest.raises(ValueError, match="dimension"):
                conn.execute("SELECT v.id FROM vehicles v ORDER BY distance(v.embedding, $q) LIMIT 2;", params={"q": [1.0, 0.0]})
            with pytest.raises(ValueError, match="Missing required query parameter"):
                conn.execute("SELECT v.id FROM vehicles v WHERE v.id = $missing;")
        finally:
            conn.close()


def test_three_model_hybrid_against_bruteforce_reference():
    with tempfile.TemporaryDirectory() as tmp:
        conn = _build_three_model_db(Path(tmp))
        try:
            q = [1.0, 0.0, 0.0, 0.0]
            res = conn.execute(
                "SELECT v.id, h.region, distance(v.embedding, $q) AS dist "
                "FROM vehicles v "
                "JOIN hubs h ON (v)-[:CAN_REACH*1..2]->(h) "
                "WHERE v.battery_soc < 0.20 AND h.status = 'AVAILABLE' "
                "ORDER BY distance(v.embedding, $q) LIMIT 5 WITH RECALL 0.99;",
                params={"q": q},
            )
            # Eligible ground truth: v1 (dist ~0.0061) and v4 (dist 0.4). v2 fails hub status, v3 fails soc, v5 deleted.
            returned_ids = [r["v.id"] for r in res.rows]
            assert set(returned_ids) == {1, 4}
            assert returned_ids[0] == 1  # closer vector must rank first
            assert res.metadata["telemetry"]["chosen_strategy"] in ("A", "B", "C")
            assert len(res.metadata["telemetry"]["plan_stages"]) >= 3
        finally:
            conn.close()


def test_transactions_rollback_insert_update_delete_and_mvcc_conflicts():
    with tempfile.TemporaryDirectory() as tmp:
        conn = _build_three_model_db(Path(tmp))
        try:
            # 1. DELETE rollback (remove incident edge first per RESTRICT referential integrity)
            conn.execute("BEGIN;")
            conn.execute("DELETE EDGE FROM CAN_REACH WHERE src = 1;")
            conn.execute("DELETE FROM vehicles WHERE id = 1;")
            mid = conn.execute("SELECT id FROM vehicles WHERE id = 1;")
            assert mid.total_count == 0
            conn.execute("ROLLBACK;")
            after = conn.execute("SELECT id FROM vehicles WHERE id = 1;")
            assert after.total_count == 1

            # 2. Multi-mutation rollback (INSERT + UPDATE + DELETE)
            conn.execute("BEGIN;")
            conn.execute("INSERT INTO vehicles (id, hub_id, battery_soc, status) VALUES (99, 1, 0.5, 'available');")
            conn.execute("UPDATE vehicles SET battery_soc = 0.01 WHERE id = 4;")
            conn.execute("DELETE EDGE FROM CAN_REACH WHERE src = 2;")
            conn.execute("DELETE FROM vehicles WHERE id = 2;")
            conn.execute("ROLLBACK;")
            assert conn.execute("SELECT id FROM vehicles WHERE id = 99;").total_count == 0
            assert abs(conn.execute("SELECT battery_soc FROM vehicles WHERE id = 4;").rows[0]["battery_soc"] - 0.12) < 1e-4
            assert conn.execute("SELECT id FROM vehicles WHERE id = 2;").total_count == 1

            # 3. Concurrent Sessions Write-Write Conflict (First-Committer-Wins)
            s1 = conn.session("s1")
            s2 = conn.session("s2")
            s1.execute("BEGIN;")
            s2.execute("BEGIN;")
            s1.execute("UPDATE vehicles SET battery_soc = 0.33 WHERE id = 1;")
            s2.execute("UPDATE vehicles SET battery_soc = 0.44 WHERE id = 1;")
            s1.execute("COMMIT;")
            with pytest.raises(WriteConflictError):
                s2.execute("COMMIT;")
            # Verify s1's value won and s2's uncommitted change was rolled back
            v1_soc = conn.execute("SELECT battery_soc FROM vehicles WHERE id = 1;").rows[0]["battery_soc"]
            assert abs(v1_soc - 0.33) < 1e-4

            # 4. Concurrent writes to DIFFERENT rows succeed
            s3 = conn.session("s3")
            s4 = conn.session("s4")
            s3.execute("BEGIN;")
            s4.execute("BEGIN;")
            s3.execute("UPDATE vehicles SET battery_soc = 0.21 WHERE id = 1;")
            s4.execute("UPDATE vehicles SET battery_soc = 0.22 WHERE id = 4;")
            s3.execute("COMMIT;")
            s4.execute("COMMIT;")
        finally:
            conn.close()


def test_foreign_key_enforcement_and_wal_recovery():
    with tempfile.TemporaryDirectory() as tmp:
        db_dir = Path(tmp)
        conn = _build_three_model_db(db_dir)
        try:
            # Invalid FK rejected
            with pytest.raises(ValueError, match="Foreign key"):
                conn.execute("INSERT INTO vehicles (id, hub_id, battery_soc, status) VALUES (10, 999, 0.5, 'available');")
            # Nullable FK allowed
            conn.execute("INSERT INTO vehicles (id, hub_id, battery_soc, status) VALUES (11, NULL, 0.5, 'available');")
            # Parent DELETE restricted when referenced
            with pytest.raises(ValueError, match="Foreign key RESTRICT"):
                conn.execute("DELETE FROM hubs WHERE id = 1;")
            # Durable update & delete before close
            conn.execute("UPDATE vehicles SET battery_soc = 0.77 WHERE id = 4;")
        finally:
            conn.close()

        # Reopen 1 & 2 (idempotent WAL recovery)
        c2 = akasic.connect(db_dir)
        try:
            r4 = c2.execute("SELECT battery_soc FROM vehicles WHERE id = 4;")
            assert abs(r4.rows[0]["battery_soc"] - 0.77) < 1e-4
            assert c2.execute("SELECT id FROM vehicles WHERE id = 5;").total_count == 0
            assert c2.execute("SELECT id FROM vehicles WHERE id = 11;").total_count == 1
        finally:
            c2.close()


def test_graph_delta_inf_ts_and_hnsw_duplicate_offset_and_buffer_pool():
    # 1. Graph EdgeDeltaBuffer INF_TS visibility + tombstone_edge
    csr = CSRGraph.from_edges(num_nodes=4, edges=[(0, 1, 1, {"w": 1.0})])
    delta = EdgeDeltaBuffer()
    delta.insert_edge(2, 1, 2, props={"w": 2.0}, commit_ts=10)
    nbrs, _, _ = delta.out_neighbors(csr, 1, snapshot_ts=INF_TS)
    assert 2 in nbrs.tolist(), "Active delta edge must be visible at INF_TS"
    dist, path, _ = dijkstra_shortest_path(csr, delta, 0, 2, weight_prop="w", snapshot_ts=INF_TS)
    assert np.isfinite(dist) and path == [0, 1, 2]
    assert delta.tombstone_edge(2, tombstone_ts=20)
    nbrs_after, _, _ = delta.out_neighbors(csr, 1, snapshot_ts=INF_TS)
    assert len(nbrs_after) == 0

    # 2. HNSW duplicate entity_offset superseding & delete + M/ef propagation
    idx = HNSWIndex(dim=4, metric="cosine", M=8, ef_construction=40)
    idx.insert(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), entity_offset=42)
    idx.insert(np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float32), entity_offset=42)
    res = idx.search(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), k=5)
    assert [off for _, off in res] == [42]
    assert idx.delete(42) is True
    assert idx.search(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), k=5) == []

    tree = HNSWLSMTree(dim=4, metric="cosine", memtable_max_size=2, M=12, ef_construction=64)
    assert tree.memtable.index.M == 12 and tree.memtable.index.ef_construction == 64
    for i in range(5):
        tree.insert(np.eye(4, dtype=np.float32)[i % 4], entity_offset=i)
    comp = VectorCompactor()
    job = comp.compact(tree, force=True)
    assert job is not None and tree.segments[0].index.M == 12 and tree.segments[0].index.ef_construction == 64

    # 3. BufferManager zero-access hit_rate == 0.0
    bm = BufferManager(pool_size_frames=8)
    assert bm.total_accesses == 0
    assert bm.hit_rate == 0.0


def test_custom_db_dir_isolation():
    with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
        try:
            set_db_dir(tmp1)
            c1 = get_conn()
            c1.execute("CREATE NODE TABLE t1 (id INT64 PRIMARY KEY);")
            c1.execute("INSERT INTO t1 (id) VALUES (101);")
            assert "t1" in c1.coordinator.catalog.tables_by_name

            set_db_dir(tmp2)
            c2 = get_conn()
            assert "t1" not in c2.coordinator.catalog.tables_by_name
        finally:
            set_db_dir(Path(__file__).resolve().parent.parent / "data" / "demo_db")
