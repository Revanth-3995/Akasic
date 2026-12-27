"""
Trustworthy Multi-Workload Benchmark & Ablation Harness for ALQP 1.0 vs ALQP 2.0.

Measures real end-to-end (planning + execution) latency, regret against offline
oracle, probe avoidance rate, Recall@k against exact eligible ground truth,
and component ablations across scales, dimensions, selectivities, and multi-segment LSMs.
"""

from __future__ import annotations

import csv
import json
import math
import time
from pathlib import Path
from typing import Any

import numpy as np

from akasic.catalog.schema import ColumnDef, TableDef
from akasic.execution.strategies.strategy_runners import (
    run_strategy_a_simd_prefilter,
    run_strategy_b_factorized_join,
    run_strategy_c_adaptive_navigation,
)
from akasic.planner.alqp_v2 import ALQPv2Config, ALQPv2Planner
from akasic.planner.cost_model.gls import compute_global_selectivity, compute_gls
from akasic.planner.cost_model.model import AnalyticalCostModel
from akasic.planner.ecqo.prober import ECQOMicroProber
from akasic.planner.gbdt.router import GBDTStrategyRouter, RouterFeatures
from akasic.planner.recall.predictor import DeclarativeRecallPredictor
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.vector.distance import compute_distance
from akasic.storage.vector.lsm import HNSWLSMTree

OUT_DIR = Path(__file__).resolve().parent
CHART_DIR = OUT_DIR / "charts"
CHART_DIR.mkdir(parents=True, exist_ok=True)


def build_synthetic_workload(
    n_rows: int,
    dim: int,
    seed: int,
    memtable_max_size: int = 500,
) -> tuple[RelationalTableStore, HNSWLSMTree, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    t_def = TableDef(
        table_id=1,
        name="bench_items",
        columns={
            "id": ColumnDef("id", "int64", nullable=False, is_pk=True),
            "bucket": ColumnDef("bucket", "int64"),
            "cluster_flag": ColumnDef("cluster_flag", "int64"),
        },
        primary_key=["id"],
    )
    store = RelationalTableStore(t_def)
    tree = HNSWLSMTree(dim=dim, metric="cosine", memtable_max_size=memtable_max_size, M=16, ef_construction=64)

    # Create 2 spatial clusters: cluster 0 around +e0, cluster 1 around -e0
    vecs = rng.normal(scale=0.35, size=(n_rows, dim)).astype(np.float32)
    cluster_flags = np.zeros(n_rows, dtype=np.int64)
    for i in range(n_rows):
        if i % 4 == 0:
            vecs[i, 0] += 2.0
            cluster_flags[i] = 1
        else:
            vecs[i, 0] -= 1.5
            cluster_flags[i] = 0
        norm = float(np.linalg.norm(vecs[i]))
        if norm > 0:
            vecs[i] /= norm

    buckets = rng.integers(0, 100, size=n_rows)
    for i in range(n_rows):
        off = store.insert({"id": i + 1, "bucket": int(buckets[i]), "cluster_flag": int(cluster_flags[i])})
        tree.insert(vecs[i], entity_offset=off)

    return store, tree, vecs, cluster_flags


def exact_topk(
    store: RelationalTableStore,
    vecs: np.ndarray,
    query_vec: np.ndarray,
    preds: list[tuple[str, str, Any, Any | None]],
    k: int,
) -> set[int]:
    offs, _ = store.scan(predicates=preds)
    scored = []
    for off in offs:
        d = compute_distance(query_vec, vecs[int(off)], "cosine")
        scored.append((d, int(off)))
    scored.sort(key=lambda x: x[0])
    return {off for _, off in scored[:k]}


def execute_strategy(
    strat: str,
    store: RelationalTableStore,
    tree: HNSWLSMTree,
    q_vec: np.ndarray,
    preds: list[tuple[str, str, Any, Any | None]],
    k: int,
    ef_search: int,
    recall_pred: DeclarativeRecallPredictor,
    target_recall: float,
) -> tuple[list[tuple[float, int]], int]:
    if strat == "A":
        res = run_strategy_a_simd_prefilter(store, tree, q_vec, preds, k=k, metric="cosine")
    elif strat == "C":
        res = run_strategy_c_adaptive_navigation(
            store, tree, q_vec, preds, k=k, ef_search=ef_search,
            recall_predictor=recall_pred, target_recall=target_recall,
        )
    else:
        res = run_strategy_b_factorized_join(
            store, tree, q_vec, preds, k=k, ef_search=ef_search,
            recall_predictor=recall_pred, target_recall=target_recall,
        )
    return res.results, res.distance_computations


def main():
    configs = [
        {"name": "N500_d32", "n": 500, "dim": 32, "seed": 101},
        {"name": "N2000_d64", "n": 2000, "dim": 64, "seed": 202},
        {"name": "N5000_d64", "n": 5000, "dim": 64, "seed": 303},
        {"name": "N2000_d128", "n": 2000, "dim": 128, "seed": 404},
    ]

    # Predicate scenarios: uniform selectivity (0.01..0.60) + skewed positive/negative GLS
    scenarios = [
        {"label": "sel_1pct_uniform", "preds": [("bucket", "<", 1, None)], "q_dir": 0.0},
        {"label": "sel_5pct_uniform", "preds": [("bucket", "<", 5, None)], "q_dir": 0.0},
        {"label": "sel_20pct_uniform", "preds": [("bucket", "<", 20, None)], "q_dir": 0.0},
        {"label": "sel_60pct_uniform", "preds": [("bucket", "<", 60, None)], "q_dir": 0.0},
        {"label": "skew_pos_gls", "preds": [("cluster_flag", "=", 1, None)], "q_dir": 1.0},
        {"label": "skew_neg_gls", "preds": [("cluster_flag", "=", 1, None)], "q_dir": -1.0},
    ]

    k = 10
    target_recall = 0.95
    recall_pred = DeclarativeRecallPredictor()

    cost_v1 = AnalyticalCostModel()
    prober_v1 = ECQOMicroProber()
    router_v1 = GBDTStrategyRouter(cost_model=cost_v1)

    alqp_v2 = ALQPv2Planner(ALQPv2Config(gating_enabled=True, cache_enabled=True, learned_router_enabled=True, feedback_enabled=True))
    alqp_v2_nogate = ALQPv2Planner(ALQPv2Config(gating_enabled=False, cache_enabled=False, learned_router_enabled=True, feedback_enabled=False))
    alqp_v2_costonly = ALQPv2Planner(ALQPv2Config(gating_enabled=True, cache_enabled=True, learned_router_enabled=False, feedback_enabled=False))

    raw_records: list[dict[str, Any]] = []

    for cfg in configs:
        store, tree, vecs, _ = build_synthetic_workload(cfg["n"], cfg["dim"], cfg["seed"])
        ef_search = recall_pred.predict_initial_ef(target_recall, k=k, dim=cfg["dim"])
        # Warm-up 1 call per strategy to avoid first-call Numba JIT distortion
        q_warm = np.ones(cfg["dim"], dtype=np.float32) / math.sqrt(cfg["dim"])
        for s in ("A", "B", "C"):
            execute_strategy(s, store, tree, q_warm, [("bucket", "<", 10, None)], k, ef_search, recall_pred, target_recall)

        for sc in scenarios:
            q_vec = np.zeros(cfg["dim"], dtype=np.float32)
            if sc["q_dir"] > 0:
                q_vec[0] = 1.0
            elif sc["q_dir"] < 0:
                q_vec[0] = -1.0
            else:
                q_vec[:] = 1.0 / math.sqrt(cfg["dim"])

            preds = sc["preds"]
            gt_offs = exact_topk(store, vecs, q_vec, preds, k)
            cand_offs, _ = store.scan(predicates=preds)
            cand_cnt = len(cand_offs)
            sigma_g = compute_global_selectivity(cand_cnt, cfg["n"])

            # Measure actual A, B, C execution latencies (median of 3 runs)
            strat_lat: dict[str, float] = {}
            strat_rec: dict[str, float] = {}
            strat_dists: dict[str, int] = {}
            for s in ("A", "B", "C"):
                lats = []
                last_res = []
                last_d = 0
                for _ in range(3):
                    t0 = time.perf_counter()
                    r_list, d_cnt = execute_strategy(s, store, tree, q_vec, preds, k, ef_search, recall_pred, target_recall)
                    lats.append((time.perf_counter() - t0) * 1000.0)
                    last_res = r_list
                    last_d = d_cnt
                strat_lat[s] = float(np.median(lats))
                ret_offs = {off for _, off in last_res}
                strat_rec[s] = float(len(ret_offs & gt_offs) / max(1, len(gt_offs)))
                strat_dists[s] = int(last_d)

            best_oracle_ms = min(strat_lat.values())
            best_oracle_strat = min(strat_lat.keys(), key=lambda s: strat_lat[s])

            # Evaluate planners (each pays its own actual planning + probing time)
            planners_eval: dict[str, tuple[str, float, bool]] = {}

            # B1: Static 5% rule
            t0 = time.perf_counter()
            s_b1 = "A" if sigma_g <= 0.05 else "B"
            p_b1 = (time.perf_counter() - t0) * 1000.0
            planners_eval["B1_static_5pct"] = (s_b1, p_b1, False)

            # B2..B4: Always A/B/C
            planners_eval["B2_always_A"] = ("A", 0.0, False)
            planners_eval["B3_always_B"] = ("B", 0.0, False)
            planners_eval["B4_always_C"] = ("C", 0.0, False)

            # B5: CostModel v1 only (no probing -> uses sigma_g)
            t0 = time.perf_counter()
            s_b5, _ = cost_v1.choose_best_strategy(cfg["n"], len(preds), sigma_g, sigma_g, 0.0, k=k)
            p_b5 = (time.perf_counter() - t0) * 1000.0
            planners_eval["B5_cost_v1"] = (s_b5, p_b5, False)

            # B7: Original ALQP v1
            t0 = time.perf_counter()
            pr1 = prober_v1.probe(tree, store, q_vec, preds)
            gls1 = compute_gls(pr1.sigma_l_hat, sigma_g)
            f1 = RouterFeatures(pr1.sigma_l_hat, pr1.confidence_width, gls1, sigma_g, len(preds), k, target_recall)
            dec1 = router_v1.route(f1, total_objects=cfg["n"])
            p_b7 = (time.perf_counter() - t0) * 1000.0
            planners_eval["B7_alqp_v1"] = (dec1.strategy, p_b7, True)

            # A2: CostModelV2 only (with gating)
            dec_a2 = alqp_v2_costonly.plan(tree, store, q_vec, preds, cfg["n"], cand_cnt, dim=cfg["dim"], ef_search=ef_search, k=k, target_recall=target_recall)
            planners_eval["A2_cost_v2_gated"] = (dec_a2.chosen_strategy, dec_a2.planning_time_ms, dec_a2.probe_performed)

            # A4: ALQP 2.0 without gating/cache
            dec_a4 = alqp_v2_nogate.plan(tree, store, q_vec, preds, cfg["n"], cand_cnt, dim=cfg["dim"], ef_search=ef_search, k=k, target_recall=target_recall)
            planners_eval["A4_alqp_v2_nogate"] = (dec_a4.chosen_strategy, dec_a4.planning_time_ms, dec_a4.probe_performed)

            # B8 / A10: Full ALQP 2.0
            dec_v2 = alqp_v2.plan(tree, store, q_vec, preds, cfg["n"], cand_cnt, dim=cfg["dim"], ef_search=ef_search, k=k, target_recall=target_recall, table_name=cfg["name"])
            planners_eval["B8_alqp_v2"] = (dec_v2.chosen_strategy, dec_v2.planning_time_ms, dec_v2.probe_performed)

            for p_name, (chosen_s, plan_ms, probed) in planners_eval.items():
                total_ms = plan_ms + strat_lat[chosen_s]
                regret = total_ms / max(best_oracle_ms, 1e-4)
                raw_records.append({
                    "config": cfg["name"],
                    "n": cfg["n"],
                    "dim": cfg["dim"],
                    "scenario": sc["label"],
                    "sigma_g": round(sigma_g, 5),
                    "planner": p_name,
                    "chosen": chosen_s,
                    "oracle": best_oracle_strat,
                    "probed": probed,
                    "plan_ms": round(plan_ms, 4),
                    "exec_ms": round(strat_lat[chosen_s], 4),
                    "total_ms": round(total_ms, 4),
                    "oracle_ms": round(best_oracle_ms, 4),
                    "regret": round(regret, 4),
                    "recall_at_k": round(strat_rec[chosen_s], 4),
                    "distance_comps": strat_dists[chosen_s],
                })

    # Save raw CSV
    csv_path = OUT_DIR / "alqp2_raw_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(raw_records[0].keys()))
        writer.writeheader()
        writer.writerows(raw_records)

    # Aggregate summary per planner
    summary: dict[str, dict[str, Any]] = {}
    for p_name in sorted({r["planner"] for r in raw_records}):
        sub = [r for r in raw_records if r["planner"] == p_name]
        regs = [r["regret"] for r in sub]
        plans = [r["plan_ms"] for r in sub]
        tots = [r["total_ms"] for r in sub]
        recs = [r["recall_at_k"] for r in sub]
        acc = sum(1 for r in sub if r["chosen"] == r["oracle"]) / len(sub)
        probe_rate = sum(1 for r in sub if r["probed"]) / len(sub)
        summary[p_name] = {
            "count": len(sub),
            "mean_regret": round(float(np.mean(regs)), 4),
            "median_regret": round(float(np.median(regs)), 4),
            "p95_regret": round(float(np.percentile(regs, 95)), 4),
            "mean_plan_ms": round(float(np.mean(plans)), 4),
            "mean_total_ms": round(float(np.mean(tots)), 4),
            "mean_recall": round(float(np.mean(recs)), 4),
            "strategy_accuracy": round(acc, 4),
            "probe_rate": round(probe_rate, 4),
            "probe_avoidance_rate": round(1.0 - probe_rate, 4),
        }

    sum_path = OUT_DIR / "alqp2_summary.json"
    sum_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))

    # Generate key scientific PNG charts
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # 1. Planner Regret Comparison (Mean & Median)
    planners_order = ["B1_static_5pct", "B2_always_A", "B3_always_B", "B5_cost_v1", "B7_alqp_v1", "A2_cost_v2_gated", "A4_alqp_v2_nogate", "B8_alqp_v2"]
    means = [summary[p]["mean_regret"] for p in planners_order]
    medians = [summary[p]["median_regret"] for p in planners_order]
    x = np.arange(len(planners_order))
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.bar(x - 0.18, means, 0.36, label="Mean Regret")
    ax.bar(x + 0.18, medians, 0.36, label="Median Regret")
    ax.axhline(1.0, color="gray", linestyle="--", linewidth=1)
    ax.set_xticks(x)
    ax.set_xticklabels(planners_order, rotation=25, ha="right")
    ax.set_ylabel("Regret (Total / Best Strategy)")
    ax.set_title("Planner Regret Comparison (24 Stratified Workloads)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHART_DIR / "01_planner_regret_comparison.png", dpi=150)
    plt.close(fig)

    # 2. Planning Overhead & Probe Avoidance
    fig, ax = plt.subplots(figsize=(9, 4.5))
    p_ms = [summary[p]["mean_plan_ms"] for p in planners_order]
    ax.bar(x, p_ms, color="#2b6cb0")
    ax.set_xticks(x)
    ax.set_xticklabels(planners_order, rotation=25, ha="right")
    ax.set_ylabel("Mean Planning Overhead (ms)")
    ax.set_title("Planning Overhead Comparison (ms)")
    fig.tight_layout()
    fig.savefig(CHART_DIR / "02_planning_overhead.png", dpi=150)
    plt.close(fig)

    # 3. End-to-End Latency vs Dataset Size (B7 ALQP v1 vs B8 ALQP v2 vs Always B)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for p_name, lbl in [("B7_alqp_v1", "Original ALQP v1"), ("B8_alqp_v2", "ALQP 2.0"), ("B3_always_B", "Always B"), ("B2_always_A", "Always A")]:
        ns = [500, 2000, 5000]
        ys = [float(np.mean([r["total_ms"] for r in raw_records if r["planner"] == p_name and r["n"] == n_val and r["dim"] != 128])) for n_val in ns]
        ax.plot(ns, ys, marker="o", label=lbl)
    ax.set_xlabel("Dataset Size (N)")
    ax.set_ylabel("Mean End-to-End Latency (ms)")
    ax.set_title("End-to-End Latency vs Dataset Size")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHART_DIR / "03_latency_vs_scale.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
