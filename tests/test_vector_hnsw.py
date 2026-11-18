import pytest
import numpy as np

from akasic.storage.vector.hnsw import HNSWIndex
from akasic.storage.vector.distance import compute_distance, batch_compute_distance


def test_hnsw_recall_against_brute_force():
    np.random.seed(42)
    dim = 16
    n_vectors = 200
    k = 10

    index = HNSWIndex(dim=dim, metric="cosine", M=16, ef_construction=100, random_seed=42)
    vectors = np.random.randn(n_vectors, dim).astype(np.float32)

    for i in range(n_vectors):
        index.insert(vectors[i], entity_offset=i)

    assert len(index) == n_vectors

    # Run queries and compute recall against exact brute-force
    recalls = []
    for q_idx in range(20):
        query = np.random.randn(dim).astype(np.float32)
        # Exact brute force
        exact_dists = batch_compute_distance(query, vectors, metric="cosine")
        exact_topk = np.argsort(exact_dists)[:k]

        # HNSW search
        hnsw_results = index.search(query, k=k, ef_search=50)
        hnsw_offsets = [off for _, off in hnsw_results]

        overlap = len(set(exact_topk).intersection(set(hnsw_offsets)))
        recalls.append(overlap / k)

    avg_recall = np.mean(recalls)
    print(f"HNSW Average Recall@{k}: {avg_recall:.4f}")
    assert avg_recall >= 0.95, f"Expected average recall >= 0.95, got {avg_recall}"


def test_hnsw_inline_filtering():
    np.random.seed(123)
    dim = 8
    n_vectors = 100
    k = 5

    index = HNSWIndex(dim=dim, metric="l2", M=16, ef_construction=64, random_seed=123)
    vectors = np.random.randn(n_vectors, dim).astype(np.float32)

    for i in range(n_vectors):
        index.insert(vectors[i], entity_offset=i)

    # Valid set is only even offsets
    valid_offsets = set(range(0, n_vectors, 2))
    query = np.random.randn(dim).astype(np.float32)

    results = index.search(query, k=k, ef_search=40, valid_offsets=valid_offsets)
    assert len(results) == k
    for _, off in results:
        assert off in valid_offsets, f"Offset {off} not in valid set!"


def test_hnsw_local_navigation_heuristics():
    np.random.seed(999)
    dim = 8
    n_vectors = 80
    index = HNSWIndex(dim=dim, metric="cosine", M=16, ef_construction=64)
    vectors = np.random.randn(n_vectors, dim).astype(np.float32)

    for i in range(n_vectors):
        index.insert(vectors[i], entity_offset=i)

    # Sparse valid set: only offsets 10, 20, 30, 40
    sparse_valid = {10, 20, 30, 40}
    query = vectors[10] + np.random.randn(dim).astype(np.float32) * 0.05

    # Test Strategy C 'blind_two_hop' and 'one_hop_s'
    res_two_hop = index.search(query, k=3, ef_search=50, valid_offsets=sparse_valid, strategy="blind_two_hop")
    res_one_hop = index.search(query, k=3, ef_search=50, valid_offsets=sparse_valid, strategy="one_hop_s")

    assert len(res_two_hop) > 0
    assert len(res_one_hop) > 0
    for _, off in res_two_hop:
        assert off in sparse_valid

