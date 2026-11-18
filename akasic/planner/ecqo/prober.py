"""
Empirical Cardinality & Query Optimization (ECQO) Micro-Prober for Akasic-Hybrid.

Estimates local selectivity sigma_l(P, q) online without executing the full query:
1. Performs low-depth greedy descent on upper HNSW layers to reach query neighborhood.
2. Samples n_s vertices around entry region.
3. Evaluates relational predicates on sample vertices via columnar point lookups.
4. Uses Beta prior: sigma_l_hat = (v + alpha) / (n_s + alpha + beta) with confidence interval.
5. Refines with momentum and decaying learning rate.
6. Caches probe results per (predicate_fingerprint, spatial_cluster).
"""

from __future__ import annotations
import math
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import numpy as np

from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.vector.distance import compute_distance
from akasic.storage.vector.hnsw import HNSWIndex
from akasic.storage.vector.lsm import HNSWLSMTree


@dataclass
class ProbeResult:
    probe_depth: int
    sampled_nodes: int
    valid_nodes: int
    sigma_l_hat: float
    confidence_width: float
    learning_rate: float
    is_valid: bool
    overhead_ms: float
    distance_computations: int


class ECQOMicroProber:
    def __init__(
        self,
        alpha: float = 1.0,
        beta: float = 1.0,
        gamma_decay: float = 0.95,
        momentum_mu: float = 0.8,
        default_samples: int = 40,
    ):
        self.alpha = alpha
        self.beta = beta
        self.gamma_decay = gamma_decay
        self.momentum_mu = momentum_mu
        self.default_samples = default_samples

        # Cache: predicate_key -> (sigma_l, delta, eta)
        self.cache: Dict[str, Tuple[float, float, float]] = {}

    def _fingerprint_predicate(self, predicates: List[Tuple[str, str, Any, Optional[Any]]]) -> str:
        parts = []
        for col, op, val, high in predicates:
            parts.append(f"{col}_{op}_{val}_{high}")
        return "|".join(parts)

    def probe(
        self,
        vector_tree: HNSWLSMTree,
        table_store: RelationalTableStore,
        query_vector: np.ndarray,
        predicates: List[Tuple[str, str, Any, Optional[Any]]],
        n_samples: Optional[int] = None,
        confidence_threshold: float = 0.20,
    ) -> ProbeResult:
        """
        Execute ECQO micro-probe.
        """
        start_t = time.perf_counter()
        n_s = n_samples or self.default_samples
        dist_comps = 0

        # Select target index (prefer latest segment or memtable)
        target_index: Optional[HNSWIndex] = None
        if len(vector_tree.segments) > 0:
            target_index = vector_tree.segments[0].index
        elif len(vector_tree.memtable) > 0:
            target_index = vector_tree.memtable.index

        if target_index is None or target_index.enter_node is None or len(target_index) == 0:
            return ProbeResult(
                probe_depth=0,
                sampled_nodes=0,
                valid_nodes=0,
                sigma_l_hat=0.5,
                confidence_width=1.0,
                learning_rate=1.0,
                is_valid=False,
                overhead_ms=0.0,
                distance_computations=0,
            )

        q = np.asarray(query_vector, dtype=np.float32)
        curr_ep = target_index.enter_node
        curr_dist = compute_distance(q, target_index.vectors[curr_ep], target_index.metric)
        dist_comps += 1

        # 1. Greedy descent down to layer 1 using upper layers
        depth = 0
        for lc in range(target_index.max_level, 0, -1):
            depth += 1
            changed = True
            while changed:
                changed = False
                neighbors = target_index.graph[lc].get(curr_ep, [])
                for nbr in neighbors:
                    d = compute_distance(q, target_index.vectors[nbr], target_index.metric)
                    dist_comps += 1
                    if d < curr_dist:
                        curr_dist = d
                        curr_ep = nbr
                        changed = True

        # 2. Collect bottom layer neighbors around entry region up to n_s
        sample_node_ids: List[int] = [curr_ep]
        visited: Set[int] = {curr_ep}
        frontier: List[int] = [curr_ep]

        while frontier and len(sample_node_ids) < n_s:
            next_frontier = []
            for node in frontier:
                nbrs = target_index.graph[0].get(node, [])
                for nbr in nbrs:
                    if nbr not in visited:
                        visited.add(nbr)
                        sample_node_ids.append(nbr)
                        next_frontier.append(nbr)
                        if len(sample_node_ids) >= n_s:
                            break
                if len(sample_node_ids) >= n_s:
                    break
            frontier = next_frontier

        # 3. Evaluate predicates on sample entity offsets via columnar point lookups
        valid_count = 0
        actual_sampled = len(sample_node_ids)

        for nid in sample_node_ids:
            if nid < len(target_index.node_to_offset):
                off = target_index.node_to_offset[nid]
                row = table_store.get_row_by_offset(off)
                if row is not None:
                    # Check predicates
                    matches = True
                    for col_name, op, val, high_val in predicates:
                        r_val = row.get(col_name)
                        if r_val is None:
                            matches = False
                            break
                        if op == "=" and r_val != val:
                            matches = False
                            break
                        elif op == "!=" and r_val == val:
                            matches = False
                            break
                        elif op == ">" and not (r_val > val):
                            matches = False
                            break
                        elif op == ">=" and not (r_val >= val):
                            matches = False
                            break
                        elif op == "<" and not (r_val < val):
                            matches = False
                            break
                        elif op == "<=" and not (r_val <= val):
                            matches = False
                            break
                        elif op == "BETWEEN" and not (val <= r_val <= high_val):
                            matches = False
                            break
                    if matches:
                        valid_count += 1

        # 4. Beta prior calculation
        raw_estimate = (valid_count + self.alpha) / (actual_sampled + self.alpha + self.beta)
        variance = (raw_estimate * (1.0 - raw_estimate)) / max(1, actual_sampled)
        ci_width = 1.96 * math.sqrt(variance)

        # 5. Momentum refinement and learning rate decay
        fp = self._fingerprint_predicate(predicates)
        if fp in self.cache:
            prev_sigma, prev_delta, eta = self.cache[fp]
            delta = eta * (raw_estimate - prev_sigma) + self.momentum_mu * prev_delta
            refined_sigma = float(np.clip(prev_sigma + delta, 0.0, 1.0))
            new_eta = max(0.05, eta * self.gamma_decay)
            self.cache[fp] = (refined_sigma, delta, new_eta)
            final_sigma = refined_sigma
            current_eta = new_eta
        else:
            final_sigma = raw_estimate
            current_eta = 0.5
            self.cache[fp] = (final_sigma, 0.0, current_eta)

        elapsed_ms = (time.perf_counter() - start_t) * 1000.0

        return ProbeResult(
            probe_depth=depth,
            sampled_nodes=actual_sampled,
            valid_nodes=valid_count,
            sigma_l_hat=final_sigma,
            confidence_width=ci_width,
            learning_rate=current_eta,
            is_valid=True,
            overhead_ms=elapsed_ms,
            distance_computations=dist_comps,
        )

