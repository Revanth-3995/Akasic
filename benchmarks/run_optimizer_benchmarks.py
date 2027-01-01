"""
Phase 5B & 5D Comprehensive Benchmark Suite:
- Track A: Held-out component & quality-aware oracle evaluation across N=500..25,000,
  dimensions 32..128, selectivities 1%..80%, uniform & skewed distributions.
- Track B: True End-to-End SQL execution through akasic.connect().execute() with
  time.perf_counter_ns().
- Statistical summary (mean, median, IQR, p90, p95, geometric mean paired speedup,
  recall attainment, probe avoidance) + PNG/SVG charts.
"""

from __future__ import annotations

import csv
import json
import math
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np

import akasic
from akasic.catalog.schema import ColumnDef, TableDef
from akasic.execution.strategies.strategy_runners import (
    run_strategy_a_simd_prefilter,
    run_strategy_b_factorized_join,
    run_strategy_c_adaptive_navigation,
)
from akasic.planner.alqp_v2 import ALQPv2Config, ALQPv2Planner
from akasic.planner.alqp_v2.empirical import EmpiricalDecisionRouter, ResidualCorrectedCostRouter
from akasic.planner.alqp_v2.router_v2 import RouterFeaturesV2
from akasic.planner.cost_model.gls import compute_global_selectivity, compute_gls
from akasic.planner.cost_model.model import AnalyticalCostModel
from akasic.planner.ecqo.prober import ECQOMicroProber
from akasic.planner.gbdt.router import GBDTStrategyRouter, RouterFeatures
from akasic.planner.recall.predictor import DeclarativeRecallPredictor
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.vector.distance import compute_distance
from akasic.storage.vector.lsm import HNSWLSMTree

OUT_DIR = Path(__file__).resolve().parent.parent / "results"
OUT_DIR.mkdir(parents=True, exist_ok=True)
CHART_DIR = Path(__file__).resolve().parent.parent / "docs" / "assets" / "benchmarks"
CHART_DIR.mkdir(parents=True, exist_ok=True)


def build_heldout_dataset(n_rows: int, dim: int, seed: int, memtable_max: int = 1000):
    rng = np.random.default_rng(seed)
    t_def = TableDef(
        table_id=1,
        name="eval_items",
        columns={
            "id": ColumnDef("id", "int64", nullable=False, is_pk=True),
            "bucket": ColumnDef("bucket", "int64"),
            "cluster_flag": ColumnDef("cluster_flag", "int64"),
        },
        primary_key=["id"],
    )
    store = RelationalTableStore(t_def)
    tree = HNSWLSMTree(dim=dim, metric="cosine", memtable_max_size=memtable_max, M=16, ef_construction=64)
    vecs = rng.normal(scale=0.35, size=(n_rows, dim)).astype(np.float32)
    flags = np.zeros(n_rows, dtype=np.int64)
    for i in range(n_rows):
        if i % 4 == 0:
            vecs[i, 0] += 2.0
            flags[i] = 1
        else:
            vecs[i, 0] -= 1.5
            flags[i] = 0
        norm = float(np.linalg.norm(vecs[i]))
        if norm > 0:
            vecs[i] /= norm
    buckets = rng.integers(0, 100, size=n_rows)
    for i in range(n_rows):
        off = store.insert({"id": i + 1, "bucket": int(buckets[i]), "cluster_flag": int(flags[i])})
        tree.insert(vecs[i], entity_offset=off)
    return store, tree, vecs


def run_track_a_heldout():
    # Completely held-out seeds (501..505) & larger N up to 25,000
    eval_configs = [
        {"name": "N500_d32", "n": 500, "dim": 32, "seed": 501},
        {"name": "N2000_d64", "n": 2000, "dim": 64, "seed": 502},
        {"name": "N10000_d64", "n": 10000, "dim": 64, "seed": 503},
        {"name": "N25000_d64", "n": 25000, "dim": 64, "seed": 504},
        {"name": "N2000_d128", "n": 2000, "dim": 128, "seed": 505},
    ]
    scenarios = [
        ("sel_1pct", [("bucket", "<", 1, None)], 0.0),
        ("sel_5pct", [("bucket", "<", 5, None)], 0.0),
        ("sel_20pct", [("bucket", "<", 20, None)], 0.0),
        ("sel_80pct", [("bucket", "<", 80, None)], 0.0),
        ("skew_pos", [("cluster_flag", "=", 1, None)], 1.0),
        ("skew_neg", [("cluster_flag", "=", 1, None)], -1.0),
    ]

    k = 10
    target_recall = 0.95
    recall_pred = DeclarativeRecallPredictor()
    cost_v1 = AnalyticalCostModel()
    prober_v1 = ECQOMicroProber()
    router_v1 = GBDTStrategyRouter(cost_model=cost_v1)

    alqp_v2 = ALQPv2Planner(ALQPv2Config(gating_enabled=True, cache_enabled=True, learned_router_enabled=True, feedback_enabled=False))
    alqp_v2_costonly = ALQPv2Planner(ALQPv2Config(gating_enabled=True, cache_enabled=True, learned_router_enabled=False, feedback_enabled=False))
    emp_router = EmpiricalDecisionRouter(cost_model=alqp_v2.cost_model)
    res_router = ResidualCorrectedCostRouter(cost_model=alqp_v2.cost_model)

    raw_records: list[dict[str, Any]] = []

    for cfg in eval_configs:
        t_build0 = time.perf_counter_ns()
        store, tree, vecs = build_heldout_dataset(cfg["n"], cfg["dim"], cfg["seed"])
        build_ms = (time.perf_counter_ns() - t_build0) / 1e6
        ef_search = recall_pred.predict_initial_ef(target_recall, k=k, dim=cfg["dim"])
        n_seg = max(1, len(tree.segments) + (1 if len(tree.memtable) > 0 else 0))

        # Warmup
        qw = np.ones(cfg["dim"], dtype=np.float32) / math.sqrt(cfg["dim"])
        run_strategy_a_simd_prefilter(store, tree, qw, [("bucket", "<", 10, None)], k=k)
        run_strategy_b_factorized_join(store, tree, qw, [("bucket", "<", 10, None)], k=k, ef_search=ef_search)
        run_strategy_c_adaptive_navigation(store, tree, qw, [("bucket", "<", 10, None)], k=k, ef_search=ef_search)

        for label, preds, q_dir in scenarios:
            q_vec = np.zeros(cfg["dim"], dtype=np.float32)
            if q_dir > 0:
                q_vec[0] = 1.0
            elif q_dir < 0:
                q_vec[0] = -1.0
            else:
                q_vec[:] = 1.0 / math.sqrt(cfg["dim"])

            cand_offs, _ = store.scan(predicates=preds)
            cand_cnt = len(cand_offs)
            sigma_g = compute_global_selectivity(cand_cnt, cfg["n"])

            scored = [(compute_distance(q_vec, vecs[int(o)], "cosine"), int(o)) for o in cand_offs]
            scored.sort(key=lambda x: x[0])
            gt_offs = {o for _, o in scored[:k]}

            strat_lat: dict[str, float] = {}
            strat_rec: dict[str, float] = {}
            strat_dists: dict[str, int] = {}
            for s in ("A", "B", "C"):
                reps = []
                last_r = []
                last_d = 0
                for _ in range(3):
                    t0 = time.perf_counter_ns()
                    if s == "A":
                        sr = run_strategy_a_simd_prefilter(store, tree, q_vec, preds, k=k)
                    elif s == "B":
                        sr = run_strategy_b_factorized_join(store, tree, q_vec, preds, k=k, ef_search=ef_search, recall_predictor=recall_pred, target_recall=target_recall)
                    else:
                        sr = run_strategy_c_adaptive_navigation(store, tree, q_vec, preds, k=k, ef_search=ef_search, recall_predictor=recall_pred, target_recall=target_recall)
                    reps.append((time.perf_counter_ns() - t0) / 1e6)
                    last_r = sr.results
                    last_d = sr.distance_computations
                strat_lat[s] = float(np.median(reps))
                ret_offs = {o for _, o in last_r}
                strat_rec[s] = float(len(ret_offs & gt_offs) / max(1, len(gt_offs)))
                strat_dists[s] = int(last_d)

            # Quality-constrained oracle: fastest strategy achieving Recall@k >= target_recall
            eligible_s = [s for s in ("A", "B", "C") if strat_rec[s] >= target_recall]
            if not eligible_s:
                eligible_s = ["A"]
            q_oracle_strat = min(eligible_s, key=lambda s: strat_lat[s])
            q_oracle_ms = strat_lat[q_oracle_strat]

            planners: dict[str, tuple[str, float, bool]] = {}
            t0 = time.perf_counter_ns()
            s_b1 = "A" if sigma_g <= 0.05 else "B"
            planners["B1_static_5pct"] = (s_b1, (time.perf_counter_ns() - t0) / 1e6, False)
            planners["B2_always_A"] = ("A", 0.0, False)
            planners["B3_always_B"] = ("B", 0.0, False)
            planners["B4_always_C"] = ("C", 0.0, False)

            t0 = time.perf_counter_ns()
            s_b5, _ = cost_v1.choose_best_strategy(cfg["n"], len(preds), sigma_g, sigma_g, 0.0, k=k)
            planners["B5_cost_v1"] = (s_b5, (time.perf_counter_ns() - t0) / 1e6, False)

            t0 = time.perf_counter_ns()
            pr1 = prober_v1.probe(tree, store, q_vec, preds)
            gls1 = compute_gls(pr1.sigma_l_hat, sigma_g)
            f1 = RouterFeatures(pr1.sigma_l_hat, pr1.confidence_width, gls1, sigma_g, len(preds), k, target_recall)
            dec1 = router_v1.route(f1, total_objects=cfg["n"])
            planners["B6_alqp_v1"] = (dec1.strategy, (time.perf_counter_ns() - t0) / 1e6, True)

            dec_v2 = alqp_v2.plan(tree, store, q_vec, preds, cfg["n"], cand_cnt, dim=cfg["dim"], ef_search=ef_search, k=k, target_recall=target_recall, table_name=cfg["name"])
            planners["B7_alqp_v2_synth"] = (dec_v2.chosen_strategy, dec_v2.planning_time_ms, dec_v2.probe_performed)

            dec_c2 = alqp_v2_costonly.plan(tree, store, q_vec, preds, cfg["n"], cand_cnt, dim=cfg["dim"], ef_search=ef_search, k=k, target_recall=target_recall, table_name=cfg["name"])
            planners["B8_cost_v2_gated"] = (dec_c2.chosen_strategy, dec_c2.planning_time_ms, dec_c2.probe_performed)

            # Empirical Tree & Residual Cost using dec_c2's gated selectivity/costs
            feats_v2 = RouterFeaturesV2(
                total_objects=cfg["n"], candidate_count=cand_cnt, dim=cfg["dim"],
                sigma_g=sigma_g, sigma_l_hat=dec_c2.sigma_l_hat, ci_width=dec_c2.ci_width,
                gls=dec_c2.gls, num_pred_cols=len(preds), k=k, target_recall=target_recall,
                num_segments=n_seg, tombstone_ratio=0.0,
                cost_a_ms=dec_c2.costs["A"].total_cost_ms,
                cost_b_ms=dec_c2.costs["B"].total_cost_ms,
                cost_c_ms=dec_c2.costs["C"].total_cost_ms,
            )
            t0 = time.perf_counter_ns()
            s_emp, _, _, _ = emp_router.route(feats_v2, dec_c2.costs)
            p_emp = dec_c2.probe_duration_ms + (time.perf_counter_ns() - t0) / 1e6
            planners["B9_empirical_tree"] = (s_emp, p_emp, dec_c2.probe_performed)

            t0 = time.perf_counter_ns()
            s_res, _, _ = res_router.route(feats_v2, dec_c2.costs)
            p_res = dec_c2.probe_duration_ms + (time.perf_counter_ns() - t0) / 1e6
            planners["B10_residual_cost"] = (s_res, p_res, dec_c2.probe_performed)

            for p_name, (ch_s, p_ms, probed) in planners.items():
                tot_ms = p_ms + strat_lat[ch_s]
                reg = tot_ms / max(q_oracle_ms, 1e-4)
                rec_val = strat_rec[ch_s]
                raw_records.append({
                    "config": cfg["name"],
                    "n": cfg["n"],
                    "dim": cfg["dim"],
                    "build_ms": round(build_ms, 2),
                    "scenario": label,
                    "sigma_g": round(sigma_g, 5),
                    "planner": p_name,
                    "chosen": ch_s,
                    "q_oracle": q_oracle_strat,
                    "probed": probed,
                    "plan_ms": round(p_ms, 4),
                    "exec_ms": round(strat_lat[ch_s], 4),
                    "total_ms": round(tot_ms, 4),
                    "q_oracle_ms": round(q_oracle_ms, 4),
                    "quality_regret": round(reg, 4),
                    "recall_at_k": round(rec_val, 4),
                    "recall_met": (rec_val >= target_recall),
                    "distance_comps": strat_dists[ch_s],
                })

    csv_path = OUT_DIR / "optimizer_policy_raw.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(raw_records[0].keys()))
        w.writeheader()
        w.writerows(raw_records)

    summary: dict[str, dict[str, Any]] = {}
    v1_tots = [r["total_ms"] for r in raw_records if r["planner"] == "B6_alqp_v1"]
    for p_name in sorted({r["planner"] for r in raw_records}):
        sub = [r for r in raw_records if r["planner"] == p_name]
        regs = [r["quality_regret"] for r in sub]
        tots = [r["total_ms"] for r in sub]
        plans = [r["plan_ms"] for r in sub]
        recs = [r["recall_at_k"] for r in sub]
        paired_sp = [v1 / max(t, 1e-4) for v1, t in zip(v1_tots, tots)]
        summary[p_name] = {
            "count": len(sub),
            "mean_regret": round(float(np.mean(regs)), 4),
            "median_regret": round(float(np.median(regs)), 4),
            "iqr_regret": round(float(np.percentile(regs, 75) - np.percentile(regs, 25)), 4),
            "p90_regret": round(float(np.percentile(regs, 90)), 4),
            "p95_regret": round(float(np.percentile(regs, 95)), 4),
            "mean_plan_ms": round(float(np.mean(plans)), 4),
            "mean_total_ms": round(float(np.mean(tots)), 4),
            "median_total_ms": round(float(np.median(tots)), 4),
            "geomean_speedup_vs_v1": round(float(np.exp(np.mean(np.log(paired_sp)))), 4),
            "mean_recall": round(float(np.mean(recs)), 4),
            "recall_attainment_rate": round(sum(1 for r in sub if r["recall_met"]) / len(sub), 4),
            "oracle_accuracy": round(sum(1 for r in sub if r["chosen"] == r["q_oracle"]) / len(sub), 4),
            "probe_avoidance_rate": round(1.0 - (sum(1 for r in sub if r["probed"]) / len(sub)), 4),
        }

    (OUT_DIR / "optimizer_policy_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return raw_records, summary


def run_track_b_end_to_end():
    """True End-to-End SQL benchmark via conn.execute() with time.perf_counter_ns()."""
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        conn = akasic.connect(tmp)
        try:
            conn.execute("CREATE NODE TABLE items (id INT64 PRIMARY KEY, bucket INT64);")
            conn.execute("CREATE VECTOR INDEX iv ON items(emb) METRIC cosine DIM 32 M 16 EF_CONSTRUCTION 48;")
            rng = np.random.default_rng(707)
            for i in range(1000):
                vec = rng.normal(size=32).astype(np.float32)
                vec /= np.linalg.norm(vec)
                conn.execute(
                    "INSERT INTO items (id, bucket, emb) VALUES ($id, $b, $e);",
                    {"id": i + 1, "b": int(rng.integers(0, 100)), "e": vec.tolist()},
                )
            q_vec = (rng.normal(size=32).astype(np.float32)).tolist()
            queries = [
                ("e2e_1pct", "SELECT id FROM items WHERE bucket < 1 ORDER BY distance(emb, $q) ASC WITH RECALL 0.95 LIMIT 10;"),
                ("e2e_20pct", "SELECT id FROM items WHERE bucket < 20 ORDER BY distance(emb, $q) ASC WITH RECALL 0.95 LIMIT 10;"),
                ("e2e_60pct", "SELECT id FROM items WHERE bucket < 60 ORDER BY distance(emb, $q) ASC WITH RECALL 0.95 LIMIT 10;"),
            ]
            # Warmup 1 call per mode
            for mode in ("alqp_v1", "alqp_v2"):
                conn.coordinator.planner_mode = mode
                conn.execute(queries[0][1], {"q": q_vec})

            for qname, sql in queries:
                for mode in ("alqp_v1", "alqp_v2"):
                    conn.coordinator.planner_mode = mode
                    wall_ms = []
                    last_tel = {}
                    for _ in range(5):
                        t0 = time.perf_counter_ns()
                        res = conn.execute(sql, {"q": q_vec})
                        wall_ms.append((time.perf_counter_ns() - t0) / 1e6)
                        last_tel = res.metadata.get("telemetry", {})
                    results.append({
                        "query": qname,
                        "planner_mode": mode,
                        "median_wall_ms": round(float(np.median(wall_ms)), 4),
                        "mean_wall_ms": round(float(np.mean(wall_ms)), 4),
                        "chosen_strategy": last_tel.get("chosen_strategy"),
                        "probe_performed": last_tel.get("probe_performed"),
                        "result_count": last_tel.get("result_count"),
                    })
        finally:
            conn.close()
    (OUT_DIR / "optimizer_e2e_api.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


def generate_charts(raw_records: list[dict[str, Any]], summary: dict[str, dict[str, Any]], e2e_results: list[dict[str, Any]]):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    order = ["B1_static_5pct", "B2_always_A", "B3_always_B", "B5_cost_v1", "B6_alqp_v1", "B7_alqp_v2_synth", "B8_cost_v2_gated", "B9_empirical_tree", "B10_residual_cost"]
    x = np.arange(len(order))

    # 1. Quality-Aware Planner Regret (Mean & Median)
    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    ax.bar(x - 0.18, [summary[p]["mean_regret"] for p in order], 0.36, label="Mean Quality Regret")
    ax.bar(x + 0.18, [summary[p]["median_regret"] for p in order], 0.36, label="Median Quality Regret")
    ax.axhline(1.0, color="gray", linestyle="--", linewidth=1)
    ax.set_xticks(x)
    ax.set_xticklabels(order, rotation=25, ha="right")
    ax.set_ylabel("Quality-Aware Regret")
    ax.set_title("Phase 5 Held-Out Quality-Aware Regret (30 Stratified Workloads, N=500..25,000)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHART_DIR / "01_quality_regret_comparison.png", dpi=150)
    fig.savefig(CHART_DIR / "01_quality_regret_comparison.svg")
    plt.close(fig)

    # 2. End-to-End Latency vs Dataset Size (N=500..25,000)
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    ns = [500, 2000, 10000, 25000]
    for p_name, lbl in [("B6_alqp_v1", "ALQP 1.0"), ("B7_alqp_v2_synth", "ALQP 2.0 (Synth)"), ("B8_cost_v2_gated", "CostModel v2 (Gated)"), ("B9_empirical_tree", "Empirical Tree"), ("B3_always_B", "Always B")]:
        ys = [float(np.mean([r["total_ms"] for r in raw_records if r["planner"] == p_name and r["n"] == nv and r["dim"] != 128])) for nv in ns]
        ax.plot(ns, ys, marker="o", label=lbl)
    ax.set_xlabel("Dataset Size (N)")
    ax.set_ylabel("Mean Total Latency (ms)")
    ax.set_title("Held-Out Latency vs Dataset Size (N=500 to 25,000)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHART_DIR / "02_latency_vs_scale_25k.png", dpi=150)
    fig.savefig(CHART_DIR / "02_latency_vs_scale_25k.svg")
    plt.close(fig)

    # 3. Recall@10 Attainment & Mean Recall
    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    ax.bar(x - 0.18, [summary[p]["mean_recall"] for p in order], 0.36, label="Mean Recall@10")
    ax.bar(x + 0.18, [summary[p]["recall_attainment_rate"] for p in order], 0.36, label="Target Attainment (>=0.95)")
    ax.axhline(0.95, color="red", linestyle="--", linewidth=1, label="Target 0.95")
    ax.set_xticks(x)
    ax.set_xticklabels(order, rotation=25, ha="right")
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("Score / Rate")
    ax.set_title("Recall@10 & Target Attainment Rate Across Planners")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHART_DIR / "03_recall_attainment.png", dpi=150)
    fig.savefig(CHART_DIR / "03_recall_attainment.svg")
    plt.close(fig)

    # 4. True End-to-End SQL Wall-Clock Comparison (Track B)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    q_names = sorted({r["query"] for r in e2e_results})
    qx = np.arange(len(q_names))
    v1_w = [next(r["median_wall_ms"] for r in e2e_results if r["query"] == q and r["planner_mode"] == "alqp_v1") for q in q_names]
    v2_w = [next(r["median_wall_ms"] for r in e2e_results if r["query"] == q and r["planner_mode"] == "alqp_v2") for q in q_names]
    ax.bar(qx - 0.18, v1_w, 0.36, label="ALQP 1.0 (End-to-End SQL)")
    ax.bar(qx + 0.18, v2_w, 0.36, label="ALQP 2.0 (End-to-End SQL)")
    ax.set_xticks(qx)
    ax.set_xticklabels(q_names)
    ax.set_ylabel("Median Wall-Clock Latency (ms)")
    ax.set_title("Track B: True End-to-End SQL Execution (conn.execute, N=1000, dim=32)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHART_DIR / "04_track_b_e2e_sql.png", dpi=150)
    fig.savefig(CHART_DIR / "04_track_b_e2e_sql.svg")
    plt.close(fig)


if __name__ == "__main__":
    raw, summ = run_track_a_heldout()
    e2e = run_track_b_end_to_end()
    generate_charts(raw, summ, e2e)
    print("TRACK_A_SUMMARY:")
    print(json.dumps(summ, indent=2))
    print("TRACK_B_E2E:")
    print(json.dumps(e2e, indent=2))
