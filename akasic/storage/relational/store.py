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
from typing import Any, Dict, List, Optional, Set, Tuple, Union
import numpy as np

from akasic.catalog.schema import TableDef, ColumnDef
from akasic.storage.buffer_manager.pool import BufferManager, PAGE_SIZE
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


class SecondaryHashIndex:
    """In-memory hash index mapping column value -> set of physical row offsets."""

    def __init__(self, column_name: str):
        self.column_name = column_name
        self._map: Dict[Any, Set[int]] = {}

    @staticmethod
    def _norm(value: Any) -> Any:
        return value.item() if hasattr(value, "item") else value

    def add(self, value: Any, offset: int) -> None:
        if value is None:
            return
        key = self._norm(value)
        bucket = self._map.get(key)
        if bucket is None:
            self._map[key] = {offset}
        else:
            bucket.add(offset)

    def remove(self, value: Any, offset: int) -> None:
        if value is None:
            return
        key = self._norm(value)
        bucket = self._map.get(key)
        if bucket is not None:
            bucket.discard(offset)
            if not bucket:
                del self._map[key]

    def lookup(self, value: Any) -> Set[int]:
        if value is None:
            return set()
        key = self._norm(value)
        return set(self._map.get(key, ()))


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
        page_ids: Optional[List[int]] = None,
        num_rows: int = 0,
        buffer_manager: Optional[BufferManager] = None,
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
        self.page_ids: List[int] = page_ids if page_ids is not None else []
        self.num_rows: int = num_rows if num_rows > 0 else len(data)
        self._buffer_manager: Optional[BufferManager] = buffer_manager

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
            if self.page_ids and self._buffer_manager is not None:
                if self.num_rows == 0:
                    return np.empty(0, dtype=self.dtype)
                itemsize = np.dtype(self.dtype).itemsize
                total_bytes = self.num_rows * itemsize
                if len(self.page_ids) == 1:
                    pid = self.page_ids[0]
                    frame = self._buffer_manager.pin_page(pid)
                    try:
                        return np.frombuffer(frame.data, dtype=self.dtype, count=self.num_rows).copy()
                    finally:
                        self._buffer_manager.unpin_page(pid, is_dirty=False)
                buf = bytearray(total_bytes)
                offset = 0
                for pid in self.page_ids:
                    take = min(PAGE_SIZE, total_bytes - offset)
                    frame = self._buffer_manager.pin_page(pid)
                    try:
                        buf[offset : offset + take] = frame.data[:take]
                    finally:
                        self._buffer_manager.unpin_page(pid, is_dirty=False)
                    offset += take
                return np.frombuffer(buf, dtype=self.dtype, count=self.num_rows).copy()
            return self.data
        elif self.encoding == "DICTIONARY":
            assert self.dict_values is not None and self.dict_codes is not None
            return self.dict_values[self.dict_codes]
        elif self.encoding == "RLE":
            assert self.rle_runs is not None and self.rle_values is not None
            return np.repeat(self.rle_values, self.rle_runs)
        return self.data

    @staticmethod
    def _try_rle_encode(arr: np.ndarray) -> Optional[Tuple[np.ndarray, np.ndarray]]:
        n = len(arr)
        if n <= 16:
            return None
        change_idx = np.flatnonzero(arr[1:] != arr[:-1]) + 1
        starts = np.concatenate(([0], change_idx))
        ends = np.concatenate((change_idx, [n]))
        runs = (ends - starts).astype(np.int32)
        if len(runs) <= n * 0.4:
            return runs, arr[starts]
        return None

    @staticmethod
    def _write_to_buffer_manager(arr: np.ndarray, buffer_manager: BufferManager) -> List[int]:
        raw_bytes = arr.tobytes()
        total_bytes = len(raw_bytes)
        page_ids: List[int] = []
        for offset in range(0, total_bytes, PAGE_SIZE):
            chunk_bytes = raw_bytes[offset : offset + PAGE_SIZE]
            pid = buffer_manager.allocate_page()
            frame = buffer_manager.pin_page(pid)
            frame.data[:len(chunk_bytes)] = chunk_bytes
            buffer_manager.unpin_page(pid, is_dirty=True)
            page_ids.append(pid)
        return page_ids

    @classmethod
    def from_array(
        cls,
        name: str,
        values: List[Any],
        col_def: ColumnDef,
        buffer_manager: Optional[BufferManager] = None,
    ) -> ColumnChunk:
        n = len(values)
        null_bitmap = np.array([v is None for v in values], dtype=np.bool_)
        has_nulls = np.any(null_bitmap)

        dt_str = col_def.data_type
        if dt_str in ("int32", "int64", "timestamp"):
            default_val = 0
            target_dtype = np.int64 if dt_str in ("int64", "timestamp") else np.int32
            cleaned = [v if v is not None else default_val for v in values]
            arr = np.array(cleaned, dtype=target_dtype)
            rle = cls._try_rle_encode(arr)
            if rle is not None:
                runs, run_vals = rle
                return cls(
                    name=name,
                    dtype=target_dtype,
                    data=np.empty(0, dtype=target_dtype),
                    null_bitmap=null_bitmap if has_nulls else None,
                    encoding="RLE",
                    rle_runs=runs,
                    rle_values=run_vals,
                    num_rows=n,
                )
            if buffer_manager is not None and n > 0:
                page_ids = cls._write_to_buffer_manager(arr, buffer_manager)
                return cls(
                    name=name,
                    dtype=target_dtype,
                    data=np.empty(0, dtype=target_dtype),
                    null_bitmap=null_bitmap if has_nulls else None,
                    encoding="RAW",
                    page_ids=page_ids,
                    num_rows=n,
                    buffer_manager=buffer_manager,
                )
            return cls(name=name, dtype=target_dtype, data=arr, null_bitmap=null_bitmap if has_nulls else None)
        elif dt_str in ("float32", "float64"):
            default_val = 0.0
            target_dtype = np.float32 if dt_str == "float32" else np.float64
            cleaned = [v if v is not None else default_val for v in values]
            arr = np.array(cleaned, dtype=target_dtype)
            rle = cls._try_rle_encode(arr)
            if rle is not None:
                runs, run_vals = rle
                return cls(
                    name=name,
                    dtype=target_dtype,
                    data=np.empty(0, dtype=target_dtype),
                    null_bitmap=null_bitmap if has_nulls else None,
                    encoding="RLE",
                    rle_runs=runs,
                    rle_values=run_vals,
                    num_rows=n,
                )
            if buffer_manager is not None and n > 0:
                page_ids = cls._write_to_buffer_manager(arr, buffer_manager)
                return cls(
                    name=name,
                    dtype=target_dtype,
                    data=np.empty(0, dtype=target_dtype),
                    null_bitmap=null_bitmap if has_nulls else None,
                    encoding="RAW",
                    page_ids=page_ids,
                    num_rows=n,
                    buffer_manager=buffer_manager,
                )
            return cls(name=name, dtype=target_dtype, data=arr, null_bitmap=null_bitmap if has_nulls else None)
        elif dt_str == "bool":
            cleaned = [bool(v) if v is not None else False for v in values]
            arr = np.array(cleaned, dtype=np.bool_)
            rle = cls._try_rle_encode(arr)
            if rle is not None:
                runs, run_vals = rle
                return cls(
                    name=name,
                    dtype=np.bool_,
                    data=np.empty(0, dtype=np.bool_),
                    null_bitmap=null_bitmap if has_nulls else None,
                    encoding="RLE",
                    rle_runs=runs,
                    rle_values=run_vals,
                    num_rows=n,
                )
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
                    num_rows=n,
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
        owner_txn_id: Optional[np.ndarray] = None,
        tombstone_txn_id: Optional[np.ndarray] = None,
    ):
        self.group_id = group_id
        self.base_offset = base_offset
        self.num_rows = num_rows
        self.columns = columns
        self.begin_ts = begin_ts
        self.end_ts = end_ts
        self.owner_txn_id = owner_txn_id if owner_txn_id is not None else np.zeros(num_rows, dtype=np.int64)
        self.tombstone_txn_id = tombstone_txn_id if tombstone_txn_id is not None else np.zeros(num_rows, dtype=np.int64)

    def is_visible(self, snapshot_ts: int, reader_txn_id: int = 0) -> np.ndarray:
        """Vectorized MVCC snapshot and transaction visibility mask."""
        if snapshot_ts == INF_TS:
            ts_vis = self.end_ts == INF_TS
        else:
            ts_vis = (self.begin_ts <= snapshot_ts) & (snapshot_ts < self.end_ts)
        owner_ok = (self.owner_txn_id == 0) | (self.owner_txn_id == reader_txn_id)
        if reader_txn_id != 0:
            tomb_hidden = (self.tombstone_txn_id != 0) & (self.tombstone_txn_id == reader_txn_id)
            return ts_vis & owner_ok & (~tomb_hidden)
        return ts_vis & owner_ok


class RelationalMemTable:
    def __init__(self, table_def: TableDef, start_offset: int = 0):
        self.table_def = table_def
        self.start_offset = start_offset
        self.rows: List[Dict[str, Any]] = []
        self.begin_ts_list: List[int] = []
        self.end_ts_list: List[int] = []
        self.owner_txn_id_list: List[int] = []
        self.tombstone_txn_id_list: List[int] = []

    def append(self, row: Dict[str, Any], commit_ts: int = 0, owner_txn_id: int = 0) -> int:
        offset = self.start_offset + len(self.rows)
        self.rows.append(row)
        self.begin_ts_list.append(commit_ts)
        self.end_ts_list.append(INF_TS)
        self.owner_txn_id_list.append(owner_txn_id)
        self.tombstone_txn_id_list.append(0)
        return offset

    def update_tombstone(self, offset: int, commit_ts: int):
        idx = offset - self.start_offset
        if 0 <= idx < len(self.end_ts_list):
            self.end_ts_list[idx] = commit_ts

    def flush(self, group_id: int, buffer_manager: Optional[BufferManager] = None) -> Optional[RowGroup]:
        n = len(self.rows)
        if n == 0:
            return None

        chunks: Dict[str, ColumnChunk] = {}
        for col_name, col_def in self.table_def.columns.items():
            vals = [r.get(col_name) for r in self.rows]
            chunks[col_name] = ColumnChunk.from_array(
                col_name, vals, col_def, buffer_manager=buffer_manager
            )

        rg = RowGroup(
            group_id=group_id,
            base_offset=self.start_offset,
            num_rows=n,
            columns=chunks,
            begin_ts=np.array(self.begin_ts_list, dtype=np.int64),
            end_ts=np.array(self.end_ts_list, dtype=np.int64),
            owner_txn_id=np.array(self.owner_txn_id_list, dtype=np.int64),
            tombstone_txn_id=np.array(self.tombstone_txn_id_list, dtype=np.int64),
        )
        return rg


class RelationalTableStore:
    def __init__(
        self,
        table_def: TableDef,
        row_group_size: int = 2048,
        buffer_manager: Optional[BufferManager] = None,
    ):
        self.table_def = table_def
        self.row_group_size = row_group_size
        self.buffer_manager = buffer_manager
        self.row_groups: List[RowGroup] = []
        self.memtable = RelationalMemTable(table_def, start_offset=0)
        self._total_rows: int = 0
        self._pk_set: Set[Any] = set()
        self._unique_sets: Dict[str, Set[Any]] = {
            col: set() for col, col_def in table_def.columns.items() if col_def.is_unique
        }
        self._composite_unique_sets: Dict[Tuple[str, ...], Set[Tuple[Any, ...]]] = {
            tuple(cols): set() for cols in table_def.unique_constraints if cols
        }
        self.secondary_indexes: Dict[str, SecondaryHashIndex] = {
            col: SecondaryHashIndex(col)
            for col, col_def in table_def.columns.items()
            if col_def.is_unique
        }

        # Telemetry / Stats
        self.stats: Dict[str, Any] = {
            "chunks_checked": 0,
            "chunks_skipped": 0,
            "rows_scanned": 0,
            "used_index": False,
        }

    def create_secondary_index(self, col_name: str) -> SecondaryHashIndex:
        """Create and populate a SecondaryHashIndex on col_name."""
        if col_name not in self.table_def.columns:
            raise ValueError(f"Column '{col_name}' does not exist in table '{self.table_def.name}'")
        if col_name in self.secondary_indexes:
            return self.secondary_indexes[col_name]

        idx = SecondaryHashIndex(col_name)
        for rg in self.row_groups:
            if col_name not in rg.columns:
                continue
            chunk = rg.columns[col_name]
            data = chunk.get_decompressed_data()
            for local_idx in range(rg.num_rows):
                if rg.end_ts[local_idx] == INF_TS and rg.tombstone_txn_id[local_idx] == 0:
                    if chunk.null_bitmap is not None and chunk.null_bitmap[local_idx]:
                        continue
                    idx.add(data[local_idx], rg.base_offset + local_idx)
        for local_idx, row in enumerate(self.memtable.rows):
            if self.memtable.end_ts_list[local_idx] == INF_TS and self.memtable.tombstone_txn_id_list[local_idx] == 0:
                idx.add(row.get(col_name), self.memtable.start_offset + local_idx)

        self.secondary_indexes[col_name] = idx
        return idx

    def _index_add_row(self, row: Dict[str, Any], offset: int) -> None:
        for col_name, idx in self.secondary_indexes.items():
            idx.add(row.get(col_name), offset)

    def _index_remove_row(self, row: Dict[str, Any], offset: int) -> None:
        for col_name, idx in self.secondary_indexes.items():
            idx.remove(row.get(col_name), offset)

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

        # 3b. Composite Unique Constraints
        for cols_tuple, cu_set in self._composite_unique_sets.items():
            vals = tuple(row.get(c) for c in cols_tuple)
            if all(v is not None for v in vals) and vals in cu_set:
                raise IntegrityError(
                    f"UNIQUE constraint failed for columns '{self.table_def.name}.{list(cols_tuple)}': duplicate values {vals}"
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
                except Exception as exc:
                    raise ValueError(
                        f"Malformed CHECK expression '{col_def.check_expr}' on '{self.table_def.name}.{col_name}': {exc}"
                    ) from exc

    def insert(self, row: Dict[str, Any], commit_ts: int = 0, owner_txn_id: int = 0) -> int:
        self._validate_row(row)

        # Record keys in uniqueness sets
        self._restore_keys(row)

        offset = self.memtable.append(row, commit_ts=commit_ts, owner_txn_id=owner_txn_id)
        self._index_add_row(row, offset)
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
        for cols_tuple, cu_set in self._composite_unique_sets.items():
            vals = tuple(row.get(c) for c in cols_tuple)
            if all(v is not None for v in vals):
                cu_set.discard(vals)

    def _mark_tombstone(
        self,
        offset: int,
        commit_ts: int,
        tombstone_txn_id: int = 0,
    ) -> Optional[Dict[str, Any]]:
        """Tombstone row at physical offset by setting end_ts = commit_ts or tombstone_txn_id."""
        if offset >= self.memtable.start_offset:
            idx = offset - self.memtable.start_offset
            if (
                0 <= idx < len(self.memtable.rows)
                and self.memtable.end_ts_list[idx] == INF_TS
                and self.memtable.tombstone_txn_id_list[idx] == 0
            ):
                old_row = dict(self.memtable.rows[idx])
                if tombstone_txn_id != 0:
                    self.memtable.tombstone_txn_id_list[idx] = tombstone_txn_id
                else:
                    self.memtable.end_ts_list[idx] = commit_ts
                return old_row
            return None

        for rg in self.row_groups:
            if rg.base_offset <= offset < rg.base_offset + rg.num_rows:
                local_idx = offset - rg.base_offset
                if rg.end_ts[local_idx] == INF_TS and rg.tombstone_txn_id[local_idx] == 0:
                    old_row = self._read_rg_row(rg, local_idx)
                    if tombstone_txn_id != 0:
                        rg.tombstone_txn_id[local_idx] = tombstone_txn_id
                    else:
                        rg.end_ts[local_idx] = commit_ts
                    return old_row
                return None
        return None

    def _read_rg_row(self, rg: RowGroup, local_idx: int) -> Dict[str, Any]:
        row: Dict[str, Any] = {}
        for col_name, chunk in rg.columns.items():
            if chunk.null_bitmap is not None and chunk.null_bitmap[local_idx]:
                row[col_name] = None
            else:
                arr = chunk.get_decompressed_data()
                v = arr[local_idx]
                row[col_name] = v.item() if hasattr(v, "item") else v
        return row

    def delete_row(self, offset: int, commit_ts: int = 0, tombstone_txn_id: int = 0) -> bool:
        """Delete an active row under MVCC by marking end_ts = commit_ts or tombstone_txn_id."""
        old_row = self._mark_tombstone(offset, commit_ts, tombstone_txn_id=tombstone_txn_id)
        if old_row is None:
            return False
        if tombstone_txn_id == 0:
            self._release_keys(old_row)
            self._index_remove_row(old_row, offset)
        return True

    def restore_deleted_row(
        self, offset: int, expected_end_ts: int, expected_txn_id: int = 0
    ) -> Optional[Dict[str, Any]]:
        """Undo a tombstone created at expected_end_ts or expected_txn_id and restore its PK/UNIQUE keys."""
        if offset >= self.memtable.start_offset:
            idx = offset - self.memtable.start_offset
            if 0 <= idx < len(self.memtable.rows):
                match_ts = expected_end_ts != 0 and self.memtable.end_ts_list[idx] == expected_end_ts
                match_txn = expected_txn_id != 0 and self.memtable.tombstone_txn_id_list[idx] == expected_txn_id
                if match_ts or match_txn:
                    self.memtable.end_ts_list[idx] = INF_TS
                    self.memtable.tombstone_txn_id_list[idx] = 0
                    row = dict(self.memtable.rows[idx])
                    self._restore_keys(row)
                    self._index_add_row(row, offset)
                    return row
            return None

        for rg in self.row_groups:
            if rg.base_offset <= offset < rg.base_offset + rg.num_rows:
                local_idx = offset - rg.base_offset
                match_ts = expected_end_ts != 0 and rg.end_ts[local_idx] == expected_end_ts
                match_txn = expected_txn_id != 0 and rg.tombstone_txn_id[local_idx] == expected_txn_id
                if match_ts or match_txn:
                    rg.end_ts[local_idx] = INF_TS
                    rg.tombstone_txn_id[local_idx] = 0
                    row = self._read_rg_row(rg, local_idx)
                    self._restore_keys(row)
                    self._index_add_row(row, offset)
                    return row
                return None
        return None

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
        for cols_tuple, cu_set in self._composite_unique_sets.items():
            vals = tuple(row.get(c) for c in cols_tuple)
            if all(v is not None for v in vals):
                cu_set.add(vals)

    def has_active_key(
        self,
        col_name: str,
        value: Any,
        snapshot_ts: int = INF_TS,
        reader_txn_id: int = 0,
    ) -> bool:
        """Return True if at least one active row at (snapshot_ts, reader_txn_id) has col_name == value."""
        if value is None or col_name not in self.table_def.columns:
            return False

        for idx, row in enumerate(self.memtable.rows):
            is_vis = self._is_entry_visible(
                self.memtable.begin_ts_list[idx],
                self.memtable.end_ts_list[idx],
                self.memtable.owner_txn_id_list[idx],
                self.memtable.tombstone_txn_id_list[idx],
                snapshot_ts,
                reader_txn_id,
            )
            if is_vis and row.get(col_name) == value:
                return True

        for rg in self.row_groups:
            if col_name not in rg.columns:
                continue
            chunk = rg.columns[col_name]
            if chunk.zone_map.can_prune("=", value, None):
                continue
            vis_mask = rg.is_visible(snapshot_ts, reader_txn_id=reader_txn_id)
            if not np.any(vis_mask):
                continue
            data = chunk.get_decompressed_data()
            eq_mask = kernels.eval_equal(data, value)
            if chunk.null_bitmap is not None:
                eq_mask = eq_mask & (~chunk.null_bitmap)
            if np.any(vis_mask & eq_mask):
                return True
        return False

    @staticmethod
    def _is_entry_visible(
        b_ts: int,
        e_ts: int,
        owner_id: int,
        tomb_id: int,
        snapshot_ts: int,
        reader_txn_id: int,
    ) -> bool:
        if owner_id != 0 and owner_id != reader_txn_id:
            return False
        if tomb_id != 0 and tomb_id == reader_txn_id and reader_txn_id != 0:
            return False
        if snapshot_ts == INF_TS:
            return e_ts == INF_TS
        return b_ts <= snapshot_ts < e_ts

    def update_row(
        self,
        offset: int,
        updates: Dict[str, Any],
        commit_ts: int = 0,
        owner_txn_id: int = 0,
    ) -> Optional[int]:
        """Update an active row under MVCC (validate first, tombstone old version, append new version)."""
        old_row = self.get_row_by_offset(offset, reader_txn_id=owner_txn_id)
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

        self._mark_tombstone(offset, commit_ts, tombstone_txn_id=owner_txn_id)
        self._restore_keys(new_row)
        new_offset = self.memtable.append(new_row, commit_ts=commit_ts, owner_txn_id=owner_txn_id)
        self._index_add_row(new_row, new_offset)
        self._total_rows += 1
        if len(self.memtable.rows) >= self.row_group_size:
            self.flush()
        return new_offset

    def publish_txn(self, txn_id: int, commit_ts: int) -> None:
        """Publish all rows inserted or tombstoned by txn_id at commit_ts."""
        if txn_id == 0:
            return

        # 1. Memtable
        for i in range(len(self.memtable.rows)):
            if self.memtable.owner_txn_id_list[i] == txn_id:
                self.memtable.owner_txn_id_list[i] = 0
                self.memtable.begin_ts_list[i] = commit_ts
            if self.memtable.tombstone_txn_id_list[i] == txn_id:
                self.memtable.tombstone_txn_id_list[i] = 0
                self.memtable.end_ts_list[i] = commit_ts
                old_row = self.memtable.rows[i]
                self._release_keys(old_row)

        # 2. RowGroups
        for rg in self.row_groups:
            own_mask = rg.owner_txn_id == txn_id
            if np.any(own_mask):
                rg.owner_txn_id[own_mask] = 0
                rg.begin_ts[own_mask] = commit_ts
            tomb_indices = np.flatnonzero(rg.tombstone_txn_id == txn_id)
            if len(tomb_indices) > 0:
                rg.tombstone_txn_id[tomb_indices] = 0
                rg.end_ts[tomb_indices] = commit_ts
                for local_idx in tomb_indices:
                    old_row = self._read_rg_row(rg, int(local_idx))
                    self._release_keys(old_row)

    def active_row_count(self, snapshot_ts: int = INF_TS, reader_txn_id: int = 0) -> int:
        """Return count of currently visible rows at snapshot_ts."""
        cnt = 0
        for rg in self.row_groups:
            cnt += int(np.count_nonzero(rg.is_visible(snapshot_ts, reader_txn_id=reader_txn_id)))
        for b_ts, e_ts, o_id, t_id in zip(
            self.memtable.begin_ts_list,
            self.memtable.end_ts_list,
            self.memtable.owner_txn_id_list,
            self.memtable.tombstone_txn_id_list,
        ):
            if self._is_entry_visible(b_ts, e_ts, o_id, t_id, snapshot_ts, reader_txn_id):
                cnt += 1
        return cnt

    def flush(self):
        if len(self.memtable.rows) == 0:
            return
        group_id = len(self.row_groups)
        rg = self.memtable.flush(group_id, buffer_manager=self.buffer_manager)
        if rg:
            self.row_groups.append(rg)
        self.memtable = RelationalMemTable(self.table_def, start_offset=self._total_rows)

    def get_row_by_offset(
        self,
        offset: int,
        snapshot_ts: int = INF_TS,
        reader_txn_id: int = 0,
    ) -> Optional[Dict[str, Any]]:
        """Point lookup by 48-bit row offset."""
        # Check active memtable first
        if offset >= self.memtable.start_offset:
            idx = offset - self.memtable.start_offset
            if 0 <= idx < len(self.memtable.rows):
                b_ts = self.memtable.begin_ts_list[idx]
                e_ts = self.memtable.end_ts_list[idx]
                o_id = self.memtable.owner_txn_id_list[idx]
                t_id = self.memtable.tombstone_txn_id_list[idx]
                if self._is_entry_visible(b_ts, e_ts, o_id, t_id, snapshot_ts, reader_txn_id):
                    return dict(self.memtable.rows[idx])
            return None

        # Scan row groups
        for rg in self.row_groups:
            if rg.base_offset <= offset < rg.base_offset + rg.num_rows:
                local_idx = offset - rg.base_offset
                b_ts = int(rg.begin_ts[local_idx])
                e_ts = int(rg.end_ts[local_idx])
                o_id = int(rg.owner_txn_id[local_idx])
                t_id = int(rg.tombstone_txn_id[local_idx])
                if self._is_entry_visible(b_ts, e_ts, o_id, t_id, snapshot_ts, reader_txn_id):
                    return self._read_rg_row(rg, local_idx)
                return None
        return None

    @staticmethod
    def _row_matches_predicates(
        row: Dict[str, Any],
        predicates: List[Tuple[str, str, Any, Optional[Any]]],
    ) -> bool:
        for col_name, op, val, high_val in predicates:
            if col_name not in row:
                continue
            v = row[col_name]
            if op == "IS NULL":
                if v is not None:
                    return False
                continue
            elif op == "IS NOT NULL":
                if v is None:
                    return False
                continue
            if v is None:
                return False
            if op == "IN":
                non_null_vals = [x for x in (val or []) if x is not None]
                if v not in non_null_vals:
                    return False
                continue
            if val is None or (op == "BETWEEN" and high_val is None):
                return False
            if op == "=" and not (v == val):
                return False
            elif op == "!=" and not (v != val):
                return False
            elif op == "<" and not (v < val):
                return False
            elif op == "<=" and not (v <= val):
                return False
            elif op == ">" and not (v > val):
                return False
            elif op == ">=" and not (v >= val):
                return False
            elif op == "BETWEEN" and not (val <= v <= high_val):
                return False
            elif op == "LIKE_PREFIX" and not str(v).startswith(str(val)):
                return False
        return True

    def scan(
        self,
        predicates: Optional[List[Tuple[str, str, Any, Optional[Any]]]] = None,
        snapshot_ts: int = INF_TS,
        columns: Optional[List[str]] = None,
        reader_txn_id: int = 0,
    ) -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
        """
        Vectorized scan with zone-map pruning and SecondaryHashIndex fast path.
        Predicates format: [(col_name, op, value, optional_high_value), ...]
        Returns: (matching_offsets_array, dict_of_column_arrays)
        """
        predicates = predicates or []
        target_cols = columns or list(self.table_def.columns.keys())
        self.stats["chunks_checked"] = 0
        self.stats["chunks_skipped"] = 0
        self.stats["rows_scanned"] = 0
        self.stats["used_index"] = False

        # Secondary hash index fast path for '=' predicates (MVCC snapshot-aware)
        for col_name, op, val, _ in predicates:
            if op == "=" and val is not None and col_name in self.secondary_indexes:
                self.stats["used_index"] = True
                candidate_offsets = sorted(self.secondary_indexes[col_name].lookup(val))
                matched_offsets: List[int] = []
                matched_rows: List[Dict[str, Any]] = []
                for off in candidate_offsets:
                    row = self.get_row_by_offset(off, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id)
                    if row is None:
                        continue
                    self.stats["rows_scanned"] += 1
                    if self._row_matches_predicates(row, predicates):
                        matched_offsets.append(off)
                        matched_rows.append(row)
                if matched_offsets:
                    final_offsets = np.array(matched_offsets, dtype=np.int64)
                    final_data = {
                        c: np.array([r.get(c) for r in matched_rows])
                        for c in target_cols
                    }
                else:
                    final_offsets = np.empty(0, dtype=np.int64)
                    final_data = {c: np.empty(0) for c in target_cols}
                return final_offsets, final_data

        res_offsets: List[np.ndarray] = []
        res_cols: Dict[str, List[np.ndarray]] = {c: [] for c in target_cols}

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

            # Evaluate MVCC & transaction visibility
            vis_mask = rg.is_visible(snapshot_ts, reader_txn_id=reader_txn_id)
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

                if op == "IS NULL":
                    p_mask = kernels.eval_is_null(chunk.null_bitmap, rg.num_rows)
                elif op == "IS NOT NULL":
                    p_mask = kernels.eval_is_not_null(chunk.null_bitmap, rg.num_rows)
                elif op == "IN":
                    non_null_vals = [x for x in (val or []) if x is not None]
                    p_mask = kernels.eval_in(data, non_null_vals) if non_null_vals else np.zeros(rg.num_rows, dtype=np.bool_)
                elif val is None or (op == "BETWEEN" and high_val is None):
                    p_mask = np.zeros(rg.num_rows, dtype=np.bool_)
                elif op == "=":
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
                elif op == "LIKE_PREFIX":
                    p_mask = kernels.eval_like_prefix(data, val)
                else:
                    p_mask = np.ones(rg.num_rows, dtype=np.bool_)

                if chunk.null_bitmap is not None and op not in ("IS NULL", "IS NOT NULL"):
                    p_mask = kernels.bit_and(p_mask, ~chunk.null_bitmap)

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
