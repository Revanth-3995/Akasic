"""
Empirical Router & Residual-Corrected Analytical Cost Model (Phase 5C).
Loads `empirical_model.pkl` trained on measured latencies & quality-constrained labels,
with deterministic fallback to ScaleAwareCostModel when unavailable or OOD.
"""

from __future__ import annotations

import math
import pickle
from pathlib import Path
from typing import Any

import numpy as np

from akasic.planner.alqp_v2.cost_model_v2 import ScaleAwareCostModel, StrategyCostV2
from akasic.planner.alqp_v2.router_v2 import INV_STRATEGY_MAP, STRATEGY_MAP, RouterFeaturesV2

_DEFAULT_ARTIFACT = Path(__file__).resolve().parent / "empirical_model.pkl"


class EmpiricalArtifactMixin:
    def __init__(self, artifact_path: Path | str | None = None):
        self.artifact_path = Path(artifact_path) if artifact_path else _DEFAULT_ARTIFACT
        self.empirical_tree = None
        self.residual_models: dict[str, Any] = {}
        self.train_bounds: tuple[np.ndarray, np.ndarray] | None = None
        if self.artifact_path.is_file():
            try:
                with self.artifact_path.open("rb") as f:
                    data = pickle.load(f)
                self.empirical_tree = data.get("empirical_tree")
                self.residual_models = data.get("residual_models", {})
                self.train_bounds = data.get("train_bounds")
            except Exception:
                self.empirical_tree = None
                self.residual_models = {}


class EmpiricalDecisionRouter(EmpiricalArtifactMixin):
    """Routes using empirically trained DecisionTreeClassifier with CostModelV2 fallback."""

    def __init__(self, cost_model: ScaleAwareCostModel | None = None, artifact_path: Path | str | None = None):
        super().__init__(artifact_path=artifact_path)
        self.cost_model = cost_model or ScaleAwareCostModel()

    def route(self, features: RouterFeaturesV2, costs: dict[str, StrategyCostV2]) -> tuple[str, float, bool, str]:
        cost_best = min(costs.keys(), key=lambda s: costs[s].total_cost_ms)
        if self.empirical_tree is None:
            return cost_best, 1.0, True, "no_empirical_artifact"
        x = features.to_array().reshape(1, -1)
        probs = self.empirical_tree.predict_proba(x)[0]
        sorted_p = np.sort(probs)[::-1]
        margin = float(sorted_p[0] - sorted_p[1]) if len(sorted_p) > 1 else 1.0
        cls_idx = int(np.argmax(probs))
        real_cls = int(self.empirical_tree.classes_[cls_idx]) if hasattr(self.empirical_tree, "classes_") else cls_idx
        strat = STRATEGY_MAP.get(real_cls, cost_best)
        return strat, margin, False, f"empirical_tree(margin={margin:.2f})"


class ResidualCorrectedCostRouter(EmpiricalArtifactMixin):
    """Analytical ScaleAwareCostModel adjusted by learned per-strategy log-residual Ridge models."""

    def __init__(self, cost_model: ScaleAwareCostModel | None = None, artifact_path: Path | str | None = None):
        super().__init__(artifact_path=artifact_path)
        self.cost_model = cost_model or ScaleAwareCostModel()

    def route(self, features: RouterFeaturesV2, costs: dict[str, StrategyCostV2]) -> tuple[str, dict[str, float], str]:
        x = features.to_array().reshape(1, -1)
        adjusted: dict[str, float] = {}
        for s in ("A", "B", "C"):
            base = costs[s].total_cost_ms
            if s in self.residual_models:
                log_mult = float(np.clip(self.residual_models[s].predict(x)[0], -2.5, 2.5))
                adjusted[s] = base * math.exp(log_mult)
            else:
                adjusted[s] = base
        best = min(adjusted.keys(), key=lambda s: adjusted[s])
        return best, adjusted, "residual_corrected_cost"
