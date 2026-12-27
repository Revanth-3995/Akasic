"""
Unified ALQP 2.0 Planner Coordinator with Explainable Telemetry Contract.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from akasic.planner.alqp_v2.cost_model_v2 import ScaleAwareCostModel, StrategyCostV2
from akasic.planner.alqp_v2.prober_v2 import AdaptiveProberV2, ProbeResultV2
from akasic.planner.alqp_v2.router_v2 import (
    CostSensitiveRouterV2,
    ExecutionFeedbackTracker,
    RouterFeaturesV2,
)
from akasic.planner.cost_model.gls import compute_global_selectivity, compute_gls
from akasic.storage.relational.store import INF_TS, RelationalTableStore
from akasic.storage.vector.lsm import HNSWLSMTree


@dataclass
class ALQPv2Config:
    gating_enabled: bool = True
    cache_enabled: bool = True
    learned_router_enabled: bool = True
    feedback_enabled: bool = True
    confidence_margin: float = 0.15


@dataclass
class ALQPv2Decision:
    planner_version: str
    chosen_strategy: str
    sigma_g: float
    sigma_l_hat: float
    gls: float
    ci_width: float
    probe_performed: bool
    probe_reason: str
    probe_sampled_count: int
    probe_segments_probed: int
    probe_duration_ms: float
    cache_status: str
    confidence: float
    fallback_used: bool
    fallback_reason: str
    planning_time_ms: float
    costs: dict[str, StrategyCostV2]
    human_explanation: str
    metric_provenance: dict[str, str] = field(default_factory=dict)


class ALQPv2Planner:
    def __init__(self, config: ALQPv2Config | None = None):
        self.config = config or ALQPv2Config()
        self.feedback = ExecutionFeedbackTracker(enabled=self.config.feedback_enabled)
        self.cost_model = ScaleAwareCostModel(feedback_multipliers=self.feedback.multipliers)
        self.prober = AdaptiveProberV2(
            cost_model=self.cost_model,
            gating_enabled=self.config.gating_enabled,
            cache_enabled=self.config.cache_enabled,
        )
        self.router = CostSensitiveRouterV2(
            cost_model=self.cost_model,
            confidence_margin=self.config.confidence_margin,
        )

    def plan(
        self,
        vector_tree: HNSWLSMTree | None,
        table_store: RelationalTableStore,
        query_vector: np.ndarray,
        predicates: list[tuple[str, str, Any, Any | None]],
        total_objects: int,
        candidate_count: int,
        dim: int = 64,
        M: int = 16,
        ef_search: int = 50,
        k: int = 10,
        target_recall: float = 0.95,
        snapshot_ts: int = INF_TS,
        reader_txn_id: int = 0,
        db_id: str = "default",
        table_name: str = "default",
        index_name: str = "default",
        generation: int = 0,
    ) -> ALQPv2Decision:
        t0 = time.perf_counter()
        sigma_g = compute_global_selectivity(candidate_count, max(1, total_objects))
        num_segments = (
            max(1, len(vector_tree.segments) + (1 if len(vector_tree.memtable) > 0 else 0))
            if vector_tree is not None
            else 1
        )
        tombstone_ratio = 0.0
        if vector_tree is not None:
            tot_v = len(vector_tree.memtable) + sum(s.num_vectors for s in vector_tree.segments)
            tot_t = len(vector_tree.memtable.tombstones) + sum(s.tombstone_count for s in vector_tree.segments)
            tombstone_ratio = float(tot_t / max(1, tot_v))

        if vector_tree is not None and (len(vector_tree.memtable) > 0 or len(vector_tree.segments) > 0) and predicates:
            probe_res = self.prober.probe(
                vector_tree=vector_tree,
                table_store=table_store,
                query_vector=query_vector,
                predicates=predicates,
                total_objects=total_objects,
                candidate_count=candidate_count,
                sigma_g=sigma_g,
                dim=dim,
                M=M,
                ef_search=ef_search,
                k=k,
                snapshot_ts=snapshot_ts,
                reader_txn_id=reader_txn_id,
                db_id=db_id,
                table_name=table_name,
                index_name=index_name,
                generation=generation,
            )
        else:
            probe_res = ProbeResultV2(
                sigma_l_hat=sigma_g,
                ci_width=0.0,
                samples_taken=0,
                segments_probed=0,
                overhead_ms=0.0,
                probe_performed=False,
                probe_reason="no_predicates_or_empty_vectors",
                cache_status="BYPASSED",
            )

        gls = compute_gls(probe_res.sigma_l_hat, sigma_g)
        _, costs = self.cost_model.estimate_all(
            total_objects=total_objects,
            candidate_count=candidate_count,
            sigma_l_hat=probe_res.sigma_l_hat,
            gls=gls,
            dim=dim,
            num_pred_cols=max(1, len(predicates)),
            M=M,
            ef_search=ef_search,
            num_segments=num_segments,
        )

        feats = RouterFeaturesV2(
            total_objects=total_objects,
            candidate_count=candidate_count,
            dim=dim,
            sigma_g=sigma_g,
            sigma_l_hat=probe_res.sigma_l_hat,
            ci_width=probe_res.ci_width,
            gls=gls,
            num_pred_cols=max(1, len(predicates)),
            k=k,
            target_recall=target_recall,
            num_segments=num_segments,
            tombstone_ratio=tombstone_ratio,
            cost_a_ms=costs["A"].total_cost_ms,
            cost_b_ms=costs["B"].total_cost_ms,
            cost_c_ms=costs["C"].total_cost_ms,
        )
        chosen, conf, fb_used, fb_reason = self.router.route(
            feats, costs, use_learned=self.config.learned_router_enabled
        )
        plan_ms = (time.perf_counter() - t0) * 1000.0

        explanation = (
            f"Strategy {chosen} selected ({fb_reason}); "
            f"candidates={candidate_count}/{total_objects} (sigma_g={sigma_g:.4f}, "
            f"sigma_l_hat={probe_res.sigma_l_hat:.4f}, gls={gls:.2f}); "
            f"probe={probe_res.probe_performed} ({probe_res.probe_reason}, cache={probe_res.cache_status}); "
            f"costs(ms): A={costs['A'].total_cost_ms:.3f}, B={costs['B'].total_cost_ms:.3f}, C={costs['C'].total_cost_ms:.3f}."
        )
        provenance = {
            "candidate_count": "MEASURED",
            "total_objects": "MEASURED",
            "sigma_g": "DERIVED",
            "sigma_l_hat": "ESTIMATED" if probe_res.probe_performed else "DERIVED",
            "gls": "DERIVED",
            "probe_duration_ms": "MEASURED",
            "planning_time_ms": "MEASURED",
            "cost_estimates": "ESTIMATED",
        }
        return ALQPv2Decision(
            planner_version="alqp_v2",
            chosen_strategy=chosen,
            sigma_g=sigma_g,
            sigma_l_hat=probe_res.sigma_l_hat,
            gls=gls,
            ci_width=probe_res.ci_width,
            probe_performed=probe_res.probe_performed,
            probe_reason=probe_res.probe_reason,
            probe_sampled_count=probe_res.samples_taken,
            probe_segments_probed=probe_res.segments_probed,
            probe_duration_ms=probe_res.overhead_ms,
            cache_status=probe_res.cache_status,
            confidence=conf,
            fallback_used=fb_used,
            fallback_reason=fb_reason,
            planning_time_ms=plan_ms,
            costs=costs,
            human_explanation=explanation,
            metric_provenance=provenance,
        )

    def record_execution_feedback(self, strategy: str, predicted_ms: float, actual_ms: float) -> None:
        self.feedback.observe(strategy, predicted_ms, actual_ms)
