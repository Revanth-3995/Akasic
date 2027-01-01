"""
Phase 3.5 Comprehensive Correctness, Isolation, Cross-Store Consistency,
Differential SQL, Randomized Schedule, Portability, and Recovery Tests.
"""

from __future__ import annotations

import os
import random
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

import akasic
from akasic.storage.vector.compactor import VectorCompactor
from akasic.storage.wal.wal import WALCorruptionError


# ---------------------------------------------------------------------------
# 1. Snapshot Isolation (Defect 1 + 15-scenario matrix)
# ---------------------------------------------------------------------------

def test_snapshot_isolation_comprehensive():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, dept INT64, bal INT64);")
            conn.execute("CREATE NODE TABLE dept (id INT64 PRIMARY KEY, name STRING);")
            conn.execute("INSERT INTO dept (id, name) VALUES (10, 'Eng'), (20, 'Sales');")
            conn.execute("INSERT INTO acct (id, dept, bal) VALUES (1, 10, 100), (2, 10, 200), (3, 20, 300);")
            conn.coordinator.relational_stores["acct"].create_secondary_index("dept")

            a = conn.session("a")
            b = conn.session("b")

            # Read -> concurrent committed UPDATE -> repeat read
            a.execute("BEGIN;")
            assert a.execute("SELECT bal FROM acct WHERE id = 1;").rows == [{"bal": 100}]
            assert a.execute("SELECT COUNT(*), SUM(bal) FROM acct;").rows[0]["SUM(bal)"] == 600
            assert sorted(r["id"] for r in a.execute("SELECT id FROM acct WHERE dept = 10;").rows) == [1, 2]
            assert len(a.execute("SELECT a.id, d.name FROM acct a JOIN dept d ON a.dept = d.id WHERE a.id = 1;").rows) == 1

            # Concurrent committed UPDATE, DELETE, INSERT from Session B
            b.execute("UPDATE acct SET bal = 999 WHERE id = 1;")
            b.execute("UPDATE acct SET dept = 20 WHERE id = 2;")
            b.execute("DELETE FROM acct WHERE id = 3;")
            b.execute("INSERT INTO acct (id, dept, bal) VALUES (4, 10, 400);")

            # Session A's snapshot MUST remain completely unchanged across point, agg, index, and join reads
            assert a.execute("SELECT bal FROM acct WHERE id = 1;").rows == [{"bal": 100}]
            assert a.execute("SELECT COUNT(*), SUM(bal) FROM acct;").rows[0]["SUM(bal)"] == 600
            assert sorted(r["id"] for r in a.execute("SELECT id FROM acct WHERE dept = 10;").rows) == [1, 2]
            assert a.execute("SELECT id FROM acct WHERE id = 3;").total_count == 1
            assert a.execute("SELECT id FROM acct WHERE id = 4;").total_count == 0

            # Read-your-own-writes inside Session A
            a.execute("INSERT INTO acct (id, dept, bal) VALUES (5, 20, 500);")
            assert a.execute("SELECT bal FROM acct WHERE id = 5;").rows == [{"bal": 500}]
            assert b.execute("SELECT bal FROM acct WHERE id = 5;").rows == []

            a.execute("ROLLBACK;")

            # Fresh read after ROLLBACK sees Session B's committed state
            assert conn.execute("SELECT bal FROM acct WHERE id = 1;").rows == [{"bal": 999}]
            assert conn.execute("SELECT id FROM acct WHERE id = 3;").rows == []
            assert conn.execute("SELECT id FROM acct WHERE id = 4;").rows == [{"id": 4}]
            assert conn.execute("SELECT id FROM acct WHERE id = 5;").rows == []

            # Reversed commit order of two explicit transactions
            s1 = conn.session("s1")
            s2 = conn.session("s2")
            s1.execute("BEGIN;")
            s2.execute("BEGIN;")
            s1.execute("INSERT INTO acct (id, dept, bal) VALUES (10, 10, 1000);")
            s2.execute("INSERT INTO acct (id, dept, bal) VALUES (11, 20, 1100);")
            s2.execute("COMMIT;")
            assert s1.execute("SELECT id FROM acct WHERE id = 11;").rows == []
            s1.execute("COMMIT;")
            assert conn.execute("SELECT id FROM acct WHERE id IN (10, 11);").total_count == 2
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# 2. Graph MVCC & Referential Integrity (Defects 2 & 3)
# ---------------------------------------------------------------------------

def test_graph_mvcc_and_referential_integrity():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, bal INT64);")
            conn.execute("INSERT INTO acct (id, bal) VALUES (101, 10), (102, 20), (201, 30);")
            conn.execute("CREATE REL TABLE LINK (FROM acct TO acct, score FLOAT32);")
            conn.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (101, 102, 0.9);")
            conn.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (102, 201, 0.9);")

            # Dangling endpoints rejected (non-contiguous PKs)
            with pytest.raises(ValueError, match="Graph referential integrity"):
                conn.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (201, 999, 0.1);")
            with pytest.raises(ValueError, match="Graph referential integrity"):
                conn.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (999, 101, 0.1);")

            # RESTRICT on deleting node with incident edge
            with pytest.raises(ValueError, match="RESTRICT"):
                conn.execute("DELETE FROM acct WHERE id = 102;")

            a = conn.session("a")
            b = conn.session("b")
            q_tri = "MATCH (x)-[:LINK]->(y)-[:LINK]->(z)-[:LINK]->(x) RETURN count(*);"
            q_nbr = "SELECT y.id FROM acct x JOIN acct y ON (x)-[:LINK*1..1]->(y:acct) WHERE x.id = 201;"

            assert b.execute(q_nbr).rows == []
            assert b.execute(q_tri).rows[0]["triangle_count"] == 0

            # Uncommitted INSERT EDGE invisible to B, visible to A
            a.execute("BEGIN;")
            a.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (201, 101, 0.9);")
            assert b.execute(q_nbr).rows == []
            assert b.execute(q_tri).rows[0]["triangle_count"] == 0
            assert a.execute(q_nbr).rows == [{"y.id": 101, "id": 101}]
            assert a.execute(q_tri).rows[0]["triangle_count"] == 1
            a.execute("ROLLBACK;")
            assert b.execute(q_nbr).rows == []
            assert b.execute(q_tri).rows[0]["triangle_count"] == 0

            # Same-txn node + edge creation, commit, then uncommitted DELETE EDGE
            a.execute("BEGIN;")
            a.execute("INSERT INTO acct (id, bal) VALUES (301, 40);")
            a.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (201, 301, 0.5);")
            # Uncommitted node 301 must not be valid for B's edge insert
            with pytest.raises(ValueError, match="Graph referential integrity"):
                b.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (101, 301, 0.5);")
            a.execute("COMMIT;")
            assert b.execute(q_nbr).rows == [{"y.id": 301, "id": 301}]

            # Uncommitted DELETE EDGE must remain visible to B until COMMIT
            a.execute("BEGIN;")
            a.execute("DELETE EDGE FROM LINK WHERE src = 201 AND dst = 301;")
            assert a.execute(q_nbr).rows == []
            assert b.execute(q_nbr).rows == [{"y.id": 301, "id": 301}]
            a.execute("ROLLBACK;")
            assert b.execute(q_nbr).rows == [{"y.id": 301, "id": 301}]
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# 3. SQL NULL & Three-Valued Logic + Differential SQLite (Defect 4)
# ---------------------------------------------------------------------------

def test_sql_null_three_valued_logic_and_sqlite_differential():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        sq = sqlite3.connect(":memory:")
        try:
            conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, grp INT64, bal INT64, tag STRING);")
            conn.execute("CREATE NODE TABLE dept (id INT64 PRIMARY KEY, dname STRING);")
            sq.execute("CREATE TABLE acct (id INTEGER PRIMARY KEY, grp INTEGER, bal INTEGER, tag TEXT);")
            sq.execute("CREATE TABLE dept (id INTEGER PRIMARY KEY, dname TEXT);")

            dept_rows = [(1, "Eng"), (2, None)]
            acct_rows = [
                (1, 1, 999, "alpha"),
                (2, 1, 200, "beta"),
                (3, 2, 300, ""),
                (4, 2, 0, None),
                (5, None, None, "alpha"),
                (6, 1, -50, None),
            ]
            for d in dept_rows:
                conn.execute("INSERT INTO dept (id, dname) VALUES ($id, $dname);", {"id": d[0], "dname": d[1]})
                sq.execute("INSERT INTO dept (id, dname) VALUES (?, ?);", d)
            for a in acct_rows:
                conn.execute(
                    "INSERT INTO acct (id, grp, bal, tag) VALUES ($id, $grp, $bal, $tag);",
                    {"id": a[0], "grp": a[1], "bal": a[2], "tag": a[3]},
                )
                sq.execute("INSERT INTO acct (id, grp, bal, tag) VALUES (?, ?, ?, ?);", a)
            sq.commit()

            # Test both non-indexed and SecondaryHashIndex paths
            for use_idx in (False, True):
                if use_idx:
                    conn.coordinator.relational_stores["acct"].create_secondary_index("grp")
                    conn.coordinator.relational_stores["acct"].create_secondary_index("bal")

                queries = [
                    "SELECT id FROM acct WHERE NOT (bal = 999) ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE NOT (bal != 999) ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE bal = 0 ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE bal != NULL ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE bal < NULL ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE bal IS NULL ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE bal IS NOT NULL ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE bal IN (200, NULL) ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE NOT (bal IN (200, NULL)) ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE bal NOT IN (200, NULL) ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE bal BETWEEN 0 AND NULL ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE bal BETWEEN 1000 AND NULL ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE (bal = 200) OR (grp = 1 AND NOT (bal = 999)) ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE tag = '' ORDER BY id ASC;",
                    "SELECT id FROM acct WHERE tag LIKE 'al%' ORDER BY id ASC;",
                    "SELECT id FROM acct ORDER BY bal ASC, id ASC;",
                    "SELECT a.id FROM acct a LEFT JOIN dept d ON a.grp = d.id WHERE d.id IS NULL ORDER BY a.id ASC;",
                    "SELECT grp, COUNT(*), COUNT(bal), SUM(bal) FROM acct GROUP BY grp HAVING COUNT(bal) >= 1 ORDER BY grp ASC;",
                ]
                for q in queries:
                    ak_res = conn.execute(q)
                    ak_rows = ak_res.rows
                    sq_rows = sq.execute(q).fetchall()
                    assert len(ak_rows) == len(sq_rows), f"Row count mismatch (idx={use_idx}) for {q}: {ak_rows} vs {sq_rows}"
                    for ak_r, sq_r in zip(ak_rows, sq_rows):
                        ak_vals = [ak_r.get(c) for c in ak_res.columns] if ak_res.columns else list(ak_r.values())
                        assert ak_vals == list(sq_r), f"Value mismatch (idx={use_idx}) for {q}: {ak_vals} vs {list(sq_r)}"
        finally:
            conn.close()
            sq.close()


# ---------------------------------------------------------------------------
# 4. Numba Fallback Portability (Defect 5)
# ---------------------------------------------------------------------------

def test_numba_fallback_isolated_subprocess():
    code = """
import sys
sys.modules["numba"] = None
import numpy as np
from akasic.execution.wco_join.leapfrog import _intersect_two_sorted_njit, leapfrog_intersect, LeapfrogArrayIterator
from akasic.storage.relational import kernels
from akasic.storage.vector import distance

a = np.array([1, 2, 5, 9], dtype=np.int64)
b = np.array([2, 4, 5, 10], dtype=np.int64)
assert _intersect_two_sorted_njit(a, b).tolist() == [2, 5]
assert leapfrog_intersect([LeapfrogArrayIterator(a), LeapfrogArrayIterator(b)]) == [2, 5]
assert kernels.eval_between(np.array([1, 5, 10]), 2, 6).tolist() == [False, True, False]
u = np.array([1.0, 0.0], dtype=np.float32)
v = np.array([0.0, 1.0], dtype=np.float32)
assert abs(distance.compute_distance(u, v, "cosine") - 1.0) < 1e-5
print("NUMBA_FALLBACK_OK")
"""
    res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert "NUMBA_FALLBACK_OK" in res.stdout


# ---------------------------------------------------------------------------
# 5. Vector Transaction Isolation & Compaction Snapshot Safety
# ---------------------------------------------------------------------------

def test_vector_transaction_isolation_and_compaction():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE items (id INT64 PRIMARY KEY, tag STRING);")
            conn.execute("CREATE VECTOR INDEX item_vec ON items(emb) METRIC cosine DIM 4 M 8 EF_CONSTRUCTION 40;")
            conn.execute("INSERT INTO items (id, tag) VALUES (1, 'a'), (2, 'b');")
            vt = conn.coordinator.vector_trees["item_vec"]
            vt.insert(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), entity_offset=0)
            vt.insert(np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float32), entity_offset=1)

            a = conn.session("a")
            b = conn.session("b")
            q_vec = [1.0, 0.0, 0.0, 0.0]
            sql = "SELECT id FROM items ORDER BY distance(emb, $q) ASC WITH RECALL 0.99 LIMIT 2;"

            # Session B starts snapshot BEFORE Session A deletes id=1
            b.execute("BEGIN;")
            res_b1 = b.execute(sql, {"q": q_vec}).rows
            assert res_b1[0]["id"] == 1

            # Session A deletes id=1 (uncommitted)
            a.execute("BEGIN;")
            a.execute("DELETE FROM items WHERE id = 1;")
            # Session A sees id=1 gone; Session B still sees id=1
            assert [r["id"] for r in a.execute(sql, {"q": q_vec}).rows] == [2]
            assert b.execute(sql, {"q": q_vec}).rows[0]["id"] == 1

            # Session A commits; Session B's older snapshot STILL sees id=1!
            a.execute("COMMIT;")
            assert b.execute(sql, {"q": q_vec}).rows[0]["id"] == 1
            b.execute("COMMIT;")

            # Fresh read sees id=1 deleted
            assert [r["id"] for r in conn.execute(sql, {"q": q_vec}).rows] == [2]

            # Compaction respects active snapshot
            vt.flush_memtable()
            comp = VectorCompactor(tombstone_ratio_threshold=0.0)
            comp.compact(vt, force=True, min_active_snapshot_ts=1)
            assert len(vt.segments) == 1
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# 6. Statement Atomicity, Randomized Multi-Session & Subprocess WAL Recovery
# ---------------------------------------------------------------------------

def test_statement_atomicity_and_randomized_schedule():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE t (id INT64 PRIMARY KEY, val INT64 CHECK (val >= 0));")
            conn.execute("INSERT INTO t (id, val) VALUES (1, 10), (2, 20);")

            # Batch INSERT failing on last row (CHECK violation) leaves zero partial rows
            with pytest.raises(Exception):
                conn.execute("INSERT INTO t (id, val) VALUES (3, 30), (4, -5);")
            assert [r["id"] for r in conn.execute("SELECT id FROM t ORDER BY id ASC;").rows] == [1, 2]

            # Batch INSERT failing on duplicate PK in middle row leaves zero partial rows
            with pytest.raises(Exception):
                conn.execute("INSERT INTO t (id, val) VALUES (3, 30), (2, 22), (4, 40);")
            assert [r["id"] for r in conn.execute("SELECT id FROM t ORDER BY id ASC;").rows] == [1, 2]

            # Randomized 120-step single-writer + concurrent reader snapshot oracle
            rng = random.Random(3501)
            oracle: dict[int, int] = {1: 10, 2: 20}
            w = conn.session("w")
            r = conn.session("r")
            for step in range(120):
                r.execute("BEGIN;")
                r_snap = dict(oracle)
                op = rng.choice(["insert", "update", "delete"])
                k = rng.randint(1, 20)
                if op == "insert" and k not in oracle:
                    v = rng.randint(0, 500)
                    w.execute("BEGIN;")
                    w.execute("INSERT INTO t (id, val) VALUES ($id, $v);", {"id": k, "v": v})
                    if rng.random() < 0.7:
                        w.execute("COMMIT;")
                        oracle[k] = v
                    else:
                        w.execute("ROLLBACK;")
                elif op == "update" and k in oracle:
                    v = rng.randint(0, 500)
                    w.execute("BEGIN;")
                    w.execute("UPDATE t SET val = $v WHERE id = $id;", {"id": k, "v": v})
                    if rng.random() < 0.7:
                        w.execute("COMMIT;")
                        oracle[k] = v
                    else:
                        w.execute("ROLLBACK;")
                elif op == "delete" and k in oracle:
                    w.execute("BEGIN;")
                    w.execute("DELETE FROM t WHERE id = $id;", {"id": k})
                    if rng.random() < 0.7:
                        w.execute("COMMIT;")
                        del oracle[k]
                    else:
                        w.execute("ROLLBACK;")
                # Reader snapshot must match r_snap even after writer commits/rollbacks!
                got = {row["id"]: row["val"] for row in r.execute("SELECT id, val FROM t;").rows}
                assert got == r_snap, f"Snapshot mismatch at step {step}: {got} vs {r_snap}"
                r.execute("COMMIT;")
        finally:
            conn.close()


def test_subprocess_wal_crash_recovery_cross_store():
    with tempfile.TemporaryDirectory() as tmp:
        # Subprocess 1: commit rows + edge, start uncommitted txn, exit abruptly (os._exit)
        child_script = f"""
import os
import akasic
conn = akasic.connect({tmp!r})
conn.execute("CREATE NODE TABLE n (id INT64 PRIMARY KEY, v INT64);")
conn.execute("CREATE REL TABLE e (FROM n TO n, w FLOAT32);")
conn.execute("INSERT INTO n (id, v) VALUES (1, 100), (2, 200), (3, 300);")
conn.execute("INSERT EDGE INTO e (src, dst, w) VALUES (1, 2, 1.0);")
conn.coordinator.catalog.save(conn.catalog_path)
conn.execute("BEGIN;")
conn.execute("INSERT INTO n (id, v) VALUES (4, 400);")
conn.execute("INSERT EDGE INTO e (src, dst, w) VALUES (2, 3, 2.0);")
conn.coordinator.wal_manager.flush()
os._exit(0)
"""
        subprocess.run([sys.executable, "-c", child_script], check=True)

        # Reopen after crash: committed (1,2,3) and edge (1->2) survive; uncommitted 4 and (2->3) excluded
        conn2 = akasic.connect(tmp)
        try:
            rows = conn2.execute("SELECT id, v FROM n ORDER BY id ASC;").rows
            assert rows == [{"id": 1, "v": 100}, {"id": 2, "v": 200}, {"id": 3, "v": 300}]
            e_rows = conn2.execute("SELECT y.id FROM n x JOIN n y ON (x)-[:e*1..1]->(y:n) WHERE x.id = 1;").rows
            assert e_rows == [{"y.id": 2, "id": 2}]
            e2_rows = conn2.execute("SELECT y.id FROM n x JOIN n y ON (x)-[:e*1..1]->(y:n) WHERE x.id = 2;").rows
            assert e2_rows == []
        finally:
            conn2.close()

        # Idempotent second recovery
        conn3 = akasic.connect(tmp)
        try:
            assert conn3.execute("SELECT id FROM n ORDER BY id ASC;").rows == [{"id": 1}, {"id": 2}, {"id": 3}]
        finally:
            conn3.close()
