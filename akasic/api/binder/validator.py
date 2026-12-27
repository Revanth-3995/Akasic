"""
Semantic Binder and Validator for Akasic-Hybrid.

Validates parsed QueryAST / GraphPatternAST against the Catalog and optional
runtime query parameters before planning and execution.
"""

from __future__ import annotations

import re
from typing import Any

from akasic.api.parser.grammar import GraphPatternAST, QueryAST
from akasic.catalog.schema import Catalog, ColumnDef, TableDef

AGGREGATE_FUNCTIONS = frozenset({"COUNT", "SUM", "AVG", "MIN", "MAX"})
SCALAR_FUNCTIONS = frozenset({"DISTANCE", "DIJKSTRA_DISTANCE"})


class SemanticBinder:
    """Validates and binds a QueryAST against a Catalog and optional params."""

    def validate(
        self,
        ast: QueryAST,
        catalog: Catalog,
        params: dict[str, Any] | None = None,
    ) -> QueryAST:
        qtype = ast.query_type

        if qtype in (
            "BEGIN",
            "COMMIT",
            "ROLLBACK",
            "SHOW_TABLES",
            "STATS",
            "SHOW_WAL",
            "SHOW_SEGMENTS",
            "SHOW_BUFFER",
            "COMPACT",
            "CHECKPOINT",
            "CREATE_TABLE",
        ):
            return ast

        if qtype == "CREATE_REL_TABLE":
            if getattr(ast, "src_table", "Node") != "Node":
                self._require_table(ast.src_table, catalog)
            if getattr(ast, "dst_table", "Node") != "Node":
                self._require_table(ast.dst_table, catalog)
            return ast

        if qtype == "DESCRIBE":
            self._require_table(ast.table_name, catalog)
            return ast

        if qtype == "CREATE_INDEX":
            tbl = self._require_table(ast.table_name, catalog)
            if ast.index_dim <= 0:
                raise ValueError(f"Invalid vector index dimension {ast.index_dim}: must be > 0.")
            if ast.index_metric not in ("cosine", "l2", "ip"):
                raise ValueError(
                    f"Unsupported vector metric '{ast.index_metric}': must be 'cosine', 'l2', or 'ip'."
                )
            if ast.order_by_vector_col and ast.order_by_vector_col in tbl.columns:
                col_dt = tbl.columns[ast.order_by_vector_col].data_type.lower()
                if col_dt not in ("vector", "float32[]", "float64[]"):
                    raise ValueError(
                        f"Column '{ast.order_by_vector_col}' in table '{tbl.name}' has type '{col_dt}', not vector."
                    )
            return ast

        if qtype == "INSERT":
            return self._validate_insert(ast, catalog, params)

        if qtype == "UPDATE":
            return self._validate_update(ast, catalog, params)

        if qtype == "DELETE":
            return self._validate_delete(ast, catalog, params)

        if qtype in ("INSERT_EDGE", "DELETE_EDGE", "MATCH_TRIANGLES"):
            rel_tbl = self._require_table(ast.table_name, catalog)
            if not rel_tbl.is_relationship:
                raise ValueError(f"Table '{ast.table_name}' is not a relationship table.")
            if qtype == "INSERT_EDGE" and getattr(ast, "edge_props", None):
                for pk in ast.edge_props.keys():
                    if pk not in rel_tbl.columns:
                        raise ValueError(
                            f"Unknown property '{pk}' on relationship table '{ast.table_name}'."
                        )
            return ast

        if qtype == "SELECT":
            return self._validate_select(ast, catalog, params)

        raise ValueError(f"Unsupported query type: {qtype}")

    @staticmethod
    def _require_table(table_name: str, catalog: Catalog) -> TableDef:
        tbl = catalog.get_table(table_name)
        if tbl is None:
            raise ValueError(f"Table '{table_name}' does not exist in catalog.")
        return tbl

    @staticmethod
    def _check_param(val: Any, params: dict[str, Any] | None) -> Any:
        if params is None:
            return val
        if isinstance(val, str) and val.startswith("$"):
            key = val.lstrip("$")
            if key not in params:
                raise ValueError(f"Missing required query parameter: '{val}'.")
            return params[key]
        if isinstance(val, list):
            for item in val:
                SemanticBinder._check_param(item, params)
        return val

    @staticmethod
    def _check_vector_dim(tbl: TableDef, col_name: str, vec: Any):
        if vec is None:
            return
        if not hasattr(vec, "__len__") or isinstance(vec, (str, bytes, dict)):
            return
        for v_def in tbl.vector_indexes.values():
            if v_def.column_name == col_name:
                if len(vec) != v_def.dim:
                    raise ValueError(
                        f"Vector dimension mismatch for '{tbl.name}.{col_name}': "
                        f"expected {v_def.dim}, got {len(vec)}."
                    )
                break

    @staticmethod
    def _resolve_col(
        alias: str | None,
        col: str,
        alias_to_table: dict[str, TableDef],
        table_instances: list[tuple[str, TableDef]],
        primary_table_name: str | None = None,
    ) -> tuple[str, TableDef, ColumnDef]:
        if alias is not None:
            tbl = alias_to_table.get(alias)
            if tbl is None and primary_table_name and alias == primary_table_name:
                # Allow using the primary table's raw name if it wasn't shadowed
                for inst_alias, inst_tbl in table_instances:
                    if inst_tbl.name == primary_table_name:
                        tbl = inst_tbl
                        alias = inst_alias
                        break
            if tbl is None:
                raise ValueError(f"Unknown table alias '{alias}'.")
            if col not in tbl.columns:
                raise ValueError(f"Column '{col}' does not exist in table '{tbl.name}'.")
            return alias, tbl, tbl.columns[col]

        matches: list[tuple[str, TableDef, ColumnDef]] = []
        for inst_alias, inst_tbl in table_instances:
            if col in inst_tbl.columns:
                matches.append((inst_alias, inst_tbl, inst_tbl.columns[col]))

        if not matches:
            table_names = ", ".join(t.name for _, t in table_instances)
            raise ValueError(f"Column '{col}' does not exist in table(s): {table_names}.")
        if len(matches) > 1:
            raise ValueError(
                f"Ambiguous column reference '{col}': exists in multiple tables "
                f"({', '.join(a for a, _, _ in matches)}). Qualify with table alias."
            )
        return matches[0]

    def _validate_insert(
        self,
        ast: QueryAST,
        catalog: Catalog,
        params: dict[str, Any] | None,
    ) -> QueryAST:
        tbl = self._require_table(ast.table_name, catalog)
        rows = ast.insert_rows if ast.insert_rows else ([ast.insert_values] if ast.insert_values else [])
        for row in rows:
            for col_name, raw_val in row.items():
                if col_name not in tbl.columns:
                    raise ValueError(f"Column '{col_name}' does not exist in table '{tbl.name}'.")
                resolved = self._check_param(raw_val, params)
                self._check_vector_dim(tbl, col_name, resolved)
        return ast

    def _validate_update(
        self,
        ast: QueryAST,
        catalog: Catalog,
        params: dict[str, Any] | None,
    ) -> QueryAST:
        tbl = self._require_table(ast.table_name, catalog)
        p_alias = ast.alias or ast.table_name
        alias_to_table = {p_alias: tbl}
        table_instances = [(p_alias, tbl)]

        for col_name, raw_val in ast.update_values.items():
            if col_name not in tbl.columns:
                raise ValueError(f"Column '{col_name}' does not exist in table '{tbl.name}'.")
            resolved = self._check_param(raw_val, params)
            self._check_vector_dim(tbl, col_name, resolved)

        self._validate_predicates(ast, alias_to_table, table_instances, tbl.name, params)
        return ast

    def _validate_delete(
        self,
        ast: QueryAST,
        catalog: Catalog,
        params: dict[str, Any] | None,
    ) -> QueryAST:
        tbl = self._require_table(ast.table_name, catalog)
        p_alias = ast.alias or ast.table_name
        alias_to_table = {p_alias: tbl}
        table_instances = [(p_alias, tbl)]
        self._validate_predicates(ast, alias_to_table, table_instances, tbl.name, params)
        return ast

    def _validate_predicates(
        self,
        ast: QueryAST,
        alias_to_table: dict[str, TableDef],
        table_instances: list[tuple[str, TableDef]],
        primary_table_name: str,
        params: dict[str, Any] | None,
    ):
        q_preds = ast.qualified_predicates
        if q_preds:
            for alias, col, _op, val, high in q_preds:
                self._resolve_col(alias, col, alias_to_table, table_instances, primary_table_name)
                self._check_param(val, params)
                self._check_param(high, params)
        else:
            for col, _op, val, high in ast.predicates:
                self._resolve_col(None, col, alias_to_table, table_instances, primary_table_name)
                self._check_param(val, params)
                self._check_param(high, params)

    def _validate_graph_pattern(
        self,
        pat: GraphPatternAST,
        catalog: Catalog,
        alias_to_table: dict[str, TableDef],
        primary_table_name: str,
        params: dict[str, Any] | None,
    ) -> TableDef | None:
        rel_tbl = catalog.get_table(pat.rel_type)
        if rel_tbl is None:
            raise ValueError(f"Relationship table '{pat.rel_type}' does not exist in catalog.")
        if not rel_tbl.is_relationship:
            raise ValueError(f"Table '{pat.rel_type}' is not a relationship table.")

        if pat.min_hops < 1:
            raise ValueError(f"Invalid hop bounds: min_hops ({pat.min_hops}) must be >= 1.")
        if pat.max_hops < pat.min_hops:
            raise ValueError(
                f"Invalid hop bounds: max_hops ({pat.max_hops}) must be >= min_hops ({pat.min_hops})."
            )

        if pat.src_table:
            self._require_table(pat.src_table, catalog)

        if pat.src_alias:
            if pat.src_alias not in alias_to_table and pat.src_alias != primary_table_name:
                raise ValueError(f"Unknown source node alias '{pat.src_alias}' in graph pattern.")

        dst_tbl: TableDef | None = None
        if pat.dst_table:
            dst_tbl = self._require_table(pat.dst_table, catalog)

        if pat.dst_anchor_param:
            self._check_param(pat.dst_anchor_param, params)

        if pat.dst_props:
            for prop_k, prop_v in pat.dst_props.items():
                self._check_param(prop_v, params)
                if dst_tbl is not None and prop_k not in dst_tbl.columns:
                    raise ValueError(
                        f"Property '{prop_k}' does not exist on node table '{dst_tbl.name}'."
                    )

        return dst_tbl

    def _validate_select(
        self,
        ast: QueryAST,
        catalog: Catalog,
        params: dict[str, Any] | None,
    ) -> QueryAST:
        primary_tbl = self._require_table(ast.table_name, catalog)
        p_alias = ast.alias or ast.table_name
        alias_to_table: dict[str, TableDef] = {p_alias: primary_tbl}
        table_instances: list[tuple[str, TableDef]] = [(p_alias, primary_tbl)]

        # 1. Validate JOINs and register aliases
        for j in ast.joins:
            j_type = j.get("type")
            j_tbl_name = j.get("table")
            j_alias = j.get("alias") or j_tbl_name

            if j_type in ("equi", "left", "cross", "left_cross"):
                j_tbl = self._require_table(j_tbl_name, catalog)
                if j_alias in alias_to_table:
                    raise ValueError(f"Duplicate table alias '{j_alias}'.")
                alias_to_table[j_alias] = j_tbl
                table_instances.append((j_alias, j_tbl))

                if j_type in ("equi", "left") and j.get("left_col") is not None and j.get("right_col") is not None:
                    l_alias = j.get("left_alias")
                    l_col = j.get("left_col")
                    r_alias = j.get("right_alias")
                    r_col = j.get("right_col")
                    self._resolve_col(l_alias, l_col, alias_to_table, table_instances, primary_tbl.name)
                    self._resolve_col(r_alias, r_col, alias_to_table, table_instances, primary_tbl.name)

            elif j_type == "graph":
                pat = j.get("pattern")
                if pat is None:
                    raise ValueError("Graph join missing pattern AST.")
                dst_tbl = self._validate_graph_pattern(pat, catalog, alias_to_table, primary_tbl.name, params)
                if dst_tbl is None and j_tbl_name:
                    dst_tbl = self._require_table(j_tbl_name, catalog)
                if dst_tbl is not None:
                    eff_alias = j_alias or dst_tbl.name
                    if eff_alias in alias_to_table:
                        raise ValueError(f"Duplicate table alias '{eff_alias}'.")
                    alias_to_table[eff_alias] = dst_tbl
                    table_instances.append((eff_alias, dst_tbl))

        # 2. Validate standalone WHERE graph_pattern if not already validated via joins
        if ast.graph_pattern and not any(j.get("pattern") is ast.graph_pattern for j in ast.joins):
            pat = ast.graph_pattern
            dst_tbl = self._validate_graph_pattern(pat, catalog, alias_to_table, primary_tbl.name, params)
            if dst_tbl is not None:
                eff_alias = pat.dst_alias or pat.dst_table
                if eff_alias and eff_alias not in alias_to_table:
                    alias_to_table[eff_alias] = dst_tbl
                    table_instances.append((eff_alias, dst_tbl))

        # 3. Validate WHERE predicates
        self._validate_predicates(ast, alias_to_table, table_instances, primary_tbl.name, params)

        # 4. Validate GROUP BY
        group_by_keys: set[tuple[str, str]] = set()
        if ast.group_by_refs:
            for g_alias, g_col in ast.group_by_refs:
                res_alias, _res_tbl, _col_def = self._resolve_col(
                    g_alias, g_col, alias_to_table, table_instances, primary_tbl.name
                )
                group_by_keys.add((res_alias, g_col))
        elif ast.group_by:
            for g_col in ast.group_by:
                res_alias, _res_tbl, _col_def = self._resolve_col(
                    None, g_col, alias_to_table, table_instances, primary_tbl.name
                )
                group_by_keys.add((res_alias, g_col))

        # 5. Validate SELECT projections and aggregation rules
        has_aggregate = False
        non_agg_cols: list[tuple[str, str]] = []
        projection_aliases: set[str] = set()
        saw_wildcard = False

        for raw_proj in ast.projections:
            proj = raw_proj.strip()
            m_as = re.match(r"^(.*?)\s+AS\s+([a-zA-Z_][a-zA-Z0-9_]*)$", proj, re.IGNORECASE | re.DOTALL)
            if m_as:
                expr = m_as.group(1).strip()
                projection_aliases.add(m_as.group(2).strip())
            else:
                expr = proj

            if expr == "*":
                saw_wildcard = True
                continue

            if expr.endswith(".*"):
                prefix = expr[:-2].strip()
                if prefix not in alias_to_table and prefix != primary_tbl.name:
                    raise ValueError(f"Unknown table alias '{prefix}' in '{expr}'.")
                saw_wildcard = True
                continue

            m_func = re.fullmatch(r"([a-zA-Z_][a-zA-Z0-9_]*)\s*\((.*)\)", expr, re.DOTALL)
            if m_func:
                func_name = m_func.group(1).upper()
                args_str = m_func.group(2).strip()
                if func_name in AGGREGATE_FUNCTIONS:
                    has_aggregate = True
                    if args_str == "*":
                        if func_name != "COUNT":
                            raise ValueError(f"Aggregate function '{func_name}(*)' is not supported; specify a column.")
                    else:
                        c_alias, c_col = self._split_col_ref(args_str, expr)
                        self._resolve_col(c_alias, c_col, alias_to_table, table_instances, primary_tbl.name)
                elif func_name == "DISTANCE":
                    args = self._split_args(args_str)
                    if len(args) != 2:
                        raise ValueError(f"distance() requires 2 arguments, got {len(args)} in '{expr}'.")
                    c_alias, c_col = self._split_col_ref(args[0], expr)
                    _res_alias, res_tbl, _col_def = self._resolve_col(
                        c_alias, c_col, alias_to_table, table_instances, primary_tbl.name
                    )
                    q_arg = args[1].strip()
                    if q_arg.startswith("$") and params:
                        resolved_vec = self._check_param(q_arg, params)
                        self._check_vector_dim(res_tbl, c_col, resolved_vec)
                elif func_name == "DIJKSTRA_DISTANCE":
                    args = self._split_args(args_str)
                    if len(args) not in (3, 4):
                        raise ValueError(
                            f"dijkstra_distance() requires 3 or 4 arguments, got {len(args)} in '{expr}'."
                        )
                    rel_name = args[0].strip().strip("'\"")
                    rel_tbl = catalog.get_table(rel_name)
                    if rel_tbl is None or not rel_tbl.is_relationship:
                        raise ValueError(
                            f"dijkstra_distance() relationship '{rel_name}' does not exist or is not a relationship table."
                        )
                    for ref in (args[1].strip(), args[2].strip()):
                        if ref.startswith("$"):
                            self._check_param(ref, params)
                        elif not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", ref):
                            c_alias, c_col = self._split_col_ref(ref, expr)
                            self._resolve_col(c_alias, c_col, alias_to_table, table_instances, primary_tbl.name)
                else:
                    raise ValueError(f"Unknown aggregate or scalar function '{m_func.group(1)}' in SELECT.")
            else:
                c_alias, c_col = self._split_col_ref(expr, expr)
                res_alias, _res_tbl, _col_def = self._resolve_col(
                    c_alias, c_col, alias_to_table, table_instances, primary_tbl.name
                )
                non_agg_cols.append((res_alias, c_col))

        if has_aggregate or group_by_keys:
            if saw_wildcard:
                raise ValueError("Cannot use '*' in SELECT when GROUP BY or aggregate functions are present.")
            for res_alias, col_name in non_agg_cols:
                if (res_alias, col_name) not in group_by_keys:
                    raise ValueError(
                        f"Column '{col_name}' must appear in the GROUP BY clause or be used in an aggregate function."
                    )

        # 6. Validate ORDER BY
        if ast.order_by_vector_col:
            _res_alias, res_tbl, col_def = self._resolve_col(
                ast.order_by_vector_alias,
                ast.order_by_vector_col,
                alias_to_table,
                table_instances,
                primary_tbl.name,
            )
            has_vec_idx = any(v.column_name == ast.order_by_vector_col for v in res_tbl.vector_indexes.values())
            if not has_vec_idx and col_def.data_type.lower() not in ("vector", "float32[]", "float64[]"):
                raise ValueError(
                    f"Column '{ast.order_by_vector_col}' on table '{res_tbl.name}' is not a vector column."
                )
            if ast.order_by_param and params:
                resolved_vec = self._check_param(ast.order_by_param, params)
                self._check_vector_dim(res_tbl, ast.order_by_vector_col, resolved_vec)
        elif ast.order_by_cols:
            for o_alias, o_col, _is_asc in ast.order_by_cols:
                if o_col not in projection_aliases:
                    self._resolve_col(
                        o_alias,
                        o_col,
                        alias_to_table,
                        table_instances,
                        primary_tbl.name,
                    )
        elif ast.order_by_col:
            if ast.order_by_col not in projection_aliases:
                self._resolve_col(
                    ast.order_by_col_alias,
                    ast.order_by_col,
                    alias_to_table,
                    table_instances,
                    primary_tbl.name,
                )

        if getattr(ast, "having_predicates", None) and not (has_aggregate or group_by_keys):
            raise ValueError("HAVING clause requires GROUP BY or aggregate functions.")

        return ast

    @staticmethod
    def _split_col_ref(ref: str, full_expr: str) -> tuple[str | None, str]:
        ref = ref.strip()
        if "." in ref:
            parts = ref.split(".", 1)
            if not parts[0] or not parts[1]:
                raise ValueError(f"Malformed column reference '{ref}' in '{full_expr}'.")
            return parts[0].strip(), parts[1].strip()
        if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", ref):
            raise ValueError(f"Malformed column expression '{ref}' in '{full_expr}'.")
        return None, ref

    @staticmethod
    def _split_args(args_str: str) -> list[str]:
        items: list[str] = []
        curr: list[str] = []
        in_quote = False
        quote_char = ""
        depth = 0
        for ch in args_str:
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
            else:
                curr.append(ch)
        if curr:
            s = "".join(curr).strip()
            if s:
                items.append(s)
        return items


def validate_ast(
    ast: QueryAST,
    catalog: Catalog,
    params: dict[str, Any] | None = None,
) -> QueryAST:
    """Convenience function to validate a QueryAST using SemanticBinder."""
    return SemanticBinder().validate(ast, catalog, params=params)
