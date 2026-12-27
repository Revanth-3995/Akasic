"""
Hybrid SQL/Cypher Parser and AST for Akasic-Hybrid.

Parses:
- Catalog / Maintenance / Telemetry: SHOW TABLES, DESCRIBE, STATS, SHOW WAL [TAIL [n]], SHOW SEGMENTS, SHOW BUFFER, COMPACT, CHECKPOINT
- DDL: CREATE NODE TABLE, CREATE REL TABLE, CREATE VECTOR INDEX
- DML: INSERT (with $params or multi-row VALUES), UPDATE, DELETE, BEGIN, COMMIT, ROLLBACK
- Hybrid Query:
    [EXPLAIN [ANALYZE]]
    SELECT <expr_list>
    FROM <table_name> [alias] [AS OF [SNAPSHOT] <ts>]
    [JOIN / MATCH ...]
    [WHERE <relational_predicates / graph_pattern / spatial_predicate>]
    [GROUP BY <cols>]
    [ORDER BY distance(alias.col, $param | 'text') | col [ASC|DESC]]
    [LIMIT <k>]
    [WITH RECALL <target_recall>];
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class BoolPred:
    alias: str | None
    col: str
    op: str
    val: Any
    high: Any | None = None


@dataclass
class BoolAnd:
    left: Any
    right: Any


@dataclass
class BoolOr:
    left: Any
    right: Any


@dataclass
class BoolNot:
    expr: Any


@dataclass
class GraphPatternAST:
    src_alias: str
    rel_type: str
    min_hops: int = 1
    max_hops: int = 1
    dst_table: str | None = None
    dst_anchor_param: str | None = None
    dst_anchor_val: Any | None = None
    src_table: str | None = None
    rel_alias: str | None = None
    dst_alias: str | None = None
    direction: str = "out"  # "out" (->) or "in" (<-)
    src_props: dict[str, Any] = field(default_factory=dict)
    dst_props: dict[str, Any] = field(default_factory=dict)


@dataclass
class QueryAST:
    is_explain: bool = False
    is_explain_analyze: bool = False
    query_type: str = "SELECT"
    table_name: str = ""
    alias: str = ""
    projections: list[str] = field(default_factory=list)
    predicates: list[tuple[str, str, Any, Any | None]] = field(default_factory=list)
    qualified_predicates: list[tuple[str | None, str, str, Any, Any | None]] = field(default_factory=list)
    spatial_predicates: list[dict[str, Any]] = field(default_factory=list)
    graph_pattern: GraphPatternAST | None = None
    joins: list[dict[str, Any]] = field(default_factory=list)
    group_by: list[str] = field(default_factory=list)
    order_by_vector_col: str | None = None
    order_by_vector_alias: str | None = None
    order_by_param: str | None = None
    order_by_text: str | None = None
    order_by_col: str | None = None
    order_by_col_alias: str | None = None
    order_by_asc: bool = True
    limit_k: int = 10
    has_explicit_limit: bool = False
    offset_k: int = 0
    distinct: bool = False
    having_predicates: list[tuple[str, str, Any]] = field(default_factory=list)
    order_by_cols: list[tuple[str | None, str, bool]] = field(default_factory=list)
    where_expr: Any | None = None
    has_complex_where: bool = False
    target_recall: float = 0.95
    snapshot_ts: int | None = None
    group_by_refs: list[tuple[str | None, str]] = field(default_factory=list)
    triangle_rel: str | None = None
    edge_src: Any | None = None
    edge_dst: Any | None = None
    edge_props: dict[str, Any] = field(default_factory=dict)
    src_table: str = "Node"
    dst_table: str = "Node"
    having_expr: Any | None = None
    # DDL / DML fields
    raw_sql: str = ""
    columns_def: list[dict[str, Any]] = field(default_factory=list)
    insert_values: dict[str, Any] = field(default_factory=dict)
    insert_rows: list[dict[str, Any]] = field(default_factory=list)
    update_values: dict[str, Any] = field(default_factory=dict)
    index_name: str = ""
    index_dim: int = 64
    index_metric: str = "cosine"
    index_M: int = 16
    index_ef_construction: int = 100


class HybridParser:
    def parse(self, sql_text: str) -> QueryAST:
        raw = self._strip_sql_comments(sql_text).strip().rstrip(";")
        ast = QueryAST(raw_sql=sql_text)

        # 1. Check EXPLAIN / EXPLAIN ANALYZE
        clean_sql = raw
        m_explain = re.match(r"^EXPLAIN(?:\s+(ANALYZE))?\b", clean_sql, re.IGNORECASE)
        if m_explain:
            ast.is_explain = True
            if m_explain.group(1):
                ast.is_explain_analyze = True
            clean_sql = clean_sql[m_explain.end():].strip()
            if not clean_sql:
                raise ValueError("EXPLAIN requires a SQL/Cypher statement to explain.")

        upper_sql = clean_sql.upper()

        # 2. Transaction & Utility Commands
        if upper_sql in ("BEGIN", "START TRANSACTION"):
            ast.query_type = "BEGIN"
            return ast
        if upper_sql in ("COMMIT", "COMMIT WORK"):
            ast.query_type = "COMMIT"
            return ast
        if upper_sql in ("ROLLBACK", "ABORT"):
            ast.query_type = "ROLLBACK"
            return ast
        if upper_sql == "SHOW TABLES":
            ast.query_type = "SHOW_TABLES"
            return ast
        if upper_sql in ("STATS", "SHOW STATS"):
            ast.query_type = "STATS"
            return ast
        if upper_sql == "COMPACT":
            ast.query_type = "COMPACT"
            return ast
        if upper_sql == "CHECKPOINT":
            ast.query_type = "CHECKPOINT"
            return ast
        if upper_sql == "SHOW SEGMENTS":
            ast.query_type = "SHOW_SEGMENTS"
            return ast
        if upper_sql == "SHOW BUFFER":
            ast.query_type = "SHOW_BUFFER"
            return ast

        m_wal = re.match(r"^SHOW\s+WAL(?:\s+TAIL)?(?:\s+([0-9]+))?$", clean_sql, re.IGNORECASE)
        if m_wal:
            ast.query_type = "SHOW_WAL"
            ast.limit_k = int(m_wal.group(1)) if m_wal.group(1) else 15
            return ast

        m_desc = re.match(r"^(?:DESCRIBE|DESC)\s+([a-zA-Z0-9_]+)$", clean_sql, re.IGNORECASE)
        if m_desc:
            ast.query_type = "DESCRIBE"
            ast.table_name = m_desc.group(1)
            return ast

        # 3. DDL: CREATE VECTOR INDEX
        if upper_sql.startswith("CREATE VECTOR INDEX"):
            ast.query_type = "CREATE_INDEX"
            self._parse_create_vector_index(clean_sql, ast)
            return ast

        # 4. DDL: CREATE NODE TABLE / CREATE TABLE
        if upper_sql.startswith(("CREATE NODE TABLE", "CREATE TABLE")):
            ast.query_type = "CREATE_TABLE"
            self._parse_create_table(clean_sql, ast)
            return ast

        # 5. DDL: CREATE REL TABLE
        if upper_sql.startswith("CREATE REL TABLE"):
            ast.query_type = "CREATE_REL_TABLE"
            self._parse_create_rel_table(clean_sql, ast)
            return ast

        # 6. DML: INSERT EDGE / DELETE EDGE / INSERT / UPDATE / DELETE
        if upper_sql.startswith("INSERT EDGE INTO"):
            ast.query_type = "INSERT_EDGE"
            self._parse_insert_edge(clean_sql, ast)
            return ast

        if upper_sql.startswith("DELETE EDGE FROM"):
            ast.query_type = "DELETE_EDGE"
            self._parse_delete_edge(clean_sql, ast)
            return ast

        if upper_sql.startswith("INSERT INTO"):
            ast.query_type = "INSERT"
            self._parse_insert(clean_sql, ast)
            return ast

        if upper_sql.startswith("UPDATE "):
            ast.query_type = "UPDATE"
            self._parse_update(clean_sql, ast)
            return ast

        if upper_sql.startswith("DELETE FROM"):
            ast.query_type = "DELETE"
            self._parse_delete(clean_sql, ast)
            return ast

        # 7. Standalone Cypher Triangle MATCH query
        if upper_sql.startswith("MATCH"):
            self._parse_standalone_match(clean_sql, ast)
            return ast

        # 8. SELECT Query
        if upper_sql.startswith("SELECT"):
            ast.query_type = "SELECT"
            self._parse_select(clean_sql, ast)
            return ast

        first_kw = (clean_sql.split(None, 1)[0] if clean_sql else "").upper()
        raise ValueError(f"Unsupported SQL/Cypher statement '{first_kw}': {sql_text}")

    @staticmethod
    def _strip_string_literals(sql: str) -> str:
        """Replace quoted string contents with spaces so keyword checks ignore literals."""
        out: list[str] = []
        in_quote = False
        quote_char = ""
        for ch in sql:
            if ch in ("'", '"'):
                if not in_quote:
                    in_quote = True
                    quote_char = ch
                elif quote_char == ch:
                    in_quote = False
                    quote_char = ""
                out.append(ch)
            elif in_quote:
                out.append(" ")
            else:
                out.append(ch)
        return "".join(out)

    @staticmethod
    def _strip_sql_comments(sql: str) -> str:
        """Strip -- line comments and /* ... */ block comments outside string literals."""
        out: list[str] = []
        i = 0
        n = len(sql)
        in_quote = False
        quote_char = ""
        while i < n:
            ch = sql[i]
            if in_quote:
                out.append(ch)
                if ch == quote_char:
                    in_quote = False
                i += 1
            elif ch in ("'", '"'):
                in_quote = True
                quote_char = ch
                out.append(ch)
                i += 1
            elif ch == "-" and i + 1 < n and sql[i + 1] == "-":
                while i < n and sql[i] != "\n":
                    i += 1
            elif ch == "/" and i + 1 < n and sql[i + 1] == "*":
                i += 2
                while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                    i += 1
                i += 2
            else:
                out.append(ch)
                i += 1
        return "".join(out)

    def _search_unquoted(self, pattern: str, sql: str, flags: int = re.IGNORECASE) -> re.Match[str] | None:
        masked = self._strip_string_literals(sql)
        return re.search(pattern, masked, flags)

    def _reject_unsupported_clauses(self, sql: str):
        masked = self._strip_string_literals(sql)
        m_set_op = re.search(r"\b(UNION(?:\s+ALL)?|INTERSECT|EXCEPT)\b", masked, re.IGNORECASE)
        if m_set_op:
            raise ValueError(f"Unsupported clause: '{m_set_op.group(1).upper()}' is not supported.")

        m_join = re.search(
            r"\b(?:RIGHT|FULL|NATURAL)(?:\s+OUTER)?\s+JOIN\b",
            masked,
            re.IGNORECASE,
        )
        if m_join:
            raise ValueError(
                f"Unsupported clause: '{m_join.group(0).upper()}' is not supported; supported joins are JOIN, INNER JOIN, LEFT JOIN, and CROSS JOIN."
            )

        if re.search(r"\(\s*SELECT\b", masked, re.IGNORECASE):
            raise ValueError("Unsupported feature: subqueries are not supported.")

        if re.search(r"\bOVER\s*\(", masked, re.IGNORECASE):
            raise ValueError("Unsupported feature: window functions ('OVER') are not supported.")

        if re.search(r"\bEXISTS\s*\(", masked, re.IGNORECASE):
            raise ValueError("Unsupported predicate: 'EXISTS' is not supported.")

    @staticmethod
    def _parse_scalar_token(raw_val: str) -> Any:
        raw_val = raw_val.strip()
        if (raw_val.startswith("'") and raw_val.endswith("'")) or (raw_val.startswith('"') and raw_val.endswith('"')):
            return raw_val[1:-1]
        if raw_val.startswith("$"):
            return raw_val
        low = raw_val.lower()
        if low == "true":
            return True
        if low == "false":
            return False
        if low == "null":
            return None
        try:
            if "." in raw_val:
                return float(raw_val)
            return int(raw_val)
        except ValueError:
            return raw_val.strip("'\"")

    def _split_top_level_commas(self, text: str) -> list[str]:
        items: list[str] = []
        curr: list[str] = []
        depth = 0
        in_quote = False
        quote_char = ""
        for ch in text:
            if ch in ("'", '"'):
                if not in_quote:
                    in_quote = True
                    quote_char = ch
                elif quote_char == ch:
                    in_quote = False
                    quote_char = ""
                curr.append(ch)
            elif not in_quote:
                if ch in ("(", "["):
                    depth += 1
                    curr.append(ch)
                elif ch in (")", "]"):
                    depth -= 1
                    curr.append(ch)
                elif ch == "," and depth == 0:
                    s = "".join(curr).strip()
                    if s:
                        items.append(s)
                    curr = []
                else:
                    curr.append(ch)
            else:
                curr.append(ch)
        if curr:
            s = "".join(curr).strip()
            if s:
                items.append(s)
        return items

    def _parse_create_vector_index(self, sql: str, ast: QueryAST):
        m = re.search(
            r"CREATE\s+VECTOR\s+INDEX\s+([a-zA-Z0-9_]+)\s+ON\s+([a-zA-Z0-9_]+)\s*\(\s*([a-zA-Z0-9_]+)\s*\)",
            sql,
            re.IGNORECASE,
        )
        if not m:
            raise ValueError(f"Malformed CREATE VECTOR INDEX syntax: {sql}")
        ast.index_name = m.group(1)
        ast.table_name = m.group(2)
        ast.order_by_vector_col = m.group(3)

        metric_m = re.search(r"METRIC\s+([a-zA-Z0-9_]+)", sql, re.IGNORECASE)
        if metric_m:
            ast.index_metric = metric_m.group(1).lower()

        dim_m = re.search(r"DIM\s+([0-9]+)", sql, re.IGNORECASE)
        if dim_m:
            ast.index_dim = int(dim_m.group(1))

        m_param = re.search(r"\bM\s+([0-9]+)", sql, re.IGNORECASE)
        if m_param:
            ast.index_M = int(m_param.group(1))

        ef_param = re.search(r"EF_CONSTRUCTION\s+([0-9]+)", sql, re.IGNORECASE)
        if ef_param:
            ast.index_ef_construction = int(ef_param.group(1))

    def _parse_create_table(self, sql: str, ast: QueryAST):
        m = re.search(r"CREATE\s+(?:NODE\s+)?TABLE\s+([a-zA-Z0-9_]+)\s*\((.*)\)", sql, re.IGNORECASE | re.DOTALL)
        if not m:
            raise ValueError(f"Malformed CREATE TABLE syntax: {sql}")
        ast.table_name = m.group(1)
        ast.columns_def = self._parse_column_definitions(m.group(2))

    def _parse_create_rel_table(self, sql: str, ast: QueryAST):
        m = re.search(r"CREATE\s+REL\s+TABLE\s+([a-zA-Z0-9_]+)\s*\((.*)\)", sql, re.IGNORECASE | re.DOTALL)
        if not m:
            raise ValueError(f"Malformed CREATE REL TABLE syntax: {sql}")
        ast.table_name = m.group(1)
        body = m.group(2)
        m_from = re.search(r"\bFROM\s+([a-zA-Z0-9_]+)\s+TO\s+([a-zA-Z0-9_]+)\b", body, re.IGNORECASE)
        if m_from:
            ast.src_table = m_from.group(1)
            ast.dst_table = m_from.group(2)
        ast.columns_def = self._parse_column_definitions(body)

    def _parse_column_definitions(self, body: str) -> list[dict[str, Any]]:
        col_defs = []
        for line in self._split_top_level_commas(body):
            parts = line.strip().split()
            if not parts:
                continue
            name = parts[0]
            if name.upper() in ("PRIMARY", "FOREIGN", "UNIQUE", "CONSTRAINT", "FROM"):
                continue
            dt = parts[1].lower() if len(parts) > 1 else "string"
            up = line.upper()
            is_pk = "PRIMARY KEY" in up
            is_unique = bool(re.search(r"\bUNIQUE\b", up))
            nullable = "NOT NULL" not in up and not is_pk
            references = None
            m_ref = re.search(r"\bREFERENCES\s+([a-zA-Z0-9_]+)\s*\(\s*([a-zA-Z0-9_]+)\s*\)", line, re.IGNORECASE)
            if m_ref:
                references = f"{m_ref.group(1)}.{m_ref.group(2)}"
            check_expr = None
            m_chk = re.search(r"\bCHECK\s*\((.+)\)\s*$", line, re.IGNORECASE)
            if m_chk:
                check_expr = m_chk.group(1).strip()
            col_defs.append({
                "name": name,
                "data_type": dt,
                "is_pk": is_pk,
                "is_unique": is_unique,
                "nullable": nullable,
                "references": references,
                "check_expr": check_expr,
            })
        return col_defs

    def _parse_insert(self, sql: str, ast: QueryAST):
        m = re.search(
            r"INSERT\s+INTO\s+([a-zA-Z0-9_]+)\s*\((.*?)\)\s*VALUES\s*(.*)",
            sql,
            re.IGNORECASE | re.DOTALL,
        )
        if not m:
            raise ValueError(f"Malformed INSERT INTO syntax: {sql}")
        ast.table_name = m.group(1)
        cols = [c.strip() for c in m.group(2).split(",")]
        values_body = m.group(3).strip()

        # Split one or more (...), (...) tuples
        tuples: list[str] = []
        curr: list[str] = []
        depth = 0
        in_quote = False
        quote_char = ""
        for ch in values_body:
            if ch in ("'", '"'):
                if not in_quote:
                    in_quote = True
                    quote_char = ch
                elif quote_char == ch:
                    in_quote = False
                    quote_char = ""
                curr.append(ch)
            elif not in_quote:
                if ch == "(":
                    if depth == 0:
                        curr = []
                    else:
                        curr.append(ch)
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        tuples.append("".join(curr))
                        curr = []
                    else:
                        curr.append(ch)
                elif depth > 0:
                    curr.append(ch)
            else:
                curr.append(ch)

        rows_list: list[dict[str, Any]] = []
        for t_str in tuples:
            raw_vals = self._split_top_level_commas(t_str)
            values_dict = {}
            for c, v in zip(cols, raw_vals):
                values_dict[c] = self._parse_scalar_token(v)
            rows_list.append(values_dict)

        ast.insert_rows = rows_list
        if rows_list:
            ast.insert_values = rows_list[0]

    def _parse_update(self, sql: str, ast: QueryAST):
        self._reject_unsupported_clauses(sql)
        m = re.search(
            r"UPDATE\s+([a-zA-Z0-9_]+)\s+SET\s+(.*?)(?:\s+WHERE\s+(.*))?$",
            sql,
            re.IGNORECASE | re.DOTALL,
        )
        if not m:
            raise ValueError(f"Malformed UPDATE syntax: {sql}")
        ast.table_name = m.group(1)
        set_str = m.group(2).strip()
        where_str = m.group(3).strip() if m.group(3) else ""

        for assign in self._split_top_level_commas(set_str):
            if "=" not in assign:
                raise ValueError(f"Malformed SET assignment: {assign}")
            col, val = assign.split("=", 1)
            ast.update_values[col.strip().split(".")[-1]] = self._parse_scalar_token(val)

        if where_str:
            self._parse_where_clause(where_str, ast)

    def _parse_delete(self, sql: str, ast: QueryAST):
        self._reject_unsupported_clauses(sql)
        m = re.search(
            r"DELETE\s+FROM\s+([a-zA-Z0-9_]+)(?:\s+([a-zA-Z0-9_]+))?(?:\s+WHERE\s+(.*))?$",
            sql,
            re.IGNORECASE | re.DOTALL,
        )
        if not m:
            raise ValueError(f"Malformed DELETE syntax: {sql}")
        ast.table_name = m.group(1)
        if m.group(2):
            ast.alias = m.group(2)
        if m.group(3):
            self._parse_where_clause(m.group(3).strip(), ast)

    def _parse_insert_edge(self, sql: str, ast: QueryAST):
        m = re.match(
            r"INSERT\s+EDGE\s+INTO\s+([a-zA-Z0-9_]+)\s*\((.*?)\)\s*VALUES\s*\((.*?)\)$",
            sql,
            re.IGNORECASE | re.DOTALL,
        )
        if not m:
            raise ValueError(f"Malformed INSERT EDGE syntax: {sql}")
        ast.table_name = m.group(1)
        cols = [c.strip() for c in m.group(2).split(",") if c.strip()]
        vals = [self._parse_scalar_token(v) for v in self._split_top_level_commas(m.group(3))]
        if len(cols) != len(vals) or len(cols) < 2:
            raise ValueError("INSERT EDGE requires at least (src, dst) columns and matching values.")
        row = dict(zip(cols, vals))
        ast.edge_src = row.get("src", vals[0])
        ast.edge_dst = row.get("dst", vals[1])
        ast.edge_props = {k: v for k, v in row.items() if k not in ("src", "dst")}
        ast.insert_values = row

    def _parse_delete_edge(self, sql: str, ast: QueryAST):
        m = re.match(
            r"DELETE\s+EDGE\s+FROM\s+([a-zA-Z0-9_]+)\s+WHERE\s+(.*)$",
            sql,
            re.IGNORECASE | re.DOTALL,
        )
        if not m:
            raise ValueError(f"Malformed DELETE EDGE syntax: {sql}")
        ast.table_name = m.group(1)
        self._parse_where_clause(m.group(2).strip(), ast)

    def _parse_standalone_match(self, sql: str, ast: QueryAST):
        sql = sql.replace("→", "->").replace("←", "<-")
        m_tri = re.match(
            r"MATCH\s+\(([a-zA-Z_][a-zA-Z0-9_]*)(?::([a-zA-Z_][a-zA-Z0-9_]*))?\)\s*-\s*\[:([a-zA-Z_][a-zA-Z0-9_]*)\]\s*->\s*"
            r"\(([a-zA-Z_][a-zA-Z0-9_]*)(?::([a-zA-Z_][a-zA-Z0-9_]*))?\)\s*-\s*\[:([a-zA-Z_][a-zA-Z0-9_]*)\]\s*->\s*"
            r"\(([a-zA-Z_][a-zA-Z0-9_]*)(?::([a-zA-Z_][a-zA-Z0-9_]*))?\)\s*-\s*\[:([a-zA-Z_][a-zA-Z0-9_]*)\]\s*->\s*"
            r"\(([a-zA-Z_][a-zA-Z0-9_]*)(?::([a-zA-Z_][a-zA-Z0-9_]*))?\)\s+RETURN\s+(.*)$",
            sql,
            re.IGNORECASE | re.DOTALL,
        )
        if m_tri and m_tri.group(1) == m_tri.group(10) and m_tri.group(3) == m_tri.group(6) == m_tri.group(9):
            ast.query_type = "MATCH_TRIANGLES"
            ast.triangle_rel = m_tri.group(3)
            ast.table_name = m_tri.group(3)
            ast.projections = [m_tri.group(12).strip()]
            return
        raise ValueError(f"Unsupported MATCH statement: {sql}")

    def _parse_select(self, sql: str, ast: QueryAST):
        # 0. Normalize unicode arrow to ASCII arrow and reject unsupported clauses
        sql = sql.replace("→", "->").replace("←", "<-")
        self._reject_unsupported_clauses(sql)

        # 1. WITH RECALL (outside string literals)
        m_recall = self._search_unquoted(r"\bWITH\s+RECALL(?:\s+([^\s;]+))?", sql)
        if m_recall:
            raw_recall = sql[m_recall.start(1):m_recall.end(1)] if m_recall.group(1) else ""
            if not raw_recall:
                raise ValueError("Malformed WITH RECALL clause: missing target recall value.")
            try:
                recall_val = float(raw_recall)
            except ValueError as exc:
                raise ValueError(f"Invalid WITH RECALL value '{raw_recall}': must be a float in (0.0, 1.0].") from exc
            if not (0.0 < recall_val <= 1.0):
                raise ValueError(f"Invalid WITH RECALL value {recall_val}: must satisfy 0.0 < recall <= 1.0.")
            ast.target_recall = recall_val
            sql = (sql[:m_recall.start()] + sql[m_recall.end():]).strip()

        # 2. OFFSET (outside string literals)
        m_offset = self._search_unquoted(r"\bOFFSET(?:\s+([^\s;]+))?", sql)
        if m_offset:
            raw_off = sql[m_offset.start(1):m_offset.end(1)] if m_offset.group(1) else ""
            if not raw_off or not re.fullmatch(r"[0-9]+", raw_off):
                raise ValueError(f"Invalid OFFSET value '{raw_off}': must be a non-negative integer.")
            ast.offset_k = int(raw_off)
            sql = (sql[:m_offset.start()] + sql[m_offset.end():]).strip()

        # 3. LIMIT (outside string literals)
        m_limit = self._search_unquoted(r"\bLIMIT(?:\s+([^\s;]+))?", sql)
        if m_limit:
            raw_limit = sql[m_limit.start(1):m_limit.end(1)] if m_limit.group(1) else ""
            if not raw_limit:
                raise ValueError("Malformed LIMIT clause: missing limit value.")
            if not re.fullmatch(r"[0-9]+", raw_limit):
                raise ValueError(f"Invalid LIMIT value '{raw_limit}': must be a non-negative integer.")
            ast.limit_k = int(raw_limit)
            ast.has_explicit_limit = True
            sql = (sql[:m_limit.start()] + sql[m_limit.end():]).strip()

        # 4. ORDER BY (vector distance OR multi-column relational)
        m_order_vec = self._search_unquoted(
            r"\bORDER\s+BY\s+distance\s*\(\s*([a-zA-Z0-9_\.]+)\s*,\s*(\$[a-zA-Z0-9_]+|'[^']*'|\"[^\"]*\")\s*\)(?:\s+(ASC|DESC))?",
            sql,
        )
        if m_order_vec:
            col_ref = sql[m_order_vec.start(1):m_order_vec.end(1)]
            if "." in col_ref:
                ast.order_by_vector_alias, ast.order_by_vector_col = col_ref.split(".", 1)
            else:
                ast.order_by_vector_col = col_ref
            target_q = sql[m_order_vec.start(2):m_order_vec.end(2)].strip()
            if target_q.startswith("$"):
                ast.order_by_param = target_q
            else:
                ast.order_by_text = target_q.strip("'\"")
            ast.order_by_asc = (m_order_vec.group(3) or "ASC").upper() != "DESC"
            sql = (sql[:m_order_vec.start()] + sql[m_order_vec.end():]).strip()
        else:
            m_order_col = self._search_unquoted(
                r"\bORDER\s+BY\s+([a-zA-Z0-9_\.\s,]+)$",
                sql,
            )
            if m_order_col:
                order_items = self._split_top_level_commas(sql[m_order_col.start(1):m_order_col.end(1)])
                for item in order_items:
                    m_oi = re.fullmatch(r"\s*([a-zA-Z0-9_\.]+)(?:\s+(ASC|DESC))?\s*", item, re.IGNORECASE)
                    if not m_oi:
                        raise ValueError(f"Malformed ORDER BY term: '{item}'")
                    col_ref = m_oi.group(1)
                    c_alias, c_name = col_ref.split(".", 1) if "." in col_ref else (None, col_ref)
                    is_asc = (m_oi.group(2) or "ASC").upper() != "DESC"
                    ast.order_by_cols.append((c_alias, c_name, is_asc))
                if ast.order_by_cols:
                    ast.order_by_col_alias, ast.order_by_col, ast.order_by_asc = ast.order_by_cols[0]
                sql = sql[:m_order_col.start()].strip()

        # 5. HAVING (after GROUP BY)
        m_having = self._search_unquoted(r"\bHAVING\s+(.*)$", sql)
        if m_having:
            having_str = sql[m_having.start(1):m_having.end(1)].strip()
            tmp_ast = QueryAST(raw_sql=having_str)
            ast.having_expr = self._parse_bool_or(having_str, tmp_ast)
            for cond in self._split_and_outside_between(having_str):
                m_hc = re.match(r"^(.*?)\s*(=|!=|<>|<=|>=|<|>)\s*(.+)$", cond.strip())
                if m_hc:
                    op = "!=" if m_hc.group(2) == "<>" else m_hc.group(2)
                    val = self._parse_scalar_token(m_hc.group(3))
                    ast.having_predicates.append((m_hc.group(1).strip(), op, val))
            sql = sql[:m_having.start()].strip()

        # 6. GROUP BY
        m_group = self._search_unquoted(r"\bGROUP\s+BY\s+([a-zA-Z0-9_,\s\.]+)$", sql)
        if m_group:
            raw_groups = [g.strip() for g in sql[m_group.start(1):m_group.end(1)].split(",") if g.strip()]
            ast.group_by = [g.split(".")[-1] for g in raw_groups]
            ast.group_by_refs = [
                (g.split(".", 1)[0], g.split(".", 1)[1]) if "." in g else (None, g)
                for g in raw_groups
            ]
            sql = sql[:m_group.start()].strip()

        # 7. Separate WHERE clause if present (outside quotes)
        m_where = self._search_unquoted(r"\bWHERE\b\s+(.*)", sql, re.IGNORECASE | re.DOTALL)
        where_str = ""
        if m_where:
            where_str = sql[m_where.start(1):m_where.end(1)].strip()
            sql_before_where = sql[:m_where.start()].strip()
        else:
            sql_before_where = sql.strip()

        # 8. Parse SELECT [DISTINCT] projections FROM ...
        m_from = self._search_unquoted(r"SELECT\s+(.*?)\s+FROM\s+(.*)", sql_before_where, re.IGNORECASE | re.DOTALL)
        if not m_from:
            raise ValueError(f"Malformed SELECT syntax: {sql}")

        proj_raw = sql_before_where[m_from.start(1):m_from.end(1)].strip()
        if re.match(r"^DISTINCT\b", proj_raw, re.IGNORECASE):
            ast.distinct = True
            proj_raw = re.sub(r"^DISTINCT\s+", "", proj_raw, count=1, flags=re.IGNORECASE).strip()

        ast.projections = self._split_top_level_commas(proj_raw)
        from_clause = sql_before_where[m_from.start(2):m_from.end(2)].strip()
        self._parse_from_and_joins(from_clause, ast)

        if where_str:
            self._parse_where_clause(where_str, ast)

    def _parse_node_spec(self, spec: str) -> tuple[str | None, str | None, dict[str, Any]]:
        """Parse Cypher node spec: (alias), (:Label), (alias:Label), and optional {k: v, ...}."""
        spec = spec.strip()
        props: dict[str, Any] = {}
        m_props = re.match(r"^(.*?)\{(.*)\}\s*$", spec, re.DOTALL)
        if m_props:
            head = m_props.group(1).strip()
            props_str = m_props.group(2).strip()
            if props_str:
                for item in self._split_top_level_commas(props_str):
                    if ":" not in item:
                        raise ValueError(f"Malformed node property filter '{item}' in '({spec})'")
                    k, v = item.split(":", 1)
                    k_clean = k.strip()
                    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", k_clean):
                        raise ValueError(f"Invalid property name '{k_clean}' in '({spec})'")
                    props[k_clean] = self._parse_scalar_token(v)
        else:
            if "{" in spec or "}" in spec:
                raise ValueError(f"Malformed braces in node pattern '({spec})'")
            head = spec

        alias: str | None = None
        table: str | None = None
        if head:
            if ":" in head:
                raw_alias, raw_table = head.split(":", 1)
                alias = raw_alias.strip() or None
                table = raw_table.strip() or None
                if not table or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", table):
                    raise ValueError(f"Malformed node label in '({spec})'")
                if alias is not None and not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", alias):
                    raise ValueError(f"Malformed node alias in '({spec})'")
            else:
                if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", head):
                    raise ValueError(f"Malformed node identifier in '({spec})'")
                alias = head
        return alias, table, props

    def _parse_rel_spec(self, spec: str) -> tuple[str | None, str, int, int]:
        """Parse Cypher relationship spec: [:REL], [r:REL], [:REL*1..2], [:REL*..3], [:REL*2]."""
        spec = spec.strip()
        m_rel = re.fullmatch(
            r"([a-zA-Z_][a-zA-Z0-9_]*)?\s*:\s*([a-zA-Z_][a-zA-Z0-9_]*)(?:\*(.*))?",
            spec,
        )
        if not m_rel:
            raise ValueError(f"Malformed relationship pattern '[{spec}]'")
        rel_alias = m_rel.group(1) or None
        rel_type = m_rel.group(2)
        hop_str = m_rel.group(3)
        if hop_str is None:
            return rel_alias, rel_type, 1, 1

        hop_str = hop_str.strip()
        m_range = re.fullmatch(r"([0-9]*)\.\.([0-9]+)", hop_str)
        if m_range:
            min_h = int(m_range.group(1)) if m_range.group(1) else 1
            max_h = int(m_range.group(2))
            return rel_alias, rel_type, min_h, max_h
        m_exact = re.fullmatch(r"([0-9]+)", hop_str)
        if m_exact:
            exact_h = int(m_exact.group(1))
            return rel_alias, rel_type, exact_h, exact_h
        raise ValueError(f"Malformed hop specification '*{hop_str}' in relationship pattern '[{spec}]'")

    def _parse_graph_pattern(self, text: str) -> tuple[GraphPatternAST | None, re.Match[str] | None]:
        pattern_regex = r"\(([^()]*)\)\s*(<-|-)\s*\[([^\[\]]*)\]\s*(->|-)\s*\(([^()]*)\)"
        m_pat = re.search(pattern_regex, text)
        if not m_pat:
            return None, None

        left_dir = m_pat.group(2)
        right_dir = m_pat.group(4)
        if left_dir == "<-" and right_dir == "-":
            direction = "in"
        elif left_dir == "-" and right_dir == "->":
            direction = "out"
        else:
            raise ValueError(f"Invalid graph pattern direction in '{m_pat.group(0)}'; use '->' or '<-'.")

        src_alias, src_table, src_props = self._parse_node_spec(m_pat.group(1))
        rel_alias, rel_type, min_h, max_h = self._parse_rel_spec(m_pat.group(3))
        dst_alias, dst_table, dst_props = self._parse_node_spec(m_pat.group(5))

        anchor_param: str | None = None
        anchor_val: Any | None = None
        if "id" in dst_props:
            id_val = dst_props["id"]
            if isinstance(id_val, str) and id_val.startswith("$"):
                anchor_param = id_val
            elif isinstance(id_val, int):
                anchor_val = id_val

        return GraphPatternAST(
            src_alias=src_alias or src_table or "",
            rel_type=rel_type,
            min_hops=min_h,
            max_hops=max_h,
            dst_table=dst_table,
            dst_anchor_param=anchor_param,
            dst_anchor_val=anchor_val,
            src_table=src_table,
            rel_alias=rel_alias,
            dst_alias=dst_alias,
            direction=direction,
            src_props=src_props,
            dst_props=dst_props,
        ), m_pat

    def _add_pattern_props_to_predicates(self, pat: GraphPatternAST, ast: QueryAST):
        target_alias = pat.dst_alias or pat.dst_table
        if pat.dst_props and target_alias:
            for k, v in pat.dst_props.items():
                if k == "id" and (pat.dst_anchor_param is not None or pat.dst_anchor_val is not None):
                    continue
                ast.predicates.append((k, "=", v, None))
                ast.qualified_predicates.append((target_alias, k, "=", v, None))

    def _parse_from_and_joins(self, from_str: str, ast: QueryAST):
        from_str = from_str.replace("→", "->").replace("←", "<-")

        # Extract AS OF [SNAPSHOT] <ts> if present right after table [alias]
        m_as_of = re.search(r"\bAS\s+OF\s+(?:SNAPSHOT\s+)?([0-9]+)\b", from_str, re.IGNORECASE)
        if m_as_of:
            ast.snapshot_ts = int(m_as_of.group(1))
            from_str = (from_str[:m_as_of.start()] + from_str[m_as_of.end():]).strip()

        m_join = self._search_unquoted(r"\b(?:LEFT(?:\s+OUTER)?\s+JOIN|INNER\s+JOIN|CROSS\s+JOIN|JOIN|MATCH)\b", from_str)
        if not m_join:
            parts = from_str.split()
            ast.table_name = parts[0]
            ast.alias = parts[1] if len(parts) > 1 else ast.table_name
            return

        lead = from_str[:m_join.start()].strip()
        parts = lead.split()
        ast.table_name = parts[0]
        ast.alias = parts[1] if len(parts) > 1 else ast.table_name

        rest = from_str[m_join.start():].strip()

        # Tokenize JOIN ... / LEFT JOIN ... / INNER JOIN ... / CROSS JOIN ... / MATCH ... clauses sequentially
        clauses = re.split(
            r"(?=(?<!LEFT\s)(?<!OUTER\s)(?<!INNER\s)(?<!CROSS\s)\b(?:LEFT(?:\s+OUTER)?\s+JOIN|INNER\s+JOIN|CROSS\s+JOIN|JOIN|MATCH)\b)",
            rest,
            flags=re.IGNORECASE,
        )
        for cl in clauses:
            cl = cl.strip()
            if not cl:
                continue
            up_cl = cl.upper()
            if up_cl.startswith("MATCH"):
                pat, _ = self._parse_graph_pattern(cl)
                if not pat:
                    raise ValueError(f"Malformed MATCH graph pattern: {cl}")
                if not ast.graph_pattern:
                    ast.graph_pattern = pat
                self._add_pattern_props_to_predicates(pat, ast)
                ast.joins.append({
                    "type": "graph",
                    "table": pat.dst_table,
                    "alias": pat.dst_alias or pat.dst_table,
                    "pattern": pat,
                })
            elif up_cl.startswith("CROSS"):
                m_c = re.match(r"CROSS\s+JOIN\s+([a-zA-Z0-9_]+)(?:\s+([a-zA-Z0-9_]+))?$", cl, re.IGNORECASE)
                if not m_c:
                    raise ValueError(f"Malformed CROSS JOIN clause: {cl}")
                j_tbl = m_c.group(1)
                j_alias = m_c.group(2) or j_tbl
                ast.joins.append({"type": "cross", "table": j_tbl, "alias": j_alias})
            elif up_cl.startswith("LEFT") or up_cl.startswith("INNER") or up_cl.startswith("JOIN"):
                m_j = re.match(
                    r"(?:LEFT(?:\s+OUTER)?|INNER)?\s*JOIN\s+([a-zA-Z0-9_]+)(?:\s+([a-zA-Z0-9_]+))?\s+ON\s+(.*)",
                    cl,
                    re.IGNORECASE | re.DOTALL,
                )
                if not m_j:
                    raise ValueError(f"Malformed JOIN clause (missing ON): {cl}")
                join_kind = "left" if up_cl.startswith("LEFT") else "equi"
                j_tbl = m_j.group(1)
                j_alias = m_j.group(2) or j_tbl
                on_expr = m_j.group(3).strip()
                pat, _ = self._parse_graph_pattern(on_expr)
                if pat:
                    if not ast.graph_pattern:
                        ast.graph_pattern = pat
                    self._add_pattern_props_to_predicates(pat, ast)
                    ast.joins.append({
                        "type": "graph",
                        "table": j_tbl,
                        "alias": j_alias,
                        "pattern": pat,
                    })
                else:
                    added_edge = False
                    extra_on_conds: list[str] = []
                    for cond in self._split_and_outside_between(on_expr):
                        cond = cond.strip()
                        if not cond:
                            continue
                        m_eq = re.match(r"^([a-zA-Z_][a-zA-Z0-9_\.]*)\s*=\s*([a-zA-Z_][a-zA-Z0-9_\.]*)$", cond)
                        if m_eq:
                            l_full, r_full = m_eq.group(1), m_eq.group(2)
                            l_alias, l_col = l_full.split(".", 1) if "." in l_full else (j_alias, l_full)
                            r_alias, r_col = r_full.split(".", 1) if "." in r_full else (ast.alias, r_full)
                            ast.joins.append({
                                "type": join_kind,
                                "table": j_tbl,
                                "alias": j_alias,
                                "left_alias": l_alias,
                                "left_col": l_col,
                                "right_alias": r_alias,
                                "right_col": r_col,
                            })
                            added_edge = True
                        else:
                            extra_on_conds.append(cond)
                    if extra_on_conds:
                        on_tmp = QueryAST(raw_sql=on_expr)
                        extra_expr = self._parse_bool_or(" AND ".join(extra_on_conds), on_tmp)
                        if added_edge:
                            ast.joins[-1]["extra_on_expr"] = extra_expr
                        else:
                            ast.joins.append({
                                "type": "left_cross" if join_kind == "left" else "cross",
                                "table": j_tbl,
                                "alias": j_alias,
                                "extra_on_expr": extra_expr,
                            })
                    elif not added_edge:
                        ast.joins.append({"type": "cross", "table": j_tbl, "alias": j_alias})

    def _split_and_outside_between(self, where_str: str) -> list[str]:
        """Split WHERE conditions on AND while preserving `col BETWEEN lo AND hi` and quoted strings."""
        # Mask BETWEEN lo AND hi temporarily
        masked = where_str
        between_placeholders: list[str] = []

        def _repl(m: re.Match[str]) -> str:
            idx = len(between_placeholders)
            between_placeholders.append(m.group(0))
            return f"__BTW_{idx}__"

        masked = re.sub(
            r"([a-zA-Z0-9_\.]+)\s+BETWEEN\s+([^\s]+)\s+AND\s+([^\s]+)",
            _repl,
            masked,
            flags=re.IGNORECASE,
        )
        parts = [p.strip() for p in re.split(r"\s+AND\s+", masked, flags=re.IGNORECASE) if p.strip()]
        restored = []
        for p in parts:
            for idx, orig in enumerate(between_placeholders):
                p = p.replace(f"__BTW_{idx}__", orig)
            restored.append(p)
        return restored

    def _parse_where_clause(self, where_str: str, ast: QueryAST):
        where_str = where_str.replace("→", "->").replace("←", "<-")

        # Check for embedded graph pattern
        pat, m_pat = self._parse_graph_pattern(where_str)
        if pat and m_pat:
            if not ast.graph_pattern:
                ast.graph_pattern = pat
            self._add_pattern_props_to_predicates(pat, ast)
            where_str = (where_str[:m_pat.start()] + " " + where_str[m_pat.end():]).strip()

        # Check for WITHIN_RADIUS(lat, lon, meters)
        m_rad = re.search(
            r"WITHIN_RADIUS\s*\(\s*([0-9\.\-]+)\s*,\s*([0-9\.\-]+)\s*,\s*([0-9\.]+)\s*\)",
            where_str,
            re.IGNORECASE,
        )
        if m_rad:
            ast.spatial_predicates.append({
                "type": "WITHIN_RADIUS",
                "latitude": float(m_rad.group(1)),
                "longitude": float(m_rad.group(2)),
                "radius_meters": float(m_rad.group(3)),
            })
            where_str = (where_str[:m_rad.start()] + " " + where_str[m_rad.end():]).strip()

        # Clean up leading/trailing dangling ANDs left by pattern removal
        where_str = re.sub(r"^\s*\bAND\b\s*", "", where_str, flags=re.IGNORECASE)
        where_str = re.sub(r"\s*\bAND\b\s*$", "", where_str, flags=re.IGNORECASE).strip()

        if not where_str:
            return

        masked_w = self._strip_string_literals(where_str)
        has_bool_complex = bool(
            re.search(r"\bOR\b", masked_w, re.IGNORECASE)
            or re.search(r"(?<!\bIS\s)\bNOT\b(?!\s+NULL\b)", masked_w, re.IGNORECASE)
            or masked_w.lstrip().startswith("(")
            or re.search(r"\b(?:AND|OR|NOT)\s*\(", masked_w, re.IGNORECASE)
        )
        expr_node = self._parse_bool_or(where_str, ast)
        ast.where_expr = expr_node
        if has_bool_complex:
            ast.has_complex_where = True

    def _split_top_level_keyword(self, text: str, keyword: str) -> list[str]:
        """Split text on top-level keyword (outside quotes, parens, and BETWEEN lo AND hi)."""
        masked = self._strip_string_literals(text)
        # Mask BETWEEN ... AND ...
        if keyword.upper() == "AND":
            for m in re.finditer(r"\bBETWEEN\s+[^\s]+\s+AND\s+[^\s]+", masked, re.IGNORECASE):
                s, e = m.start(), m.end()
                masked = masked[:s] + (" " * (e - s)) + masked[e:]
        parts: list[str] = []
        depth = 0
        last = 0
        i = 0
        kw_len = len(keyword)
        while i < len(masked):
            ch = masked[i]
            if ch == "(":
                depth += 1
                i += 1
            elif ch == ")":
                depth = max(0, depth - 1)
                i += 1
            elif depth == 0 and masked[i:i + kw_len].upper() == keyword.upper():
                prev_ok = (i == 0 or not (masked[i - 1].isalnum() or masked[i - 1] == "_"))
                next_ok = (i + kw_len == len(masked) or not (masked[i + kw_len].isalnum() or masked[i + kw_len] == "_"))
                if prev_ok and next_ok:
                    parts.append(text[last:i].strip())
                    i += kw_len
                    last = i
                    continue
                i += 1
            else:
                i += 1
        parts.append(text[last:].strip())
        return [p for p in parts if p]

    def _parse_bool_or(self, text: str, ast: QueryAST) -> Any:
        parts = self._split_top_level_keyword(text, "OR")
        if len(parts) > 1:
            node = self._parse_bool_and(parts[0], ast)
            for p in parts[1:]:
                node = BoolOr(node, self._parse_bool_and(p, ast))
            return node
        return self._parse_bool_and(parts[0], ast)

    def _parse_bool_and(self, text: str, ast: QueryAST) -> Any:
        parts = self._split_top_level_keyword(text, "AND")
        if len(parts) > 1:
            node = self._parse_bool_not(parts[0], ast)
            for p in parts[1:]:
                node = BoolAnd(node, self._parse_bool_not(p, ast))
            return node
        return self._parse_bool_not(parts[0], ast)

    def _parse_bool_not(self, text: str, ast: QueryAST) -> Any:
        s = text.strip()
        if re.match(r"^NOT\b", s, re.IGNORECASE):
            inner = s[3:].strip()
            if not inner:
                raise ValueError("Malformed NOT expression in WHERE clause.")
            return BoolNot(self._parse_bool_not(inner, ast))
        # Strip outer matching parentheses if they wrap the entire expression
        if s.startswith("(") and s.endswith(")"):
            depth = 0
            in_q = False
            qc = ""
            wraps_all = True
            for idx, ch in enumerate(s):
                if in_q:
                    if ch == qc:
                        in_q = False
                elif ch in ("'", '"'):
                    in_q = True
                    qc = ch
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0 and idx < len(s) - 1:
                        wraps_all = False
                        break
            if wraps_all and depth == 0:
                return self._parse_bool_or(s[1:-1], ast)
        return self._parse_atomic_pred(s, ast)

    def _parse_atomic_pred(self, tok: str, ast: QueryAST) -> Any:
        tok = tok.strip()
        # [NOT] BETWEEN <scalar> AND <scalar>
        m_btw = re.search(
            r"^([a-zA-Z0-9_\.]+)\s+(?:(NOT)\s+)?BETWEEN\s+(.+?)\s+AND\s+(.+)$",
            tok,
            re.IGNORECASE,
        )
        if m_btw:
            full_col = m_btw.group(1)
            alias, col = full_col.split(".", 1) if "." in full_col else (None, full_col)
            is_not = bool(m_btw.group(2))
            low = self._parse_scalar_token(m_btw.group(3))
            high = self._parse_scalar_token(m_btw.group(4))
            node = BoolPred(alias, col, "BETWEEN", low, high)
            if is_not:
                ast.has_complex_where = True
                return BoolNot(node)
            ast.predicates.append((col, "BETWEEN", low, high))
            ast.qualified_predicates.append((alias, col, "BETWEEN", low, high))
            return node

        # [NOT] LIKE <scalar_or_str>
        m_like = re.search(r"^([a-zA-Z0-9_\.]+)\s+(?:(NOT)\s+)?LIKE\s+(.+)$", tok, re.IGNORECASE)
        if m_like:
            full_col = m_like.group(1)
            alias, col = full_col.split(".", 1) if "." in full_col else (None, full_col)
            is_not = bool(m_like.group(2))
            raw_pat = self._parse_scalar_token(m_like.group(3))
            pat_val = raw_pat.rstrip("%") if isinstance(raw_pat, str) else raw_pat
            node = BoolPred(alias, col, "LIKE_PREFIX", pat_val, None)
            if is_not:
                ast.has_complex_where = True
                return BoolNot(node)
            ast.predicates.append((col, "LIKE_PREFIX", pat_val, None))
            ast.qualified_predicates.append((alias, col, "LIKE_PREFIX", pat_val, None))
            return node

        # IS [NOT] NULL
        m_null = re.search(r"^([a-zA-Z0-9_\.\(\)\*]+)\s+(IS\s+NOT\s+NULL|IS\s+NULL)$", tok, re.IGNORECASE)
        if m_null:
            full_col = m_null.group(1)
            alias, col = (full_col.split(".", 1) if ("." in full_col and "(" not in full_col) else (None, full_col))
            op = "IS NOT NULL" if "NOT" in m_null.group(2).upper() else "IS NULL"
            ast.predicates.append((col, op, None, None))
            ast.qualified_predicates.append((alias, col, op, None, None))
            return BoolPred(alias, col, op, None, None)

        # [NOT] IN (a, b, ...)
        m_in = re.search(r"^([a-zA-Z0-9_\.]+)\s+(?:(NOT)\s+)?IN\s*\((.*?)\)$", tok, re.IGNORECASE)
        if m_in:
            full_col = m_in.group(1)
            alias, col = full_col.split(".", 1) if "." in full_col else (None, full_col)
            is_not = bool(m_in.group(2))
            vals = [self._parse_scalar_token(v) for v in self._split_top_level_commas(m_in.group(3))]
            node = BoolPred(alias, col, "IN", vals, None)
            if is_not:
                ast.has_complex_where = True
                return BoolNot(node)
            ast.predicates.append((col, "IN", vals, None))
            ast.qualified_predicates.append((alias, col, "IN", vals, None))
            return node

        # Standard binary comparisons: =, !=, <>, <=, >=, <, >
        m_comp = re.search(r"^([a-zA-Z0-9_\.\(\)\*]+)\s*(=|!=|<>|<=|>=|<|>)\s*(.+)$", tok)
        if m_comp:
            full_col = m_comp.group(1)
            alias, col = (full_col.split(".", 1) if ("." in full_col and "(" not in full_col) else (None, full_col))
            op = "!=" if m_comp.group(2) == "<>" else m_comp.group(2)
            val = self._parse_scalar_token(m_comp.group(3))
            ast.predicates.append((col, op, val, None))
            ast.qualified_predicates.append((alias, col, op, val, None))
            return BoolPred(alias, col, op, val, None)

        raise ValueError(f"Unsupported or malformed WHERE predicate: {tok}")
