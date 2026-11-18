"""
Compressed Sparse Row (CSR) Graph Storage for Akasic-Hybrid.

Implements:
- Forward CSR (out-edges) and Backward CSR (in-edges)
- O(1) contiguous neighbor array slicing
- Columnar edge properties (e.g., length_m, speed_limit_kmh)
- Conversion between dynamic graph representations and immutable CSR arrays
"""

from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np


@dataclass
class CSRGraph:
    num_nodes: int
    # Forward CSR
    fwd_indptr: np.ndarray    # shape (num_nodes + 1,), dtype int64
    fwd_indices: np.ndarray   # shape (num_edges,), dtype int64
    # Backward CSR
    bwd_indptr: np.ndarray    # shape (num_nodes + 1,), dtype int64
    bwd_indices: np.ndarray   # shape (num_edges,), dtype int64
    # Edge Properties (aligned with fwd_indices)
    edge_properties: Dict[str, np.ndarray] = field(default_factory=dict)
    # Edge IDs (global offset or row index)
    edge_ids: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=np.int64))

    def out_degree(self, u: int) -> int:
        if u < 0 or u >= self.num_nodes:
            return 0
        return int(self.fwd_indptr[u + 1] - self.fwd_indptr[u])

    def in_degree(self, v: int) -> int:
        if v < 0 or v >= self.num_nodes:
            return 0
        return int(self.bwd_indptr[v + 1] - self.bwd_indptr[v])

    def out_neighbors(self, u: int) -> np.ndarray:
        """Return array of outgoing neighbor node offsets for node u in O(1)."""
        if u < 0 or u >= self.num_nodes:
            return np.empty(0, dtype=np.int64)
        start = self.fwd_indptr[u]
        end = self.fwd_indptr[u + 1]
        return self.fwd_indices[start:end]

    def in_neighbors(self, v: int) -> np.ndarray:
        """Return array of incoming neighbor node offsets for node v in O(1)."""
        if v < 0 or v >= self.num_nodes:
            return np.empty(0, dtype=np.int64)
        start = self.bwd_indptr[v]
        end = self.bwd_indptr[v + 1]
        return self.bwd_indices[start:end]

    def get_edge_property(self, prop_name: str, u: int, v: int) -> Optional[Any]:
        """Look up edge property between u and v."""
        if u < 0 or u >= self.num_nodes or prop_name not in self.edge_properties:
            return None
        start = self.fwd_indptr[u]
        end = self.fwd_indptr[u + 1]
        nbrs = self.fwd_indices[start:end]
        match_idx = np.where(nbrs == v)[0]
        if len(match_idx) > 0:
            edge_pos = start + match_idx[0]
            return self.edge_properties[prop_name][edge_pos]
        return None

    def save_npz(self, filepath: str | Path):
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        data_dict = {
            "num_nodes": np.array([self.num_nodes], dtype=np.int64),
            "fwd_indptr": self.fwd_indptr,
            "fwd_indices": self.fwd_indices,
            "bwd_indptr": self.bwd_indptr,
            "bwd_indices": self.bwd_indices,
            "edge_ids": self.edge_ids,
        }
        for k, v in self.edge_properties.items():
            data_dict[f"prop_{k}"] = v
        np.savez(path, **data_dict)

    @classmethod
    def load_npz(cls, filepath: str | Path) -> CSRGraph:
        path = Path(filepath)
        if not path.exists():
            return cls.from_edges(0, [])
        with np.load(path, allow_pickle=True) as data:
            num_nodes = int(data["num_nodes"][0])
            fwd_indptr = data["fwd_indptr"]
            fwd_indices = data["fwd_indices"]
            bwd_indptr = data["bwd_indptr"]
            bwd_indices = data["bwd_indices"]
            edge_ids = data["edge_ids"]
            props = {}
            for k in data.files:
                if k.startswith("prop_"):
                    prop_name = k[len("prop_"):]
                    props[prop_name] = data[k]
            return cls(
                num_nodes=num_nodes,
                fwd_indptr=fwd_indptr,
                fwd_indices=fwd_indices,
                bwd_indptr=bwd_indptr,
                bwd_indices=bwd_indices,
                edge_properties=props,
                edge_ids=edge_ids,
            )

    @classmethod
    def from_edges(
        cls,
        num_nodes: int,
        edges: List[Tuple[int, int, int, Dict[str, Any]]],  # (src, dst, edge_id, props)
    ) -> CSRGraph:
        """Build forward and backward CSR structures from edge list."""
        if num_nodes == 0:
            return cls(
                num_nodes=0,
                fwd_indptr=np.array([0], dtype=np.int64),
                fwd_indices=np.empty(0, dtype=np.int64),
                bwd_indptr=np.array([0], dtype=np.int64),
                bwd_indices=np.empty(0, dtype=np.int64),
            )

        # Sort edges by src, then dst
        sorted_fwd = sorted(edges, key=lambda e: (e[0], e[1]))
        fwd_counts = np.zeros(num_nodes, dtype=np.int64)
        for src, _, _, _ in sorted_fwd:
            if 0 <= src < num_nodes:
                fwd_counts[src] += 1

        fwd_indptr = np.zeros(num_nodes + 1, dtype=np.int64)
        fwd_indptr[1:] = np.cumsum(fwd_counts)

        num_edges = len(sorted_fwd)
        fwd_indices = np.zeros(num_edges, dtype=np.int64)
        edge_ids = np.zeros(num_edges, dtype=np.int64)
        
        # Collect property keys
        prop_keys = set()
        for _, _, _, p in sorted_fwd:
            prop_keys.update(p.keys())

        prop_arrays: Dict[str, list] = {k: [] for k in prop_keys}

        for i, (src, dst, e_id, p) in enumerate(sorted_fwd):
            fwd_indices[i] = dst
            edge_ids[i] = e_id
            for k in prop_keys:
                prop_arrays[k].append(p.get(k))

        final_props = {k: np.array(v) for k, v in prop_arrays.items()}

        # Build backward CSR
        sorted_bwd = sorted(edges, key=lambda e: (e[1], e[0]))
        bwd_counts = np.zeros(num_nodes, dtype=np.int64)
        for _, dst, _, _ in sorted_bwd:
            if 0 <= dst < num_nodes:
                bwd_counts[dst] += 1

        bwd_indptr = np.zeros(num_nodes + 1, dtype=np.int64)
        bwd_indptr[1:] = np.cumsum(bwd_counts)

        bwd_indices = np.zeros(num_edges, dtype=np.int64)
        for i, (src, dst, _, _) in enumerate(sorted_bwd):
            bwd_indices[i] = src

        return cls(
            num_nodes=num_nodes,
            fwd_indptr=fwd_indptr,
            fwd_indices=fwd_indices,
            bwd_indptr=bwd_indptr,
            bwd_indices=bwd_indices,
            edge_properties=final_props,
            edge_ids=edge_ids,
        )
