"""
Synthetic Correlated Workload Generator for Akasic-Hybrid.

Generates Gaussian Mixture Vector clusters with controlled attribute correlation (rho)
allowing independent sweeping of Global Selectivity (sigma_g) and GLS.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import numpy as np


@dataclass
class SyntheticDataset:
    vectors: np.ndarray       # shape (N, dim)
    attributes: Dict[str, np.ndarray]  # attribute arrays
    cluster_labels: np.ndarray
    centroids: np.ndarray


class CorrelatedWorkloadGenerator:
    def __init__(
        self,
        num_objects: int = 1000,
        dim: int = 64,
        num_clusters: int = 5,
        random_seed: int = 42,
    ):
        self.num_objects = num_objects
        self.dim = dim
        self.num_clusters = num_clusters
        self.rng = np.random.default_rng(random_seed)

    def generate(
        self,
        rho: float = 0.0,  # correlation parameter in [-1.0, 1.0]
        cluster_std: float = 0.25,
    ) -> SyntheticDataset:
        """
        Generate vectors clustered via Gaussian Mixture Models.
        Correlate primary attribute 'metric_val' with cluster assignment:
        - rho = 0: Independent (GLS ~ 0)
        - rho > 0: Valid attribute concentrated in cluster centers (GLS > 0)
        - rho < 0: Valid attribute pushed to periphery / depleted in cluster (GLS < 0)
        """
        # 1. Random cluster centroids on unit hypersphere
        centroids = self.rng.normal(size=(self.num_clusters, self.dim)).astype(np.float32)
        centroids /= np.linalg.norm(centroids, axis=1, keepdims=True)

        # 2. Assign objects to clusters uniformly
        cluster_labels = self.rng.integers(0, self.num_clusters, size=self.num_objects)
        vectors = np.empty((self.num_objects, self.dim), dtype=np.float32)

        for i in range(self.num_objects):
            c_idx = cluster_labels[i]
            noise = self.rng.normal(scale=cluster_std, size=self.dim).astype(np.float32)
            v = centroids[c_idx] + noise
            norm = np.linalg.norm(v)
            vectors[i] = v / norm if norm > 1e-12 else v

        # 3. Generate correlated scalar attribute
        # Base independent attribute uniformly distributed in [0, 100]
        base_noise = self.rng.uniform(0.0, 100.0, size=self.num_objects).astype(np.float32)

        # Cluster signal: cluster 0 gets high signal, others get lower signal
        cluster_signal = np.where(cluster_labels == 0, 90.0, 20.0).astype(np.float32)

        # Mix according to rho
        if rho >= 0:
            final_attr = (1.0 - rho) * base_noise + rho * cluster_signal
        else:
            # Negative correlation: invert cluster signal
            inv_signal = 100.0 - cluster_signal
            abs_rho = abs(rho)
            final_attr = (1.0 - abs_rho) * base_noise + abs_rho * inv_signal

        final_attr = np.clip(final_attr, 0.0, 100.0)

        # Secondary categorical attributes
        status_choices = np.array(["available", "charging", "in_service", "offline"])
        statuses = self.rng.choice(status_choices, size=self.num_objects)

        return SyntheticDataset(
            vectors=vectors,
            attributes={
                "battery_health_pct": final_attr,
                "status": statuses,
            },
            cluster_labels=cluster_labels,
            centroids=centroids,
        )

