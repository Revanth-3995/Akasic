import tempfile

import numpy as np

import akasic
from akasic.api.parser.grammar import HybridParser


def test_parser_ddl_and_dml():
    parser = HybridParser()

    # DDL: Node table
    sql_node = "CREATE NODE TABLE vehicles (id INT64 PRIMARY KEY, model STRING NOT NULL, battery_health_pct FLOAT32);"
    ast_node = parser.parse(sql_node)
    assert ast_node.query_type == "CREATE_TABLE"
    assert ast_node.table_name == "vehicles"
    assert len(ast_node.columns_def) == 3

    # DDL: Vector index
    sql_idx = "CREATE VECTOR INDEX v_idx ON vehicles(embedding) METRIC cosine DIM 64 M 16 EF_CONSTRUCTION 100;"
    ast_idx = parser.parse(sql_idx)
    assert ast_idx.query_type == "CREATE_INDEX"
    assert ast_idx.index_name == "v_idx"
    assert ast_idx.index_dim == 64
    assert ast_idx.index_metric == "cosine"

    # DML: Insert
    sql_ins = "INSERT INTO vehicles (id, model, battery_health_pct) VALUES (1, 'Tesla Model 3', 92.5);"
    ast_ins = parser.parse(sql_ins)
    assert ast_ins.query_type == "INSERT"
    assert ast_ins.table_name == "vehicles"
    assert ast_ins.insert_values["id"] == 1
    assert ast_ins.insert_values["model"] == "Tesla Model 3"
    assert ast_ins.insert_values["battery_health_pct"] == 92.5


def test_parser_hybrid_select():
    parser = HybridParser()
    sql = """
    EXPLAIN ANALYZE
    SELECT n.id, n.model, n.battery_health_pct
    FROM vehicles n
    WHERE n.status = 'available' AND n.battery_health_pct > 85.0
      AND (n)-[:CONNECTS_TO*1..2]->(:charging_stations {id: $hub_id})
    ORDER BY distance(n.embedding, $q)
    LIMIT 10
    WITH RECALL 0.95;
    """
    ast = parser.parse(sql)
    assert ast.is_explain is True
    assert ast.is_explain_analyze is True
    assert ast.query_type == "SELECT"
    assert ast.table_name == "vehicles"
    assert ast.alias == "n"
    assert len(ast.projections) == 3
    assert ast.limit_k == 10
    assert ast.target_recall == 0.95
    assert ast.order_by_vector_col == "embedding"
    assert ast.order_by_param == "$q"

    # Predicates
    assert ("status", "=", "available", None) in ast.predicates
    assert ("battery_health_pct", ">", 85.0, None) in ast.predicates

    # Graph pattern
    assert ast.graph_pattern is not None
    assert ast.graph_pattern.rel_type == "CONNECTS_TO"
    assert ast.graph_pattern.min_hops == 1
    assert ast.graph_pattern.max_hops == 2
    assert ast.graph_pattern.dst_anchor_param == "$hub_id"


def test_client_end_to_end_execution():
    with tempfile.TemporaryDirectory() as tmpdir:
        conn = akasic.connect(tmpdir)
        try:
            # 1. DDL
            conn.execute("CREATE NODE TABLE vehicles (id INT64 PRIMARY KEY, status STRING, battery_health_pct FLOAT32);")
            conn.execute("CREATE VECTOR INDEX v_idx ON vehicles(embedding) METRIC cosine DIM 8;")

            # 2. DML
            for i in range(25):
                stat = "available" if i % 2 == 0 else "charging"
                conn.execute(f"INSERT INTO vehicles (id, status, battery_health_pct) VALUES ({i}, '{stat}', {float(70 + i)});")

            # 3. Hybrid SELECT
            q_vec = np.random.randn(8).astype(np.float32).tolist()
            res = conn.execute(
                """
                SELECT v.id, v.status, v.battery_health_pct
                FROM vehicles v
                WHERE v.status = 'available' AND v.battery_health_pct > 80.0
                ORDER BY distance(v.embedding, $q)
                LIMIT 5
                WITH RECALL 0.95;
                """,
                params={"q": q_vec}
            )
            assert res.total_count > 0
            assert len(res.rows) <= 5
            for r in res.rows:
                assert r["status"] == "available"
                assert r["battery_health_pct"] > 80.0

            # 4. EXPLAIN query
            explain_res = conn.execute(
                """
                EXPLAIN
                SELECT v.id FROM vehicles v WHERE v.battery_health_pct > 85.0 LIMIT 5;
                """
            )
            assert explain_res.explain_output is not None
            assert "AKASIC-HYBRID QUERY PLAN REPORT" in explain_res.explain_output

            # 5. DBAPI Cursor fetchone and fetchall testing
            cur = conn.cursor()
            cur.execute("SELECT v.id, v.status FROM vehicles v WHERE v.status = 'available' LIMIT 5;")
            assert cur.rowcount == 5
            assert cur.description is not None
            row1 = cur.fetchone()
            assert row1 is not None
            assert row1["status"] == "available"
            rest = cur.fetchall()
            assert len(rest) == 4
            assert cur.fetchone() is None
            cur.close()
        finally:
            conn.close()
