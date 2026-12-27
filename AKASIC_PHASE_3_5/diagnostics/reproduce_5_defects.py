"""Independent reproduction of the 5 defects reported in Phase 3.5."""
import json
import sys
import tempfile
import akasic

results = {}

# DEFECT 1: Broken Snapshot Isolation (Non-repeatable read)
try:
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, bal INT64);")
        conn.execute("INSERT INTO acct (id, bal) VALUES (1, 100), (2, 200), (3, 300);")
        a = conn.session("a")
        b = conn.session("b")
        a.execute("BEGIN;")
        first = a.execute("SELECT bal FROM acct WHERE id = 1;").rows
        b.execute("UPDATE acct SET bal = 999 WHERE id = 1;")
        second = a.execute("SELECT bal FROM acct WHERE id = 1;").rows
        a.execute("ROLLBACK;")
        conn.close()
        results["defect_1_snapshot_isolation"] = {
            "first": first,
            "second": second,
            "reproduced": (first != second),
        }
except Exception as e:
    results["defect_1_snapshot_isolation"] = {"error": repr(e), "reproduced": True}

# DEFECT 2: Uncommitted graph edges are visible (dirty read)
try:
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, bal INT64);")
            conn.execute("INSERT INTO acct (id, bal) VALUES (1, 100), (2, 200), (3, 300);")
            conn.execute("CREATE REL TABLE LINK (FROM acct TO acct, score FLOAT32);")
            conn.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (1, 2, 0.9);")
            conn.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (2, 3, 0.9);")
            a = conn.session("a")
            b = conn.session("b")
            query = "SELECT y.id FROM acct x JOIN acct y ON (x)-[:LINK*1..1]->(y:acct) WHERE x.id = 3;"
            before = b.execute(query).rows
            a.execute("BEGIN;")
            a.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (3, 1, 0.9);")
            during = b.execute(query).rows
            a.execute("ROLLBACK;")
            after = b.execute(query).rows
        finally:
            conn.close()
        results["defect_2_graph_dirty_read"] = {
            "before": before,
            "during": during,
            "after": after,
            "reproduced": (len(during) > 0),
        }
except Exception as e:
    results["defect_2_graph_dirty_read"] = {"error": repr(e), "reproduced": True}

# DEFECT 3: Missing graph referential integrity
try:
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, bal INT64);")
            conn.execute("INSERT INTO acct (id, bal) VALUES (1, 100), (2, 200), (3, 300);")
            conn.execute("CREATE REL TABLE LINK (FROM acct TO acct, score FLOAT32);")
            res = conn.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (3, 99, 0.1);")
        finally:
            conn.close()
        results["defect_3_graph_referential_integrity"] = {
            "rows": res.rows,
            "reproduced": True,
        }
except Exception as e:
    results["defect_3_graph_referential_integrity"] = {
        "error": repr(e),
        "reproduced": False,
    }

# DEFECT 4: SQL NULL and Three-Valued Logic
try:
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, bal INT64);")
        conn.execute("INSERT INTO acct (id, bal) VALUES (1, 999), (2, 200), (3, 300), (5, NULL);")
        rows = conn.execute("SELECT id FROM acct WHERE NOT (bal = 999);").rows
        conn.close()
        ids = sorted(r["id"] for r in rows)
        results["defect_4_sql_null_3vl"] = {
            "ids": ids,
            "expected": [2, 3],
            "reproduced": (ids != [2, 3]),
        }
except Exception as e:
    results["defect_4_sql_null_3vl"] = {"error": repr(e), "reproduced": True}

# DEFECT 5: Numba fallback portability in Leapfrog intersection
try:
    # Simulate missing numba in sys.modules
    saved = sys.modules.get("numba")
    sys.modules["numba"] = None
    # Force reload of leapfrog without numba
    import importlib
    if "akasic.execution.wco_join.leapfrog" in sys.modules:
        del sys.modules["akasic.execution.wco_join.leapfrog"]
    import akasic.execution.wco_join.leapfrog as lf
    import numpy as np
    out = lf._intersect_two_sorted_njit(np.array([1, 2, 3], dtype=np.int64), np.array([2, 3, 4], dtype=np.int64))
    results["defect_5_numba_fallback"] = {
        "loaded": True,
        "result": out.tolist(),
        "reproduced": False,
    }
except Exception as e:
    results["defect_5_numba_fallback"] = {
        "error": repr(e),
        "reproduced": True,
    }
finally:
    if saved is not None:
        sys.modules["numba"] = saved
    elif "numba" in sys.modules:
        del sys.modules["numba"]
    if "akasic.execution.wco_join.leapfrog" in sys.modules:
        del sys.modules["akasic.execution.wco_join.leapfrog"]

print(json.dumps(results, indent=2, default=str))
