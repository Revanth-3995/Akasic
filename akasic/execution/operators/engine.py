"""
Vectorized Query Execution Pipeline and Operators for Akasic-Hybrid.

Implements standard Volcano-style or vectorized batch operators:
- ScanOperator
- FilterOperator
- ExpandOperator (CSR Graph Traversal)
- VectorSearchOperator (with SIP integration)
- HashJoinOperator & AntiJoinOperator
- TopKOperator
- ProjectOperator
- AggregateOperator (COUNT, AVG, MIN, MAX, SUM)
"""

from __future__ import annotations
import heapq
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterator, List, Optional, Set, Tuple
import numpy as np

from akasic.catalog.schema import TableDef
from akasic.execution.operators.sip import SIPContext
from akasic.storage.graph.csr import CSRGraph
from akasic.storage.graph.delta import EdgeDeltaBuffer, INF_TS
from akasic.storage.graph.traversal import bfs_k_hop
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.vector.lsm import HNSWLSMTree


@dataclass
class RecordBatch:
    num_rows: int
    offsets: np.ndarray  # int64 global row offsets
    columns: Dict[str, np.ndarray]  # col_name -> 1D numpy array
    scores: Optional[np.ndarray] = None  # optional vector distance/similarity scores


class Operator:
    def open(self):
        pass

    def next_batch(self) -> Optional[RecordBatch]:
        raise NotImplementedError

    def close(self):
        pass


class ScanOperator(Operator):
    def __init__(
        self,
        table_store: RelationalTableStore,
        columns: Optional[List[str]] = None,
        predicates: Optional[List[Tuple[str, str, Any, Optional[Any]]]] = None,
        snapshot_ts: int = INF_TS,
        batch_size: int = 2048,
    ):
        self.table_store = table_store
        self.columns = columns
        self.predicates = predicates or []
        self.snapshot_ts = snapshot_ts
        self.batch_size = batch_size
        self._offsets: Optional[np.ndarray] = None
        self._cols_data: Optional[Dict[str, np.ndarray]] = None
        self._cursor: int = 0

    def open(self):
        self._offsets, self._cols_data = self.table_store.scan(
            predicates=self.predicates,
            snapshot_ts=self.snapshot_ts,
            columns=self.columns,
        )
        self._cursor = 0

    def next_batch(self) -> Optional[RecordBatch]:
        if self._offsets is None or self._cursor >= len(self._offsets):
            return None
        end = min(self._cursor + self.batch_size, len(self._offsets))
        batch_offsets = self._offsets[self._cursor:end]
        batch_cols = {c: arr[self._cursor:end] for c, arr in self._cols_data.items()}
        self._cursor = end
        return RecordBatch(num_rows=len(batch_offsets), offsets=batch_offsets, columns=batch_cols)


class VectorSearchOperator(Operator):
    def __init__(
        self,
        vector_tree: HNSWLSMTree,
        query_vector: np.ndarray,
        k: int = 10,
        ef_search: int = 50,
        sip_context: Optional[SIPContext] = None,
        strategy: str = "standard",
    ):
        self.vector_tree = vector_tree
        self.query_vector = np.asarray(query_vector, dtype=np.float32)
        self.k = k
        self.ef_search = ef_search
        self.sip_context = sip_context
        self.strategy = strategy
        self._emitted: bool = False

    def open(self):
        self._emitted = False

    def next_batch(self) -> Optional[RecordBatch]:
        if self._emitted:
            return None

        valid_offsets = self.sip_context.valid_offsets if self.sip_context else None
        results = self.vector_tree.search(
            query=self.query_vector,
            k=self.k,
            ef_search=self.ef_search,
            valid_offsets=valid_offsets,
            strategy=self.strategy,
        )
        self._emitted = True

        if not results:
            return RecordBatch(num_rows=0, offsets=np.empty(0, dtype=np.int64), columns={})

        dists, offsets = zip(*results)
        return RecordBatch(
            num_rows=len(offsets),
            offsets=np.array(offsets, dtype=np.int64),
            columns={"_vector_distance": np.array(dists, dtype=np.float32)},
            scores=np.array(dists, dtype=np.float32),
        )


class ExpandOperator(Operator):
    """Expands graph neighbors from incoming entity offsets using CSR + Delta."""

    def __init__(
        self,
        child: Operator,
        csr: CSRGraph,
        delta: Optional[EdgeDeltaBuffer] = None,
        max_hops: int = 1,
        snapshot_ts: int = INF_TS,
    ):
        self.child = child
        self.csr = csr
        self.delta = delta
        self.max_hops = max_hops
        self.snapshot_ts = snapshot_ts

    def open(self):
        self.child.open()

    def next_batch(self) -> Optional[RecordBatch]:
        batch = self.child.next_batch()
        if batch is None:
            return None

        expanded_srcs = []
        expanded_dsts = []
        expanded_hops = []

        for off in batch.offsets:
            reachable = bfs_k_hop(
                self.csr,
                self.delta,
                start_nodes=[int(off)],
                max_hops=self.max_hops,
                snapshot_ts=self.snapshot_ts,
            )
            for dst, h in reachable.items():
                if dst != off:
                    expanded_srcs.append(off)
                    expanded_dsts.append(dst)
                    expanded_hops.append(h)

        return RecordBatch(
            num_rows=len(expanded_dsts),
            offsets=np.array(expanded_dsts, dtype=np.int64),
            columns={
                "src_offset": np.array(expanded_srcs, dtype=np.int64),
                "dst_offset": np.array(expanded_dsts, dtype=np.int64),
                "hops": np.array(expanded_hops, dtype=np.int32),
            },
        )


class HashJoinOperator(Operator):
    """In-memory hash join between build side (left) and probe side (right)."""

    def __init__(self, left: Operator, right: Operator, join_key: str):
        self.left = left
        self.right = right
        self.join_key = join_key
        self.hash_table: Dict[Any, List[Dict[str, Any]]] = {}
        self._probe_exhausted = False

    def open(self):
        self.left.open()
        self.right.open()
        self.hash_table.clear()

        # Build phase
        while True:
            b = self.left.next_batch()
            if b is None:
                break
            keys = b.columns.get(self.join_key)
            if keys is None:
                continue
            for i in range(b.num_rows):
                k = keys[i]
                row = {c: arr[i] for c, arr in b.columns.items()}
                row["_offset"] = b.offsets[i]
                self.hash_table.setdefault(k, []).append(row)

    def next_batch(self) -> Optional[RecordBatch]:
        while True:
            right_batch = self.right.next_batch()
            if right_batch is None:
                return None

            probe_keys = right_batch.columns.get(self.join_key)
            if probe_keys is None:
                continue

            joined_rows: List[Dict[str, Any]] = []
            joined_offsets: List[int] = []

            for i in range(right_batch.num_rows):
                pk = probe_keys[i]
                matches = self.hash_table.get(pk, [])
                for m in matches:
                    merged = dict(m)
                    merged.update({f"right_{c}": arr[i] for c, arr in right_batch.columns.items()})
                    joined_rows.append(merged)
                    joined_offsets.append(right_batch.offsets[i])

            if joined_rows:
                col_keys = list(joined_rows[0].keys())
                col_data = {c: np.array([r[c] for r in joined_rows]) for c in col_keys}
                return RecordBatch(num_rows=len(joined_offsets), offsets=np.array(joined_offsets, dtype=np.int64), columns=col_data)


class TopKOperator(Operator):
    def __init__(self, child: Operator, k: int, sort_col: str, ascending: bool = True):
        self.child = child
        self.k = k
        self.sort_col = sort_col
        self.ascending = ascending
        self._all_rows: List[Dict[str, Any]] = []
        self._emitted = False

    def open(self):
        self.child.open()
        self._all_rows.clear()
        self._emitted = False

    def next_batch(self) -> Optional[RecordBatch]:
        if self._emitted:
            return None

        while True:
            b = self.child.next_batch()
            if b is None:
                break
            vals = b.columns.get(self.sort_col)
            if vals is None:
                continue
            for i in range(b.num_rows):
                row = {c: arr[i] for c, arr in b.columns.items()}
                row["_offset"] = b.offsets[i]
                row["_val"] = vals[i]
                self._all_rows.append(row)

        self._all_rows.sort(key=lambda r: r["_val"], reverse=not self.ascending)
        top = self._all_rows[:self.k]
        self._emitted = True

        if not top:
            return None

        offsets = np.array([r["_offset"] for r in top], dtype=np.int64)
        col_names = [c for c in top[0].keys() if not c.startswith("_")]
        col_data = {c: np.array([r[c] for r in top]) for c in col_names}
        return RecordBatch(num_rows=len(top), offsets=offsets, columns=col_data)


class FilterOperator(Operator):
    """Filters incoming batches based on columnar predicates or callable."""

    def __init__(
        self,
        child: Operator,
        predicates: Optional[List[Tuple[str, str, Any, Optional[Any]]]] = None,
        predicate_fn: Optional[Callable[[Dict[str, Any]], bool]] = None,
    ):
        self.child = child
        self.predicates = predicates or []
        self.predicate_fn = predicate_fn

    def open(self):
        self.child.open()

    def next_batch(self) -> Optional[RecordBatch]:
        while True:
            batch = self.child.next_batch()
            if batch is None:
                return None
            if batch.num_rows == 0:
                continue

            mask = np.ones(batch.num_rows, dtype=np.bool_)
            if self.predicates:
                from akasic.storage.relational.kernels import eval_predicate
                for col_name, op, val, high_val in self.predicates:
                    if col_name in batch.columns:
                        col_data = batch.columns[col_name]
                        col_mask = eval_predicate(col_data, op, val, high_val)
                        mask &= col_mask
                    elif col_name == "_offset":
                        col_mask = eval_predicate(batch.offsets, op, val, high_val)
                        mask &= col_mask

            if self.predicate_fn is not None:
                fn_mask = np.zeros(batch.num_rows, dtype=np.bool_)
                for i in range(batch.num_rows):
                    row = {c: arr[i] for c, arr in batch.columns.items()}
                    row["_offset"] = batch.offsets[i]
                    if self.predicate_fn(row):
                        fn_mask[i] = True
                mask &= fn_mask

            surviving_indices = np.flatnonzero(mask)
            if len(surviving_indices) == 0:
                continue

            filtered_cols = {c: arr[surviving_indices] for c, arr in batch.columns.items()}
            filtered_offsets = batch.offsets[surviving_indices]
            filtered_scores = batch.scores[surviving_indices] if batch.scores is not None else None
            return RecordBatch(
                num_rows=len(surviving_indices),
                offsets=filtered_offsets,
                columns=filtered_cols,
                scores=filtered_scores,
            )


class ProjectOperator(Operator):
    """Projects only requested columns from child operator batches."""

    def __init__(self, child: Operator, columns: List[str]):
        self.child = child
        self.columns = columns

    def open(self):
        self.child.open()

    def next_batch(self) -> Optional[RecordBatch]:
        batch = self.child.next_batch()
        if batch is None:
            return None
        proj_cols = {c: batch.columns[c] for c in self.columns if c in batch.columns}
        return RecordBatch(
            num_rows=batch.num_rows,
            offsets=batch.offsets,
            columns=proj_cols,
            scores=batch.scores,
        )


class AntiJoinOperator(Operator):
    """Anti-join: emits left rows that have no match in right operator on join_key."""

    def __init__(self, left: Operator, right: Operator, join_key: str):
        self.left = left
        self.right = right
        self.join_key = join_key
        self.right_keys: Set[Any] = set()

    def open(self):
        self.left.open()
        self.right.open()
        self.right_keys.clear()
        while True:
            b = self.right.next_batch()
            if b is None:
                break
            keys = b.columns.get(self.join_key)
            if keys is not None:
                self.right_keys.update(keys.tolist())

    def next_batch(self) -> Optional[RecordBatch]:
        while True:
            batch = self.left.next_batch()
            if batch is None:
                return None
            keys = batch.columns.get(self.join_key)
            if keys is None:
                return batch

            mask = np.array([k not in self.right_keys for k in keys], dtype=np.bool_)
            survivors = np.flatnonzero(mask)
            if len(survivors) == 0:
                continue

            cols = {c: arr[survivors] for c, arr in batch.columns.items()}
            offsets = batch.offsets[survivors]
            scores = batch.scores[survivors] if batch.scores is not None else None
            return RecordBatch(
                num_rows=len(survivors),
                offsets=offsets,
                columns=cols,
                scores=scores,
            )


class IntersectOperator(Operator):
    """Set intersection of offsets or join keys between left and right operators."""

    def __init__(self, left: Operator, right: Operator, join_key: Optional[str] = None):
        self.left = left
        self.right = right
        self.join_key = join_key
        self.right_set: Set[Any] = set()

    def open(self):
        self.left.open()
        self.right.open()
        self.right_set.clear()
        while True:
            b = self.right.next_batch()
            if b is None:
                break
            if self.join_key and self.join_key in b.columns:
                self.right_set.update(b.columns[self.join_key].tolist())
            else:
                self.right_set.update(b.offsets.tolist())

    def next_batch(self) -> Optional[RecordBatch]:
        while True:
            batch = self.left.next_batch()
            if batch is None:
                return None
            if self.join_key and self.join_key in batch.columns:
                keys = batch.columns[self.join_key]
                mask = np.array([k in self.right_set for k in keys], dtype=np.bool_)
            else:
                mask = np.array([off in self.right_set for off in batch.offsets], dtype=np.bool_)

            survivors = np.flatnonzero(mask)
            if len(survivors) == 0:
                continue

            cols = {c: arr[survivors] for c, arr in batch.columns.items()}
            offsets = batch.offsets[survivors]
            scores = batch.scores[survivors] if batch.scores is not None else None
            return RecordBatch(
                num_rows=len(survivors),
                offsets=offsets,
                columns=cols,
                scores=scores,
            )


class AggregateOperator(Operator):
    """Vectorized aggregation operator (COUNT, SUM, AVG, MIN, MAX)."""

    def __init__(
        self,
        child: Operator,
        aggregates: Dict[str, str],  # col_name -> "COUNT" | "SUM" | "AVG" | "MIN" | "MAX"
        group_by: Optional[List[str]] = None,
    ):
        self.child = child
        self.aggregates = aggregates
        self.group_by = group_by or []
        self._emitted = False

    def open(self):
        self.child.open()
        self._emitted = False

    def next_batch(self) -> Optional[RecordBatch]:
        if self._emitted:
            return None

        all_rows: List[Dict[str, Any]] = []
        while True:
            b = self.child.next_batch()
            if b is None:
                break
            for i in range(b.num_rows):
                row = {c: arr[i] for c, arr in b.columns.items()}
                row["_offset"] = b.offsets[i]
                all_rows.append(row)

        self._emitted = True
        if not all_rows:
            return None

        # Global aggregation if no group_by
        if not self.group_by:
            result_cols: Dict[str, np.ndarray] = {}
            for col_name, agg_func in self.aggregates.items():
                agg_type = agg_func.upper()
                vals = [r[col_name] for r in all_rows if col_name in r and r[col_name] is not None]
                if not vals and agg_type != "COUNT":
                    res_val = None
                elif agg_type == "COUNT":
                    res_val = len(vals)
                elif agg_type == "SUM":
                    res_val = float(np.sum(vals))
                elif agg_type == "AVG":
                    res_val = float(np.mean(vals))
                elif agg_type == "MIN":
                    res_val = float(np.min(vals))
                elif agg_type == "MAX":
                    res_val = float(np.max(vals))
                else:
                    raise ValueError(f"Unknown aggregate function: {agg_type}")
                result_cols[f"{agg_type.lower()}_{col_name}"] = np.array([res_val])

            return RecordBatch(
                num_rows=1,
                offsets=np.array([0], dtype=np.int64),
                columns=result_cols,
            )

        # Group-by aggregation
        groups: Dict[Tuple[Any, ...], List[Dict[str, Any]]] = {}
        for r in all_rows:
            key = tuple(r.get(g) for g in self.group_by)
            groups.setdefault(key, []).append(r)

        output_rows: List[Dict[str, Any]] = []
        for grp_key, rows in groups.items():
            out_row = {g: grp_key[idx] for idx, g in enumerate(self.group_by)}
            for col_name, agg_func in self.aggregates.items():
                agg_type = agg_func.upper()
                vals = [r[col_name] for r in rows if col_name in r and r[col_name] is not None]
                if not vals and agg_type != "COUNT":
                    res_val = None
                elif agg_type == "COUNT":
                    res_val = len(vals)
                elif agg_type == "SUM":
                    res_val = float(np.sum(vals))
                elif agg_type == "AVG":
                    res_val = float(np.mean(vals))
                elif agg_type == "MIN":
                    res_val = float(np.min(vals))
                elif agg_type == "MAX":
                    res_val = float(np.max(vals))
                else:
                    raise ValueError(f"Unknown aggregate function: {agg_type}")
                out_row[f"{agg_type.lower()}_{col_name}"] = res_val
            output_rows.append(out_row)

        cols = {c: np.array([r[c] for r in output_rows]) for c in output_rows[0].keys()}
        return RecordBatch(
            num_rows=len(output_rows),
            offsets=np.arange(len(output_rows), dtype=np.int64),
            columns=cols,
        )


