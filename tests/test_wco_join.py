import pytest
import numpy as np
from hypothesis import given, strategies as st, settings

from akasic.execution.wco_join.leapfrog import (
    LeapfrogArrayIterator,
    leapfrog_intersect,
    find_triangles_wco,
    find_triangles_naive,
)


def test_leapfrog_array_iterator_and_intersect():
    a1 = np.array([1, 5, 10, 15, 20, 25], dtype=np.int64)
    a2 = np.array([5, 12, 15, 30], dtype=np.int64)
    a3 = np.array([2, 5, 9, 15, 18], dtype=np.int64)

    it1 = LeapfrogArrayIterator(a1)
    it2 = LeapfrogArrayIterator(a2)
    it3 = LeapfrogArrayIterator(a3)

    common = leapfrog_intersect([it1, it2, it3])
    assert common == [5, 15]


def test_find_triangles_wco_vs_naive_fixed():
    # Construct graph with triangles (0, 1, 2) and (1, 2, 3)
    edges = [
        (0, 1), (1, 2), (0, 2),
        (1, 3), (2, 3),
        (3, 0),
    ]
    adj_out_np = {}
    adj_out_set = {}
    for u, v in edges:
        adj_out_set.setdefault(u, set()).add(v)
    for u in adj_out_set:
        adj_out_np[u] = np.array(sorted(adj_out_set[u]), dtype=np.int64)

    wco_triangles = sorted(find_triangles_wco(adj_out_np))
    naive_triangles = sorted(find_triangles_naive(adj_out_set))

    assert wco_triangles == naive_triangles
    assert (0, 1, 2) in wco_triangles
    assert (1, 2, 3) in wco_triangles


@settings(max_examples=25, deadline=None)
@given(st.random_module())
def test_find_triangles_property(random_mod):
    """Property test comparing WCO leapfrog triejoin against naive join on random graphs."""
    np.random.seed(42)
    num_nodes = 8
    # Random adjacency with density ~0.35
    adj_matrix = np.random.rand(num_nodes, num_nodes) < 0.35
    np.fill_diagonal(adj_matrix, False)

    adj_out_np = {}
    adj_out_set = {}
    for u in range(num_nodes):
        nbrs = np.flatnonzero(adj_matrix[u])
        adj_out_np[u] = np.array(nbrs, dtype=np.int64)
        adj_out_set[u] = set(int(x) for x in nbrs)

    wco_res = sorted(find_triangles_wco(adj_out_np))
    naive_res = sorted(find_triangles_naive(adj_out_set))

    assert wco_res == naive_res

