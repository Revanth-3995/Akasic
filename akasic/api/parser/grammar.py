"""
Hybrid SQL/Cypher Parser and AST for Akasic-Hybrid.

Parses:
- DDL: CREATE NODE TABLE, CREATE REL TABLE, CREATE VECTOR INDEX, DROP TABLE
- DML: INSERT, UPDATE, DELETE, BEGIN, COMMIT, ROLLBACK
- Hybrid Query:
    [EXPLAIN [ANALYZE]]
    SELECT <expr_list>
    FROM <table_name> [alias]
    WHERE <relational_predicates>
      [AND (alias)-[:REL*min..max]->(:TargetTable {id: $anchor})]
    [ORDER BY distance(alias.col, $param) [ASC]]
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
    query_type: str = "SELECT"  # SELECT, CREATE_TABLE, CREATE_INDEX, INSERT, UPDATE, DELETE, BEGIN, COMMIT, ROLLBACK
    table_name: str = ""
    alias: str = ""
    projections: list[str] = field(default_factory=list)
    predicates: list[tuple[str, str, Any, Any | None]] = field(default_factory=list)
    spatial_predicates: list[dict[str, Any]] = field(default_factory=list)
    graph_pattern: GraphPatternAST | None = None
    order_by_vector_col: str | None = None
    order_by_param: str | None = None
    limit_k: int = 10
    target_recall: float = 0.95
    # DDL / DML fields
    raw_sql: str = ""
    columns_def: list[dict[str, Any]] = field(default_factory=list)
    insert_values: dict[str, Any] = field(default_factory=dict)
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

        # 2. Transaction commands
        if upper_sql in ("BEGIN", "START TRANSACTION"):
            ast.query_type = "BEGIN"
            return ast
        elif upper_sql in ("COMMIT", "COMMIT WORK"):
            ast.query_type = "COMMIT"
            return ast
        elif upper_sql in ("ROLLBACK", "ABORT"):
            ast.query_type = "ROLLBACK"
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

        # 6. DML: INSERT INTO
        if upper_sql.startswith("INSERT INTO"):
            ast.query_type = "INSERT"
            self._parse_insert(clean_sql, ast)
            return ast

        # 7. SELECT Query
        if upper_sql.startswith("SELECT"):
            ast.query_type = "SELECT"
            self._parse_select(clean_sql, ast)
            return ast

        raise ValueError(f"Unsupported SQL/Cypher statement: {sql_text}")

    def _parse_create_vector_index(self, sql: str, ast: QueryAST):
        # Syntax: CREATE VECTOR INDEX idx_name ON table(col) [METRIC m] [DIM d] [M 16] [EF_CONSTRUCTION 100]
        m = re.search(r"CREATE\s+VECTOR\s+INDEX\s+([a-zA-Z0-9_]+)\s+ON\s+([a-zA-Z0-9_]+)\s*\(\s*([a-zA-Z0-9_]+)\s*\)", sql, re.IGNORECASE)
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
        body = m.group(2)
        ast.columns_def = self._parse_column_definitions(body)

    def _parse_create_rel_table(self, sql: str, ast: QueryAST):
        m = re.search(r"CREATE\s+REL\s+TABLE\s+([a-zA-Z0-9_]+)\s*\((.*)\)", sql, re.IGNORECASE | re.DOTALL)
        if not m:
            raise ValueError(f"Malformed CREATE REL TABLE syntax: {sql}")
        ast.table_name = m.group(1)
        body = m.group(2)
        ast.columns_def = self._parse_column_definitions(body)

    def _parse_column_definitions(self, body: str) -> list[dict[str, Any]]:
        col_defs = []
        for line in body.split(","):
            parts = line.strip().split()
            if not parts:
                continue
            name = parts[0]
            if name.upper() in ("PRIMARY", "FOREIGN", "UNIQUE", "CONSTRAINT"):
                continue
            dt = parts[1].lower() if len(parts) > 1 else "string"
            is_pk = "PRIMARY KEY" in line.upper()
            nullable = "NOT NULL" not in line.upper() and not is_pk
            col_defs.append({"name": name, "data_type": dt, "is_pk": is_pk, "nullable": nullable})
        return col_defs

    def _parse_insert(self, sql: str, ast: QueryAST):
        m = re.search(r"INSERT\s+INTO\s+([a-zA-Z0-9_]+)\s*\((.*?)\)\s*VALUES\s*\((.*?)\)", sql, re.IGNORECASE | re.DOTALL)
        if not m:
            raise ValueError(f"Malformed INSERT INTO syntax: {sql}")
        ast.table_name = m.group(1)
        cols = [c.strip() for c in m.group(2).split(",")]

        # Tokenize values taking quotes into account
        val_str = m.group(3).strip()
        raw_vals = []
        in_quote = False
        quote_char = ''
        curr_token = []
        for ch in val_str:
            if ch in ("'", '"'):
                if not in_quote:
                    in_quote = True
                    quote_char = ch
                elif quote_char == ch:
                    in_quote = False
                    quote_char = ''
                curr_token.append(ch)
            elif ch == ',' and not in_quote:
                raw_vals.append("".join(curr_token).strip().strip("'\""))
                curr_token = []
            else:
                curr_token.append(ch)
        if curr_token:
            raw_vals.append("".join(curr_token).strip().strip("'\""))

        values_dict = {}
        for c, v in zip(cols, raw_vals):
            # Parse numeric if possible
            try:
                if "." in v:
                    parsed_v = float(v)
                else:
                    parsed_v = int(v)
            except ValueError:
                parsed_v = v
            values_dict[c] = parsed_v
        ast.insert_values = values_dict

    def _parse_select(self, sql: str, ast: QueryAST):
        # 0. Normalize unicode arrow '→' to '->'
        sql = sql.replace("→", "->")

        # 1. WITH RECALL
        m_recall = re.search(r"WITH\s+RECALL\s+([0-9\.]+)", sql, re.IGNORECASE)
        if m_recall:
            ast.target_recall = float(m_recall.group(1))
            sql = sql[:m_recall.start()] + sql[m_recall.end():]

        # 2. LIMIT
        m_limit = re.search(r"LIMIT\s+([0-9]+)", sql, re.IGNORECASE)
        if m_limit:
            ast.limit_k = int(m_limit.group(1))
            sql = sql[:m_limit.start()] + sql[m_limit.end():]

        # 3. ORDER BY distance(col, $param) or general ORDER BY
        m_order = re.search(
            r"ORDER\s+BY\s+(?:distance\s*\(\s*([a-zA-Z0-9_\.]+)\s*,\s*(\$[a-zA-Z0-9_]+)\s*\)|([a-zA-Z0-9_\.]+))(?:\s+ASC|\s+DESC)?",
            sql,
            re.IGNORECASE,
        )
        if m_order:
            if m_order.group(1):
                ast.order_by_vector_col = m_order.group(1).split(".")[-1]
                ast.order_by_param = m_order.group(2)
            elif m_order.group(3):
                ast.order_by_vector_col = m_order.group(3).split(".")[-1]
            sql = sql[:m_order.start()] + sql[m_order.end():]

        # 4. Separate WHERE clause if present
        m_where = re.search(r"\bWHERE\b\s+(.*)", sql, re.IGNORECASE | re.DOTALL)
        where_str = ""
        if m_where:
            where_str = m_where.group(1).strip()
            sql_before_where = sql[:m_where.start()].strip()
        else:
            sql_before_where = sql.strip()

        # 5. Parse SELECT projections FROM table_and_joins
        m_from = re.search(r"SELECT\s+(.*?)\s+FROM\s+(.*)", sql_before_where, re.IGNORECASE | re.DOTALL)
        if not m_from:
            raise ValueError(f"Malformed SELECT syntax: {sql}")

        proj_str = m_from.group(1)
        ast.projections = self._split_projections(proj_str)

        from_clause = m_from.group(2).strip()
        self._parse_from_and_joins(from_clause, ast)

        if where_str:
            self._parse_where_clause(where_str, ast)

    def _split_projections(self, proj_str: str) -> list[str]:
        items = []
        curr = []
        depth = 0
        for ch in proj_str:
            if ch == "(":
                depth += 1
                curr.append(ch)
            elif ch == ")":
                depth -= 1
                curr.append(ch)
            elif ch == "," and depth == 0:
                s = "".join(curr).strip()
                if s:
                    items.append(s)
                curr = []
            else:
                curr.append(ch)
        if curr:
            s = "".join(curr).strip()
            if s:
                items.append(s)
        return items

    def _parse_from_and_joins(self, from_str: str, ast: QueryAST):
        from_str = from_str.replace("→", "->")

        # Find first JOIN or MATCH
        m_join = re.search(r"\b(JOIN|MATCH)\b", from_str, re.IGNORECASE)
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

        # Extract graph pattern from JOIN ... ON or MATCH ...
        # (src)-[:REL*min..max]->(dst)
        pattern_regex = r"\(([a-zA-Z0-9_]+)\)\s*-\s*\[:([a-zA-Z0-9_]+)(?:\*([0-9]+)\.\.([0-9]+))?\]\s*->\s*\((?::([a-zA-Z0-9_]+)|([a-zA-Z0-9_]+))?\s*(?:\{\s*([a-zA-Z0-9_]+)\s*:\s*(\$[a-zA-Z0-9_]+|[0-9]+)\s*\})?\)"
        m_pat = re.search(pattern_regex, rest)
        if m_pat and not ast.graph_pattern:
            src_a = m_pat.group(1)
            rel_t = m_pat.group(2)
            min_h = int(m_pat.group(3)) if m_pat.group(3) else 1
            max_h = int(m_pat.group(4)) if m_pat.group(4) else min_h
            dst_t = m_pat.group(5) or m_pat.group(6)
            anchor_val_str = m_pat.group(8)

            anchor_param = anchor_val_str if (anchor_val_str and anchor_val_str.startswith("$")) else None
            anchor_val = int(anchor_val_str) if (anchor_val_str and not anchor_val_str.startswith("$")) else None

            ast.graph_pattern = GraphPatternAST(
                src_alias=src_a,
                rel_type=rel_t,
                min_hops=min_h,
                max_hops=max_h,
                dst_table=dst_t,
                dst_anchor_param=anchor_param,
                dst_anchor_val=anchor_val,
            )

    def _parse_where_clause(self, where_str: str, ast: QueryAST):
        where_str = where_str.replace("→", "->")

        # Check for graph pattern: (n)-[:REL*1..2]->(:Node {id: $anchor})
        pattern_regex = r"\(([a-zA-Z0-9_]+)\)\s*-\s*\[:([a-zA-Z0-9_]+)(?:\*([0-9]+)\.\.([0-9]+))?\]\s*->\s*\((?::([a-zA-Z0-9_]+)|([a-zA-Z0-9_]+))?\s*(?:\{\s*([a-zA-Z0-9_]+)\s*:\s*(\$[a-zA-Z0-9_]+|[0-9]+)\s*\})?\)"
        m_pat = re.search(pattern_regex, where_str)
        if m_pat and not ast.graph_pattern:
            src_a = m_pat.group(1)
            rel_t = m_pat.group(2)
            min_h = int(m_pat.group(3)) if m_pat.group(3) else 1
            max_h = int(m_pat.group(4)) if m_pat.group(4) else min_h
            dst_t = m_pat.group(5) or m_pat.group(6)
            anchor_val_str = m_pat.group(8)

            anchor_param = anchor_val_str if (anchor_val_str and anchor_val_str.startswith("$")) else None
            anchor_val = int(anchor_val_str) if (anchor_val_str and not anchor_val_str.startswith("$")) else None

            ast.graph_pattern = GraphPatternAST(
                src_alias=src_a,
                rel_type=rel_t,
                min_hops=min_h,
                max_hops=max_h,
                dst_table=dst_t,
                dst_anchor_param=anchor_param,
                dst_anchor_val=anchor_val,
            )
            # Remove pattern from where_str
            where_str = where_str[:m_pat.start()] + where_str[m_pat.end():]

        # Check for WITHIN_RADIUS(lat, lon, meters)
        m_rad = re.search(r"WITHIN_RADIUS\s*\(\s*([0-9\.\-]+)\s*,\s*([0-9\.\-]+)\s*,\s*([0-9\.]+)\s*\)", where_str, re.IGNORECASE)
        if m_rad:
            ast.spatial_predicates.append({
                "type": "WITHIN_RADIUS",
                "latitude": float(m_rad.group(1)),
                "longitude": float(m_rad.group(2)),
                "radius_meters": float(m_rad.group(3)),
            })
            where_str = where_str[:m_rad.start()] + where_str[m_rad.end():]

        # Split remaining conditions by AND
        tokens = [t.strip() for t in re.split(r"\s+AND\s+", where_str, flags=re.IGNORECASE) if t.strip()]
        for tok in tokens:
            # Check BETWEEN
            m_btw = re.search(r"([a-zA-Z0-9_\.]+)\s+BETWEEN\s+([0-9\.]+)\s+AND\s+([0-9\.]+)", tok, re.IGNORECASE)
            if m_btw:
                col = m_btw.group(1).split(".")[-1]
                low = float(m_btw.group(2))
                high = float(m_btw.group(3))
                ast.predicates.append((col, "BETWEEN", low, high))
                continue

            # Standard binary comparisons: =, !=, <=, >=, <, >
            m_comp = re.search(r"([a-zA-Z0-9_\.]+)\s*(=|!=|<=|>=|<|>)\s*(.*)", tok)
            if m_comp:
                col = m_comp.group(1).split(".")[-1]
                op = m_comp.group(2)
                raw_val = m_comp.group(3).strip().strip("'\"")
                try:
                    val = float(raw_val) if "." in raw_val else int(raw_val)
                except ValueError:
                    val = raw_val
                ast.predicates.append((col, op, val, None))
