"""
Dynamic Graph Delta Buffer for Akasic-Hybrid.

Buffers newly inserted edges before compaction merge.
Provides unified snapshot-isolated adjacency queries combining static CSR and dynamic delta.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from akasic.storage.graph.csr import CSRGraph

INF_TS = 0x7FFFFFFFFFFFFFFF


@dataclass
class DeltaEdge:
    edge_id: int
    src: int
    dst: int
    props: dict[str, Any]
    commit_ts: int = 0
    tombstone_ts: int = INF_TS
    owner_txn_id: int = 0
    tombstone_txn_id: int = 0


class EdgeDeltaBuffer:
    def __init__(self):
        self.edges: list[DeltaEdge] = []
        # Index: src -> list of DeltaEdge
        self.fwd_delta: dict[int, list[DeltaEdge]] = {}
        # Index: dst -> list of DeltaEdge
        self.bwd_delta: dict[int, list[DeltaEdge]] = {}
        # Tombstones for static CSR edges: edge_id -> (tombstone_ts, tombstone_txn_id)
        self.csr_tombstones: dict[int, tuple[int, int]] = {}

    def __len__(self) -> int:
        return len(self.edges)

    def insert_edge(
        self,
        edge_id: int,
        src: int,
        dst: int,
        props: dict[str, Any] | None = None,
        commit_ts: int = 0,
        owner_txn_id: int = 0,
    ) -> DeltaEdge:
        edge = DeltaEdge(
            edge_id=edge_id,
            src=src,
            dst=dst,
            props=props or {},
            commit_ts=commit_ts,
            owner_txn_id=owner_txn_id,
        )
        self.edges.append(edge)
        self.fwd_delta.setdefault(src, []).append(edge)
        self.bwd_delta.setdefault(dst, []).append(edge)
        return edge

    @staticmethod
    def _is_csr_edge_tombstoned(
        t_info: tuple[int, int] | None,
        snapshot_ts: int,
        reader_txn_id: int,
    ) -> bool:
        if t_info is None:
            return False
        t_ts, t_txn = t_info
        if t_txn != 0:
            return reader_txn_id != 0 and t_txn == reader_txn_id
        if snapshot_ts == INF_TS:
            return t_ts != INF_TS
        return snapshot_ts >= t_ts

    @staticmethod
    def is_edge_visible(
        e: DeltaEdge,
        snapshot_ts: int = INF_TS,
        reader_txn_id: int = 0,
    ) -> bool:
        if e.owner_txn_id != 0:
            if reader_txn_id == 0 or e.owner_txn_id != reader_txn_id:
                return False
        elif snapshot_ts != INF_TS and e.commit_ts > snapshot_ts:
            return False

        if e.tombstone_txn_id != 0:
            if reader_txn_id != 0 and e.tombstone_txn_id == reader_txn_id:
                return False
            return True
        if e.tombstone_ts == INF_TS:
            return True
        if snapshot_ts == INF_TS:
            return False
        return snapshot_ts < e.tombstone_ts

    def out_neighbors(
        self,
        csr: CSRGraph,
        u: int,
        snapshot_ts: int = INF_TS,
        reader_txn_id: int = 0,
    ) -> tuple[np.ndarray, list[dict[str, Any]], list[int]]:
        """
        Return outgoing neighbors combining static CSR and dynamic delta under snapshot visibility.
        Returns: (neighbor_nodes_array, edge_props_list, edge_ids_list)
        """
        nbr_nodes: list[int] = []
        nbr_props: list[dict[str, Any]] = []
        nbr_edge_ids: list[int] = []

        # 1. CSR static edges
        if u < csr.num_nodes:
            start = csr.fwd_indptr[u]
            end = csr.fwd_indptr[u + 1]
            static_nbrs = csr.fwd_indices[start:end]
            static_eids = csr.edge_ids[start:end] if len(csr.edge_ids) > 0 else np.arange(start, end)
            
            for idx, (nbr, e_id) in enumerate(zip(static_nbrs, static_eids)):
                eid_int = int(e_id)
                if self._is_csr_edge_tombstoned(self.csr_tombstones.get(eid_int), snapshot_ts, reader_txn_id):
                    continue
                nbr_nodes.append(int(nbr))
                nbr_edge_ids.append(eid_int)
                p = {}
                pos = start + idx
                for k, arr in csr.edge_properties.items():
                    if pos < len(arr):
                        p[k] = arr[pos]
                nbr_props.append(p)

        # 2. Dynamic delta edges visible under snapshot
        for e in self.fwd_delta.get(u, []):
            if self.is_edge_visible(e, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id):
                nbr_nodes.append(e.dst)
                nbr_edge_ids.append(e.edge_id)
                nbr_props.append(e.props)

        return np.array(nbr_nodes, dtype=np.int64), nbr_props, nbr_edge_ids

    def tombstone_edge(self, edge_id: int, tombstone_ts: int, tombstone_txn_id: int = 0) -> bool:
        """Mark a delta or CSR edge as deleted at tombstone_ts / tombstone_txn_id."""
        found = False
        for e in self.edges:
            if e.edge_id == edge_id and e.tombstone_ts == INF_TS and e.tombstone_txn_id == 0:
                if tombstone_txn_id != 0:
                    e.tombstone_txn_id = tombstone_txn_id
                else:
                    e.tombstone_ts = tombstone_ts
                found = True
        if not found:
            self.csr_tombstones[edge_id] = (
                INF_TS if tombstone_txn_id != 0 else tombstone_ts,
                tombstone_txn_id,
            )
            found = True
        return found

    def unmark_tombstone(self, edge_id: int, expected_txn_id: int = 0) -> bool:
        """Restore a tombstoned delta or CSR edge on rollback."""
        restored = False
        for e in self.edges:
            if e.edge_id == edge_id and (expected_txn_id == 0 or e.tombstone_txn_id == expected_txn_id):
                e.tombstone_ts = INF_TS
                e.tombstone_txn_id = 0
                restored = True
        if edge_id in self.csr_tombstones:
            _, t_txn = self.csr_tombstones[edge_id]
            if expected_txn_id == 0 or t_txn == expected_txn_id:
                del self.csr_tombstones[edge_id]
                restored = True
        return restored

    def publish_txn(self, txn_id: int, commit_ts: int) -> None:
        """Publish all uncommitted inserts and deletes owned by txn_id at commit_ts."""
        for e in self.edges:
            if e.owner_txn_id == txn_id:
                e.commit_ts = commit_ts
                e.owner_txn_id = 0
            if e.tombstone_txn_id == txn_id:
                e.tombstone_ts = commit_ts
                e.tombstone_txn_id = 0
        for eid, (t_ts, t_txn) in list(self.csr_tombstones.items()):
            if t_txn == txn_id:
                self.csr_tombstones[eid] = (commit_ts, 0)

    def abort_txn(self, txn_id: int) -> None:
        """Discard uncommitted inserts and restore uncommitted deletes owned by txn_id."""
        surviving: list[DeltaEdge] = []
        for e in self.edges:
            if e.owner_txn_id == txn_id:
                continue
            if e.tombstone_txn_id == txn_id:
                e.tombstone_txn_id = 0
                e.tombstone_ts = INF_TS
            surviving.append(e)
        if len(surviving) != len(self.edges):
            self.edges = surviving
            self.fwd_delta.clear()
            self.bwd_delta.clear()
            for e in self.edges:
                self.fwd_delta.setdefault(e.src, []).append(e)
                self.bwd_delta.setdefault(e.dst, []).append(e)
        for eid, (t_ts, t_txn) in list(self.csr_tombstones.items()):
            if t_txn == txn_id:
                del self.csr_tombstones[eid]

    def has_outgoing_edges(
        self,
        csr: CSRGraph,
        node_id: int,
        snapshot_ts: int = INF_TS,
        reader_txn_id: int = 0,
    ) -> bool:
        """Check whether any visible outgoing edge originates at node_id."""
        nbrs, _, _ = self.out_neighbors(csr, node_id, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id)
        return len(nbrs) > 0

    def has_incoming_edges(
        self,
        csr: CSRGraph,
        node_id: int,
        snapshot_ts: int = INF_TS,
        reader_txn_id: int = 0,
    ) -> bool:
        """Check whether any visible incoming edge targets node_id."""
        for e in self.bwd_delta.get(node_id, []):
            if self.is_edge_visible(e, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id):
                return True
        if node_id < csr.num_nodes and hasattr(csr, "bwd_indptr") and len(csr.bwd_indptr) > node_id + 1:
            b_start = csr.bwd_indptr[node_id]
            b_end = csr.bwd_indptr[node_id + 1]
            if b_end > b_start:
                b_srcs = csr.bwd_indices[b_start:b_end]
                for u in b_srcs:
                    u_int = int(u)
                    f_start = csr.fwd_indptr[u_int]
                    f_end = csr.fwd_indptr[u_int + 1]
                    static_eids = csr.edge_ids[f_start:f_end] if len(csr.edge_ids) > 0 else np.arange(f_start, f_end)
                    for idx, dst_v in enumerate(csr.fwd_indices[f_start:f_end]):
                        if int(dst_v) == node_id:
                            eid_int = int(static_eids[idx])
                            if not self._is_csr_edge_tombstoned(self.csr_tombstones.get(eid_int), snapshot_ts, reader_txn_id):
                                return True
        return False

    def has_incident_edges(
        self,
        csr: CSRGraph,
        node_id: int,
        snapshot_ts: int = INF_TS,
        reader_txn_id: int = 0,
    ) -> bool:
        """Check whether any visible outgoing or incoming edge touches node_id."""
        return self.has_outgoing_edges(
            csr, node_id, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id
        ) or self.has_incoming_edges(
            csr, node_id, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id
        )

    def snapshot_csr(
        self,
        csr: CSRGraph,
        snapshot_ts: int = INF_TS,
        reader_txn_id: int = 0,
    ) -> CSRGraph:
        """Build a non-destructive snapshot CSRGraph view without mutating delta."""
        all_edges: list[tuple[int, int, int, dict[str, Any]]] = []
        max_node = csr.num_nodes - 1
        for u in range(csr.num_nodes):
            start = csr.fwd_indptr[u]
            end = csr.fwd_indptr[u + 1]
            static_eids = csr.edge_ids[start:end] if len(csr.edge_ids) > 0 else np.arange(start, end)
            for idx, v in enumerate(csr.fwd_indices[start:end]):
                pos = start + idx
                e_id = int(static_eids[idx]) if idx < len(static_eids) else pos
                if self._is_csr_edge_tombstoned(self.csr_tombstones.get(e_id), snapshot_ts, reader_txn_id):
                    continue
                p = {k: arr[pos] for k, arr in csr.edge_properties.items() if pos < len(arr)}
                all_edges.append((u, int(v), e_id, p))
        for e in self.edges:
            if self.is_edge_visible(e, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id):
                all_edges.append((e.src, e.dst, e.edge_id, e.props))
                max_node = max(max_node, e.src, e.dst)
        new_num_nodes = max_node + 1 if max_node >= 0 else 0
        return CSRGraph.from_edges(new_num_nodes, all_edges)

    def merge_into_csr(self, csr: CSRGraph) -> CSRGraph:
        """Merge all committed surviving delta edges into a new consolidated CSRGraph."""
        all_edges: list[tuple[int, int, int, dict[str, Any]]] = []

        # 1. Extract static CSR edges excluding committed tombstones
        for u in range(csr.num_nodes):
            start = csr.fwd_indptr[u]
            end = csr.fwd_indptr[u + 1]
            static_eids = csr.edge_ids[start:end] if len(csr.edge_ids) > 0 else np.arange(start, end)
            for idx, v in enumerate(csr.fwd_indices[start:end]):
                pos = start + idx
                e_id = int(static_eids[idx]) if idx < len(static_eids) else pos
                t_info = self.csr_tombstones.get(e_id)
                if t_info is not None and t_info[1] == 0 and t_info[0] != INF_TS:
                    continue
                p = {k: arr[pos] for k, arr in csr.edge_properties.items() if pos < len(arr)}
                all_edges.append((u, int(v), e_id, p))

        # 2. Add committed surviving delta edges; retain uncommitted/pending edges
        max_node = csr.num_nodes - 1
        retained: list[DeltaEdge] = []
        for e in self.edges:
            if e.owner_txn_id != 0 or e.tombstone_txn_id != 0:
                retained.append(e)
            elif e.tombstone_ts == INF_TS:
                all_edges.append((e.src, e.dst, e.edge_id, e.props))
                max_node = max(max_node, e.src, e.dst)

        new_num_nodes = max_node + 1 if max_node >= 0 else 0
        new_csr = CSRGraph.from_edges(new_num_nodes, all_edges)
        self.edges = retained
        self.fwd_delta.clear()
        self.bwd_delta.clear()
        for e in self.edges:
            self.fwd_delta.setdefault(e.src, []).append(e)
            self.bwd_delta.setdefault(e.dst, []).append(e)
        self.csr_tombstones = {k: v for k, v in self.csr_tombstones.items() if v[1] != 0}
        return new_csr

