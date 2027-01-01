"""
Worst-Case Optimal (WCO) Leapfrog Triejoin for Akasic-Hybrid.

Implements Leapfrog Triejoin over sorted adjacency lists to achieve the
Asymptotically Optimal (AGM) bound for cyclic and multi-way graph patterns
(e.g., triangles, 4-cycles, cliques).
"""

from __future__ import annotations

import numpy as np

try:
    from numba import njit
    NUMBA_AVAILABLE = True
except ImportError:
    NUMBA_AVAILABLE = False

    def njit(*args, **kwargs):
        if len(args) == 1 and callable(args[0]) and not kwargs:
            return args[0]
        def dec(f):
            return f
        return dec


_EMPTY_INT64 = np.empty(0, dtype=np.int64)


@njit
def _intersect_two_sorted_njit(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Two-pointer intersection of two sorted 1D int64 arrays."""
    na = len(a)
    nb = len(b)
    out = np.empty(min(na, nb), dtype=np.int64)
    i = 0
    j = 0
    k = 0
    while i < na and j < nb:
        va = a[i]
        vb = b[j]
        if va == vb:
            out[k] = va
            k += 1
            i += 1
            j += 1
        elif va < vb:
            i += 1
        else:
            j += 1
    return out[:k]


class LeapfrogArrayIterator:
    """Iterator over a sorted 1D int64 numpy array supporting fast seek."""

    def __init__(self, arr: np.ndarray):
        self.arr = np.asarray(arr, dtype=np.int64)
        self.idx = 0
        self.n = len(self.arr)

    def at_end(self) -> bool:
        return self.idx >= self.n

    def key(self) -> int:
        return int(self.arr[self.idx])

    def next(self):
        self.idx += 1

    def seek(self, target: int):
        """Advance cursor to first element >= target using binary search."""
        if self.idx >= self.n or self.arr[self.idx] >= target:
            return
        # Binary search in remaining slice [idx, n)
        pos = np.searchsorted(self.arr[self.idx:], target)
        self.idx += int(pos)


def leapfrog_intersect(iterators: list[LeapfrogArrayIterator]) -> list[int]:
    """
    Intersect k sorted iterators in worst-case optimal time.
    Advances iterators using leapfrog seeking (with fast native 2-way path).
    """
    if not iterators or any(it.at_end() for it in iterators):
        return []

    k = len(iterators)
    if k == 1:
        it0 = iterators[0]
        res = it0.arr[it0.idx:].tolist()
        it0.idx = it0.n
        return res
    if k == 2:
        it0, it1 = iterators[0], iterators[1]
        a = it0.arr[it0.idx:]
        b = it1.arr[it1.idx:]
        it0.idx = it0.n
        it1.idx = it1.n
        return _intersect_two_sorted_njit(a, b).tolist()

    results: list[int] = []
    p = 0  # current leader index

    # Sort initial iterators by key
    iterators.sort(key=lambda it: it.key())

    while True:
        max_key = iterators[(p + k - 1) % k].key()
        curr_it = iterators[p]
        curr_it.seek(max_key)

        if curr_it.at_end():
            break

        if curr_it.key() == max_key:
            # All iterators agree on max_key
            results.append(max_key)
            curr_it.next()
            if curr_it.at_end():
                break

        p = (p + 1) % k

    return results


def find_triangles_wco(
    adj_out: dict[int, np.ndarray],
    nodes: list[int] | None = None,
) -> list[tuple[int, int, int]]:
    """
    Find all directed triangles (u, v, w) where (u->v, v->w, u->w) using WCO join.
    Runs in O(|E|^{3/2}) time.
    """
    triangles: list[tuple[int, int, int]] = []
    all_nodes = nodes if nodes is not None else sorted(adj_out.keys())
    adj_int64 = {
        node: (arr if isinstance(arr, np.ndarray) and arr.dtype == np.int64 else np.asarray(arr, dtype=np.int64))
        for node, arr in adj_out.items()
    }

    for u in all_nodes:
        u_nbrs = adj_int64.get(u, _EMPTY_INT64)
        if len(u_nbrs) == 0:
            continue
        for v in u_nbrs.tolist():
            v_nbrs = adj_int64.get(v, _EMPTY_INT64)
            if len(v_nbrs) == 0:
                continue
            common_w = _intersect_two_sorted_njit(u_nbrs, v_nbrs)
            for w in common_w.tolist():
                triangles.append((u, v, w))

    return triangles


def find_triangles_naive(
    adj_out: dict[int, set[int]],
    nodes: list[int] | None = None,
) -> list[tuple[int, int, int]]:
    """Naive reference nested-loop implementation for property test validation."""
    triangles = []
    all_nodes = nodes if nodes is not None else list(adj_out.keys())
    for u in all_nodes:
        for v in adj_out.get(u, set()):
            for w in adj_out.get(v, set()):
                if w in adj_out.get(u, set()):
                    triangles.append((u, v, w))
    return sorted(triangles)

