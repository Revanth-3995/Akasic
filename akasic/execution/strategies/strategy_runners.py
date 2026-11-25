"""
Physical Execution Strategy Runners for Filtered Vector-Relational-Graph Search.

Implements:
- Strategy A: SIMD Pre-Filtering
- Strategy B: Factorized Native Traversal-Join
- Strategy C: Adaptive Local Navigation (one-hop-s, blind 2-hop, directed)
- ExactBruteForceFilteredSearch: Ground-truth reference for recall calculation
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import numpy as np

from akasic.execution.factorized.tree import FactorizedNode
from akasic.storage.graph.delta import INF_TS
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.vector.distance import batch_compute_distance, compute_distance
from akasic.storage.vector.lsm import HNSWLSMTree


@dataclass
class StrategyResult:
    strategy_code: str
    results: list[tuple[float, int]]  # (distance, entity_offset)
    latency_ms: float
    distance_computations: int
    nodes_visited: int
    achieved_recall: float | None = None
    factorized_tree: FactorizedNode | None = None


def run_exact_ground_truth(
    vectors: np.ndarray,  # N x D
    all_offsets: np.ndarray,  # N
    valid_offsets: set[int],
    query: np.ndarray,
    k: int = 10,
    metric: str = "cosine",
) -> list[tuple[float, int]]:
    """Ground truth exact brute-force search over valid candidates."""
    valid_mask = np.array([off in valid_offsets for off in all_offsets], dtype=np.bool_)
    surviving_indices = np.flatnonzero(valid_mask)
    if len(surviving_indices) == 0:
        return []

    surviving_vecs = vectors[surviving_indices]
    surviving_offsets = all_offsets[surviving_indices]

    dists = batch_compute_distance(query, surviving_vecs, metric=metric)
    sort_idx = np.argsort(dists)[:k]

    return [(float(dists[i]), int(surviving_offsets[i])) for i in sort_idx]


def run_strategy_a_simd_prefilter(
    table_store: RelationalTableStore,
    vector_tree: HNSWLSMTree,
    query_vector: np.ndarray,
    predicates: list[tuple[str, str, Any, Any | None]],
    k: int = 10,
    metric: str = "cosine",
    snapshot_ts: int = INF_TS,
    precomputed_valid_offsets: set[int] | None = None,
) -> StrategyResult:
    """
    Strategy A: Relational vectorized SIMD scan first -> bitset of valid IDs ->
    exact distance evaluation over survivors.
    """
    start_t = time.perf_counter()
    if precomputed_valid_offsets is not None:
        matching_offsets = sorted(precomputed_valid_offsets)
    else:
        matching_offsets, _ = table_store.scan(predicates=predicates, snapshot_ts=snapshot_ts)

    if len(matching_offsets) == 0:
        elapsed_ms = (time.perf_counter() - start_t) * 1000.0
        return StrategyResult(
            strategy_code="A",
            results=[],
            latency_ms=elapsed_ms,
            distance_computations=0,
            nodes_visited=0,
        )

    # Collect surviving vectors across segments and memtable
    dist_comps = 0
    scored_candidates: list[tuple[float, int]] = []

    # Map entity_offset -> vector
    # Look up vectors from segments/memtable
    for off in matching_offsets:
        # Check active memtable
        found_vec = None
        if off in vector_tree.memtable.index.offset_to_node:
            nid = vector_tree.memtable.index.offset_to_node[off]
            found_vec = vector_tree.memtable.index.vectors[nid]
        else:
            for seg in vector_tree.segments:
                if off in seg.index.offset_to_node:
                    nid = seg.index.offset_to_node[off]
                    found_vec = seg.index.vectors[nid]
                    break

        if found_vec is not None:
            d = compute_distance(query_vector, found_vec, metric=metric)
            dist_comps += 1
            scored_candidates.append((d, int(off)))

    scored_candidates.sort(key=lambda x: x[0])
    top_k = scored_candidates[:k]
    elapsed_ms = (time.perf_counter() - start_t) * 1000.0

    return StrategyResult(
        strategy_code="A",
        results=top_k,
        latency_ms=elapsed_ms,
        distance_computations=dist_comps,
        nodes_visited=len(matching_offsets),
    )


def run_strategy_b_factorized_join(
    table_store: RelationalTableStore,
    vector_tree: HNSWLSMTree,
    query_vector: np.ndarray,
    predicates: list[tuple[str, str, Any, Any | None]],
    k: int = 10,
    ef_search: int = 50,
    snapshot_ts: int = INF_TS,
    precomputed_valid_offsets: set[int] | None = None,
) -> StrategyResult:
    """
    Strategy B: Factorized Native Traversal-Join.
    HNSW graph search with inline predicate validation; factorizes intermediate records.
    """
    start_t = time.perf_counter()

    # Pre-compute valid IDs into a set via SIP
    if precomputed_valid_offsets is not None:
        valid_set = set(precomputed_valid_offsets)
    else:
        matching_offsets, _ = table_store.scan(predicates=predicates, snapshot_ts=snapshot_ts)
        valid_set = set(matching_offsets)

    # Inline beam search
    dist_before = sum(s.index.distance_computations for s in vector_tree.segments) + vector_tree.memtable.index.distance_computations
    results = vector_tree.search(
        query=query_vector,
        k=k,
        ef_search=ef_search,
        valid_offsets=valid_set,
        strategy="standard",
    )

    elapsed_ms = (time.perf_counter() - start_t) * 1000.0
    dist_after = sum(s.index.distance_computations for s in vector_tree.segments) + vector_tree.memtable.index.distance_computations
    dist_comps = max(0, dist_after - dist_before)

    return StrategyResult(
        strategy_code="B",
        results=results,
        latency_ms=elapsed_ms,
        distance_computations=dist_comps,
        nodes_visited=len(results),
    )


def run_strategy_c_adaptive_navigation(
    table_store: RelationalTableStore,
    vector_tree: HNSWLSMTree,
    query_vector: np.ndarray,
    predicates: list[tuple[str, str, Any, Any | None]],
    k: int = 10,
    ef_search: int = 50,
    heuristic: str = "blind_two_hop",
    snapshot_ts: int = INF_TS,
    precomputed_valid_offsets: set[int] | None = None,
) -> StrategyResult:
    """
    Strategy C: Adaptive Local Navigation for sparse/divergent local neighborhoods.
    Uses adaptive heuristics (blind 2-hop jump or one-hop-s) during graph exploration.
    """
    start_t = time.perf_counter()

    if precomputed_valid_offsets is not None:
        valid_set = set(precomputed_valid_offsets)
    else:
        matching_offsets, _ = table_store.scan(predicates=predicates, snapshot_ts=snapshot_ts)
        valid_set = set(matching_offsets)

    dist_before = sum(s.index.distance_computations for s in vector_tree.segments) + vector_tree.memtable.index.distance_computations
    results = vector_tree.search(
        query=query_vector,
        k=k,
        ef_search=ef_search,
        valid_offsets=valid_set,
        strategy=heuristic,
    )

    elapsed_ms = (time.perf_counter() - start_t) * 1000.0
    dist_after = sum(s.index.distance_computations for s in vector_tree.segments) + vector_tree.memtable.index.distance_computations
    dist_comps = max(0, dist_after - dist_before)

    return StrategyResult(
        strategy_code="C",
        results=results,
        latency_ms=elapsed_ms,
        distance_computations=dist_comps,
        nodes_visited=len(results),
    )

