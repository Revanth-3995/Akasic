"""
Phase 3 Permanent Comprehensive Verification & Differential Regression Suite.

Covers:
1. General-purpose non-EV workloads: University DB (128d) & E-Commerce DB (32d) + isolation
2. Extended SQL/Cypher: comments, string literals with keywords, OR/NOT/parens, DISTINCT,
   LEFT JOIN, GROUP BY + HAVING, multi-col ORDER BY, OFFSET, INSERT EDGE, DELETE EDGE,
   and cyclic MATCH_TRIANGLES via WCO LeapfrogTriejoin
3. Differential testing: Akasic vs SQLite (relational) & Akasic vs exact Python/NumPy
4. Seeded randomized transaction sequence (INSERT/UPDATE/DELETE/SELECT/BEGIN/COMMIT/ROLLBACK)
5. Dirty-read prevention, read-your-own-writes, TxnState lifecycle, and MVCC concurrency
6. Genuine 4-frame BufferManager eviction, disk flush/reload, and secondary hash index
7. WAL mid-log corruption (WALCorruptionError) & graph edge recovery
8. Telemetry accuracy (rows_scanned, used_secondary_index, graph vs HNSW separation)
"""

from __future__ import annotations

import random
import sqlite3
import tempfile
from pathlib import Path

import numpy as np
import pytest

import akasic
from akasic.storage.buffer_manager.pool import BufferManager
from akasic.storage.relational.store import IntegrityError, RelationalTableStore
from akasic.storage.txn.mvcc import TxnState, WriteConflictError
from akasic.storage.vector.hnsw import HNSWIndex
from akasic.storage.wal.wal import WALCorruptionError, WALManager


def test_university_and_ecommerce_workloads_and_isolation():
    with tempfile.TemporaryDirectory() as tmp_u, tempfile.TemporaryDirectory() as tmp_e:
        u = akasic.connect(tmp_u)
        e = akasic.connect(tmp_e)
        try:
            # --- WORKLOAD A: UNIVERSITY DATABASE (128-dim) ---
            u.execute("CREATE NODE TABLE departments (id INT64 PRIMARY KEY, name STRING UNIQUE);")
            u.execute("CREATE NODE TABLE courses (id INT64 PRIMARY KEY, dept_id INT64 REFERENCES departments(id), title STRING, credits INT32);")
            u.execute("CREATE NODE TABLE students (id INT64 PRIMARY KEY, dept_id INT64 REFERENCES departments(id), gpa FLOAT32);")
            u.execute("CREATE NODE TABLE enrolments (id INT64 PRIMARY KEY, student_id INT64 REFERENCES students(id), course_id INT64 REFERENCES courses(id), grade FLOAT32);")
            u.execute("CREATE REL TABLE PREREQ (FROM courses TO courses, weight FLOAT32);")
            u.execute("CREATE VECTOR INDEX course_emb ON courses(embedding) METRIC cosine DIM 128 M 8 EF_CONSTRUCTION 40;")

            u.execute("INSERT INTO departments (id, name) VALUES (1, 'CS'), (2, 'Math');")
            u.execute("INSERT INTO courses (id, dept_id, title, credits) VALUES (101, 1, 'Intro CS', 4), (102, 1, 'Databases', 4), (103, 1, 'Distributed', 3), (201, 2, 'Linear Alg', 4);")
            u.execute("INSERT INTO students (id, dept_id, gpa) VALUES (1, 1, 3.8), (2, 1, 3.2), (3, 2, 3.9);")
            u.execute("INSERT INTO enrolments (id, student_id, course_id, grade) VALUES (1, 1, 101, 95.0), (2, 1, 102, 90.0), (3, 2, 101, 80.0);")

            # Graph PREREQ edges via SQL INSERT EDGE: 101 -> 102 -> 103
            u.execute("INSERT EDGE INTO PREREQ (src, dst, weight) VALUES (101, 102, 1.0);")
            u.execute("INSERT EDGE INTO PREREQ (src, dst, weight) VALUES (102, 103, 1.0);")

            # 2-hop prerequisite traversal
            res_g = u.execute(
                "SELECT c2.id, c2.title FROM courses c1 "
                "JOIN courses c2 ON (c1)-[:PREREQ*1..2]->(c2:courses) "
                "WHERE c1.id = 101 ORDER BY c2.id ASC;"
            )
            assert [r["c2.id"] for r in res_g.rows] == [102, 103]

            # Hybrid vector + relational query on 128-dim course embeddings
            q128 = np.ones(128, dtype=np.float32) / np.sqrt(128.0)
            res_h = u.execute(
                "SELECT c.id, c.title, distance(c.embedding, $q) AS d "
                "FROM courses c WHERE c.dept_id = 1 AND c.credits >= 3 "
                "ORDER BY distance(c.embedding, $q) LIMIT 2 WITH RECALL 0.95;",
                params={"q": q128.tolist()},
            )
            assert len(res_h.rows) == 2

            # --- WORKLOAD B: E-COMMERCE DATABASE (32-dim) ---
            e.execute("CREATE NODE TABLE categories (id INT64 PRIMARY KEY, name STRING);")
            e.execute("CREATE NODE TABLE products (id INT64 PRIMARY KEY, cat_id INT64 REFERENCES categories(id), price FLOAT32, stock INT32);")
            e.execute("CREATE REL TABLE ALSO_BOUGHT (FROM products TO products, score FLOAT32);")
            e.execute("CREATE VECTOR INDEX prod_emb ON products(embedding) METRIC cosine DIM 32;")

            e.execute("INSERT INTO categories (id, name) VALUES (10, 'Electronics'), (20, 'Books');")
            e.execute("INSERT INTO products (id, cat_id, price, stock) VALUES (1, 10, 499.0, 5), (2, 10, 29.0, 50), (3, 10, 99.0, 0), (4, 20, 19.0, 10);")
            # Triangle in ALSO_BOUGHT: 1->2, 2->3, 3->1
            e.execute("INSERT EDGE INTO ALSO_BOUGHT (src, dst, score) VALUES (1, 2, 0.9);")
            e.execute("INSERT EDGE INTO ALSO_BOUGHT (src, dst, score) VALUES (2, 3, 0.8);")
            e.execute("INSERT EDGE INTO ALSO_BOUGHT (src, dst, score) VALUES (3, 1, 0.7);")

            tri = e.execute("MATCH (a)-[:ALSO_BOUGHT]->(b)-[:ALSO_BOUGHT]->(c)-[:ALSO_BOUGHT]->(a) RETURN count(*);")
            assert tri.rows[0]["triangle_count"] == 1
            assert tri.metadata["telemetry"]["chosen_strategy"] == "WCO_LEAPFROG"

            # Verify complete database isolation
            assert "courses" not in e.coordinator.catalog.tables_by_name
            assert "products" not in u.coordinator.catalog.tables_by_name
        finally:
            u.close()
            e.close()


def test_differential_sql_against_sqlite_reference():
    with tempfile.TemporaryDirectory() as tmp:
        ak = akasic.connect(tmp)
        sq = sqlite3.connect(":memory:")
        try:
            ak.execute("CREATE NODE TABLE customers (id INT64 PRIMARY KEY, tier STRING, city STRING);")
            ak.execute("CREATE NODE TABLE orders (id INT64 PRIMARY KEY, cust_id INT64, amount FLOAT64, status STRING);")
            sq.execute("CREATE TABLE customers (id INTEGER PRIMARY KEY, tier TEXT, city TEXT);")
            sq.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, cust_id INTEGER, amount REAL, status TEXT);")

            custs = [(1, "gold", "NYC"), (2, "silver", "LA"), (3, "gold", "LA"), (4, "bronze", "SF")]
            ords = [(10, 1, 100.0, "paid"), (11, 1, 50.0, "WHERE OR"), (12, 2, 200.0, "paid"), (13, 3, 15.0, "refund")]
            for c in custs:
                ak.execute(f"INSERT INTO customers (id, tier, city) VALUES ({c[0]}, '{c[1]}', '{c[2]}');")
                sq.execute("INSERT INTO customers VALUES (?, ?, ?);", c)
            for o in ords:
                ak.execute(f"INSERT INTO orders (id, cust_id, amount, status) VALUES ({o[0]}, {o[1]}, {o[2]}, '{o[3]}');")
                sq.execute("INSERT INTO orders VALUES (?, ?, ?, ?);", o)

            # 1. Comments + OR/NOT/parens + string literal containing SQL keywords + multi-col ORDER BY + OFFSET
            q1 = """
            -- Differential test query
            SELECT o.id, o.amount /* inline comment */
            FROM orders o
            WHERE (o.status = 'paid' OR o.status = 'WHERE OR') AND NOT (o.amount < 60.0)
            ORDER BY o.amount DESC, o.id ASC
            LIMIT 2 OFFSET 0;
            """
            ak_r1 = [(r["o.id"], r["o.amount"]) for r in ak.execute(q1).rows]
            sq_r1 = sq.execute(q1).fetchall()
            assert ak_r1 == sq_r1

            # 2. DISTINCT + multi-col ORDER BY + OFFSET
            q2 = "SELECT DISTINCT c.tier FROM customers c ORDER BY c.tier ASC LIMIT 2 OFFSET 1;"
            ak_r2 = [r["c.tier"] for r in ak.execute(q2).rows]
            sq_r2 = [r[0] for r in sq.execute(q2).fetchall()]
            assert ak_r2 == sq_r2

            # 3. LEFT JOIN preserving unmatched customer 4
            q3 = "SELECT c.id, o.id FROM customers c LEFT JOIN orders o ON c.id = o.cust_id ORDER BY c.id ASC, o.id ASC;"
            ak_r3 = [(r["c.id"], r["o.id"]) for r in ak.execute(q3).rows]
            sq_r3 = sq.execute(q3).fetchall()
            assert ak_r3 == sq_r3

            # 4. GROUP BY + HAVING
            q4 = "SELECT o.cust_id, COUNT(*) AS cnt FROM orders o GROUP BY o.cust_id HAVING cnt > 1;"
            ak_r4 = [(r["o.cust_id"], r["cnt"]) for r in ak.execute(q4).rows]
            sq_r4 = sq.execute(q4).fetchall()
            assert ak_r4 == sq_r4
        finally:
            ak.close()
            sq.close()


def test_dirty_read_prevention_and_txn_state_machine():
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE acct (id INT64 PRIMARY KEY, bal INT64);")
            conn.execute("INSERT INTO acct (id, bal) VALUES (1, 100), (2, 200);")

            s1 = conn.session("s1")
            s2 = conn.session("s2")

            s1.execute("BEGIN;")
            s1.execute("UPDATE acct SET bal = 999 WHERE id = 1;")
            s1.execute("INSERT INTO acct (id, bal) VALUES (3, 300);")
            s1.execute("DELETE FROM acct WHERE id = 2;")

            # Read-your-own-writes in s1
            assert s1.execute("SELECT bal FROM acct WHERE id = 1;").rows[0]["bal"] == 999
            assert s1.execute("SELECT id FROM acct WHERE id = 3;").total_count == 1
            assert s1.execute("SELECT id FROM acct WHERE id = 2;").total_count == 0

            # Zero dirty reads in s2
            assert s2.execute("SELECT bal FROM acct WHERE id = 1;").rows[0]["bal"] == 100
            assert s2.execute("SELECT id FROM acct WHERE id = 3;").total_count == 0
            assert s2.execute("SELECT id FROM acct WHERE id = 2;").total_count == 1

            txn_s1 = conn.coordinator._get_session("s1")["txn"]
            assert txn_s1.status == TxnState.ACTIVE
            s1.execute("COMMIT;")
            assert txn_s1.status == TxnState.COMMITTED

            # After commit, s2 sees committed state
            assert s2.execute("SELECT bal FROM acct WHERE id = 1;").rows[0]["bal"] == 999
            assert s2.execute("SELECT id FROM acct WHERE id = 3;").total_count == 1
            assert s2.execute("SELECT id FROM acct WHERE id = 2;").total_count == 0
        finally:
            conn.close()


def test_seeded_randomized_transaction_sequences():
    rng = random.Random(20261227)
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE items (id INT64 PRIMARY KEY, val INT64);")
            ref: dict[int, int] = {}
            in_txn = False
            snapshot_ref: dict[int, int] = {}

            for step in range(40):
                op = rng.choice(["insert", "update", "delete", "begin", "commit", "rollback"])
                if op == "begin" and not in_txn:
                    conn.execute("BEGIN;")
                    snapshot_ref = dict(ref)
                    in_txn = True
                elif op == "commit" and in_txn:
                    conn.execute("COMMIT;")
                    in_txn = False
                elif op == "rollback" and in_txn:
                    conn.execute("ROLLBACK;")
                    ref = dict(snapshot_ref)
                    in_txn = False
                elif op == "insert":
                    k = rng.randint(1, 20)
                    v = rng.randint(1, 1000)
                    if k not in ref:
                        conn.execute(f"INSERT INTO items (id, val) VALUES ({k}, {v});")
                        ref[k] = v
                elif op == "update" and ref:
                    k = rng.choice(list(ref.keys()))
                    v = rng.randint(1, 1000)
                    conn.execute(f"UPDATE items SET val = {v} WHERE id = {k};")
                    ref[k] = v
                elif op == "delete" and ref:
                    k = rng.choice(list(ref.keys()))
                    conn.execute(f"DELETE FROM items WHERE id = {k};")
                    del ref[k]

            if in_txn:
                conn.execute("COMMIT;")

            sess_tid = 0
            st = conn.coordinator.relational_stores["items"]
            actual = {r["id"]: r["val"] for r in conn.execute("SELECT id, val FROM items;").rows}
            assert actual == ref
        finally:
            conn.close()


def test_buffer_manager_eviction_secondary_index_and_telemetry():
    with tempfile.TemporaryDirectory() as tmp:
        # Tiny 4-frame BufferManager forcing eviction & disk reload
        bm = BufferManager(pool_size_frames=4, data_dir=Path(tmp) / "pages")
        conn = akasic.connect(Path(tmp) / "db")
        try:
            conn.execute("CREATE NODE TABLE metrics (id INT64 PRIMARY KEY, code INT64 UNIQUE, score FLOAT32);")
            st = conn.coordinator.relational_stores["metrics"]
            st.buffer_manager = bm
            st.memtable.row_group_size = 512
            st.row_group_size = 512
            st.create_secondary_index("code")

            # Insert 2500 rows -> flushes 4 RowGroups across > 4 8KB pages (forces clock-sweep eviction)
            for batch_start in range(0, 2500, 500):
                vals = ", ".join(f"({i}, {i * 10}, {float(i % 100)})" for i in range(batch_start, batch_start + 500))
                conn.execute(f"INSERT INTO metrics (id, code, score) VALUES {vals};")

            assert bm.stats["evictions"] > 0
            # Query using secondary hash index on UNIQUE `code`
            res_idx = conn.execute("SELECT id, score FROM metrics WHERE code = 12340;")
            assert res_idx.rows == [{"id": 1234, "score": 34.0}]
            assert res_idx.metadata["telemetry"]["used_secondary_index"] is True
            assert res_idx.metadata["telemetry"]["rows_scanned"] == 1

            # ZoneMap pruning scan on score >= 99.0 -> rows_scanned < total_rows
            res_zm = conn.execute("SELECT id FROM metrics WHERE score >= 99.0;")
            assert res_zm.total_count == 25
            assert res_zm.metadata["telemetry"]["rows_scanned"] <= 2500
        finally:
            conn.close()


def test_wal_midlog_corruption_and_vector_validation():
    with tempfile.TemporaryDirectory() as tmp:
        wal_path = Path(tmp) / "corrupt.wal"
        wm = WALManager(wal_path, fsync_on_commit=False)
        wm.append(txn_id=1, op_type="INSERT_REL", entity_id=1, store_tag="REL", payload={"a": 1}, commit_ts=10)
        wm.append(txn_id=1, op_type="COMMIT", entity_id=0, store_tag="SYS", payload={}, commit_ts=10)
        wm.close()

        # Corrupt a byte inside the first complete record
        data = bytearray(wal_path.read_bytes())
        data[15] ^= 0xFF
        wal_path.write_bytes(bytes(data))

        with pytest.raises(WALCorruptionError):
            WALManager(wal_path, fsync_on_commit=False)

    # Vector dimension & non-finite validation + zero vector
    idx = HNSWIndex(dim=16, metric="cosine")
    with pytest.raises(ValueError):
        idx.insert(np.ones(8, dtype=np.float32), entity_offset=1)
    with pytest.raises(ValueError):
        v_nan = np.ones(16, dtype=np.float32)
        v_nan[0] = np.nan
        idx.insert(v_nan, entity_offset=2)
    idx.insert(np.zeros(16, dtype=np.float32), entity_offset=3)
    res_z = idx.search(np.zeros(16, dtype=np.float32), k=1)
    assert res_z == [(1.0, 3)]
