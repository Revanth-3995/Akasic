"""
Disposable diagnostic script for Phase 1 ALQP Audit.
Analyzes rq1_alqp_comparison.json and gap_alqp_ablation.json, checks GBDT router
live behavior, cost model accuracy, and GLS computation discrepancies.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np

from akasic.planner.cost_model.gls import compute_gls
from akasic.planner.cost_model.model import AnalyticalCostModel
from akasic.planner.gbdt.router import GBDTStrategyRouter, RouterFeatures


def main():
    rq1_path = ROOT / "results" / "rq1_alqp_comparison.json"
    ablation_path = ROOT / "results" / "gap_alqp_ablation.json"

    with open(rq1_path, "r", encoding="utf-8") as f:
        rq1 = json.load(f)
    with open(ablation_path, "r", encoding="utf-8") as f:
        ablation = json.load(f)

    cost_model = AnalyticalCostModel()
    router = GBDTStrategyRouter(cost_model=cost_model)

    oracle_counts = Counter(r["oracle_strategy"] for r in rq1)
    alqp_counts = Counter(r["alqp_strategy"] for r in rq1)
    static_counts = Counter(r["static_strategy"] for r in rq1)

    alqp_matches_oracle = sum(1 for r in rq1 if r["alqp_strategy"] == r["oracle_strategy"])
    cost_only_matches_oracle = 0
    no_probe_matches_oracle = 0

    regrets_full = []
    regrets_full_exec_only = []
    regrets_cost_only = []
    regrets_no_probe = []
    outliers = []

    for idx, r in enumerate(rq1):
        sg = float(r["sigma_g"])
        gls = float(r["measured_gls"])
        sl = float(r["sigma_l_est"])
        oracle_lat = float(r["oracle_latency_ms"])
        strat_lats = {"A": float(r["lat_A_ms"]), "B": float(r["lat_B_ms"]), "C": float(r["lat_C_ms"])}

        alqp_strat = r["alqp_strategy"]
        alqp_plan_ms = float(r["alqp_plan_ms"])
        alqp_exec_lat = strat_lats[alqp_strat]
        regrets_full.append((alqp_exec_lat + alqp_plan_ms) / oracle_lat)
        regrets_full_exec_only.append(alqp_exec_lat / oracle_lat)

        c_only, _ = cost_model.choose_best_strategy(
            total_objects=1200, num_predicate_cols=1, sigma_g=sg, sigma_l_hat=sl, gls=gls, k=10
        )
        if c_only == r["oracle_strategy"]:
            cost_only_matches_oracle += 1
        regrets_cost_only.append((strat_lats[c_only] + 0.3) / oracle_lat)

        c_np, _ = cost_model.choose_best_strategy(
            total_objects=1200, num_predicate_cols=1, sigma_g=sg, sigma_l_hat=sg, gls=0.0, k=10
        )
        if c_np == r["oracle_strategy"]:
            no_probe_matches_oracle += 1
        regrets_no_probe.append((strat_lats[c_np] + 0.5) / oracle_lat)

        if r["alqp_regret"] > 2.0:
            outliers.append({
                "row_idx": idx,
                "sigma_g": sg,
                "oracle": r["oracle_strategy"],
                "oracle_ms": oracle_lat,
                "alqp": alqp_strat,
                "alqp_ms": r["alqp_latency_ms"],
                "plan_ms": alqp_plan_ms,
                "regret": r["alqp_regret"],
            })

    # Check live GBDT router sensitivity to features
    test_cases = [
        ("low_sg_clustered", RouterFeatures(sigma_l_hat=0.40, ci_width=0.05, gls=compute_gls(0.40, 0.02), sigma_g=0.02, k=10)),
        ("low_sg_sparse", RouterFeatures(sigma_l_hat=0.01, ci_width=0.05, gls=compute_gls(0.01, 0.02), sigma_g=0.02, k=10)),
        ("high_sg_independent", RouterFeatures(sigma_l_hat=0.50, ci_width=0.05, gls=compute_gls(0.50, 0.50), sigma_g=0.50, k=10)),
        ("med_sg_depleted", RouterFeatures(sigma_l_hat=0.02, ci_width=0.05, gls=compute_gls(0.02, 0.20), sigma_g=0.20, k=10)),
    ]
    router_probes = []
    for label, feats in test_cases:
        dec = router.route(feats, total_objects=10000)
        router_probes.append({
            "case": label,
            "strategy": dec.strategy,
            "confidence": round(dec.confidence, 4),
            "fallback_to_cost_model": dec.fallback_to_cost_model,
            "probs": {k: round(v, 4) for k, v in dec.all_probabilities.items()},
            "inference_latency_ms": round(dec.inference_latency_ms, 4),
        })

    # Check tree feature importances of live bootstrap router
    feature_names = [
        "sigma_l_hat", "ci_width", "gls", "sigma_g", "num_pred_cols",
        "k", "target_recall", "graph_hops", "est_fanout",
        "l3_saturation", "mem_bandwidth", "buffer_hit_rate",
    ]
    live_importances = {
        name: round(float(val), 4)
        for name, val in zip(feature_names, router.model.feature_importances_)
    }

    summary = {
        "n_rq1_rows": len(rq1),
        "ablation_reported": ablation,
        "strategy_distribution": {
            "oracle": dict(oracle_counts),
            "alqp": dict(alqp_counts),
            "static": dict(static_counts),
        },
        "oracle_match_rate": {
            "full_alqp": f"{alqp_matches_oracle}/{len(rq1)} ({alqp_matches_oracle/len(rq1)*100:.1f}%)",
            "cost_model_only_N1200": f"{cost_only_matches_oracle}/{len(rq1)} ({cost_only_matches_oracle/len(rq1)*100:.1f}%)",
            "no_probing_N1200": f"{no_probe_matches_oracle}/{len(rq1)} ({no_probe_matches_oracle/len(rq1)*100:.1f}%)",
        },
        "regret_breakdown": {
            "full_alqp_mean": round(float(np.mean(regrets_full)), 3),
            "full_alqp_median": round(float(np.median(regrets_full)), 3),
            "full_alqp_exec_only_mean": round(float(np.mean(regrets_full_exec_only)), 3),
            "full_alqp_exec_only_median": round(float(np.median(regrets_full_exec_only)), 3),
            "cost_only_mean": round(float(np.mean(regrets_cost_only)), 3),
            "cost_only_median": round(float(np.median(regrets_cost_only)), 3),
            "no_probe_mean": round(float(np.mean(regrets_no_probe)), 3),
            "no_probe_median": round(float(np.median(regrets_no_probe)), 3),
            "mean_plan_ms": round(float(np.mean([r["alqp_plan_ms"] for r in rq1])), 3),
            "mean_oracle_ms": round(float(np.mean([r["oracle_latency_ms"] for r in rq1])), 3),
            "median_plan_ms": round(float(np.median([r["alqp_plan_ms"] for r in rq1])), 3),
            "median_oracle_ms": round(float(np.median([r["oracle_latency_ms"] for r in rq1])), 3),
        },
        "high_regret_outliers": outliers,
        "live_router_probes": router_probes,
        "live_router_feature_importances": live_importances,
    }

    out_path = ROOT / "AKASIC_PHASE_1_AUDIT" / "evidence" / "diagnostics" / "alqp_analysis.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"Wrote ALQP analysis to {out_path}")


if __name__ == "__main__":
    main()
