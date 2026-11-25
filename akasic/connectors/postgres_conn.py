"""Real PostgreSQL connector (psycopg v3)."""

from __future__ import annotations

import time
from typing import Any, Iterator


PG_TYPE_TO_AKASIC = {
    "integer": "int32",
    "int4": "int32",
    "smallint": "int32",
    "bigint": "int64",
    "int8": "int64",
    "real": "float32",
    "float4": "float32",
    "double precision": "float64",
    "float8": "float64",
    "numeric": "float64",
    "boolean": "bool",
    "bool": "bool",
    "timestamp": "timestamp",
    "timestamp without time zone": "timestamp",
    "timestamp with time zone": "timestamp",
}


class PostgresConnector:
    def __init__(self, config: dict[str, Any]):
        self.host = config.get("host", "127.0.0.1")
        self.port = int(config.get("port", 15432))
        self.dbname = config.get("dbname", "akasic_demo")
        self.user = config.get("user", "postgres")
        self.password = config.get("password", "")
        self.sslmode = config.get("sslmode", "prefer")

    def _conninfo(self) -> dict[str, Any]:
        kw: dict[str, Any] = {
            "host": self.host,
            "port": self.port,
            "dbname": self.dbname,
            "user": self.user,
            "connect_timeout": 4,
            "sslmode": self.sslmode,
        }
        if self.password:
            kw["password"] = self.password
        return kw

    def test_connection(self) -> dict[str, Any]:
        import psycopg
        t0 = time.perf_counter()
        try:
            with psycopg.connect(**self._conninfo()) as conn:
                ver = conn.execute("SHOW server_version;").fetchone()[0]
                db = conn.execute("SELECT current_database();").fetchone()[0]
                cnt = conn.execute(
                    "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public';"
                ).fetchone()[0]
            return {
                "connected": True,
                "kind": "postgres",
                "version": str(ver),
                "database": str(db),
                "table_count": int(cnt),
                "ping_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "provenance": "LIVE",
            }
        except Exception as e:
            return {
                "connected": False,
                "kind": "postgres",
                "error": str(e),
                "ping_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }

    def introspect(self) -> dict[str, Any]:
        import psycopg
        with psycopg.connect(**self._conninfo()) as conn:
            tbl_rows = conn.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY table_name;"
            ).fetchall()
            tables: list[dict[str, Any]] = []
            for (tname,) in tbl_rows:
                cols_raw = conn.execute(
                    "SELECT column_name, data_type, is_nullable "
                    "FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position;",
                    (tname,),
                ).fetchall()
                pks_raw = conn.execute(
                    "SELECT kcu.column_name "
                    "FROM information_schema.table_constraints tc "
                    "JOIN information_schema.key_column_usage kcu "
                    "ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema "
                    "WHERE tc.table_schema = 'public' AND tc.table_name = %s AND tc.constraint_type = 'PRIMARY KEY';",
                    (tname,),
                ).fetchall()
                pk_set = {r[0] for r in pks_raw}
                row_cnt = conn.execute(f'SELECT COUNT(*) FROM "{tname}";').fetchone()[0]
                cols = [
                    {
                        "name": c_name,
                        "source_type": dtype,
                        "akasic_type": PG_TYPE_TO_AKASIC.get(dtype.lower(), "string"),
                        "is_pk": c_name in pk_set,
                        "nullable": (is_null == "YES") and (c_name not in pk_set),
                    }
                    for c_name, dtype, is_null in cols_raw
                ]
                tables.append({
                    "name": tname,
                    "row_count": int(row_cnt),
                    "primary_keys": sorted(pk_set),
                    "columns": cols,
                })
        return {"kind": "postgres", "tables": tables, "provenance": "LIVE"}

    def stream_batches(self, table_name: str, batch_size: int = 500) -> Iterator[list[dict[str, Any]]]:
        import psycopg
        with psycopg.connect(**self._conninfo()) as conn:
            with conn.cursor() as cur:
                cur.execute(f'SELECT * FROM "{table_name}";')
                col_names = [d.name for d in cur.description]
                while True:
                    rows = cur.fetchmany(batch_size)
                    if not rows:
                        break
                    yield [dict(zip(col_names, r)) for r in rows]
