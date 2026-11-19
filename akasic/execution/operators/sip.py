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
        return self.valid_offsets is not None or self.selection_bitmask is not None

    def is_valid_offset(self, offset: int) -> bool:
        if self.valid_offsets is None:
            return True
        return offset in self.valid_offsets

    def intersect_offsets(self, offsets: set[int]):
        """Intersect current valid offsets with new candidate set."""
        if self.valid_offsets is None:
            self.valid_offsets = set(offsets)
        else:
            self.valid_offsets &= offsets

    @classmethod
    def from_array(cls, offsets: np.ndarray) -> SIPContext:
        return cls(valid_offsets={int(x) for x in offsets})

