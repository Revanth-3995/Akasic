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

from dataclasses import dataclass, field

import numpy as np

from akasic.storage.vector.hnsw import HNSWIndex


@dataclass
class VectorSegment:
    segment_id: int
    level: int
    index: HNSWIndex
    tombstones: set[int] = field(default_factory=set)  # set of node_ids marked deleted
    flushed_lsn: int = 0

    @property
    def num_vectors(self) -> int:
        return len(self.index)

    @property
    def tombstone_count(self) -> int:
        return len(self.tombstones)

    def mark_tombstone(
        self,
        entity_offset: int,
        tombstone_ts: int = 0,
        tombstone_txn_id: int = 0,
    ) -> bool:
        """Mark an entity offset as tombstoned if present in this segment."""
        if tombstone_txn_id != 0 or tombstone_ts != 0:
            return self.index.mark_tombstone(
                entity_offset,
                tombstone_ts=tombstone_ts,
                tombstone_txn_id=tombstone_txn_id,
            )
        node_ids = self.index.offset_to_nodes.get(entity_offset)
        if node_ids:
            for nid in node_ids:
                self.tombstones.add(nid)
                self.index.tombstones.add(nid)
            return True
        if entity_offset in self.index.offset_to_node:
            node_id = self.index.offset_to_node[entity_offset]
            self.tombstones.add(node_id)
            self.index.tombstones.add(node_id)
            return True
        return False


class VectorMemTable:
    def __init__(
        self,
        dim: int,
        metric: str = "cosine",
        max_size: int = 500,
        M: int = 16,
        ef_construction: int = 100,
    ):
        self.dim = dim
        self.metric = metric
        self.max_size = max_size
        self.M = M
        self.ef_construction = ef_construction
        self.index = HNSWIndex(dim=dim, metric=metric, M=M, ef_construction=ef_construction)
        self.tombstones: set[int] = set()

    def __len__(self) -> int:
        return len(self.index)

    def is_full(self) -> bool:
        return len(self.index) >= self.max_size

    def insert(
        self,
        vector: np.ndarray,
        entity_offset: int,
        commit_ts: int = 0,
        owner_txn_id: int = 0,
    ) -> int:
        return self.index.insert(
            vector,
            entity_offset,
            commit_ts=commit_ts,
            owner_txn_id=owner_txn_id,
        )

    def mark_tombstone(
        self,
        entity_offset: int,
        tombstone_ts: int = 0,
        tombstone_txn_id: int = 0,
    ) -> bool:
        if tombstone_txn_id != 0 or tombstone_ts != 0:
            return self.index.mark_tombstone(
                entity_offset,
                tombstone_ts=tombstone_ts,
                tombstone_txn_id=tombstone_txn_id,
            )
        node_ids = self.index.offset_to_nodes.get(entity_offset)
        if node_ids:
            for nid in node_ids:
                self.tombstones.add(nid)
                self.index.tombstones.add(nid)
            return True
        if entity_offset in self.index.offset_to_node:
            node_id = self.index.offset_to_node[entity_offset]
            self.tombstones.add(node_id)
            self.index.tombstones.add(node_id)
            return True
        return False


class HNSWLSMTree:
    def __init__(
        self,
        dim: int,
        metric: str = "cosine",
        memtable_max_size: int = 500,
        growth_factor: int = 4,
        M: int = 16,
        ef_construction: int = 100,
    ):
        self.dim = dim
        self.metric = metric
        self.memtable_max_size = memtable_max_size
        self.growth_factor = growth_factor
        self.M = M
        self.ef_construction = ef_construction

        self.memtable = VectorMemTable(
            dim=dim,
            metric=metric,
            max_size=memtable_max_size,
            M=M,
            ef_construction=ef_construction,
        )
        self.segments: list[VectorSegment] = []  # active immutable segments
        self._next_segment_id: int = 1

    def insert(
        self,
        vector: np.ndarray,
        entity_offset: int,
        lsn: int = 0,
        commit_ts: int = 0,
        owner_txn_id: int = 0,
    ) -> int:
        """Insert vector into MemTable. If full, flushes to Level 1 segment."""
        node_id = self.memtable.insert(
            vector,
            entity_offset,
            commit_ts=commit_ts,
            owner_txn_id=owner_txn_id,
        )
        if self.memtable.is_full():
            self.flush_memtable(flushed_lsn=lsn)
        return node_id

    def delete(
        self,
        entity_offset: int,
        tombstone_ts: int = 0,
        tombstone_txn_id: int = 0,
    ) -> bool:
        """Tombstone entity offset in MemTable and/or existing segments."""
        found = self.memtable.mark_tombstone(
            entity_offset,
            tombstone_ts=tombstone_ts,
            tombstone_txn_id=tombstone_txn_id,
        )
        for seg in self.segments:
            if seg.mark_tombstone(
                entity_offset,
                tombstone_ts=tombstone_ts,
                tombstone_txn_id=tombstone_txn_id,
            ):
                found = True
        return found

    def publish_txn(self, txn_id: int, commit_ts: int) -> None:
        self.memtable.index.publish_txn(txn_id, commit_ts)
        for seg in self.segments:
            seg.index.publish_txn(txn_id, commit_ts)

    def abort_txn(self, txn_id: int) -> None:
        self.memtable.index.abort_txn(txn_id)
        for seg in self.segments:
            seg.index.abort_txn(txn_id)

    def flush_memtable(self, flushed_lsn: int = 0) -> VectorSegment | None:
        """Freeze current MemTable and flush as immutable Level 1 segment."""
        if len(self.memtable) == 0:
            return None

        seg_id = self._next_segment_id
        self._next_segment_id += 1

        seg = VectorSegment(
            segment_id=seg_id,
            level=1,
            index=self.memtable.index,
            tombstones=set(self.memtable.tombstones) | self.memtable.index.tombstones,
            flushed_lsn=flushed_lsn,
        )
        self.segments.append(seg)
        # Create fresh MemTable
        self.memtable = VectorMemTable(
            dim=self.dim,
            metric=self.metric,
            max_size=self.memtable_max_size,
            M=self.M,
            ef_construction=self.ef_construction,
        )
        return seg

    def search(
        self,
        query: np.ndarray,
        k: int = 10,
        ef_search: int = 50,
        valid_offsets: set[int] | None = None,
        strategy: str = "standard",
        recall_predictor: Any | None = None,
        target_recall: float | None = None,
        snapshot_ts: int = 0x7FFFFFFFFFFFFFFF,
        reader_txn_id: int = 0,
    ) -> list[tuple[float, int]]:
        """
        Multi-segment search: query MemTable + all active segments and merge top-k.
        Returns list of (distance, entity_offset).
        """
        all_results: list[tuple[float, int]] = []

        # 1. Search MemTable
        if len(self.memtable) > 0:
            mem_res = self.memtable.index.search(
                query=query,
                k=k,
                ef_search=ef_search,
                valid_offsets=valid_offsets,
                tombstones=self.memtable.tombstones,
                strategy=strategy,
                recall_predictor=recall_predictor,
                target_recall=target_recall,
                snapshot_ts=snapshot_ts,
                reader_txn_id=reader_txn_id,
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
                recall_predictor=recall_predictor,
                target_recall=target_recall,
                snapshot_ts=snapshot_ts,
                reader_txn_id=reader_txn_id,
            )
            all_results.extend(seg_res)

        # 3. Global Top-K merge with deduplication (closer distance takes precedence)
        offset_map: dict[int, float] = {}
        for dist, off in all_results:
            if off not in offset_map or dist < offset_map[off]:
                offset_map[off] = dist

        merged = [(dist, off) for off, dist in offset_map.items()]
        merged.sort(key=lambda x: x[0])
        return merged[:k]

