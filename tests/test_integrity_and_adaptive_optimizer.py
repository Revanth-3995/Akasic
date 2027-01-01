"""
Phase 4 Permanent Regression Tests:
- Phase 4A: Concurrent FK integrity, concurrent graph endpoint lifecycle & anti-resurrection,
  and multi-row INSERT/UPDATE statement atomicity.
- Phase 4B: ALQP 2.0 probe gating, progressive multi-segment probing, query/snapshot/generation
  probe cache, confidence-aware fallback, and end-to-end explainable telemetry.
"""

from __future__ import annotations

import tempfile

import numpy as np
import pytest

import akasic
from akasic.catalog.schema import ColumnDef, TableDef
from akasic.planner.alqp_v2 import ALQPv2Config, ALQPv2Planner
from akasic.storage.relational.store import IntegrityError, RelationalTableStore
from akasic.storage.txn.mvcc import WriteConflictError
from akasic.storage.vector.lsm import HNSWLSMTree


# ---------------------------------------------------------------------------
# Phase 4A: Concurrent FK, Graph Endpoint Lifecycle & Multi-Row Atomicity
# ---------------------------------------------------------------------------

def test_phase4a_concurrent_fk_integrity_and_recovery():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, bal INT64);")
            conn.execute("INSERT INTO acct (id, bal) VALUES (1, 100), (2, 200), (3, 300);")
            conn.execute("CREATE NODE TABLE child (id INT64 PRIMARY KEY, ref INT64 REFERENCES acct(id));")

            a = conn.session("a")
            b = conn.session("b")

            # Schedule 1: A inserts child referencing 1; B deletes parent 1; A commits -> MUST FAIL
            a.execute("BEGIN;")
            a.execute("INSERT INTO child (id, ref) VALUES (10, 1);")
            b.execute("DELETE FROM acct WHERE id = 1;")
            with pytest.raises((WriteConflictError, ValueError)):
                a.execute("COMMIT;")

            assert conn.execute("SELECT id FROM child WHERE id = 10;").rows == []
            assert conn.execute("SELECT id FROM acct WHERE id = 1;").rows == []

            # Schedule 2: Two explicit txns, A commits child(11, ref=2) first, B tries to delete 2 -> MUST FAIL
            a.execute("BEGIN;")
            b.execute("BEGIN;")
            a.execute("INSERT INTO child (id, ref) VALUES (11, 2);")
            b.execute("DELETE FROM acct WHERE id = 2;")
            a.execute("COMMIT;")
            with pytest.raises((WriteConflictError, ValueError)):
                b.execute("COMMIT;")
            assert conn.execute("SELECT id FROM acct WHERE id = 2;").rows == [{"id": 2}]
            assert conn.execute("SELECT id, ref FROM child WHERE id = 11;").rows == [{"id": 11, "ref": 2}]

            # Nullable FK and same-txn parent+child creation succeed
            a.execute("BEGIN;")
            a.execute("INSERT INTO acct (id, bal) VALUES (4, 400);")
            a.execute("INSERT INTO child (id, ref) VALUES (12, 4), (13, NULL);")
            a.execute("COMMIT;")
            assert conn.execute("SELECT id FROM child WHERE id IN (12, 13);").total_count == 2
        finally:
            conn.close()

        # Reopen and verify recovered FK consistency
        conn2 = akasic.connect(tmp)
        try:
            c_rows = conn2.execute("SELECT id, ref FROM child ORDER BY id ASC;").rows
            assert c_rows == [{"id": 11, "ref": 2}, {"id": 12, "ref": 4}, {"id": 13, "ref": None}]
        finally:
            conn2.close()


def test_phase4a_concurrent_graph_endpoint_and_no_resurrection():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, bal INT64);")
            conn.execute("INSERT INTO acct (id, bal) VALUES (1, 100), (2, 200), (3, 300);")
            conn.execute("CREATE REL TABLE LINK (FROM acct TO acct, score FLOAT32);")

            a = conn.session("a")
            b = conn.session("b")

            # A inserts edge (3 -> 1), B deletes node 1, A commits -> MUST FAIL
            a.execute("BEGIN;")
            a.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (3, 1, 0.9);")
            b.execute("DELETE FROM acct WHERE id = 1;")
            with pytest.raises((WriteConflictError, ValueError)):
                a.execute("COMMIT;")

            # Reinsert acct(1, 777): no orphaned edge may resurrect!
            conn.execute("INSERT INTO acct (id, bal) VALUES (1, 777);")
            nbrs = conn.execute(
                "SELECT y.id, y.bal FROM acct x JOIN acct y ON (x)-[:LINK*1..1]->(y:acct) WHERE x.id = 3;"
            ).rows
            assert nbrs == []
        finally:
            conn.close()


def test_phase4a_multirow_statement_atomicity():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE codes (id INT64 PRIMARY KEY, code INT64 UNIQUE, tag STRING UNIQUE);")
            # Duplicate UNIQUE within incoming batch
            with pytest.raises(IntegrityError):
                conn.execute("INSERT INTO codes (id, code, tag) VALUES (1, 10, 'a'), (2, 10, 'b');")
            assert conn.execute("SELECT id, code FROM codes;").rows == []

            # Multiple NULLs in nullable UNIQUE allowed
            conn.execute("INSERT INTO codes (id, code, tag) VALUES (1, 10, NULL), (2, 20, NULL);")
            assert conn.execute("SELECT id FROM codes ORDER BY id ASC;").rows == [{"id": 1}, {"id": 2}]

            # Multi-row UPDATE producing duplicate UNIQUE fails atomically
            with pytest.raises(IntegrityError):
                conn.execute("UPDATE codes SET code = 99;")
            assert conn.execute("SELECT code FROM codes ORDER BY id ASC;").rows == [{"code": 10}, {"code": 20}]
        finally:
            conn.close()

        # Reopen and confirm failed batch did not survive in WAL
        conn2 = akasic.connect(tmp)
        try:
            assert conn2.execute("SELECT id, code FROM codes ORDER BY id ASC;").rows == [
                {"id": 1, "code": 10},
                {"id": 2, "code": 20},
            ]
        finally:
            conn2.close()


# ---------------------------------------------------------------------------
# Phase 4B: ALQP 2.0 Gating, Multi-Segment Probing, Cache & Telemetry
# ---------------------------------------------------------------------------

def test_phase4b_alqp2_gating_multisegment_cache_and_fallback():
    t_def = TableDef(
        table_id=1,
        name="docs",
        columns={"id": ColumnDef("id", "int64", nullable=False, is_pk=True), "grp": ColumnDef("grp", "int64")},
        primary_key=["id"],
    )
    store = RelationalTableStore(t_def)
    tree = HNSWLSMTree(dim=32, metric="cosine", memtable_max_size=300, M=16, ef_construction=40)
    rng = np.random.default_rng(77)
    for i in range(700):
        off = store.insert({"id": i + 1, "grp": i % 10})
        v = rng.normal(size=32).astype(np.float32)
        v /= np.linalg.norm(v)
        tree.insert(v, entity_offset=off)

    assert len(tree.segments) >= 2 and len(tree.memtable) > 0
    q = rng.normal(size=32).astype(np.float32)
    q /= np.linalg.norm(q)

    planner = ALQPv2Planner(ALQPv2Config())
    # 1. Small candidate count bypasses probe
    d_small = planner.plan(tree, store, q, [("grp", "=", 1, None)], total_objects=700, candidate_count=20, dim=32, k=10)
    assert d_small.probe_performed is False
    assert d_small.cache_status == "BYPASSED"

    # 2. Ambiguous regime with gating disabled triggers multi-segment progressive probe & populates cache
    planner_nogate = ALQPv2Planner(ALQPv2Config(gating_enabled=False, cache_enabled=True))
    d_miss = planner_nogate.plan(tree, store, q, [("grp", "<", 5, None)], total_objects=700, candidate_count=350, dim=32, k=10, generation=1)
    assert d_miss.probe_performed is True
    assert d_miss.cache_status == "MISS"
    assert d_miss.probe_segments_probed >= 2
    assert 0 < d_miss.probe_sampled_count <= 64

    # 3. Same query & generation hits cache and skips probing
    d_hit = planner_nogate.plan(tree, store, q, [("grp", "<", 5, None)], total_objects=700, candidate_count=350, dim=32, k=10, generation=1)
    assert d_hit.probe_performed is False
    assert d_hit.cache_status == "HIT"

    # 4. Different generation misses cache
    d_gen2 = planner_nogate.plan(tree, store, q, [("grp", "<", 5, None)], total_objects=700, candidate_count=350, dim=32, k=10, generation=2)
    assert d_gen2.cache_status == "MISS"

    # 5. OOD scale triggers safe fallback to CostModelV2
    d_ood = planner.plan(tree, store, q, [("grp", "<", 5, None)], total_objects=5_000_000, candidate_count=1000, dim=32, k=10)
    assert d_ood.fallback_used is True


def test_phase4b_end_to_end_alqp_v1_and_v2_telemetry():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE items (id INT64 PRIMARY KEY, cat INT64);")
            conn.execute("CREATE VECTOR INDEX item_vec ON items(emb) METRIC cosine DIM 16 M 8 EF_CONSTRUCTION 32;")
            rng = np.random.default_rng(19)
            for i in range(120):
                vec = rng.normal(size=16).astype(np.float32).tolist()
                conn.execute("INSERT INTO items (id, cat, emb) VALUES ($id, $cat, $emb);", {"id": i + 1, "cat": i % 4, "emb": vec})

            q_vec = rng.normal(size=16).astype(np.float32).tolist()
            sql = "SELECT id FROM items WHERE cat = 1 ORDER BY distance(emb, $q) ASC WITH RECALL 0.95 LIMIT 5;"

            conn.coordinator.planner_mode = "alqp_v2"
            res_v2 = conn.execute(sql, {"q": q_vec})
            tel2 = res_v2.metadata["telemetry"]
            assert tel2["planner_version"] == "alqp_v2"
            assert "human_explanation" not in tel2 or isinstance(tel2["strategy_reason"], str)
            assert tel2["probe_performed"] is False
            assert len(res_v2.rows) == 5

            conn.coordinator.planner_mode = "alqp_v1"
            res_v1 = conn.execute(sql, {"q": q_vec})
            assert res_v1.metadata["telemetry"]["planner_version"] == "alqp_v1"
            assert len(res_v1.rows) == 5
        finally:
            conn.close()
