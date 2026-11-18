import pytest
import numpy as np

from akasic.storage.graph.csr import CSRGraph
from akasic.storage.graph.delta import EdgeDeltaBuffer


def test_csr_build_and_neighbors():
    # Graph:
    # 0 -> 1, 0 -> 2
    # 1 -> 2
    # 2 -> 0
    edges = [
        (0, 1, 101, {"length_m": 500.0, "speed_limit_kmh": 60}),
        (0, 2, 102, {"length_m": 800.0, "speed_limit_kmh": 40}),
        (1, 2, 103, {"length_m": 300.0, "speed_limit_kmh": 50}),
        (2, 0, 104, {"length_m": 800.0, "speed_limit_kmh": 40}),
    ]
    csr = CSRGraph.from_edges(num_nodes=3, edges=edges)

    assert csr.out_degree(0) == 2
    assert csr.out_degree(1) == 1
    assert csr.out_degree(2) == 1

    np.testing.assert_array_equal(csr.out_neighbors(0), [1, 2])
    np.testing.assert_array_equal(csr.out_neighbors(1), [2])
    np.testing.assert_array_equal(csr.in_neighbors(2), [0, 1])

    assert csr.get_edge_property("length_m", 0, 1) == 500.0
    assert csr.get_edge_property("speed_limit_kmh", 1, 2) == 50


def test_edge_delta_buffer_and_merge():
    # Base CSR
    edges = [(0, 1, 1, {"length_m": 100.0})]
    csr = CSRGraph.from_edges(num_nodes=3, edges=edges)

    delta = EdgeDeltaBuffer()
    # Insert dynamic edge: 1 -> 2 at ts=200
    delta.insert_edge(edge_id=2, src=1, dst=2, props={"length_m": 150.0}, commit_ts=200)

    # Query at ts=150 (before delta commit) -> edge 1 -> 2 not visible
    nbrs_150, _, _ = delta.out_neighbors(csr, 1, snapshot_ts=150)
    assert len(nbrs_150) == 0

    # Query at ts=250 -> visible
    nbrs_250, props_250, _ = delta.out_neighbors(csr, 1, snapshot_ts=250)
    assert len(nbrs_250) == 1
    assert nbrs_250[0] == 2
    assert props_250[0]["length_m"] == 150.0

    # Merge into CSR
    merged_csr = delta.merge_into_csr(csr)
    assert merged_csr.out_degree(0) == 1
    assert merged_csr.out_degree(1) == 1
    np.testing.assert_array_equal(merged_csr.out_neighbors(1), [2])
    assert len(delta) == 0

