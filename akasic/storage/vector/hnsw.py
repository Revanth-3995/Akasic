"""
Native Hierarchical Navigable Small World (HNSW) Index for Akasic-Hybrid.

Implements from scratch:
- Exponential layer assignment: level ~ -log(unif) * mL
- Multi-layer greedy descent (layers L..1)
- Bottom-layer beam search with dynamic candidate priority queue
- Heuristic neighbor pruning with M and M0=2*M limits
- Integrated distance calculation counting for cost profiling
- Inline predicate filtering via valid-ID bitsets or filter functions
- Strategy C local navigation heuristics (one-hop-s, blind 2-hop, directed)
"""

from __future__ import annotations
import heapq
import math
import random
from typing import Callable, Dict, List, Optional, Set, Tuple, Union
import numpy as np

from akasic.storage.vector.distance import compute_distance


class HNSWIndex:
    def __init__(
        self,
        dim: int,
        metric: str = "cosine",
        M: int = 16,
        ef_construction: int = 100,
        random_seed: int = 42,
    ):
        self.dim = dim
        self.metric = metric.lower()
        self.M = M
        self.M0 = 2 * M
        self.ef_construction = ef_construction
        self.mL = 1.0 / math.log(M)
        self.rng = random.Random(random_seed)

        # Storage
        self.vectors: List[np.ndarray] = []
        # graph[layer][node_id] -> list of neighbor node_ids
        self.graph: List[Dict[int, List[int]]] = []
        self.node_levels: List[int] = []
        self.enter_node: Optional[int] = None
        self.max_level: int = -1

        # Global entity mapping: node_id -> entity_offset
        self.node_to_offset: List[int] = []
        self.offset_to_node: Dict[int, int] = {}

        # Telemetry stats
        self.distance_computations: int = 0
        self.nodes_visited: int = 0

    def __len__(self) -> int:
        return len(self.vectors)

    def _get_random_level(self) -> int:
        r = self.rng.random()
        while r == 0.0:
            r = self.rng.random()
        return int(-math.log(r) * self.mL)

    def _dist(self, u: np.ndarray, v: np.ndarray) -> float:
        self.distance_computations += 1
        return compute_distance(u, v, self.metric)

    def insert(self, vector: np.ndarray, entity_offset: int) -> int:
        """Insert a vector linked to a 48-bit entity offset."""
        v = np.asarray(vector, dtype=np.float32)
        if len(v) != self.dim:
            raise ValueError(f"Vector dim {len(v)} does not match index dim {self.dim}")

        node_id = len(self.vectors)
        self.vectors.append(v)
        self.node_to_offset.append(entity_offset)
        self.offset_to_node[entity_offset] = node_id

        target_level = self._get_random_level()
        self.node_levels.append(target_level)

        # Ensure layers exist in graph
        while len(self.graph) <= target_level:
            self.graph.append({})

        if self.enter_node is None:
            self.enter_node = node_id
            self.max_level = target_level
            for lc in range(target_level + 1):
                self.graph[lc][node_id] = []
            return node_id

        curr_ep = self.enter_node
        curr_dist = self._dist(v, self.vectors[curr_ep])

        # 1. Greedy descent from top layer down to target_level + 1
        for lc in range(self.max_level, target_level, -1):
            changed = True
            while changed:
                changed = False
                neighbors = self.graph[lc].get(curr_ep, [])
                for nbr in neighbors:
                    d = self._dist(v, self.vectors[nbr])
                    if d < curr_dist:
                        curr_dist = d
                        curr_ep = nbr
                        changed = True

        # 2. Search and connect for layers min(max_level, target_level) down to 0
        ep_list = [curr_ep]
        for lc in range(min(self.max_level, target_level), -1, -1):
            candidates = self._search_layer(v, ep_list, ef=self.ef_construction, layer=lc)
            # Select neighbors
            m_max = self.M0 if lc == 0 else self.M
            neighbors = self._select_neighbors(candidates, m_max)
            self.graph[lc][node_id] = neighbors

            # Add reverse connections
            for nbr in neighbors:
                nbr_links = self.graph[lc].setdefault(nbr, [])
                nbr_links.append(node_id)
                if len(nbr_links) > m_max:
                    # Shrink neighbor list
                    nbr_candidates = [(self._dist(self.vectors[nbr], self.vectors[n_cand]), n_cand) for n_cand in nbr_links]
                    self.graph[lc][nbr] = self._select_neighbors(nbr_candidates, m_max)

            ep_list = [c[1] for c in candidates]

        if target_level > self.max_level:
            self.max_level = target_level
            self.enter_node = node_id

        return node_id

    def _select_neighbors(self, candidates: List[Tuple[float, int]], m_max: int) -> List[int]:
        """Simple greedy heuristic selection: pick closest m_max nodes."""
        candidates.sort(key=lambda x: x[0])
        return [c[1] for c in candidates[:m_max]]

    def _search_layer(
        self,
        query: np.ndarray,
        entry_points: List[int],
        ef: int,
        layer: int,
    ) -> List[Tuple[float, int]]:
        """Beam search on a single layer."""
        visited: Set[int] = set(entry_points)
        # candidates: min-heap of (dist, node_id)
        candidates: List[Tuple[float, int]] = []
        # nearest: max-heap of (-dist, node_id) of size up to ef
        nearest: List[Tuple[float, int]] = []

        for ep in entry_points:
            d = self._dist(query, self.vectors[ep])
            heapq.heappush(candidates, (d, ep))
            heapq.heappush(nearest, (-d, ep))

        while candidates:
            c_dist, c_node = heapq.heappop(candidates)
            furthest_nearest = -nearest[0][0]
            if c_dist > furthest_nearest and len(nearest) >= ef:
                break

            neighbors = self.graph[layer].get(c_node, [])
            for nbr in neighbors:
                if nbr not in visited:
                    visited.add(nbr)
                    self.nodes_visited += 1
                    d = self._dist(query, self.vectors[nbr])
                    furthest_nearest = -nearest[0][0]
                    if d < furthest_nearest or len(nearest) < ef:
                        heapq.heappush(candidates, (d, nbr))
                        heapq.heappush(nearest, (-d, nbr))
                        if len(nearest) > ef:
                            heapq.heappop(nearest)

        res = [(-d, node) for d, node in nearest]
        res.sort(key=lambda x: x[0])
        return res

    def search(
        self,
        query: np.ndarray,
        k: int = 10,
        ef_search: int = 50,
        valid_offsets: Optional[Set[int]] = None,
        tombstones: Optional[Set[int]] = None,
        strategy: str = "standard",
    ) -> List[Tuple[float, int]]:
        """
        Search for top-k closest vectors to query.
        Returns: list of (distance, entity_offset).
        Supports:
        - valid_offsets: set of allowed entity offsets (inline filter)
        - tombstones: set of tombstoned node_ids to exclude from results
        - strategy: 'standard' (B), 'one_hop_s' (C), 'blind_two_hop' (C)
        """
        if self.enter_node is None or len(self.vectors) == 0:
            return []

        q = np.asarray(query, dtype=np.float32)
        ef = max(ef_search, k)

        curr_ep = self.enter_node
        curr_dist = self._dist(q, self.vectors[curr_ep])

        # 1. Greedy descent down to layer 1
        for lc in range(self.max_level, 0, -1):
            changed = True
            while changed:
                changed = False
                neighbors = self.graph[lc].get(curr_ep, [])
                for nbr in neighbors:
                    d = self._dist(q, self.vectors[nbr])
                    if d < curr_dist:
                        curr_dist = d
                        curr_ep = nbr
                        changed = True

        # 2. Layer 0 beam search with filtering and strategy heuristics
        visited: Set[int] = {curr_ep}
        candidates: List[Tuple[float, int]] = [(curr_dist, curr_ep)]
        # Track valid results in a max-heap: (-dist, node_id)
        results: List[Tuple[float, int]] = []

        # Check if entry point itself is valid
        ep_offset = self.node_to_offset[curr_ep]
        is_tomb = tombstones is not None and curr_ep in tombstones
        if not is_tomb and (valid_offsets is None or ep_offset in valid_offsets):
            heapq.heappush(results, (-curr_dist, curr_ep))

        while candidates:
            c_dist, c_node = heapq.heappop(candidates)
            furthest_valid = -results[0][0] if len(results) >= k else float("inf")
            if c_dist > furthest_valid and len(candidates) > ef:
                break

            neighbors = self.graph[0].get(c_node, [])

            if strategy == "one_hop_s" and valid_offsets is not None:
                # Expand only neighbors that are valid
                filtered_nbrs = [
                    nbr for nbr in neighbors
                    if (self.node_to_offset[nbr] in valid_offsets) and (tombstones is None or nbr not in tombstones)
                ]
                neighbors = filtered_nbrs if filtered_nbrs else neighbors
            elif strategy == "blind_two_hop" and valid_offsets is not None:
                # If local valid count is 0, include 2-hop neighbors
                valid_nbr_count = sum(1 for nbr in neighbors if self.node_to_offset[nbr] in valid_offsets)
                if valid_nbr_count == 0:
                    two_hop = []
                    for nbr in neighbors:
                        two_hop.extend(self.graph[0].get(nbr, []))
                    neighbors = list(set(neighbors + two_hop))

            for nbr in neighbors:
                if nbr not in visited:
                    visited.add(nbr)
                    self.nodes_visited += 1
                    d = self._dist(q, self.vectors[nbr])
                    heapq.heappush(candidates, (d, nbr))

                    nbr_offset = self.node_to_offset[nbr]
                    is_tomb = tombstones is not None and nbr in tombstones
                    if not is_tomb and (valid_offsets is None or nbr_offset in valid_offsets):
                        heapq.heappush(results, (-d, nbr))
                        if len(results) > ef:
                            heapq.heappop(results)

        # Convert result node_ids to entity_offsets
        final_list = [(-neg_d, self.node_to_offset[nid]) for neg_d, nid in results]
        final_list.sort(key=lambda x: x[0])
        return final_list[:k]

