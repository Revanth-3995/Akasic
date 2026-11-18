import pytest
import numpy as np

from akasic.storage.graph.csr import CSRGraph
from akasic.storage.graph.delta import EdgeDeltaBuffer
from akasic.storage.graph.traversal import bfs_k_hop, dijkstra_shortest_path, is_connected


def test_bfs_k_hop():
    # 0 -> 1 -> 2 -> 3
    edges = [
        (0, 1, 1, {}),
        (1, 2, 2, {}),
        (2, 3, 3, {}),
    ]
    csr = CSRGraph.from_edges(num_nodes=4, edges=edges)

    # 1 hop from 0
    hops_1 = bfs_k_hop(csr, delta=None, start_nodes=[0], max_hops=1)
    assert hops_1 == {0: 0, 1: 1}

    # 2 hops from 0
    hops_2 = bfs_k_hop(csr, delta=None, start_nodes=[0], max_hops=2)
    assert hops_2 == {0: 0, 1: 1, 2: 2}

    # Valid node filter: only node 2 is valid
    hops_filtered = bfs_k_hop(csr, delta=None, start_nodes=[0], max_hops=3, valid_node_offsets={0, 2})
    assert 1 not in hops_filtered


def test_dijkstra_shortest_path():
    # Diamond graph:
    # 0 -> 1 (weight 10), 1 -> 3 (weight 10) => total 20
    # 0 -> 2 (weight 5), 2 -> 3 (weight 7) => total 12
    edges = [
        (0, 1, 10, {"length_m": 10.0}),
        (1, 3, 11, {"length_m": 10.0}),
        (0, 2, 20, {"length_m": 5.0}),
        (2, 3, 21, {"length_m": 7.0}),
    ]
    csr = CSRGraph.from_edges(num_nodes=4, edges=edges)

    cost, path_nodes, path_edges = dijkstra_shortest_path(csr, delta=None, src=0, dst=3, weight_prop="length_m")
    assert cost == 12.0
    assert path_nodes == [0, 2, 3]
    assert path_edges == [20, 21]

    # Reachability
    assert is_connected(csr, delta=None, src=0, dst=3) is True
    assert is_connected(csr, delta=None, src=3, dst=0) is False

