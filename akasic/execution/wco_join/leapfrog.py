"""
Worst-Case Optimal (WCO) Leapfrog Triejoin for Akasic-Hybrid.

Implements Leapfrog Triejoin over sorted adjacency lists to achieve the
Asymptotically Optimal (AGM) bound for cyclic and multi-way graph patterns
(e.g., triangles, 4-cycles, cliques).
"""

from __future__ import annotations
from typing import Any, Callable, Dict, Iterator, List, Optional, Set, Tuple
import numpy as np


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


def leapfrog_intersect(iterators: List[LeapfrogArrayIterator]) -> List[int]:
    """
    Intersect k sorted iterators in worst-case optimal time.
    Advances iterators using leapfrog seeking.
    """
    if not iterators or any(it.at_end() for it in iterators):
        return []

    results: List[int] = []
    k = len(iterators)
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
    adj_out: Dict[int, np.ndarray],
    nodes: Optional[List[int]] = None,
) -> List[Tuple[int, int, int]]:
    """
    Find all directed triangles (u, v, w) where (u->v, v->w, u->w) using WCO join.
    Runs in O(|E|^{3/2}) time.
    """
    triangles: List[Tuple[int, int, int]] = []
    all_nodes = nodes if nodes is not None else sorted(adj_out.keys())

    for u in all_nodes:
        u_nbrs = adj_out.get(u, np.empty(0, dtype=np.int64))
        for v in u_nbrs:
            v = int(v)
            v_nbrs = adj_out.get(v, np.empty(0, dtype=np.int64))
            # Leapfrog intersection of u's neighbors and v's neighbors
            it_u = LeapfrogArrayIterator(u_nbrs)
            it_v = LeapfrogArrayIterator(v_nbrs)
            common_w = leapfrog_intersect([it_u, it_v])
            for w in common_w:
                triangles.append((u, v, int(w)))

    return triangles


def find_triangles_naive(
    adj_out: Dict[int, Set[int]],
    nodes: Optional[List[int]] = None,
) -> List[Tuple[int, int, int]]:
    """Naive reference nested-loop implementation for property test validation."""
    triangles = []
    all_nodes = nodes if nodes is not None else list(adj_out.keys())
    for u in all_nodes:
        for v in adj_out.get(u, set()):
            for w in adj_out.get(v, set()):
                if w in adj_out.get(u, set()):
                    triangles.append((u, v, w))
    return sorted(triangles)

