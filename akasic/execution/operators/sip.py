"""
Sideways Information Passing (SIP) for Akasic-Hybrid.

Passes valid-ID bitsets and candidate sets bidirectionally between
relational, graph, and vector operators to prune search spaces early.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class SIPContext:
    valid_offsets: set[int] | None = None
    selection_bitmask: np.ndarray | None = None
    candidate_offsets: set[int] | None = None

    def has_filter(self) -> bool:
        return (
            self.valid_offsets is not None
            or self.selection_bitmask is not None
            or self.candidate_offsets is not None
        )

    def is_valid_offset(self, offset: int) -> bool:
        if self.valid_offsets is not None and offset not in self.valid_offsets:
            return False
        if self.candidate_offsets is not None and offset not in self.candidate_offsets:
            return False
        if self.selection_bitmask is not None:
            if self.selection_bitmask.dtype == np.bool_:
                if offset < 0 or offset >= len(self.selection_bitmask) or not bool(self.selection_bitmask[offset]):
                    return False
        return True

    @staticmethod
    def _to_offset_set(offsets: set[int] | np.ndarray) -> set[int]:
        if isinstance(offsets, np.ndarray):
            if offsets.dtype == np.bool_:
                return set(np.flatnonzero(offsets).tolist())
            return set(offsets.astype(np.int64).tolist())
        return set(offsets)

    def intersect_offsets(self, offsets: set[int] | np.ndarray):
        """Intersect current valid offsets (and bitmask if present) with new candidate set."""
        new_set = self._to_offset_set(offsets)
        if self.valid_offsets is None:
            self.valid_offsets = new_set
        else:
            self.valid_offsets &= new_set

        if self.candidate_offsets is not None:
            self.candidate_offsets &= new_set

        if self.selection_bitmask is not None and self.selection_bitmask.dtype == np.bool_:
            mask = np.zeros_like(self.selection_bitmask, dtype=np.bool_)
            for off in self.valid_offsets:
                if 0 <= off < len(mask):
                    mask[off] = True
            self.selection_bitmask = mask

    def intersect_bitmask(self, bitmask: np.ndarray):
        """Intersect current selection_bitmask (and valid_offsets if present) with a boolean bitmask."""
        bm = np.asarray(bitmask, dtype=np.bool_)
        if self.selection_bitmask is None:
            self.selection_bitmask = bm.copy()
        else:
            n = min(len(self.selection_bitmask), len(bm))
            out = np.zeros(max(len(self.selection_bitmask), len(bm)), dtype=np.bool_)
            out[:n] = self.selection_bitmask[:n] & bm[:n]
            self.selection_bitmask = out

        bm_set = set(np.flatnonzero(self.selection_bitmask).tolist())
        if self.valid_offsets is None:
            self.valid_offsets = bm_set
        else:
            self.valid_offsets &= bm_set

    def to_bitmask(self, size: int) -> np.ndarray:
        """Materialize a boolean np.ndarray bitmask of length `size`."""
        mask = np.zeros(size, dtype=np.bool_)
        if self.valid_offsets is not None:
            for off in self.valid_offsets:
                if 0 <= off < size:
                    mask[off] = True
        elif self.selection_bitmask is not None and self.selection_bitmask.dtype == np.bool_:
            n = min(size, len(self.selection_bitmask))
            mask[:n] = self.selection_bitmask[:n]
        else:
            mask[:] = True
        return mask

    @classmethod
    def from_array(cls, offsets: np.ndarray) -> SIPContext:
        arr = np.asarray(offsets)
        if arr.dtype == np.bool_:
            return cls(
                valid_offsets=set(np.flatnonzero(arr).tolist()),
                selection_bitmask=arr.copy(),
            )
        return cls(valid_offsets=set(arr.astype(np.int64).tolist()))

    @classmethod
    def from_bitmask(cls, bitmask: np.ndarray) -> SIPContext:
        bm = np.asarray(bitmask, dtype=np.bool_)
        return cls(
            valid_offsets=set(np.flatnonzero(bm).tolist()),
            selection_bitmask=bm.copy(),
        )

