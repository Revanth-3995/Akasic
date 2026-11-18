import pytest
import numpy as np

from akasic.storage.vector.lsm import HNSWLSMTree


def test_lsm_tree_flush_and_search():
    np.random.seed(42)
    dim = 8
    # memtable max size = 20
    lsm = HNSWLSMTree(dim=dim, metric="cosine", memtable_max_size=20)

    # Insert 65 vectors (should trigger 3 flushes: 20, 20, 20 -> 3 segments, 5 in memtable)
    for i in range(65):
        vec = np.random.randn(dim).astype(np.float32)
        lsm.insert(vec, entity_offset=i, lsn=i + 1)

    assert len(lsm.segments) == 3
    assert len(lsm.memtable) == 5

    # Top-k search
    query = np.random.randn(dim).astype(np.float32)
    results = lsm.search(query, k=10)
    assert len(results) == 10
    # Ensure distances are sorted ascending
    dists = [d for d, _ in results]
    assert dists == sorted(dists)


def test_lsm_tree_tombstone():
    np.random.seed(42)
    dim = 8
    lsm = HNSWLSMTree(dim=dim, metric="cosine", memtable_max_size=20)

    # Insert 30 vectors
    for i in range(30):
        vec = np.random.randn(dim).astype(np.float32)
        lsm.insert(vec, entity_offset=i, lsn=i + 1)

    # Delete offset 5
    assert lsm.delete(5) is True

    # Search with offset 5's exact vector
    target_vec = lsm.segments[0].index.vectors[lsm.segments[0].index.offset_to_node[5]]
    results = lsm.search(target_vec, k=10)
    returned_offsets = [off for _, off in results]
    assert 5 not in returned_offsets

