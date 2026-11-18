"""
Planner Telemetry, Audit Logger and EXPLAIN Formatter for Akasic-Hybrid.

Implements:
- Logging of query plans, ECQO micro-probes, hardware snapshots, and execution telemetry
- Comprehensive EXPLAIN and EXPLAIN ANALYZE report generator
"""

from __future__ import annotations
import json
import time
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional

from akasic.planner.cost_model.model import CostEstimate
from akasic.planner.ecqo.prober import ProbeResult
from akasic.planner.gbdt.router import RoutingDecision


@dataclass
class PlanAuditRecord:
    query_id: int
    query_text: str
    target_recall: float
    predicates: List[str]
    sigma_g: float
    sigma_l_hat: float
    confidence_width: float
    gls: float
    chosen_strategy: str
    router_confidence: float
    fallback_used: bool
    planning_time_ms: float
    probe_overhead_ms: float
    cost_estimates: Dict[str, float]
    hardware_snapshot: Dict[str, float]
    # Execution telemetry (populated for EXPLAIN ANALYZE)
    actual_latency_ms: Optional[float] = None
    distance_computations: Optional[int] = None
    nodes_visited: Optional[int] = None
    achieved_recall: Optional[float] = None


class TelemetryLogger:
    def __init__(self):
        self.query_plans: List[PlanAuditRecord] = []
        self.sys_exec_telemetry: List[Dict[str, Any]] = []
        self._next_query_id: int = 1

    def next_query_id(self) -> int:
        qid = self._next_query_id
        self._next_query_id += 1
        return qid

    def record_plan(self, record: PlanAuditRecord):
        self.query_plans.append(record)
        if record.actual_latency_ms is not None:
            self.sys_exec_telemetry.append({
                "query_id": record.query_id,
                "strategy": record.chosen_strategy,
                "latency_ms": record.actual_latency_ms,
                "distance_computations": record.distance_computations,
                "nodes_visited": record.nodes_visited,
                "achieved_recall": record.achieved_recall,
                "l3_saturation": record.hardware_snapshot.get("l3_saturation"),
                "mem_bandwidth": record.hardware_snapshot.get("mem_bandwidth_gbps"),
                "timestamp": time.time(),
            })

    @staticmethod
    def format_explain(record: PlanAuditRecord, analyze: bool = False) -> str:
        lines = []
        lines.append("=" * 70)
        lines.append(f"AKASIC-HYBRID QUERY PLAN REPORT (Query ID: {record.query_id})")
        lines.append(f"Query: {record.query_text}")
        lines.append(f"Target Recall: {record.target_recall:.2f}")
        lines.append("-" * 70)
        lines.append("1. PREDICATES & SELECTIVITY ESTIMATES:")
        lines.append(f"   Predicates: {', '.join(record.predicates) if record.predicates else 'NONE'}")
        lines.append(f"   Global Selectivity (sigma_g): {record.sigma_g:.4f}")
        lines.append(f"   ECQO Probe Local Selectivity (sigma_l_hat): {record.sigma_l_hat:.4f} (+/- {record.confidence_width:.4f})")
        lines.append(f"   GLS Divergence Metric: {record.gls:+.3f}")
        lines.append("-" * 70)
        lines.append("2. ANALYTICAL COST ESTIMATES (Distance Computation Equivalents):")
        for s_code, c_val in record.cost_estimates.items():
            lines.append(f"   Strategy {s_code}: {c_val:.1f} DCE")
        lines.append("-" * 70)
        lines.append("3. ALQP ROUTING DECISION:")
        lines.append(f"   Selected Strategy: Strategy {record.chosen_strategy}")
        lines.append(f"   Router Confidence: {record.router_confidence:.3f}")
        lines.append(f"   Cost-Model Fallback: {'YES' if record.fallback_used else 'NO'}")
        lines.append(f"   Planning Latency: {record.planning_time_ms:.3f} ms (Probe: {record.probe_overhead_ms:.3f} ms)")
        lines.append("-" * 70)
        lines.append("4. HARDWARE TELEMETRY SNAPSHOT:")
        lines.append(f"   L3-Saturation Proxy: {record.hardware_snapshot.get('l3_saturation', 0.0):.2f}")
        lines.append(f"   Memory Bandwidth Proxy: {record.hardware_snapshot.get('mem_bandwidth_gbps', 0.0):.1f} GB/s")

        if analyze:
            lines.append("-" * 70)
            lines.append("5. EXECUTION PROFILING (EXPLAIN ANALYZE):")
            lines.append(f"   Actual Execution Latency: {record.actual_latency_ms:.3f} ms")
            lines.append(f"   Distance Computations: {record.distance_computations}")
            lines.append(f"   Graph / Candidate Nodes Visited: {record.nodes_visited}")
            if record.achieved_recall is not None:
                lines.append(f"   Achieved Recall: {record.achieved_recall:.4f}")
        lines.append("=" * 70)
        return "\n".join(lines)

