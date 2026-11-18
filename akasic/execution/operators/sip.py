"""
Sideways Information Passing (SIP) for Akasic-Hybrid.

Passes valid-ID bitsets and candidate sets bidirectionally between
relational, graph, and vector operators to prune search spaces early.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional, Set
import numpy as np

from akasic.storage.relational import kernels


@dataclass
class SIPContext:
    valid_offsets: Optional[Set[int]] = None
    selection_bitmask: Optional[np.ndarray] = None
    candidate_offsets: Optional[Set[int]] = None

    def has_filter(self) -> bool:
        return self.valid_offsets is not None or self.selection_bitmask is not None

    def is_valid_offset(self, offset: int) -> bool:
        if self.valid_offsets is None:
            return True
        return offset in self.valid_offsets

    def intersect_offsets(self, offsets: Set[int]):
        """Intersect current valid offsets with new candidate set."""
        if self.valid_offsets is None:
            self.valid_offsets = set(offsets)
        else:
            self.valid_offsets &= offsets

    @classmethod
    def from_array(cls, offsets: np.ndarray) -> SIPContext:
        return cls(valid_offsets=set(int(x) for x in offsets))

