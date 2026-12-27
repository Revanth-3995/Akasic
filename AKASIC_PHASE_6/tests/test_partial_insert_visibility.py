"""
Section 3: Controlled partial-insert visibility test (no source code modified).
Pauses writer immediately after the first actual row insertion of a two-row
autocommit INSERT using threading.Event, runs an ordinary concurrent SELECT
with bounded waiting, releases in finally, rechecks, and reopens DB.
"""
import json
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import akasic
from akasic.storage.relational.store import RelationalTableStore

OUT = Path("AKASIC_PHASE_6/evidence/partial_insert_visibility.json")


def run_test():
    results = {}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE t_vis (id INT64 PRIMARY KEY, val INT64);")
            a = conn.session("writer")
            b = conn.session("reader")

            first_row_done = threading.Event()
            release_writer = threading.Event()
            insert_calls = {"count": 0}
            orig_insert = RelationalTableStore.insert

            def wrapped_insert(self, row, commit_ts=0, owner_txn_id=0):
                res = orig_insert(self, row, commit_ts=commit_ts, owner_txn_id=owner_txn_id)
                if getattr(self.table_def, "name", None) == "t_vis":
                    insert_calls["count"] += 1
                    if insert_calls["count"] == 1:
                        first_row_done.set()
                        release_writer.wait(timeout=3.0)
                return res

            RelationalTableStore.insert = wrapped_insert
            reader_rows_during = None
            reader_timed_out = False
            reader_error = None
            writer_error = None

            def writer_fn():
                nonlocal writer_error
                try:
                    a.execute("INSERT INTO t_vis (id, val) VALUES (1, 100), (2, 200);")
                except Exception as exc:
                    writer_error = repr(exc)

            def reader_fn():
                nonlocal reader_rows_during, reader_timed_out, reader_error
                try:
                    if not first_row_done.wait(timeout=3.0):
                        reader_timed_out = True
                        return
                    res = b.execute("SELECT id, val FROM t_vis ORDER BY id ASC;")
                    reader_rows_during = res.rows
                except Exception as exc:
                    reader_error = repr(exc)

            try:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    fw = pool.submit(writer_fn)
                    fr = pool.submit(reader_fn)
                    # Wait bounded time for reader to complete or block
                    try:
                        fr.result(timeout=2.0)
                    except Exception as exc:
                        reader_timed_out = True
                        reader_error = repr(exc)
                    finally:
                        release_writer.set()
                    fw.result(timeout=5.0)
            finally:
                release_writer.set()
                RelationalTableStore.insert = orig_insert

            after_commit = conn.execute("SELECT id, val FROM t_vis ORDER BY id ASC;").rows
            results = {
                "insert_calls": insert_calls["count"],
                "writer_error": writer_error,
                "reader_timed_out": reader_timed_out,
                "reader_error": reader_error,
                "reader_rows_during": reader_rows_during,
                "observed_during_count": len(reader_rows_during) if isinstance(reader_rows_during, list) else None,
                "after_commit_rows": after_commit,
                "after_commit_count": len(after_commit),
            }
        finally:
            conn.close()

        conn2 = akasic.connect(tmp)
        try:
            reopened = conn2.execute("SELECT id, val FROM t_vis ORDER BY id ASC;").rows
            results["reopened_rows"] = reopened
            results["reopened_count"] = len(reopened)
        finally:
            conn2.close()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    run_test()
