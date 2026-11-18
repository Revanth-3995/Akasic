import pytest
import numpy as np

from akasic.storage.vector.lsm import HNSWLSMTree
from akasic.storage.vector.compactor import VectorCompactor


def test_vector_compaction():
    np.random.seed(42)
    dim = 8
    lsm = HNSWLSMTree(dim=dim, metric="cosine", memtable_max_size=15)

    # Insert 50 vectors (creates 3 segments)
    for i in range(50):
        vec = np.random.randn(dim).astype(np.float32)
        lsm.insert(vec, entity_offset=i, lsn=i + 1)
    lsm.flush_memtable(flushed_lsn=50)

    assert len(lsm.segments) == 4

    # Delete 10 offsets
    for i in range(10):
        lsm.delete(i)

    compactor = VectorCompactor(tombstone_ratio_threshold=0.10)
    assert compactor.should_compact(lsm) is True

    # Run compaction
    job = compactor.compact(lsm)
    assert job is not None
    assert job.segments_merged == 4
    assert job.tombstones_pruned == 10
    assert len(lsm.segments) == 1
    assert lsm.segments[0].num_vectors == 40
    assert lsm.segments[0].tombstone_count == 0

    # Ensure none of the pruned offsets appear in search
    query = np.random.randn(dim).astype(np.float32)
    res = lsm.search(query, k=15)
    offsets = [off for _, off in res]
    for pruned in range(10):
        assert pruned not in offsets
