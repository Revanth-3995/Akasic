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

from typing import Any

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
        self.vectors: list[np.ndarray] = []
        # graph[layer][node_id] -> list of neighbor node_ids
        self.graph: list[dict[int, list[int]]] = []
        self.node_levels: list[int] = []
        self.enter_node: int | None = None
        self.max_level: int = -1

        # Global entity mapping: node_id -> entity_offset
        self.node_to_offset: list[int] = []
        self.offset_to_node: dict[int, int] = {}
        self.offset_to_nodes: dict[int, list[int]] = {}
        self.tombstones: set[int] = set()
        # MVCC per-node metadata
        self.node_begin_ts: list[int] = []
        self.node_end_ts: list[int] = []
        self.node_owner_txn: list[int] = []
        self.node_tombstone_txn: list[int] = []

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

    def _validate_vector(self, vector: np.ndarray) -> np.ndarray:
        v = np.asarray(vector, dtype=np.float32)
        if v.ndim != 1 or len(v) != self.dim:
            raise ValueError(f"Vector dim {v.shape} does not match index dim ({self.dim},)")
        if not np.all(np.isfinite(v)):
            raise ValueError("Vector contains non-finite (NaN/Inf) values")
        return v

    def insert(
        self,
        vector: np.ndarray,
        entity_offset: int,
        commit_ts: int = 0,
        owner_txn_id: int = 0,
    ) -> int:
        """Insert a vector linked to a 48-bit entity offset."""
        v = self._validate_vector(vector)
        INF_TS = 0x7FFFFFFFFFFFFFFF

        if entity_offset in self.offset_to_node and owner_txn_id == 0:
            old_nid = self.offset_to_node[entity_offset]
            if commit_ts == 0:
                self.tombstones.add(old_nid)
            else:
                self.node_end_ts[old_nid] = commit_ts

        node_id = len(self.vectors)
        self.vectors.append(v)
        self.node_to_offset.append(entity_offset)
        self.offset_to_node[entity_offset] = node_id
        self.offset_to_nodes.setdefault(entity_offset, []).append(node_id)
        self.node_begin_ts.append(commit_ts)
        self.node_end_ts.append(INF_TS)
        self.node_owner_txn.append(owner_txn_id)
        self.node_tombstone_txn.append(0)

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

    def _select_neighbors(self, candidates: list[tuple[float, int]], m_max: int) -> list[int]:
        """Simple greedy heuristic selection: pick closest m_max nodes."""
        candidates.sort(key=lambda x: x[0])
        return [c[1] for c in candidates[:m_max]]

    def _search_layer(
        self,
        query: np.ndarray,
        entry_points: list[int],
        ef: int,
        layer: int,
    ) -> list[tuple[float, int]]:
        """Beam search on a single layer."""
        visited: set[int] = set(entry_points)
        # candidates: min-heap of (dist, node_id)
        candidates: list[tuple[float, int]] = []
        # nearest: max-heap of (-dist, node_id) of size up to ef
        nearest: list[tuple[float, int]] = []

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

    def delete(self, entity_offset: int) -> bool:
        """Tombstone all node versions associated with entity_offset."""
        node_ids = self.offset_to_nodes.get(entity_offset)
        if not node_ids:
            return False
        deleted_any = False
        for nid in node_ids:
            if nid not in self.tombstones:
                self.tombstones.add(nid)
                deleted_any = True
        return deleted_any

    def mark_tombstone(
        self,
        entity_offset: int,
        tombstone_ts: int = 0,
        tombstone_txn_id: int = 0,
    ) -> bool:
        """Mark active nodes for entity_offset as deleted (transactionally or immediately)."""
        INF_TS = 0x7FFFFFFFFFFFFFFF
        nids = self.offset_to_nodes.get(entity_offset)
        if not nids and entity_offset in self.offset_to_node:
            nids = [self.offset_to_node[entity_offset]]
        if not nids:
            return False
        found = False
        for nid in nids:
            if nid in self.tombstones:
                continue
            if self.node_end_ts[nid] != INF_TS:
                continue
            if tombstone_txn_id != 0:
                self.node_tombstone_txn[nid] = tombstone_txn_id
                found = True
            elif tombstone_ts == 0:
                self.tombstones.add(nid)
                found = True
            else:
                self.node_end_ts[nid] = tombstone_ts
                found = True
        return found

    def publish_txn(self, txn_id: int, commit_ts: int) -> None:
        """Publish uncommitted inserts and deletes owned by txn_id at commit_ts."""
        for nid in range(len(self.vectors)):
            if self.node_owner_txn[nid] == txn_id:
                self.node_begin_ts[nid] = commit_ts
                self.node_owner_txn[nid] = 0
            if self.node_tombstone_txn[nid] == txn_id:
                self.node_end_ts[nid] = commit_ts
                self.node_tombstone_txn[nid] = 0

    def abort_txn(self, txn_id: int) -> None:
        """Abort uncommitted inserts and restore uncommitted deletes owned by txn_id."""
        for nid in range(len(self.vectors)):
            if self.node_owner_txn[nid] == txn_id:
                self.node_owner_txn[nid] = 0
                self.node_end_ts[nid] = 0
                self.tombstones.add(nid)
            if self.node_tombstone_txn[nid] == txn_id:
                self.node_tombstone_txn[nid] = 0

    def is_node_visible(
        self,
        node_id: int,
        snapshot_ts: int = 0x7FFFFFFFFFFFFFFF,
        reader_txn_id: int = 0,
        effective_tombstones: set[int] | None = None,
    ) -> bool:
        INF_TS = 0x7FFFFFFFFFFFFFFF
        if effective_tombstones is not None and node_id in effective_tombstones:
            return False
        owner = self.node_owner_txn[node_id]
        begin_ts = self.node_begin_ts[node_id]
        end_ts = self.node_end_ts[node_id]
        t_txn = self.node_tombstone_txn[node_id]
        if owner != 0:
            if reader_txn_id == 0 or owner != reader_txn_id:
                return False
        elif snapshot_ts != INF_TS and begin_ts > snapshot_ts:
            return False
        if t_txn != 0:
            if reader_txn_id != 0 and t_txn == reader_txn_id:
                return False
            return True
        if end_ts == INF_TS:
            return True
        if snapshot_ts == INF_TS:
            return False
        return snapshot_ts < end_ts

    def search(
        self,
        query: np.ndarray,
        k: int = 10,
        ef_search: int = 50,
        valid_offsets: set[int] | None = None,
        tombstones: set[int] | None = None,
        strategy: str = "standard",
        recall_predictor: Any | None = None,
        target_recall: float | None = None,
        snapshot_ts: int = 0x7FFFFFFFFFFFFFFF,
        reader_txn_id: int = 0,
    ) -> list[tuple[float, int]]:
        """
        Search for top-k closest vectors to query.
        Returns: list of (distance, entity_offset).
        Supports:
        - valid_offsets: set of allowed entity offsets (inline filter)
        - tombstones: set of tombstoned node_ids to exclude from results
        - strategy: 'standard' (B), 'one_hop_s' (C), 'blind_two_hop' (C)
        - recall_predictor & target_recall: optional adaptive early stopping
        """
        q = self._validate_vector(query)

        if self.enter_node is None or len(self.vectors) == 0:
            return []

        if self.tombstones and tombstones is not None:
            effective_tombstones: set[int] | None = self.tombstones | tombstones
        elif self.tombstones:
            effective_tombstones = self.tombstones
        else:
            effective_tombstones = tombstones

        ef = max(ef_search, k)
        use_recall_stop = recall_predictor is not None and target_recall is not None
        if use_recall_stop:
            from akasic.planner.recall.predictor import SearchProgressState

            start_dist_comps = self.distance_computations
            start_nodes_visited = self.nodes_visited
            next_check_step = recall_predictor.compute_next_check_interval(0.0, target_recall)
            queue_updates_window = 0
            valid_candidates_seen = 0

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
        visited: set[int] = {curr_ep}
        candidates: list[tuple[float, int]] = [(curr_dist, curr_ep)]
        # Track valid results in a max-heap: (-dist, node_id)
        results: list[tuple[float, int]] = []

        # Check if entry point itself is valid
        ep_offset = self.node_to_offset[curr_ep]
        if self.is_node_visible(curr_ep, snapshot_ts, reader_txn_id, effective_tombstones) and (
            valid_offsets is None or ep_offset in valid_offsets
        ):
            heapq.heappush(results, (-curr_dist, curr_ep))
            if use_recall_stop:
                valid_candidates_seen += 1
                queue_updates_window += 1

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
                    if (self.node_to_offset[nbr] in valid_offsets)
                    and self.is_node_visible(nbr, snapshot_ts, reader_txn_id, effective_tombstones)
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
                    if self.is_node_visible(nbr, snapshot_ts, reader_txn_id, effective_tombstones) and (
                        valid_offsets is None or nbr_offset in valid_offsets
                    ):
                        prev_worst = -results[0][0] if results else float("inf")
                        heapq.heappush(results, (-d, nbr))
                        if len(results) > ef:
                            heapq.heappop(results)
                        if use_recall_stop:
                            valid_candidates_seen += 1
                            if len(results) <= ef or d < prev_worst:
                                queue_updates_window += 1

            if use_recall_stop and len(results) >= k:
                steps = self.nodes_visited - start_nodes_visited
                if steps >= next_check_step:
                    kth_dist = (
                        -results[0][0]
                        if len(results) >= k
                        else (max(-r[0] for r in results) if results else float("inf"))
                    )
                    state = SearchProgressState(
                        kth_distance=kth_dist,
                        distance_computations=self.distance_computations - start_dist_comps,
                        nodes_visited=steps,
                        queue_updates_last_window=queue_updates_window,
                        valid_candidates_seen=valid_candidates_seen,
                    )
                    r_hat = recall_predictor.estimate_recall(state, k=k)
                    if recall_predictor.should_terminate(r_hat, target_recall):
                        break
                    dt = recall_predictor.compute_next_check_interval(r_hat, target_recall)
                    next_check_step = steps + dt
                    queue_updates_window = 0

        # Convert result node_ids to entity_offsets
        final_list = [(-neg_d, self.node_to_offset[nid]) for neg_d, nid in results]
        final_list.sort(key=lambda x: x[0])
        return final_list[:k]

