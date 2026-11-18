"""
Global-Local Selectivity (GLS) Divergence Metric for Akasic-Hybrid.

Computes:
- Global Selectivity: sigma_g(P) = |{e in E : P(e)}| / |E|
- Local Selectivity: sigma_l(P, q) = |{e in N_m(q) : P(e)}| / |N_m(q)|
- GLS Divergence: log2( sigma_l(P, q) / sigma_g(P) )
"""

import math
from typing import Optional, Set
import numpy as np

from akasic.storage.vector.distance import batch_compute_distance


def compute_global_selectivity(valid_count: int, total_count: int) -> float:
    """Compute global selectivity sigma_g."""
    if total_count <= 0:
        return 0.0
    return float(np.clip(valid_count / total_count, 1e-6, 1.0))


def compute_local_selectivity_exact(
    query_vector: np.ndarray,
    all_vectors: np.ndarray,
    all_offsets: np.ndarray,
    valid_offsets: Set[int],
    m: int = 50,
    metric: str = "cosine",
) -> float:
    """
    Compute ground-truth local selectivity sigma_l(P, q) over the m nearest vectors of q.
    """
    if len(all_vectors) == 0 or m <= 0:
        return 0.0

    dists = batch_compute_distance(query_vector, all_vectors, metric=metric)
    top_m_indices = np.argsort(dists)[:m]
    top_m_offsets = all_offsets[top_m_indices]

    valid_local = sum(1 for off in top_m_offsets if off in valid_offsets)
    return float(np.clip(valid_local / len(top_m_offsets), 1e-6, 1.0))


def compute_gls(sigma_l: float, sigma_g: float) -> float:
    """
    GLS = log2( sigma_l / sigma_g ).
    ~0 indicates independence between predicate attributes and embedding space.
    Positive values (> 1.0) indicate local clustering / enrichment.
    Negative values (< -1.0) indicate local depletion / sparsity.
    """
    s_l = max(sigma_l, 1e-6)
    s_g = max(sigma_g, 1e-6)
    return float(math.log2(s_l / s_g))

