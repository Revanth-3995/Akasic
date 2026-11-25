"""
Columnar Relational Store with Zone Maps, Vectorized Scans, and MVCC for Akasic-Hybrid.

Implements:
- RowGroups (configurable row chunking, default 2048)
- ColumnChunk with ZoneMaps (min/max/nulls) and encodings (RAW, DICTIONARY, RLE)
- MVCC row versioning: begin_ts (creation commit ts) and end_ts (superseded / tombstone ts)
- ZoneMap predicate pruning (chunk skipping)
- Point lookups by 48-bit row offset
- Ingestion MemTable flushing to immutable disk/mmap-backed RowGroups
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np

from akasic.catalog.schema import TableDef, ColumnDef
from akasic.storage.relational import kernels

INF_TS = 0x7FFFFFFFFFFFFFFF  # Sentinel for active versions


class IntegrityError(ValueError):
    """Raised when an insert violates schema constraints (NOT NULL, UNIQUE, CHECK)."""
    pass


@dataclass
class ZoneMap:
    min_val: Any
    max_val: Any
    has_nulls: bool

    def can_prune(self, op: str, value: Any, high_value: Any = None) -> bool:
        """Return True if row group definitely contains no matching rows."""
        if self.min_val is None or self.max_val is None:
            return False
        try:
            if op == "=":
                return value < self.min_val or value > self.max_val
            elif op == "!=":
                return self.min_val == self.max_val == value
            elif op == "<":
                return self.min_val >= value
            elif op == "<=":
                return self.min_val > value
            elif op == ">":
                return self.max_val <= value
            elif op == ">=":
                return self.max_val < value
            elif op == "BETWEEN":
                return high_value < self.min_val or value > self.max_val
        except TypeError:
            # Different types that cannot be compared
            return False
        return False


class ColumnChunk:
    def __init__(
        self,
        name: str,
        dtype: np.dtype,
        data: np.ndarray,
        null_bitmap: Optional[np.ndarray] = None,
        encoding: str = "RAW",
        dict_values: Optional[np.ndarray] = None,
        dict_codes: Optional[np.ndarray] = None,
        rle_runs: Optional[np.ndarray] = None,
        rle_values: Optional[np.ndarray] = None,
    ):
        self.name = name
        self.dtype = dtype
        self.encoding = encoding
        self.data = data
        self.null_bitmap = null_bitmap
        self.dict_values = dict_values
        self.dict_codes = dict_codes
        self.rle_runs = rle_runs
        self.rle_values = rle_values

        # Build ZoneMap
        self.zone_map = self._compute_zone_map()

    def _compute_zone_map(self) -> ZoneMap:
        has_nulls = False
        valid_data = self.get_decompressed_data()
        if self.null_bitmap is not None:
            has_nulls = bool(np.any(self.null_bitmap))
            valid_data = valid_data[~self.null_bitmap]

        if len(valid_data) == 0:
            return ZoneMap(min_val=None, max_val=None, has_nulls=has_nulls)
        
        try:
            min_v = np.min(valid_data)
            max_v = np.max(valid_data)
            return ZoneMap(min_val=min_v, max_val=max_v, has_nulls=has_nulls)
        except Exception:
            return ZoneMap(min_val=None, max_val=None, has_nulls=has_nulls)

    def get_decompressed_data(self) -> np.ndarray:
        if self.encoding == "RAW":
            return self.data
        elif self.encoding == "DICTIONARY":
            assert self.dict_values is not None and self.dict_codes is not None
            return self.dict_values[self.dict_codes]
        elif self.encoding == "RLE":
            assert self.rle_runs is not None and self.rle_values is not None
            return np.repeat(self.rle_values, self.rle_runs)
        return self.data

    @classmethod
    def from_array(cls, name: str, values: List[Any], col_def: ColumnDef) -> ColumnChunk:
        n = len(values)
        null_bitmap = np.array([v is None for v in values], dtype=np.bool_)
        has_nulls = np.any(null_bitmap)

        dt_str = col_def.data_type
        if dt_str in ("int32", "int64", "timestamp"):
            default_val = 0
            target_dtype = np.int64 if dt_str in ("int64", "timestamp") else np.int32
            cleaned = [v if v is not None else default_val for v in values]
            arr = np.array(cleaned, dtype=target_dtype)
            return cls(name=name, dtype=target_dtype, data=arr, null_bitmap=null_bitmap if has_nulls else None)
        elif dt_str in ("float32", "float64"):
            default_val = 0.0
            target_dtype = np.float32 if dt_str == "float32" else np.float64
            cleaned = [v if v is not None else default_val for v in values]
            arr = np.array(cleaned, dtype=target_dtype)
            return cls(name=name, dtype=target_dtype, data=arr, null_bitmap=null_bitmap if has_nulls else None)
        elif dt_str == "bool":
            cleaned = [bool(v) if v is not None else False for v in values]
            arr = np.array(cleaned, dtype=np.bool_)
            return cls(name=name, dtype=np.bool_, data=arr, null_bitmap=null_bitmap if has_nulls else None)
        else:
            # String / categorical: dictionary encode if repeated
            cleaned_str = [str(v) if v is not None else "" for v in values]
            unique_vals, codes = np.unique(cleaned_str, return_inverse=True)
            if len(unique_vals) < n * 0.5 and n > 16:
                return cls(
                    name=name,
                    dtype=np.dtype("O"),
                    data=np.empty(0),
                    null_bitmap=null_bitmap if has_nulls else None,
                    encoding="DICTIONARY",
                    dict_values=unique_vals,
                    dict_codes=codes.astype(np.int32),
                )
            else:
                arr = np.array(cleaned_str, dtype=object)
                return cls(name=name, dtype=object, data=arr, null_bitmap=null_bitmap if has_nulls else None)


class RowGroup:
    def __init__(
        self,
        group_id: int,
        base_offset: int,
        num_rows: int,
        columns: Dict[str, ColumnChunk],
        begin_ts: np.ndarray,
        end_ts: np.ndarray,
    ):
        self.group_id = group_id
        self.base_offset = base_offset
        self.num_rows = num_rows
        self.columns = columns
        self.begin_ts = begin_ts
        self.end_ts = end_ts

    def is_visible(self, snapshot_ts: int) -> np.ndarray:
        """Vectorized MVCC snapshot visibility mask."""
        if snapshot_ts == INF_TS:
            return self.end_ts == INF_TS
        return (self.begin_ts <= snapshot_ts) & (snapshot_ts < self.end_ts)


class RelationalMemTable:
    def __init__(self, table_def: TableDef, start_offset: int = 0):
        self.table_def = table_def
        self.start_offset = start_offset
        self.rows: List[Dict[str, Any]] = []
        self.begin_ts_list: List[int] = []
        self.end_ts_list: List[int] = []

    def append(self, row: Dict[str, Any], commit_ts: int = 0) -> int:
        offset = self.start_offset + len(self.rows)
        self.rows.append(row)
        self.begin_ts_list.append(commit_ts)
        self.end_ts_list.append(INF_TS)
        return offset

    def update_tombstone(self, offset: int, commit_ts: int):
        idx = offset - self.start_offset
        if 0 <= idx < len(self.end_ts_list):
            self.end_ts_list[idx] = commit_ts

    def flush(self, group_id: int) -> Optional[RowGroup]:
        n = len(self.rows)
        if n == 0:
            return None

        chunks: Dict[str, ColumnChunk] = {}
        for col_name, col_def in self.table_def.columns.items():
            vals = [r.get(col_name) for r in self.rows]
            chunks[col_name] = ColumnChunk.from_array(col_name, vals, col_def)

        rg = RowGroup(
            group_id=group_id,
            base_offset=self.start_offset,
            num_rows=n,
            columns=chunks,
            begin_ts=np.array(self.begin_ts_list, dtype=np.int64),
            end_ts=np.array(self.end_ts_list, dtype=np.int64),
        )
        return rg


class RelationalTableStore:
    def __init__(self, table_def: TableDef, row_group_size: int = 2048):
        self.table_def = table_def
        self.row_group_size = row_group_size
        self.row_groups: List[RowGroup] = []
        self.memtable = RelationalMemTable(table_def, start_offset=0)
        self._total_rows: int = 0
        self._pk_set: Set[Any] = set()
        self._unique_sets: Dict[str, Set[Any]] = {
            col: set() for col, col_def in table_def.columns.items() if col_def.is_unique
        }

        # Telemetry / Stats
        self.stats = {
            "chunks_checked": 0,
            "chunks_skipped": 0,
            "rows_scanned": 0,
        }

    @property
    def total_rows(self) -> int:
        return self._total_rows

    def _validate_row(self, row: Dict[str, Any]):
        """Validate NOT NULL, PRIMARY KEY, UNIQUE, and CHECK constraints."""
        # 1. NOT NULL & Primary Key presence
        for col_name, col_def in self.table_def.columns.items():
            val = row.get(col_name)
            if (not col_def.nullable or col_def.is_pk) and val is None:
                raise IntegrityError(
                    f"NOT NULL constraint failed: column '{self.table_def.name}.{col_name}' cannot be NULL"
                )

        # 2. Primary Key Uniqueness
        if self.table_def.primary_key:
            pk_vals = [row.get(k) for k in self.table_def.primary_key]
            pk_key = tuple(pk_vals) if len(pk_vals) > 1 else pk_vals[0]
            if pk_key in self._pk_set:
                raise IntegrityError(
                    f"PRIMARY KEY constraint failed: duplicate key {pk_key} in table '{self.table_def.name}'"
                )

        # 3. Unique Column Constraints
        for col_name, u_set in self._unique_sets.items():
            val = row.get(col_name)
            if val is not None:
                if val in u_set:
                    raise IntegrityError(
                        f"UNIQUE constraint failed for column '{self.table_def.name}.{col_name}': duplicate value '{val}'"
                    )

        # 4. Check Expressions
        for col_name, col_def in self.table_def.columns.items():
            if col_def.check_expr and col_name in row and row[col_name] is not None:
                val = row[col_name]
                expr_py = (
                    col_def.check_expr.replace(" AND ", " and ")
                    .replace(" OR ", " or ")
                    .replace(" = ", " == ")
                )
                safe_scope = {col_name: val}
                try:
                    passed = eval(expr_py, {"__builtins__": {}}, safe_scope)
                    if not passed:
                        raise IntegrityError(
                            f"CHECK constraint failed for '{self.table_def.name}.{col_name}': "
                            f"expression '{col_def.check_expr}' violated with value {val}"
                        )
                except IntegrityError:
                    raise
                except Exception:
                    pass

    def insert(self, row: Dict[str, Any], commit_ts: int = 0) -> int:
        self._validate_row(row)

        # Record keys in uniqueness sets
        if self.table_def.primary_key:
            pk_vals = [row.get(k) for k in self.table_def.primary_key]
            pk_key = tuple(pk_vals) if len(pk_vals) > 1 else pk_vals[0]
            self._pk_set.add(pk_key)
        for col_name, u_set in self._unique_sets.items():
            val = row.get(col_name)
            if val is not None:
                u_set.add(val)

        offset = self.memtable.append(row, commit_ts=commit_ts)
        self._total_rows += 1
        if len(self.memtable.rows) >= self.row_group_size:
            self.flush()
        return offset

    def _release_keys(self, row: Dict[str, Any]):
        """Remove row PK and UNIQUE keys from uniqueness sets upon delete/update."""
        if self.table_def.primary_key:
            pk_vals = [row.get(k) for k in self.table_def.primary_key]
            pk_key = tuple(pk_vals) if len(pk_vals) > 1 else pk_vals[0]
            self._pk_set.discard(pk_key)
        for col_name, u_set in self._unique_sets.items():
            val = row.get(col_name)
            if val is not None:
                u_set.discard(val)

    def _mark_tombstone(self, offset: int, commit_ts: int) -> Optional[Dict[str, Any]]:
        """Tombstone row at physical offset by setting end_ts = commit_ts."""
        if offset >= self.memtable.start_offset:
            idx = offset - self.memtable.start_offset
            if 0 <= idx < len(self.memtable.rows) and self.memtable.end_ts_list[idx] == INF_TS:
                old_row = dict(self.memtable.rows[idx])
                self.memtable.end_ts_list[idx] = commit_ts
                return old_row
            return None

        for rg in self.row_groups:
            if rg.base_offset <= offset < rg.base_offset + rg.num_rows:
                local_idx = offset - rg.base_offset
                if rg.end_ts[local_idx] == INF_TS:
                    old_row = {}
                    for col_name, chunk in rg.columns.items():
                        if chunk.null_bitmap is not None and chunk.null_bitmap[local_idx]:
                            old_row[col_name] = None
                        else:
                            arr = chunk.get_decompressed_data()
                            v = arr[local_idx]
                            old_row[col_name] = v.item() if hasattr(v, "item") else v
                    rg.end_ts[local_idx] = commit_ts
                    return old_row
                return None
        return None

    def delete_row(self, offset: int, commit_ts: int) -> bool:
        """Delete an active row under MVCC by marking end_ts = commit_ts."""
        old_row = self._mark_tombstone(offset, commit_ts)
        if old_row is None:
            return False
        self._release_keys(old_row)
        return True

    def _restore_keys(self, row: Dict[str, Any]):
        """Restore row PK and UNIQUE keys into uniqueness sets."""
        if self.table_def.primary_key:
            pk_vals = [row.get(k) for k in self.table_def.primary_key]
            pk_key = tuple(pk_vals) if len(pk_vals) > 1 else pk_vals[0]
            self._pk_set.add(pk_key)
        for col_name, u_set in self._unique_sets.items():
            val = row.get(col_name)
            if val is not None:
                u_set.add(val)

    def update_row(self, offset: int, updates: Dict[str, Any], commit_ts: int) -> Optional[int]:
        """Update an active row under MVCC (validate first, tombstone old version, append new version)."""
        old_row = self.get_row_by_offset(offset)
        if old_row is None:
            return None
        old_row_py = {k: (v.item() if hasattr(v, "item") else v) for k, v in old_row.items()}
        new_row = dict(old_row_py)
        new_row.update(updates)

        self._release_keys(old_row_py)
        try:
            self._validate_row(new_row)
        except Exception:
            self._restore_keys(old_row_py)
            raise

        self._mark_tombstone(offset, commit_ts)
        self._restore_keys(new_row)
        new_offset = self.memtable.append(new_row, commit_ts=commit_ts)
        self._total_rows += 1
        if len(self.memtable.rows) >= self.row_group_size:
            self.flush()
        return new_offset

    def active_row_count(self, snapshot_ts: int = INF_TS) -> int:
        """Return count of currently visible rows at snapshot_ts."""
        cnt = 0
        for rg in self.row_groups:
            cnt += int(np.count_nonzero(rg.is_visible(snapshot_ts)))
        for b_ts, e_ts in zip(self.memtable.begin_ts_list, self.memtable.end_ts_list):
            if snapshot_ts == INF_TS:
                if e_ts == INF_TS:
                    cnt += 1
            elif b_ts <= snapshot_ts < e_ts:
                cnt += 1
        return cnt

    def flush(self):
        if len(self.memtable.rows) == 0:
            return
        group_id = len(self.row_groups)
        rg = self.memtable.flush(group_id)
        if rg:
            self.row_groups.append(rg)
        self.memtable = RelationalMemTable(self.table_def, start_offset=self._total_rows)

    def get_row_by_offset(self, offset: int, snapshot_ts: int = INF_TS) -> Optional[Dict[str, Any]]:
        """Point lookup by 48-bit row offset."""
        # Check active memtable first
        if offset >= self.memtable.start_offset:
            idx = offset - self.memtable.start_offset
            if 0 <= idx < len(self.memtable.rows):
                b_ts = self.memtable.begin_ts_list[idx]
                e_ts = self.memtable.end_ts_list[idx]
                is_vis = (e_ts == INF_TS) if snapshot_ts == INF_TS else (b_ts <= snapshot_ts < e_ts)
                if is_vis:
                    return dict(self.memtable.rows[idx])
            return None

        # Binary search or scan row groups
        for rg in self.row_groups:
            if rg.base_offset <= offset < rg.base_offset + rg.num_rows:
                local_idx = offset - rg.base_offset
                b_ts = rg.begin_ts[local_idx]
                e_ts = rg.end_ts[local_idx]
                is_vis = (e_ts == INF_TS) if snapshot_ts == INF_TS else (b_ts <= snapshot_ts < e_ts)
                if is_vis:
                    row = {}
                    for col_name, chunk in rg.columns.items():
                        if chunk.null_bitmap is not None and chunk.null_bitmap[local_idx]:
                            row[col_name] = None
                        else:
                            arr = chunk.get_decompressed_data()
                            row[col_name] = arr[local_idx]
                    return row
                return None
        return None

    def scan(
        self,
        predicates: Optional[List[Tuple[str, str, Any, Optional[Any]]]] = None,
        snapshot_ts: int = INF_TS,
        columns: Optional[List[str]] = None,
    ) -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
        """
        Vectorized scan with zone-map pruning.
        Predicates format: [(col_name, op, value, optional_high_value), ...]
        Returns: (matching_offsets_array, dict_of_column_arrays)
        """
        predicates = predicates or []
        res_offsets: List[np.ndarray] = []
        res_cols: Dict[str, List[np.ndarray]] = {c: [] for c in (columns or list(self.table_def.columns.keys()))}

        # Flush any uncommitted memtable rows temporarily into a volatile scan view
        active_rg: Optional[RowGroup] = None
        if len(self.memtable.rows) > 0:
            active_rg = self.memtable.flush(group_id=999999)

        all_rgs = self.row_groups + ([active_rg] if active_rg else [])

        for rg in all_rgs:
            # Check zone maps
            skip_group = False
            for col_name, op, val, high_val in predicates:
                if col_name in rg.columns:
                    self.stats["chunks_checked"] += 1
                    chunk = rg.columns[col_name]
                    if chunk.zone_map.can_prune(op, val, high_val):
                        self.stats["chunks_skipped"] += 1
                        skip_group = True
                        break
            if skip_group:
                continue

            # Evaluate MVCC visibility
            vis_mask = rg.is_visible(snapshot_ts)
            self.stats["rows_scanned"] += rg.num_rows

            # Evaluate predicates
            curr_mask = vis_mask
            for col_name, op, val, high_val in predicates:
                if not np.any(curr_mask):
                    break
                if col_name not in rg.columns:
                    continue
                chunk = rg.columns[col_name]
                data = chunk.get_decompressed_data()

                if op == "=":
                    p_mask = kernels.eval_equal(data, val)
                elif op == "!=":
                    p_mask = kernels.eval_not_equal(data, val)
                elif op == "<":
                    p_mask = kernels.eval_lt(data, val)
                elif op == "<=":
                    p_mask = kernels.eval_lte(data, val)
                elif op == ">":
                    p_mask = kernels.eval_gt(data, val)
                elif op == ">=":
                    p_mask = kernels.eval_gte(data, val)
                elif op == "BETWEEN":
                    p_mask = kernels.eval_between(data, val, high_val)
                elif op == "IN":
                    p_mask = kernels.eval_in(data, val)
                elif op == "LIKE_PREFIX":
                    p_mask = kernels.eval_like_prefix(data, val)
                elif op == "IS NULL":
                    p_mask = kernels.eval_is_null(chunk.null_bitmap, rg.num_rows)
                elif op == "IS NOT NULL":
                    p_mask = kernels.eval_is_not_null(chunk.null_bitmap, rg.num_rows)
                else:
                    p_mask = np.ones(rg.num_rows, dtype=np.bool_)

                curr_mask = kernels.bit_and(curr_mask, p_mask)

            match_indices = kernels.bitmask_to_indices(curr_mask)
            if len(match_indices) > 0:
                global_offsets = rg.base_offset + match_indices
                res_offsets.append(global_offsets)
                for c in res_cols.keys():
                    if c in rg.columns:
                        c_data = rg.columns[c].get_decompressed_data()
                        res_cols[c].append(c_data[match_indices])

        if res_offsets:
            final_offsets = np.concatenate(res_offsets)
            final_data = {c: np.concatenate(arrs) if arrs else np.empty(0) for c, arrs in res_cols.items()}
        else:
            final_offsets = np.empty(0, dtype=np.int64)
            final_data = {c: np.empty(0) for c in res_cols.keys()}

        return final_offsets, final_data
