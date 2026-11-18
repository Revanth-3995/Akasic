"""
Factorized Intermediate Representation for Akasic-Hybrid.

Implements factorized representation trees (unflattened relation groups) to avoid
the Cartesian product explosion of multi-way one-to-many joins.

Example:
  A node with 100 telemetry readings and 100 maintenance reports
  Flat representation: 10,000 rows
  Factorized representation: 1 parent + 100 children + 100 children = 201 nodes (50x compression)
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Optional, Tuple


@dataclass
class FactorizedNode:
    key_col: str
    key_val: Any
    attributes: Dict[str, Any] = field(default_factory=dict)
    # Child relations: rel_name -> list of child FactorizedNodes
    children: Dict[str, List[FactorizedNode]] = field(default_factory=dict)

    def add_child(self, rel_name: str, child: FactorizedNode):
        self.children.setdefault(rel_name, []).append(child)

    def count_nodes(self) -> int:
        """Count total nodes stored in this factorized subtree."""
        total = 1
        for rel_children in self.children.values():
            for c in rel_children:
                total += c.count_nodes()
        return total

    def count_flat_tuples(self) -> int:
        """Compute the equivalent number of rows if Cartesian product was unrolled."""
        if not self.children:
            return 1
        # Product of child counts across different child relation branches
        prod = 1
        for rel_children in self.children.values():
            branch_tuples = sum(c.count_flat_tuples() for c in rel_children)
            if branch_tuples > 0:
                prod *= branch_tuples
        return prod

    def unroll_tuples(self, prefix: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Flatten factorized tree into relational rows."""
        current = dict(prefix or {})
        current[self.key_col] = self.key_val
        current.update(self.attributes)

        if not self.children:
            return [current]

        # Cartesian product across child branches
        branch_results: List[List[Dict[str, Any]]] = []
        for rel_name, rel_children in self.children.items():
            branch_tuples = []
            for c in rel_children:
                branch_tuples.extend(c.unroll_tuples())
            if branch_tuples:
                branch_results.append(branch_tuples)

        if not branch_results:
            return [current]

        # Combine branch tuples
        combined = [current]
        for branch in branch_results:
            next_combined = []
            for parent_row in combined:
                for child_row in branch:
                    merged = dict(parent_row)
                    merged.update(child_row)
                    next_combined.append(merged)
            combined = next_combined

        return combined

