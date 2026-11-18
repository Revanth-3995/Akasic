"""
Dynamic Graph Delta Buffer for Akasic-Hybrid.

Buffers newly inserted edges before compaction merge.
Provides unified snapshot-isolated adjacency queries combining static CSR and dynamic delta.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple
import numpy as np

from akasic.storage.graph.csr import CSRGraph

INF_TS = 0x7FFFFFFFFFFFFFFF


@dataclass
class DeltaEdge:
    edge_id: int
    src: int
    dst: int
    props: Dict[str, Any]
    commit_ts: int = 0
    tombstone_ts: int = INF_TS


class EdgeDeltaBuffer:
    def __init__(self):
        self.edges: List[DeltaEdge] = []
        # Index: src -> list of DeltaEdge
        self.fwd_delta: Dict[int, List[DeltaEdge]] = {}
        # Index: dst -> list of DeltaEdge
        self.bwd_delta: Dict[int, List[DeltaEdge]] = {}

    def __len__(self) -> int:
        return len(self.edges)

    def insert_edge(
        self,
        edge_id: int,
        src: int,
        dst: int,
        props: Optional[Dict[str, Any]] = None,
        commit_ts: int = 0,
    ) -> DeltaEdge:
        edge = DeltaEdge(
            edge_id=edge_id,
            src=src,
            dst=dst,
            props=props or {},
            commit_ts=commit_ts,
        )
        self.edges.append(edge)
        self.fwd_delta.setdefault(src, []).append(edge)
        self.bwd_delta.setdefault(dst, []).append(edge)
        return edge

    def out_neighbors(self, csr: CSRGraph, u: int, snapshot_ts: int = INF_TS) -> Tuple[np.ndarray, List[Dict[str, Any]], List[int]]:
        """
        Return outgoing neighbors combining static CSR and dynamic delta under snapshot visibility.
        Returns: (neighbor_nodes_array, edge_props_list, edge_ids_list)
        """
        nbr_nodes: List[int] = []
        nbr_props: List[Dict[str, Any]] = []
        nbr_edge_ids: List[int] = []

        # 1. CSR static edges
        if u < csr.num_nodes:
            start = csr.fwd_indptr[u]
            end = csr.fwd_indptr[u + 1]
            static_nbrs = csr.fwd_indices[start:end]
            static_eids = csr.edge_ids[start:end] if len(csr.edge_ids) > 0 else np.arange(start, end)
            
            for idx, (nbr, e_id) in enumerate(zip(static_nbrs, static_eids)):
                nbr_nodes.append(int(nbr))
                nbr_edge_ids.append(int(e_id))
                p = {}
                pos = start + idx
                for k, arr in csr.edge_properties.items():
                    if pos < len(arr):
                        p[k] = arr[pos]
                nbr_props.append(p)

        # 2. Dynamic delta edges visible under snapshot
        for e in self.fwd_delta.get(u, []):
            if e.commit_ts <= snapshot_ts < e.tombstone_ts:
                nbr_nodes.append(e.dst)
                nbr_edge_ids.append(e.edge_id)
                nbr_props.append(e.props)

        return np.array(nbr_nodes, dtype=np.int64), nbr_props, nbr_edge_ids

    def merge_into_csr(self, csr: CSRGraph) -> CSRGraph:
        """Merge all surviving delta edges into a new consolidated CSRGraph."""
        all_edges: List[Tuple[int, int, int, Dict[str, Any]]] = []

        # 1. Extract static CSR edges
        for u in range(csr.num_nodes):
            start = csr.fwd_indptr[u]
            end = csr.fwd_indptr[u + 1]
            for idx, v in enumerate(csr.fwd_indices[start:end]):
                pos = start + idx
                e_id = int(csr.edge_ids[pos]) if len(csr.edge_ids) > pos else pos
                p = {k: arr[pos] for k, arr in csr.edge_properties.items() if pos < len(arr)}
                all_edges.append((u, int(v), e_id, p))

        # 2. Add delta edges
        max_node = csr.num_nodes - 1
        for e in self.edges:
            if e.tombstone_ts == INF_TS:
                all_edges.append((e.src, e.dst, e.edge_id, e.props))
                max_node = max(max_node, e.src, e.dst)

        new_num_nodes = max_node + 1 if max_node >= 0 else 0
        new_csr = CSRGraph.from_edges(new_num_nodes, all_edges)
        # Clear merged delta buffer
        self.edges.clear()
        self.fwd_delta.clear()
        self.bwd_delta.clear()
        return new_csr

