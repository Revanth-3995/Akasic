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
class GraphPatternAST:
    src_alias: str
    rel_type: str
    min_hops: int = 1
    max_hops: int = 1
    dst_table: str | None = None
    dst_anchor_param: str | None = None
    dst_anchor_val: Any | None = None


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
    order_by_asc: bool = True
    limit_k: int = 10
    has_explicit_limit: bool = False
    target_recall: float = 0.95
    snapshot_ts: int | None = None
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
        raw = sql_text.strip().rstrip(";")
        ast = QueryAST(raw_sql=sql_text)

        # 1. Check EXPLAIN / EXPLAIN ANALYZE
        clean_sql = raw
        if clean_sql.upper().startswith("EXPLAIN ANALYZE"):
            ast.is_explain = True
            ast.is_explain_analyze = True
            clean_sql = clean_sql[len("EXPLAIN ANALYZE"):].strip()
        elif clean_sql.upper().startswith("EXPLAIN"):
            ast.is_explain = True
            clean_sql = clean_sql[len("EXPLAIN"):].strip()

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

        # 6. DML: INSERT / UPDATE / DELETE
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

        # 7. SELECT Query
        if upper_sql.startswith("SELECT"):
            ast.query_type = "SELECT"
            self._parse_select(clean_sql, ast)
            return ast

        raise ValueError(f"Unsupported SQL/Cypher statement: {sql_text}")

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
        ast.columns_def = self._parse_column_definitions(m.group(2))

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
            is_pk = "PRIMARY KEY" in line.upper()
            nullable = "NOT NULL" not in line.upper() and not is_pk
            col_defs.append({"name": name, "data_type": dt, "is_pk": is_pk, "nullable": nullable})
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

    def _parse_select(self, sql: str, ast: QueryAST):
        # 0. Normalize unicode arrow to ASCII arrow
        sql = sql.replace("→", "->")

        # 1. WITH RECALL
        m_recall = re.search(r"\bWITH\s+RECALL\s+([0-9\.]+)", sql, re.IGNORECASE)
        if m_recall:
            ast.target_recall = float(m_recall.group(1))
            sql = (sql[:m_recall.start()] + sql[m_recall.end():]).strip()

        # 2. LIMIT
        m_limit = re.search(r"\bLIMIT\s+([0-9]+)\b", sql, re.IGNORECASE)
        if m_limit:
            ast.limit_k = int(m_limit.group(1))
            ast.has_explicit_limit = True
            sql = (sql[:m_limit.start()] + sql[m_limit.end():]).strip()

        # 3. ORDER BY (vector distance OR relational column)
        m_order_vec = re.search(
            r"\bORDER\s+BY\s+distance\s*\(\s*([a-zA-Z0-9_\.]+)\s*,\s*(\$[a-zA-Z0-9_]+|'[^']*'|\"[^\"]*\")\s*\)(?:\s+(ASC|DESC))?",
            sql,
            re.IGNORECASE,
        )
        if m_order_vec:
            col_ref = m_order_vec.group(1)
            if "." in col_ref:
                ast.order_by_vector_alias, ast.order_by_vector_col = col_ref.split(".", 1)
            else:
                ast.order_by_vector_col = col_ref
            target_q = m_order_vec.group(2).strip()
            if target_q.startswith("$"):
                ast.order_by_param = target_q
            else:
                ast.order_by_text = target_q.strip("'\"")
            ast.order_by_asc = (m_order_vec.group(3) or "ASC").upper() != "DESC"
            sql = (sql[:m_order_vec.start()] + sql[m_order_vec.end():]).strip()
        else:
            m_order_col = re.search(
                r"\bORDER\s+BY\s+([a-zA-Z0-9_\.]+)(?:\s+(ASC|DESC))?",
                sql,
                re.IGNORECASE,
            )
            if m_order_col:
                ast.order_by_col = m_order_col.group(1).split(".")[-1]
                ast.order_by_asc = (m_order_col.group(2) or "ASC").upper() != "DESC"
                sql = (sql[:m_order_col.start()] + sql[m_order_col.end():]).strip()

        # 4. GROUP BY
        m_group = re.search(r"\bGROUP\s+BY\s+([a-zA-Z0-9_,\s\.]+)$", sql, re.IGNORECASE)
        if m_group:
            ast.group_by = [g.strip().split(".")[-1] for g in m_group.group(1).split(",") if g.strip()]
            sql = sql[:m_group.start()].strip()

        # 5. Separate WHERE clause if present
        m_where = re.search(r"\bWHERE\b\s+(.*)", sql, re.IGNORECASE | re.DOTALL)
        where_str = ""
        if m_where:
            where_str = m_where.group(1).strip()
            sql_before_where = sql[:m_where.start()].strip()
        else:
            sql_before_where = sql.strip()

        # 6. Parse SELECT projections FROM ...
        m_from = re.search(r"SELECT\s+(.*?)\s+FROM\s+(.*)", sql_before_where, re.IGNORECASE | re.DOTALL)
        if not m_from:
            raise ValueError(f"Malformed SELECT syntax: {sql}")

        ast.projections = self._split_top_level_commas(m_from.group(1))
        from_clause = m_from.group(2).strip()
        self._parse_from_and_joins(from_clause, ast)

        if where_str:
            self._parse_where_clause(where_str, ast)

    def _parse_graph_pattern(self, text: str) -> tuple[GraphPatternAST | None, re.Match[str] | None]:
        pattern_regex = (
            r"\(([a-zA-Z0-9_]+)\)\s*-\s*"
            r"\[:([a-zA-Z0-9_]+)(?:\*([0-9]+)(?:\.\.([0-9]+))?)?\]\s*->\s*"
            r"\((?::([a-zA-Z0-9_]+)|([a-zA-Z0-9_]+))?"
            r"(?:\s*\{\s*([a-zA-Z0-9_]+)\s*:\s*(\$[a-zA-Z0-9_]+|[0-9]+)\s*\})?\s*\)"
        )
        m_pat = re.search(pattern_regex, text)
        if not m_pat:
            return None, None
        src_a = m_pat.group(1)
        rel_t = m_pat.group(2)
        min_h = int(m_pat.group(3)) if m_pat.group(3) else 1
        max_h = int(m_pat.group(4)) if m_pat.group(4) else min_h
        dst_t = m_pat.group(5) or m_pat.group(6)
        anchor_val_str = m_pat.group(8)
        anchor_param = anchor_val_str if (anchor_val_str and anchor_val_str.startswith("$")) else None
        anchor_val = int(anchor_val_str) if (anchor_val_str and not anchor_val_str.startswith("$")) else None
        return GraphPatternAST(
            src_alias=src_a,
            rel_type=rel_t,
            min_hops=min_h,
            max_hops=max_h,
            dst_table=dst_t,
            dst_anchor_param=anchor_param,
            dst_anchor_val=anchor_val,
        ), m_pat

    def _parse_from_and_joins(self, from_str: str, ast: QueryAST):
        from_str = from_str.replace("→", "->")

        # Extract AS OF [SNAPSHOT] <ts> if present right after table [alias]
        m_as_of = re.search(r"\bAS\s+OF\s+(?:SNAPSHOT\s+)?([0-9]+)\b", from_str, re.IGNORECASE)
        if m_as_of:
            ast.snapshot_ts = int(m_as_of.group(1))
            from_str = (from_str[:m_as_of.start()] + from_str[m_as_of.end():]).strip()

        m_join = re.search(r"\b(?:CROSS\s+)?(?:JOIN|MATCH)\b", from_str, re.IGNORECASE)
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

        # Tokenize JOIN ... / CROSS JOIN ... / MATCH ... clauses sequentially
        clauses = re.split(r"(?=\b(?:CROSS\s+JOIN|JOIN|MATCH)\b)", rest, flags=re.IGNORECASE)
        for cl in clauses:
            cl = cl.strip()
            if not cl:
                continue
            if cl.upper().startswith("MATCH"):
                pat, _ = self._parse_graph_pattern(cl)
                if pat:
                    if not ast.graph_pattern:
                        ast.graph_pattern = pat
                    ast.joins.append({
                        "type": "graph",
                        "table": pat.dst_table,
                        "alias": pat.dst_table,
                        "pattern": pat,
                    })
            elif cl.upper().startswith("CROSS"):
                m_c = re.match(r"CROSS\s+JOIN\s+([a-zA-Z0-9_]+)(?:\s+([a-zA-Z0-9_]+))?", cl, re.IGNORECASE)
                if m_c:
                    j_tbl = m_c.group(1)
                    j_alias = m_c.group(2) or j_tbl
                    ast.joins.append({"type": "cross", "table": j_tbl, "alias": j_alias})
            elif cl.upper().startswith("JOIN"):
                m_j = re.match(r"JOIN\s+([a-zA-Z0-9_]+)(?:\s+([a-zA-Z0-9_]+))?\s+ON\s+(.*)", cl, re.IGNORECASE | re.DOTALL)
                if not m_j:
                    continue
                j_tbl = m_j.group(1)
                j_alias = m_j.group(2) or j_tbl
                on_expr = m_j.group(3).strip()
                pat, _ = self._parse_graph_pattern(on_expr)
                if pat:
                    if not ast.graph_pattern:
                        ast.graph_pattern = pat
                    ast.joins.append({
                        "type": "graph",
                        "table": j_tbl,
                        "alias": j_alias,
                        "pattern": pat,
                    })
                else:
                    added_edge = False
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
                                "type": "equi",
                                "table": j_tbl,
                                "alias": j_alias,
                                "left_alias": l_alias,
                                "left_col": l_col,
                                "right_alias": r_alias,
                                "right_col": r_col,
                            })
                            added_edge = True
                        else:
                            self._parse_where_clause(cond, ast)
                    if not added_edge:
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
        where_str = where_str.replace("→", "->")

        # Check for embedded graph pattern
        pat, m_pat = self._parse_graph_pattern(where_str)
        if pat and m_pat:
            if not ast.graph_pattern:
                ast.graph_pattern = pat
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

        for tok in self._split_and_outside_between(where_str):
            if not tok:
                continue

            # BETWEEN
            m_btw = re.search(
                r"^([a-zA-Z0-9_\.]+)\s+BETWEEN\s+([0-9\.\-]+)\s+AND\s+([0-9\.\-]+)$",
                tok,
                re.IGNORECASE,
            )
            if m_btw:
                full_col = m_btw.group(1)
                alias, col = full_col.split(".", 1) if "." in full_col else (None, full_col)
                low = float(m_btw.group(2))
                high = float(m_btw.group(3))
                ast.predicates.append((col, "BETWEEN", low, high))
                ast.qualified_predicates.append((alias, col, "BETWEEN", low, high))
                continue

            # LIKE 'prefix%'
            m_like = re.search(r"^([a-zA-Z0-9_\.]+)\s+LIKE\s+['\"]([^'\"]+)['\"]$", tok, re.IGNORECASE)
            if m_like:
                full_col = m_like.group(1)
                alias, col = full_col.split(".", 1) if "." in full_col else (None, full_col)
                pat_val = m_like.group(2).rstrip("%")
                ast.predicates.append((col, "LIKE_PREFIX", pat_val, None))
                ast.qualified_predicates.append((alias, col, "LIKE_PREFIX", pat_val, None))
                continue

            # IS [NOT] NULL
            m_null = re.search(r"^([a-zA-Z0-9_\.]+)\s+(IS\s+NOT\s+NULL|IS\s+NULL)$", tok, re.IGNORECASE)
            if m_null:
                full_col = m_null.group(1)
                alias, col = full_col.split(".", 1) if "." in full_col else (None, full_col)
                op = "IS NOT NULL" if "NOT" in m_null.group(2).upper() else "IS NULL"
                ast.predicates.append((col, op, None, None))
                ast.qualified_predicates.append((alias, col, op, None, None))
                continue

            # IN (a, b, ...)
            m_in = re.search(r"^([a-zA-Z0-9_\.]+)\s+IN\s*\((.*?)\)$", tok, re.IGNORECASE)
            if m_in:
                full_col = m_in.group(1)
                alias, col = full_col.split(".", 1) if "." in full_col else (None, full_col)
                vals = [self._parse_scalar_token(v) for v in self._split_top_level_commas(m_in.group(2))]
                ast.predicates.append((col, "IN", vals, None))
                ast.qualified_predicates.append((alias, col, "IN", vals, None))
                continue

            # Standard binary comparisons: =, !=, <>, <=, >=, <, >
            m_comp = re.search(r"^([a-zA-Z0-9_\.]+)\s*(=|!=|<>|<=|>=|<|>)\s*(.+)$", tok)
            if m_comp:
                full_col = m_comp.group(1)
                alias, col = full_col.split(".", 1) if "." in full_col else (None, full_col)
                op = "!=" if m_comp.group(2) == "<>" else m_comp.group(2)
                val = self._parse_scalar_token(m_comp.group(3))
                ast.predicates.append((col, op, val, None))
                ast.qualified_predicates.append((alias, col, op, val, None))
