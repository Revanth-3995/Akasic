"""
Cost-Sensitive Learned Strategy Router, Confidence Calibration,
and Bounded EWMA Execution Feedback (ALQP 2.0).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.tree import DecisionTreeClassifier

from akasic.planner.alqp_v2.cost_model_v2 import ScaleAwareCostModel, StrategyCostV2

STRATEGY_MAP = {0: "A", 1: "B", 2: "C"}
INV_STRATEGY_MAP = {"A": 0, "B": 1, "C": 2}


@dataclass
class RouterFeaturesV2:
    total_objects: int
    candidate_count: int
    dim: int
    sigma_g: float
    sigma_l_hat: float
    ci_width: float
    gls: float
    num_pred_cols: int
    k: int
    target_recall: float
    num_segments: int
    tombstone_ratio: float
    cost_a_ms: float
    cost_b_ms: float
    cost_c_ms: float

    def to_array(self) -> np.ndarray:
        return np.array(
            [
                float(np.log1p(max(0, self.total_objects))),
                float(np.log1p(max(0, self.candidate_count))),
                float(self.dim),
                float(self.sigma_g),
                float(self.sigma_l_hat),
                float(self.ci_width),
                float(self.gls),
                float(self.num_pred_cols),
                float(self.k),
                float(self.target_recall),
                float(self.num_segments),
                float(self.tombstone_ratio),
                float(self.cost_a_ms),
                float(self.cost_b_ms),
                float(self.cost_c_ms),
            ],
            dtype=np.float32,
        )


class ExecutionFeedbackTracker:
    """Bounded EWMA multiplier calibration per strategy (freezable for deterministic eval)."""

    def __init__(self, alpha: float = 0.15, min_mult: float = 0.5, max_mult: float = 2.0, enabled: bool = True):
        self.alpha = alpha
        self.min_mult = min_mult
        self.max_mult = max_mult
        self.enabled = enabled
        self.multipliers: dict[str, float] = {"A": 1.0, "B": 1.0, "C": 1.0}
        self.updates_count: int = 0

    def observe(self, strategy: str, predicted_ms: float, actual_ms: float) -> None:
        if not self.enabled or predicted_ms <= 0.01 or actual_ms <= 0.0:
            return
        ratio = float(np.clip(actual_ms / predicted_ms, self.min_mult, self.max_mult))
        cur = self.multipliers.get(strategy, 1.0)
        self.multipliers[strategy] = float(np.clip((1.0 - self.alpha) * cur + self.alpha * ratio, self.min_mult, self.max_mult))
        self.updates_count += 1


class CostSensitiveRouterV2:
    """
    Cost-sensitive DecisionTreeClassifier trained with regret-weighted samples,
    out-of-distribution bounds, and confidence-aware CostModelV2 fallback.
    (Replaced HistGradientBoostingClassifier after benchmarking showed ~3.1 ms
    single-row predict_proba overhead vs <0.03 ms for DecisionTreeClassifier.)
    """

    def __init__(
        self,
        cost_model: ScaleAwareCostModel | None = None,
        confidence_margin: float = 0.15,
    ):
        self.cost_model = cost_model or ScaleAwareCostModel()
        self.confidence_margin = confidence_margin
        self.model: DecisionTreeClassifier | None = None
        self.train_bounds: tuple[np.ndarray, np.ndarray] | None = None
        self._fit_bootstrap()

    def fit_from_records(self, records: list[dict[str, Any]]) -> None:
        """
        Train on measured multi-strategy execution records.
        Each record must provide RouterFeaturesV2 fields + latencies {"A": ms, "B": ms, "C": ms}.
        Sample weight = relative regret penalty of worst misprediction so costly mistakes dominate.
        """
        X_list: list[np.ndarray] = []
        y_list: list[int] = []
        w_list: list[float] = []
        for rec in records:
            lats = rec["latencies"]
            best_s = min(lats.keys(), key=lambda s: lats[s])
            best_lat = max(lats[best_s], 1e-4)
            second_lat = sorted(lats.values())[1]
            # Cost-sensitive weight: how expensive is choosing the second-best / worst strategy?
            regret_gap = max(0.1, (second_lat - best_lat) / best_lat)
            feats = rec["features"]
            X_list.append(feats.to_array())
            y_list.append(INV_STRATEGY_MAP[best_s])
            w_list.append(float(np.clip(1.0 + regret_gap, 1.0, 10.0)))

        X = np.vstack(X_list)
        y = np.array(y_list, dtype=np.int64)
        w = np.array(w_list, dtype=np.float32)

        clf = DecisionTreeClassifier(
            max_depth=5,
            min_samples_leaf=8,
            random_state=42,
        )
        clf.fit(X, y, sample_weight=w)
        self.model = clf
        self.train_bounds = (np.min(X, axis=0), np.max(X, axis=0))

    def _fit_bootstrap(self) -> None:
        """Bootstrap on diverse multi-scale, multi-dim CostModelV2 grid (no fixed N=20k)."""
        rng = np.random.default_rng(4202)
        records: list[dict[str, Any]] = []
        for _ in range(900):
            n_obj = int(rng.choice([250, 500, 1000, 2000, 5000, 10000, 20000, 50000]))
            dim = int(rng.choice([16, 32, 64, 128, 256]))
            sg = float(rng.uniform(0.001, 0.90))
            gls = float(rng.uniform(-2.5, 2.5))
            sl = float(np.clip(sg * (2.0 ** gls), 0.0005, 1.0))
            k = int(rng.choice([1, 5, 10, 20, 50]))
            n_seg = int(rng.choice([1, 2, 4]))
            n_pred = int(rng.choice([1, 2, 3]))
            recall = float(rng.choice([0.80, 0.90, 0.95, 0.98]))
            cand = max(1, int(n_obj * sg))
            _, costs = self.cost_model.estimate_all(
                total_objects=n_obj,
                candidate_count=cand,
                sigma_l_hat=sl,
                gls=gls,
                dim=dim,
                num_pred_cols=n_pred,
                M=16,
                ef_search=max(k, int(11 * np.sqrt(dim / 32.0) * (-np.log(max(1.0 - recall, 0.005))))),
                num_segments=n_seg,
            )
            feats = RouterFeaturesV2(
                total_objects=n_obj,
                candidate_count=cand,
                dim=dim,
                sigma_g=sg,
                sigma_l_hat=sl,
                ci_width=float(rng.uniform(0.03, 0.25)),
                gls=gls,
                num_pred_cols=n_pred,
                k=k,
                target_recall=recall,
                num_segments=n_seg,
                tombstone_ratio=float(rng.uniform(0.0, 0.2)),
                cost_a_ms=costs["A"].total_cost_ms,
                cost_b_ms=costs["B"].total_cost_ms,
                cost_c_ms=costs["C"].total_cost_ms,
            )
            records.append(
                {
                    "features": feats,
                    "latencies": {s: costs[s].total_cost_ms for s in ("A", "B", "C")},
                }
            )
        self.fit_from_records(records)

    def route(
        self,
        features: RouterFeaturesV2,
        costs: dict[str, StrategyCostV2],
        use_learned: bool = True,
    ) -> tuple[str, float, bool, str]:
        """Returns (chosen_strategy, confidence, fallback_used, reason)."""
        cost_best = min(costs.keys(), key=lambda s: costs[s].total_cost_ms)
        if not use_learned or self.model is None:
            return cost_best, 1.0, True, "cost_model_direct"

        x = features.to_array().reshape(1, -1)
        if self.train_bounds is not None:
            lo, hi = self.train_bounds
            # Check OOD on scale/dim (indices 0 and 2)
            if x[0, 0] < lo[0] - 0.5 or x[0, 0] > hi[0] + 0.5 or x[0, 2] > hi[2] * 1.5:
                return cost_best, 0.5, True, "ood_fallback_to_cost_model"

        probs = self.model.predict_proba(x)[0]
        sorted_p = np.sort(probs)[::-1]
        margin = float(sorted_p[0] - sorted_p[1]) if len(sorted_p) > 1 else float(sorted_p[0])
        pred_cls = int(np.argmax(probs))
        # Map classifier class index safely via self.model.classes_
        real_cls = int(self.model.classes_[pred_cls]) if hasattr(self.model, "classes_") else pred_cls
        learned_strat = STRATEGY_MAP.get(real_cls, cost_best)

        if margin < self.confidence_margin:
            return cost_best, margin, True, f"low_confidence_margin({margin:.2f}<{self.confidence_margin})"

        # Guard against severe cost-model disagreement (>2.5x predicted cost)
        if costs[learned_strat].total_cost_ms > costs[cost_best].total_cost_ms * 2.5:
            return cost_best, margin, True, f"cost_guard_override({learned_strat}->{cost_best})"

        return learned_strat, margin, False, f"learned_router(margin={margin:.2f})"
