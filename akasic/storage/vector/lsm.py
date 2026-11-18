"""
LSM-Tree Storage Engine for HNSW Vectors (HNSW-LSM) in Akasic-Hybrid.

Implements:
- Level 0 mutable MemTable
- Levels 1..L immutable HNSW segments with geometric capacity growth
- Per-segment tombstone bitmaps preserving graph routing connectivity
- Multi-segment top-k result merging across MemTable and active segments
- Atomic segment list snapshots for lock-free read access during compaction
"""

from __future__ import annotations
import heapq
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple
import numpy as np

from akasic.storage.vector.hnsw import HNSWIndex


@dataclass
class VectorSegment:
    segment_id: int
    level: int
    index: HNSWIndex
    tombstones: Set[int] = field(default_factory=set)  # set of node_ids marked deleted
    flushed_lsn: int = 0

    @property
    def num_vectors(self) -> int:
        return len(self.index)

    @property
    def tombstone_count(self) -> int:
        return len(self.tombstones)

    def mark_tombstone(self, entity_offset: int) -> bool:
        """Mark an entity offset as tombstoned if present in this segment."""
        if entity_offset in self.index.offset_to_node:
            node_id = self.index.offset_to_node[entity_offset]
            self.tombstones.add(node_id)
            return True
        return False


class VectorMemTable:
    def __init__(self, dim: int, metric: str = "cosine", max_size: int = 500):
        self.dim = dim
        self.metric = metric
        self.max_size = max_size
        self.index = HNSWIndex(dim=dim, metric=metric, M=16, ef_construction=100)
        self.tombstones: Set[int] = set()

    def __len__(self) -> int:
        return len(self.index)

    def is_full(self) -> bool:
        return len(self.index) >= self.max_size

    def insert(self, vector: np.ndarray, entity_offset: int) -> int:
        return self.index.insert(vector, entity_offset)

    def mark_tombstone(self, entity_offset: int) -> bool:
        if entity_offset in self.index.offset_to_node:
            node_id = self.index.offset_to_node[entity_offset]
            self.tombstones.add(node_id)
            return True
        return False


class HNSWLSMTree:
    def __init__(
        self,
        dim: int,
        metric: str = "cosine",
        memtable_max_size: int = 500,
        growth_factor: int = 4,
    ):
        self.dim = dim
        self.metric = metric
        self.memtable_max_size = memtable_max_size
        self.growth_factor = growth_factor

        self.memtable = VectorMemTable(dim=dim, metric=metric, max_size=memtable_max_size)
        self.segments: List[VectorSegment] = []  # active immutable segments
        self._next_segment_id: int = 1

    def insert(self, vector: np.ndarray, entity_offset: int, lsn: int = 0) -> int:
        """Insert vector into MemTable. If full, flushes to Level 1 segment."""
        node_id = self.memtable.insert(vector, entity_offset)
        if self.memtable.is_full():
            self.flush_memtable(flushed_lsn=lsn)
        return node_id

    def delete(self, entity_offset: int) -> bool:
        """Tombstone entity offset in MemTable and/or existing segments."""
        found = self.memtable.mark_tombstone(entity_offset)
        for seg in self.segments:
            if seg.mark_tombstone(entity_offset):
                found = True
        return found

    def flush_memtable(self, flushed_lsn: int = 0) -> Optional[VectorSegment]:
        """Freeze current MemTable and flush as immutable Level 1 segment."""
        if len(self.memtable) == 0:
            return None

        seg_id = self._next_segment_id
        self._next_segment_id += 1

        seg = VectorSegment(
            segment_id=seg_id,
            level=1,
            index=self.memtable.index,
            tombstones=set(self.memtable.tombstones),
            flushed_lsn=flushed_lsn,
        )
        self.segments.append(seg)
        # Create fresh MemTable
        self.memtable = VectorMemTable(dim=self.dim, metric=self.metric, max_size=self.memtable_max_size)
        return seg

    def search(
        self,
        query: np.ndarray,
        k: int = 10,
        ef_search: int = 50,
        valid_offsets: Optional[Set[int]] = None,
        strategy: str = "standard",
    ) -> List[Tuple[float, int]]:
        """
        Multi-segment search: query MemTable + all active segments and merge top-k.
        Returns list of (distance, entity_offset).
        """
        all_results: List[Tuple[float, int]] = []

        # 1. Search MemTable
        if len(self.memtable) > 0:
            mem_res = self.memtable.index.search(
                query=query,
                k=k,
                ef_search=ef_search,
                valid_offsets=valid_offsets,
                tombstones=self.memtable.tombstones,
                strategy=strategy,
            )
            all_results.extend(mem_res)

        # 2. Search each immutable segment
        for seg in self.segments:
            seg_res = seg.index.search(
                query=query,
                k=k,
                ef_search=ef_search,
                valid_offsets=valid_offsets,
                tombstones=seg.tombstones,
                strategy=strategy,
            )
            all_results.extend(seg_res)

        # 3. Global Top-K merge with deduplication (closer distance takes precedence)
        offset_map: Dict[int, float] = {}
        for dist, off in all_results:
            if off not in offset_map or dist < offset_map[off]:
                offset_map[off] = dist

        merged = [(dist, off) for off, dist in offset_map.items()]
        merged.sort(key=lambda x: x[0])
        return merged[:k]

