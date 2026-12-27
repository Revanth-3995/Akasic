"""Independent reproduction of Phase 5A autocommit validation-to-publication races."""
import json
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

import akasic


def run_repro_a_fk():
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

            def worker_a():
                return a.execute("INSERT INTO child (id, ref) VALUES (10, 1);")

            def worker_b():
                paused.wait(timeout=2.0)
                return b.execute("DELETE FROM acct WHERE id = 1;")

            with ThreadPoolExecutor(max_workers=2) as ex:
                fa = ex.submit(worker_a)
                fb = ex.submit(worker_b)
                # Give worker B a chance to run while A is paused before WAL INSERT_REL
                paused.wait(timeout=2.0)
                threading.Event().wait(0.15)
                resume.set()
                res_a, err_a = None, None
                res_b, err_b = None, None
                try:
                    res_a = fa.result(timeout=5.0).rows
                except Exception as e:
                    err_a = repr(e)
                try:
                    res_b = fb.result(timeout=5.0).rows
                except Exception as e:
                    err_b = repr(e)

            conn.coordinator.wal_manager.append = orig_append
            parent_rows = conn.execute("SELECT id FROM acct ORDER BY id ASC;").rows
            child_rows = conn.execute("SELECT id, ref FROM child ORDER BY id ASC;").rows
            dangling = len(child_rows) > 0 and not any(p["id"] == 1 for p in parent_rows)
            return {
                "res_a": res_a,
                "err_a": err_a,
                "res_b": res_b,
                "err_b": err_b,
                "parent_rows": parent_rows,
                "child_rows": child_rows,
                "reproduced": dangling,
            }
        finally:
            conn.close()


def run_repro_b_graph():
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

            def worker_a():
                return a.execute("INSERT EDGE INTO LINK (src, dst, score) VALUES (3, 1, 0.9);")

            def worker_b():
                paused.wait(timeout=2.0)
                return b.execute("DELETE FROM acct WHERE id = 1;")

            with ThreadPoolExecutor(max_workers=2) as ex:
                fa = ex.submit(worker_a)
                fb = ex.submit(worker_b)
                paused.wait(timeout=2.0)
                threading.Event().wait(0.15)
                resume.set()
                res_a, err_a = None, None
                res_b, err_b = None, None
                try:
                    res_a = fa.result(timeout=5.0).rows
                except Exception as e:
                    err_a = repr(e)
                try:
                    res_b = fb.result(timeout=5.0).rows
                except Exception as e:
                    err_b = repr(e)

            conn.coordinator.wal_manager.append = orig_append
            if not any(r["id"] == 1 for r in conn.execute("SELECT id FROM acct WHERE id = 1;").rows):
                conn.execute("INSERT INTO acct (id, bal) VALUES (1, 777);")
            nbrs = conn.execute(
                "SELECT y.id, y.bal FROM acct x JOIN acct y ON (x)-[:LINK*1..1]->(y:acct) WHERE x.id = 3;"
            ).rows
            reattached = any(r.get("bal") == 777 for r in nbrs)
            return {
                "res_a": res_a,
                "err_a": err_a,
                "res_b": res_b,
                "err_b": err_b,
                "nbrs_after_reinsert": nbrs,
                "reproduced": reattached,
            }
        finally:
            conn.close()


if __name__ == "__main__":
    out = {
        "repro_a_fk_race": run_repro_a_fk(),
        "repro_b_graph_race": run_repro_b_graph(),
    }
    print(json.dumps(out, indent=2, default=str))
