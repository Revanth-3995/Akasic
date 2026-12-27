"""
Phase 5 Permanent Concurrency, WAL Failure-Injection, Consistency Checker,
and Empirical Optimizer Tests.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

import akasic
from akasic.catalog.consistency import check_database_consistency
from akasic.storage.txn.mvcc import WriteConflictError


# ---------------------------------------------------------------------------
# 1. Exact Autocommit Validation-to-Publication Races (Phase 5A)
# ---------------------------------------------------------------------------

def test_phase5a_autocommit_fk_validation_publication_race():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, bal INT64);")
            conn.execute("INSERT INTO acct (id, bal) VALUES (1, 100), (2, 200), (3, 300);")
            conn.execute("CREATE NODE TABLE child (id INT64 PRIMARY KEY, ref INT64 REFERENCES acct(id));")

            a = conn.session("a")
            b = conn.session("b")
            paused = threading.Event()
            resume = threading.Event()
            orig_append = conn.coordinator.wal_manager.append

            def wrapped_append(*args, **kwargs):
                op = kwargs.get("op_type") if "op_type" in kwargs else (args[1] if len(args) > 1 else None)
                payload = kwargs.get("payload") if "payload" in kwargs else (args[4] if len(args) > 4 else {})
                if op == "INSERT_REL" and isinstance(payload, dict) and payload.get("table") == "child":
                    paused.set()
                    resume.wait(timeout=2.0)
                return orig_append(*args, **kwargs)

            conn.coordinator.wal_manager.append = wrapped_append

            with ThreadPoolExecutor(max_workers=2) as ex:
                fa = ex.submit(lambda: a.execute("INSERT INTO child (id, ref) VALUES (10, 1);"))
                fb = ex.submit(lambda: (paused.wait(timeout=2.0), b.execute("DELETE FROM acct WHERE id = 1;"))[1])
                paused.wait(timeout=2.0)
                threading.Event().wait(0.1)
                resume.set()

                # Neither may commit an inconsistent state
                outcomes = []
                for f in (fa, fb):
                    try:
                        f.result(timeout=5.0)
                        outcomes.append("ok")
                    except Exception as e:
                        outcomes.append(f"err:{type(e).__name__}")

            conn.coordinator.wal_manager.append = orig_append
            assert check_database_consistency(conn.coordinator) == []
            assert "ok" in outcomes
        finally:
            conn.close()


def test_phase5a_autocommit_graph_validation_publication_race():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, bal INT64);")
            conn.execute("INSERT INTO acct (id, bal) VALUES (1, 100), (2, 200), (3, 300);")
            conn.execute("CREATE REL TABLE LINK (FROM acct TO acct, score FLOAT32);")

            a = conn.session("a")
            b = conn.session("b")
            paused = threading.Event()
            resume = threading.Event()
            orig_append = conn.coordinator.wal_manager.append

            def wrapped_append(*args, **kwargs):
                op = kwargs.get("op_type") if "op_type" in kwargs else (args[1] if len(args) > 1 else None)
                if op == "INSERT_EDGE":
                    paused.set()
                    resume.wait(timeout=2.0)
                return orig_append(*args, **kwargs)

            conn.coordinator.wal_manager.append = wrapped_append

            with ThreadPoolExecutor(max_workers=2) as ex:
                fa = ex.submit(lambda: a.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (3, 1, 0.9);"))
                fb = ex.submit(lambda: (paused.wait(timeout=2.0), b.execute("DELETE FROM acct WHERE id = 1;"))[1])
                paused.wait(timeout=2.0)
                threading.Event().wait(0.1)
                resume.set()

                for f in (fa, fb):
                    try:
                        f.result(timeout=5.0)
                    except Exception:
                        pass

            conn.coordinator.wal_manager.append = orig_append
            assert check_database_consistency(conn.coordinator) == []

            # If acct 1 was deleted, reinserting acct(1, 777) must NOT resurrect any edge
            if not conn.execute("SELECT id FROM acct WHERE id = 1;").rows:
                conn.execute("INSERT INTO acct (id, bal) VALUES (1, 777);")
                nbrs = conn.execute(
                    "SELECT y.id, y.bal FROM acct x JOIN acct y ON (x)-[:LINK*1..1]->(y:acct) WHERE x.id = 3;"
                ).rows
                assert nbrs == []
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# 2. Multithreaded Concurrent Writes, Offset/ID Allocation & Consistency
# ---------------------------------------------------------------------------

def test_phase5a_multithreaded_concurrent_writes_and_id_allocation():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE items (id INT64 PRIMARY KEY, code INT64 UNIQUE, v INT64);")
            conn.execute("CREATE REL TABLE REL (FROM items TO items, w FLOAT32);")

            # 4 concurrent workers inserting distinct PKs (should all succeed with unique offsets)
            def insert_worker(wid: int):
                s = conn.session(f"w_{wid}")
                for j in range(10):
                    pk = wid * 100 + j + 1
                    s.execute("INSERT INTO items (id, code, v) VALUES ($id, $c, $v);", {"id": pk, "c": pk * 10, "v": wid})

            with ThreadPoolExecutor(max_workers=4) as ex:
                futs = [ex.submit(insert_worker, w) for w in range(4)]
                for f in futs:
                    f.result(timeout=10.0)

            rows = conn.execute("SELECT id FROM items;").rows
            assert len(rows) == 40
            assert len({r["id"] for r in rows}) == 40

            # 4 concurrent workers racing on the SAME PK/UNIQUE (exactly 1 wins)
            barrier = threading.Barrier(4)
            wins = []
            lock = threading.Lock()

            def race_pk(wid: int):
                s = conn.session(f"race_{wid}")
                barrier.wait(timeout=3.0)
                try:
                    s.execute("INSERT INTO items (id, code, v) VALUES (9999, 99990, $v);", {"v": wid})
                    with lock:
                        wins.append(wid)
                except Exception:
                    pass

            with ThreadPoolExecutor(max_workers=4) as ex:
                for f in [ex.submit(race_pk, w) for w in range(4)]:
                    f.result(timeout=10.0)
            assert len(wins) == 1

            # 4 concurrent workers inserting graph edges (unique edge_ids)
            def edge_worker(wid: int):
                s = conn.session(f"ew_{wid}")
                for j in range(5):
                    src = wid * 100 + j + 1
                    dst = wid * 100 + j + 2
                    s.execute("INSERT EDGE INTO REL (src, dst, w) VALUES ($s, $d, 1.0);", {"s": src, "d": dst})

            with ThreadPoolExecutor(max_workers=4) as ex:
                for f in [ex.submit(edge_worker, w) for w in range(4)]:
                    f.result(timeout=10.0)

            delta = conn.coordinator.graph_deltas["REL"]
            eids = [e.edge_id for e in delta.edges]
            assert len(eids) == 20 and len(set(eids)) == 20
            assert check_database_consistency(conn.coordinator) == []
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# 3. WAL Failure Injection Before Commit Decision
# ---------------------------------------------------------------------------

def test_phase5a_wal_failure_before_commit_leaves_clean_state():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE t (id INT64 PRIMARY KEY, val INT64);")
            conn.execute("INSERT INTO t (id, val) VALUES (1, 100);")

            orig_append = conn.coordinator.wal_manager.append

            def fail_on_insert(*args, **kwargs):
                op = kwargs.get("op_type") if "op_type" in kwargs else (args[1] if len(args) > 1 else None)
                if op == "INSERT_REL":
                    raise IOError("Simulated disk error before durable commit")
                return orig_append(*args, **kwargs)

            conn.coordinator.wal_manager.append = fail_on_insert
            with pytest.raises(IOError, match="Simulated disk error"):
                conn.execute("INSERT INTO t (id, val) VALUES (2, 200);")
            conn.coordinator.wal_manager.append = orig_append

            # Failed statement must NOT be visible and locks/txn state must be clean
            assert conn.execute("SELECT id FROM t ORDER BY id ASC;").rows == [{"id": 1}]
            conn.execute("INSERT INTO t (id, val) VALUES (2, 200);")
            assert conn.execute("SELECT id FROM t ORDER BY id ASC;").rows == [{"id": 1}, {"id": 2}]
            assert check_database_consistency(conn.coordinator) == []
        finally:
            conn.close()
