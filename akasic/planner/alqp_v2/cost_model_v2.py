"""
Scale-Aware, Hardware-Calibrated Cost Model (ALQP 2.0).

Fixes the unit mismatches and hardcoded constants in AnalyticalCostModel:
- Models Strategy A (exact pre-filtered scoring) with actual N, candidate_count, dim, num_segments, and k.
- Models Strategy B (HNSW filtered beam search) with actual M, ef_search, layers=log2(N), and sigma_l.
- Models Strategy C (adaptive 2-hop / one-hop-s navigation) without artificial 1.15x constant penalties.
- Uses consistent millisecond-proxy cost units calibrated on local hardware (with fast cached defaults).
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

import numpy as np

from akasic.storage.vector.distance import compute_distance


@dataclass
class StrategyCostV2:
    strategy: str
    scan_cost_ms: float
    traversal_cost_ms: float
    distance_cost_ms: float
    total_cost_ms: float
    estimated_distance_comps: int


class ScaleAwareCostModel:
    """Hardware-calibrated analytical cost model in millisecond-proxy units."""

    def __init__(self, feedback_multipliers: dict[str, float] | None = None):
        # Conservative CPU defaults (i7-1255U class, float32 dim=64)
        self.us_per_dist_32: float = 1.2
        self.us_per_scan_row: float = 0.04
        self.us_per_offset_lookup: float = 0.65
        self.us_per_hnsw_hop: float = 0.35
        self.calibrated: bool = False
        self.feedback_multipliers: dict[str, float] = feedback_multipliers or {"A": 1.0, "B": 1.0, "C": 1.0}

    def calibrate(self, dim: int = 64, n_dist_iters: int = 1000) -> dict[str, float]:
        """Lightweight (<15 ms) hardware microbenchmark."""
        rng = np.random.default_rng(42)
        u = rng.normal(size=dim).astype(np.float32)
        v = rng.normal(size=dim).astype(np.float32)
        # Warm 1 call
        _ = compute_distance(u, v, "cosine")
        t0 = time.perf_counter()
        for _ in range(n_dist_iters):
            _ = compute_distance(u, v, "cosine")
        dt_us = ((time.perf_counter() - t0) * 1e6) / max(1, n_dist_iters)
        self.us_per_dist_32 = float(np.clip(dt_us * (32.0 / max(1, dim)), 0.2, 15.0))

        col = rng.random(4096, dtype=np.float32)
        t1 = time.perf_counter()
        for _ in range(50):
            _ = col > 0.5
        scan_us = ((time.perf_counter() - t1) * 1e6) / (50.0 * 4096.0)
        self.us_per_scan_row = float(np.clip(scan_us, 0.005, 0.5))
        self.calibrated = True
        return {
            "us_per_dist_32": self.us_per_dist_32,
            "us_per_scan_row": self.us_per_scan_row,
        }

    def _dist_unit_us(self, dim: int) -> float:
        return self.us_per_dist_32 * (0.5 + 0.5 * (max(1, dim) / 32.0))

    def estimate_a(
        self,
        total_objects: int,
        candidate_count: int,
        dim: int = 64,
        num_pred_cols: int = 1,
        num_segments: int = 1,
    ) -> StrategyCostV2:
        n = max(1, total_objects)
        cand = max(0, candidate_count)
        scan_ms = (n * max(1, num_pred_cols) * self.us_per_scan_row) / 1000.0
        lookup_ms = (cand * max(1, num_segments) * self.us_per_offset_lookup) / 1000.0
        dist_ms = (cand * self._dist_unit_us(dim)) / 1000.0
        mult = self.feedback_multipliers.get("A", 1.0)
        total = (scan_ms + lookup_ms + dist_ms) * mult
        return StrategyCostV2("A", scan_ms, lookup_ms, dist_ms, total, cand)

    def estimate_b(
        self,
        total_objects: int,
        sigma_l_hat: float,
        dim: int = 64,
        M: int = 16,
        ef_search: int = 50,
        num_segments: int = 1,
    ) -> StrategyCostV2:
        n = max(1, total_objects)
        layers = max(1, int(math.log2(max(2, n)) / max(1.0, math.log2(max(2, M)))))
        eff_sigma_l = max(float(sigma_l_hat), 0.01)
        upper_comps = int((M / 2.0) * layers)
        # In filtered HNSW, expansion grows inversely with local selectivity, capped at N
        layer0_comps = int(min(n, (ef_search * max(2, M // 2)) / max(0.05, math.sqrt(eff_sigma_l)))) * max(1, num_segments)
        total_comps = upper_comps + layer0_comps
        trav_ms = (total_comps * self.us_per_hnsw_hop) / 1000.0
        dist_ms = (total_comps * self._dist_unit_us(dim)) / 1000.0
        mult = self.feedback_multipliers.get("B", 1.0)
        total = (trav_ms + dist_ms) * mult
        return StrategyCostV2("B", 0.0, trav_ms, dist_ms, total, total_comps)

    def estimate_c(
        self,
        total_objects: int,
        sigma_l_hat: float,
        gls: float,
        dim: int = 64,
        M: int = 16,
        ef_search: int = 50,
        num_segments: int = 1,
    ) -> StrategyCostV2:
        n = max(1, total_objects)
        layers = max(1, int(math.log2(max(2, n)) / max(1.0, math.log2(max(2, M)))))
        eff_sigma_l = max(float(sigma_l_hat), 0.01)
        # Strategy C pays extra 2-hop neighborhood inspection when local selectivity is scarce (gls < 0)
        # and avoids dead-end restarts compared to B when gls is strongly negative.
        upper_comps = int((M / 2.0) * layers)
        hop_factor = 1.12 if gls >= -0.3 else (0.88 + 0.08 * min(3.0, abs(gls)))
        layer0_comps = int(min(n, (ef_search * max(2, M // 2) * hop_factor) / max(0.06, math.sqrt(eff_sigma_l)))) * max(1, num_segments)
        total_comps = upper_comps + layer0_comps
        trav_ms = (total_comps * self.us_per_hnsw_hop * 1.05) / 1000.0
        dist_ms = (total_comps * self._dist_unit_us(dim)) / 1000.0
        mult = self.feedback_multipliers.get("C", 1.0)
        total = (trav_ms + dist_ms) * mult
        return StrategyCostV2("C", 0.0, trav_ms, dist_ms, total, total_comps)

    def estimate_all(
        self,
        total_objects: int,
        candidate_count: int,
        sigma_l_hat: float,
        gls: float,
        dim: int = 64,
        num_pred_cols: int = 1,
        M: int = 16,
        ef_search: int = 50,
        num_segments: int = 1,
    ) -> tuple[str, dict[str, StrategyCostV2]]:
        ca = self.estimate_a(total_objects, candidate_count, dim=dim, num_pred_cols=num_pred_cols, num_segments=num_segments)
        cb = self.estimate_b(total_objects, sigma_l_hat, dim=dim, M=M, ef_search=ef_search, num_segments=num_segments)
        cc = self.estimate_c(total_objects, sigma_l_hat, gls, dim=dim, M=M, ef_search=ef_search, num_segments=num_segments)
        costs = {"A": ca, "B": cb, "C": cc}
        best = min(costs.keys(), key=lambda s: costs[s].total_cost_ms)
        return best, costs
