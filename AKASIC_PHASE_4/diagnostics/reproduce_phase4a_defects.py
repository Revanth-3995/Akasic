"""Reproduce the 3 Phase 4A integrity defects."""
import json
import tempfile
import akasic

out = {}

# DEFECT 1: Concurrent Foreign-Key Violation
with tempfile.TemporaryDirectory() as tmp:
    conn = akasic.connect(tmp)
    try:
        conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, bal INT64);")
        conn.execute("INSERT INTO acct (id, bal) VALUES (1, 100), (2, 200), (3, 300);")
        conn.execute("CREATE NODE TABLE child (id INT64 PRIMARY KEY, ref INT64 REFERENCES acct(id));")
        a = conn.session("a")
        b = conn.session("b")
        try:
            a.execute("BEGIN;")
            a.execute("INSERT INTO child (id, ref) VALUES (10, 1);")
            b.execute("DELETE FROM acct WHERE id = 1;")
            a.execute("COMMIT;")
            c_rows = conn.execute("SELECT id, ref FROM child;").rows
            p_rows = conn.execute("SELECT id FROM acct WHERE id = 1;").rows
            out["defect_1_concurrent_fk"] = {
                "child_rows": c_rows,
                "parent_1_rows": p_rows,
                "reproduced": (len(c_rows) == 1 and len(p_rows) == 0),
            }
        except Exception as e:
            out["defect_1_concurrent_fk"] = {"error": repr(e), "reproduced": False}
    finally:
        conn.close()

# DEFECT 2: Concurrent Graph Endpoint Violation + Resurrection
with tempfile.TemporaryDirectory() as tmp:
    conn = akasic.connect(tmp)
    try:
        conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, bal INT64);")
        conn.execute("INSERT INTO acct (id, bal) VALUES (1, 100), (2, 200), (3, 300);")
        conn.execute("CREATE REL TABLE LINK (FROM acct TO acct, score FLOAT32);")
        a = conn.session("a")
        b = conn.session("b")
        try:
            a.execute("BEGIN;")
            a.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (3, 1, 0.9);")
            b.execute("DELETE FROM acct WHERE id = 1;")
            a.execute("COMMIT;")
            conn.execute("INSERT INTO acct (id, bal) VALUES (1, 777);")
            nbrs = conn.execute("SELECT y.id, y.bal FROM acct x JOIN acct y ON (x)-[:LINK*1..1]->(y:acct) WHERE x.id = 3;").rows
            out["defect_2_concurrent_graph_endpoint"] = {
                "reattached_nbrs": nbrs,
                "reproduced": (len(nbrs) > 0),
            }
        except Exception as e:
            out["defect_2_concurrent_graph_endpoint"] = {"error": repr(e), "reproduced": False}
    finally:
        conn.close()

# DEFECT 3: Failed Multi-Row INSERT Leaves Partial Data on UNIQUE
with tempfile.TemporaryDirectory() as tmp:
    conn = akasic.connect(tmp)
    try:
        conn.execute("CREATE NODE TABLE codes (id INT64 PRIMARY KEY, code INT64 UNIQUE);")
        err = None
        try:
            conn.execute("INSERT INTO codes (id, code) VALUES (1, 10), (2, 10);")
        except Exception as e:
            err = repr(e)
        rows = conn.execute("SELECT id, code FROM codes;").rows
        out["defect_3_multirow_unique_partial"] = {
            "error": err,
            "surviving_rows": rows,
            "reproduced": (len(rows) > 0),
        }
    finally:
        conn.close()

print(json.dumps(out, indent=2, default=str))
