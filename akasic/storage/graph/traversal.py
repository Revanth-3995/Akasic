"""
Graph Traversal Algorithms for Akasic-Hybrid.

Implements:
- Bounded k-hop BFS with bitmask predicate pushdown
- Dijkstra shortest path with edge property weighting (length_m, travel time)
- Reachability testing and path reconstruction
"""

from __future__ import annotations

import heapq
from collections import deque
from collections.abc import Callable
from typing import Any

import numpy as np

from akasic.storage.graph.csr import CSRGraph
from akasic.storage.graph.delta import INF_TS, EdgeDeltaBuffer


def bfs_k_hop(
    csr: CSRGraph,
    delta: EdgeDeltaBuffer | None,
    start_nodes: list[int],
    max_hops: int = 2,
    valid_node_offsets: set[int] | None = None,
    edge_predicate: Callable[[dict[str, Any]], bool] | None = None,
    snapshot_ts: int = INF_TS,
    reader_txn_id: int = 0,
) -> dict[int, int]:
    """
    Bounded k-hop BFS traversal.
    Returns mapping: reachable_node_offset -> min_distance_in_hops.
    Supports:
    - valid_node_offsets: filter on target node validity
    - edge_predicate: inline filter on edge properties
    """
    visited: dict[int, int] = {}
    queue: deque[tuple[int, int]] = deque()

    for s in start_nodes:
        visited[s] = 0
        queue.append((s, 0))

    while queue:
        curr, hops = queue.popleft()
        if hops >= max_hops:
            continue

        if delta is not None:
            nbrs, props_list, _ = delta.out_neighbors(csr, curr, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id)
        else:
            nbrs = csr.out_neighbors(curr)
            props_list = [{k: arr[csr.fwd_indptr[curr] + i] for k, arr in csr.edge_properties.items()} for i in range(len(nbrs))]

        for idx, nbr in enumerate(nbrs):
            nbr = int(nbr)
            props = props_list[idx] if idx < len(props_list) else {}

            if edge_predicate is not None and not edge_predicate(props):
                continue

            if valid_node_offsets is not None and nbr not in valid_node_offsets:
                continue

            if nbr not in visited or hops + 1 < visited[nbr]:
                visited[nbr] = hops + 1
                queue.append((nbr, hops + 1))

    return visited


def dijkstra_shortest_path(
    csr: CSRGraph,
    delta: EdgeDeltaBuffer | None,
    src: int,
    dst: int,
    weight_prop: str = "length_m",
    snapshot_ts: int = INF_TS,
    reader_txn_id: int = 0,
) -> tuple[float, list[int], list[int]]:
    """
    Dijkstra shortest path between src and dst.
    Returns: (total_weight, path_nodes, path_edge_ids).
    If unreachable, returns (float('inf'), [], []).
    """
    if src == dst:
        return 0.0, [src], []

    # Priority queue: (dist, current_node)
    pq: list[tuple[float, int]] = [(0.0, src)]
    dists: dict[int, float] = {src: 0.0}
    parent_node: dict[int, int] = {}
    parent_edge: dict[int, int] = {}

    while pq:
        curr_d, u = heapq.heappop(pq)
        if curr_d > dists.get(u, float("inf")):
            continue

        if u == dst:
            break

        if delta is not None:
            nbrs, props_list, eids = delta.out_neighbors(csr, u, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id)
        else:
            nbrs = csr.out_neighbors(u)
            eids = csr.edge_ids[csr.fwd_indptr[u]:csr.fwd_indptr[u + 1]] if len(csr.edge_ids) > 0 else np.arange(len(nbrs))
            props_list = [{k: arr[csr.fwd_indptr[u] + i] for k, arr in csr.edge_properties.items()} for i in range(len(nbrs))]

        for idx, nbr in enumerate(nbrs):
            nbr = int(nbr)
            e_id = int(eids[idx]) if idx < len(eids) else idx
            props = props_list[idx] if idx < len(props_list) else {}
            weight = float(props.get(weight_prop, 1.0))
            if weight < 0:
                weight = 1.0

            cand_d = curr_d + weight
            if cand_d < dists.get(nbr, float("inf")):
                dists[nbr] = cand_d
                parent_node[nbr] = u
                parent_edge[nbr] = e_id
                heapq.heappush(pq, (cand_d, nbr))

    if dst not in dists:
        return float("inf"), [], []

    # Reconstruct path
    curr = dst
    path_nodes = [curr]
    path_edges = []
    while curr in parent_node:
        path_edges.append(parent_edge[curr])
        curr = parent_node[curr]
        path_nodes.append(curr)

    path_nodes.reverse()
    path_edges.reverse()
    return dists[dst], path_nodes, path_edges


def is_connected(
    csr: CSRGraph,
    delta: EdgeDeltaBuffer | None,
    src: int,
    dst: int,
    max_hops: int = 15,
    snapshot_ts: int = INF_TS,
    reader_txn_id: int = 0,
) -> bool:
    """Return True if path exists between src and dst within max_hops."""
    hops = bfs_k_hop(csr, delta, [src], max_hops=max_hops, snapshot_ts=snapshot_ts, reader_txn_id=reader_txn_id)
    return dst in hops

