"""
Analytical Hardware-Calibrated Cost Model for Akasic-Hybrid.

Estimates execution costs in Distance Computation Equivalents (DCE):
- Cost A (SIMD Pre-filtering): c_scan * N * |cols(P)| + min(sigma_g * N, C_search)
- Cost B (Factorized Native Traversal-Join): C_traverse + C_bottom(sigma_l_hat) + c_pred * V_visited + C_join
- Cost C (Adaptive Local Navigation): C_traverse + ef * E[b_h(sigma_l_hat)]
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

from akasic.storage.vector.distance import compute_distance


@dataclass
class HardwareCoefficients:
    c_scan: float = 0.005   # relative cost of scanning one columnar value vs one distance comp
    c_pred: float = 0.015   # relative cost of evaluating a predicate on a value
    c_dist: float = 1.0     # normalized base unit: 1 distance computation


@dataclass
class CostEstimate:
    strategy: str
    total_cost: float
    c_scan_cost: float = 0.0
    c_traverse_cost: float = 0.0
    c_bottom_cost: float = 0.0
    c_predicate_cost: float = 0.0
    details: str = ""


class AnalyticalCostModel:
    def __init__(self, coefficients: HardwareCoefficients | None = None):
        self.coeffs = coefficients or self.calibrate()

    @staticmethod
    def calibrate(dim: int = 64) -> HardwareCoefficients:
        """Microbenchmark to estimate machine-specific cost ratios."""
        u = np.random.randn(dim).astype(np.float32)
        v = np.random.randn(dim).astype(np.float32)

        # 1. Measure distance computation time
        iters_dist = 5000
        t0 = time.perf_counter()
        for _ in range(iters_dist):
            compute_distance(u, v, "cosine")
        t_dist_total = time.perf_counter() - t0
        t_one_dist = max(t_dist_total / iters_dist, 1e-9)

        # 2. Measure columnar scan memory copy / compare
        test_col = np.random.rand(10000).astype(np.float32)
        t0 = time.perf_counter()
        for _ in range(100):
            _ = test_col > 0.5
        t_scan_total = time.perf_counter() - t0
        t_one_scan = max((t_scan_total / 100) / 10000, 1e-11)

        # Ratios
        c_scan = float(np.clip(t_one_scan / t_one_dist, 0.0001, 0.05))
        c_pred = float(np.clip(c_scan * 3.0, 0.0005, 0.10))

        return HardwareCoefficients(c_scan=c_scan, c_pred=c_pred, c_dist=1.0)

    def estimate_cost_a(
        self,
        total_objects: int,
        num_predicate_cols: int,
        sigma_g: float,
        k: int,
    ) -> CostEstimate:
        """
        Strategy A: SIMD Pre-filtering.
        Cost = c_scan * N * |cols(P)| + sigma_g * N distance evaluations.
        """
        scan_cost = self.coeffs.c_scan * total_objects * num_predicate_cols
        survivors = max(1, int(total_objects * sigma_g))
        dist_cost = self.coeffs.c_dist * survivors

        total = scan_cost + dist_cost
        return CostEstimate(
            strategy="A",
            total_cost=total,
            c_scan_cost=scan_cost,
            c_bottom_cost=dist_cost,
            details=f"SIMD Scan {total_objects} rows -> {survivors} exact distances",
        )

    def estimate_cost_b(
        self,
        total_objects: int,
        sigma_l_hat: float,
        k: int,
        M: int = 16,
        ef: int = 50,
        layers: int = 4,
    ) -> CostEstimate:
        """
        Strategy B: Factorized Native Traversal-Join.
        C_traverse = (M/2) * 2 * h
        C_bottom = min(N, M * ef / max(sigma_l_hat, 0.01))
        """
        c_traverse = (M / 2.0) * 2.0 * max(1, layers)
        effective_sigma_l = max(sigma_l_hat, 0.01)
        c_bottom = min(float(total_objects), (M * ef) / effective_sigma_l)
        pred_cost = self.coeffs.c_pred * c_bottom

        total = c_traverse + c_bottom + pred_cost
        return CostEstimate(
            strategy="B",
            total_cost=total,
            c_traverse_cost=c_traverse,
            c_bottom_cost=c_bottom,
            c_predicate_cost=pred_cost,
            details=f"Inline join with sigma_l={effective_sigma_l:.3f}, estimated expansions={c_bottom:.1f}",
        )

    def estimate_cost_c(
        self,
        total_objects: int,
        sigma_l_hat: float,
        gls: float,
        k: int,
        M: int = 16,
        ef: int = 50,
        layers: int = 4,
    ) -> CostEstimate:
        """
        Strategy C: Adaptive Local Navigation.
        Effective branching factor adapts to local sparsity; blind 2-hop navigation
        avoids local dead ends at moderate penalty.
        """
        c_traverse = (M / 2.0) * 2.0 * max(1, layers)
        if gls >= -0.5:
            # In dense/independent regimes, Strategy C incurs 15% monitoring overhead over Strategy B
            effective_sigma_l = max(sigma_l_hat, 0.01)
            c_bottom = min(float(total_objects), (M * ef) / effective_sigma_l) * 1.15
        else:
            # In sparse diverging voids (GLS < -0.5), blind 2-hop leaps bypass candidate dead ends
            branching = M * 1.25
            c_bottom = min(float(total_objects), branching * ef * (1.0 + 0.25 * abs(gls)))

        pred_cost = self.coeffs.c_pred * c_bottom * 1.2
        total = c_traverse + c_bottom + pred_cost
        return CostEstimate(
            strategy="C",
            total_cost=total,
            c_traverse_cost=c_traverse,
            c_bottom_cost=c_bottom,
            c_predicate_cost=pred_cost,
            details=f"Adaptive navigation with GLS={gls:.2f}, estimated expansions={c_bottom:.1f}",
        )

    def choose_best_strategy(
        self,
        total_objects: int,
        num_predicate_cols: int,
        sigma_g: float,
        sigma_l_hat: float,
        gls: float,
        k: int,
    ) -> tuple[str, dict[str, CostEstimate]]:
        """Evaluate analytical costs for A, B, C and select minimum cost strategy."""
        cA = self.estimate_cost_a(total_objects, num_predicate_cols, sigma_g, k)
        cB = self.estimate_cost_b(total_objects, sigma_l_hat, k)
        cC = self.estimate_cost_c(total_objects, sigma_l_hat, gls, k)

        estimates = {"A": cA, "B": cB, "C": cC}
        best = min(estimates.keys(), key=lambda s: estimates[s].total_cost)
        return best, estimates

