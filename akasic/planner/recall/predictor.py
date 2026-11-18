"""
Declarative Recall Predictor and Early Termination Loop for Akasic-Hybrid.

Implements:
- Runtime estimation of achieved recall r_hat from search trajectory features
- Adaptive interrogation intervals: dt = max(dt_min, dt0 * (r* - r_hat) / r*)
- Early stopping when r_hat >= r* (satisfying WITH RECALL clause without ef tuning)
"""

from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Optional
import numpy as np


@dataclass
class SearchProgressState:
    kth_distance: float
    distance_computations: int
    nodes_visited: int
    queue_updates_last_window: int
    valid_candidates_seen: int


class DeclarativeRecallPredictor:
    def __init__(
        self,
        dt0_interval: int = 20,
        dt_min: int = 5,
        alpha_decay: float = 8.0,
    ):
        self.dt0_interval = dt0_interval
        self.dt_min = dt_min
        self.alpha_decay = alpha_decay

    def predict_initial_ef(self, target_recall: float, k: int = 10, dim: int = 32) -> int:
        """
        Predict optimal initial efSearch beam parameter to reach target recall.
        Replaces static manual efSearch tuning.
        """
        if target_recall <= 0.5:
            return max(k, 10)
        dim_factor = math.sqrt(dim / 32.0)
        gap = max(1.0 - target_recall, 0.002)
        ef = int(k + 11.0 * dim_factor * (-math.log(gap)))
        return max(k, min(128, ef))

    def estimate_recall(self, state: SearchProgressState, k: int = 10) -> float:
        """
        Estimate current recall r_hat from search runtime features.
        As distance computations grow and queue stabilizes (updates approach 0),
        recall estimate approaches 1.0.
        """
        if state.valid_candidates_seen < k:
            return float(state.valid_candidates_seen / (2.0 * k))

        # Normalized progress based on distance computations per k items
        norm_effort = state.distance_computations / max(1.0, k * self.alpha_decay)
        # Distance stability term (closer / smaller distance implies better fit)
        dist_factor = 1.0 / (1.0 + max(0.0, state.kth_distance))
        # Stability penalty if queue is still rapidly changing
        stab_penalty = 0.15 if state.queue_updates_last_window > 3 else 0.0

        r_hat = 1.0 - math.exp(-norm_effort * dist_factor) - stab_penalty
        return float(np.clip(r_hat, 0.0, 0.999))

    def compute_next_check_interval(self, current_r_hat: float, target_recall: float) -> int:
        """
        Compute adaptive invocation interval:
        dt = max(dt_min, dt0 * (r* - r_hat) / r*)
        """
        if target_recall <= 0:
            return self.dt_min

        gap = max(0.0, target_recall - current_r_hat)
        dt = int(self.dt0_interval * (gap / target_recall))
        return max(self.dt_min, dt)

    def should_terminate(self, current_r_hat: float, target_recall: float) -> bool:
        """Halt search early if target recall is predicted to be achieved."""
        return current_r_hat >= target_recall
