"""
Phase 5C Offline Empirical Training Pipeline for ALQP.

Generates disjoint training workloads (seeds 11, 22, 33, 44), measures actual
execution latency & Recall@k for Strategies A, B, and C, labels each query with
the quality-constrained fastest eligible strategy, and fits:
1. Empirical cost-sensitive DecisionTreeClassifier (trained on measured latencies).
2. Empirical per-strategy log-residual linear correction over ScaleAwareCostModel.
"""

from __future__ import annotations

import csv
import json
import math
import pickle
import time
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.tree import DecisionTreeClassifier

from akasic.catalog.schema import ColumnDef, TableDef
from akasic.execution.strategies.strategy_runners import (
    run_strategy_a_simd_prefilter,
    run_strategy_b_factorized_join,
    run_strategy_c_adaptive_navigation,
)
from akasic.planner.alqp_v2.cost_model_v2 import ScaleAwareCostModel
from akasic.planner.alqp_v2.prober_v2 import AdaptiveProberV2
from akasic.planner.alqp_v2.router_v2 import INV_STRATEGY_MAP, RouterFeaturesV2
from akasic.planner.cost_model.gls import compute_global_selectivity, compute_gls
from akasic.planner.recall.predictor import DeclarativeRecallPredictor
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.vector.distance import compute_distance
from akasic.storage.vector.lsm import HNSWLSMTree

OUT_DIR = Path(__file__).resolve().parent.parent / "results"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def build_dataset(n_rows: int, dim: int, seed: int, memtable_max: int = 500):
    rng = np.random.default_rng(seed)
    t_def = TableDef(
        table_id=1,
        name="train_items",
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


def main():
    train_configs = [
        (500, 16, 11),
        (1000, 32, 22),
        (2000, 64, 33),
        (5000, 64, 44),
        (10000, 32, 55),
    ]
    scenarios = [
        ("sel_1pct", [("bucket", "<", 1, None)], 0.0),
        ("sel_5pct", [("bucket", "<", 5, None)], 0.0),
        ("sel_20pct", [("bucket", "<", 20, None)], 0.0),
        ("sel_60pct", [("bucket", "<", 60, None)], 0.0),
        ("skew_pos", [("cluster_flag", "=", 1, None)], 1.0),
        ("skew_neg", [("cluster_flag", "=", 1, None)], -1.0),
    ]

    k = 10
    target_recall = 0.95
    recall_pred = DeclarativeRecallPredictor()
    cost_model = ScaleAwareCostModel()
    prober = AdaptiveProberV2(cost_model=cost_model, gating_enabled=False, cache_enabled=False)

    records: list[dict[str, Any]] = []
    X_list: list[np.ndarray] = []
    y_list: list[int] = []
    w_list: list[float] = []
    # For residual log-ratio regression per strategy: log(actual_ms / cost_ms)
    res_X: dict[str, list[np.ndarray]] = {"A": [], "B": [], "C": []}
    res_y: dict[str, list[float]] = {"A": [], "B": [], "C": []}

    for n_rows, dim, seed in train_configs:
        store, tree, vecs = build_dataset(n_rows, dim, seed)
        ef_search = recall_pred.predict_initial_ef(target_recall, k=k, dim=dim)
        n_seg = max(1, len(tree.segments) + (1 if len(tree.memtable) > 0 else 0))

        # Warmup
        q_w = np.ones(dim, dtype=np.float32) / math.sqrt(dim)
        run_strategy_a_simd_prefilter(store, tree, q_w, [("bucket", "<", 10, None)], k=k)
        run_strategy_b_factorized_join(store, tree, q_w, [("bucket", "<", 10, None)], k=k, ef_search=ef_search)
        run_strategy_c_adaptive_navigation(store, tree, q_w, [("bucket", "<", 10, None)], k=k, ef_search=ef_search)

        for label, preds, q_dir in scenarios:
            q_vec = np.zeros(dim, dtype=np.float32)
            if q_dir > 0:
                q_vec[0] = 1.0
            elif q_dir < 0:
                q_vec[0] = -1.0
            else:
                q_vec[:] = 1.0 / math.sqrt(dim)

            cand_offs, _ = store.scan(predicates=preds)
            cand_cnt = len(cand_offs)
            sigma_g = compute_global_selectivity(cand_cnt, n_rows)

            scored = [(compute_distance(q_vec, vecs[int(o)], "cosine"), int(o)) for o in cand_offs]
            scored.sort(key=lambda x: x[0])
            gt_offs = {o for _, o in scored[:k]}

            pr = prober.probe(tree, store, q_vec, preds, n_rows, cand_cnt, sigma_g, dim=dim, ef_search=ef_search, k=k)
            gls = compute_gls(pr.sigma_l_hat, sigma_g)
            _, costs = cost_model.estimate_all(n_rows, cand_cnt, pr.sigma_l_hat, gls, dim=dim, num_pred_cols=len(preds), M=16, ef_search=ef_search, num_segments=n_seg)

            lat: dict[str, float] = {}
            rec: dict[str, float] = {}
            for s in ("A", "B", "C"):
                reps = []
                last_r = []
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
                lat[s] = float(np.median(reps))
                ret_offs = {o for _, o in last_r}
                rec[s] = float(len(ret_offs & gt_offs) / max(1, len(gt_offs)))

            eligible = [s for s in ("A", "B", "C") if rec[s] >= target_recall]
            if not eligible:
                eligible = ["A"]
            winner = min(eligible, key=lambda s: lat[s])
            best_lat = max(lat[winner], 1e-4)
            worst_other = max(lat[s] for s in ("A", "B", "C") if s != winner)
            regret_w = float(np.clip(1.0 + (worst_other - best_lat) / best_lat, 1.0, 10.0))

            feats = RouterFeaturesV2(
                total_objects=n_rows,
                candidate_count=cand_cnt,
                dim=dim,
                sigma_g=sigma_g,
                sigma_l_hat=pr.sigma_l_hat,
                ci_width=pr.ci_width,
                gls=gls,
                num_pred_cols=len(preds),
                k=k,
                target_recall=target_recall,
                num_segments=n_seg,
                tombstone_ratio=0.0,
                cost_a_ms=costs["A"].total_cost_ms,
                cost_b_ms=costs["B"].total_cost_ms,
                cost_c_ms=costs["C"].total_cost_ms,
            )
            f_arr = feats.to_array()
            X_list.append(f_arr)
            y_list.append(INV_STRATEGY_MAP[winner])
            w_list.append(regret_w)
            for s in ("A", "B", "C"):
                res_X[s].append(f_arr)
                res_y[s].append(float(np.clip(math.log(max(lat[s], 1e-3) / max(costs[s].total_cost_ms, 1e-3)), -2.5, 2.5)))

            records.append({
                "n": n_rows, "dim": dim, "seed": seed, "scenario": label,
                "sigma_g": round(sigma_g, 5), "sigma_l_hat": round(pr.sigma_l_hat, 5), "gls": round(gls, 4),
                "lat_A_ms": round(lat["A"], 4), "lat_B_ms": round(lat["B"], 4), "lat_C_ms": round(lat["C"], 4),
                "rec_A": round(rec["A"], 4), "rec_B": round(rec["B"], 4), "rec_C": round(rec["C"], 4),
                "winner": winner,
            })

    csv_path = OUT_DIR / "empirical_train_records.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        w.writeheader()
        w.writerows(records)

    X = np.vstack(X_list)
    y = np.array(y_list, dtype=np.int64)
    sw = np.array(w_list, dtype=np.float32)

    emp_tree = DecisionTreeClassifier(max_depth=4, min_samples_leaf=3, random_state=42)
    emp_tree.fit(X, y, sample_weight=sw)

    residual_models = {}
    for s in ("A", "B", "C"):
        reg = Ridge(alpha=1.0)
        reg.fit(np.vstack(res_X[s]), np.array(res_y[s], dtype=np.float32))
        residual_models[s] = reg

    artifact = {
        "empirical_tree": emp_tree,
        "residual_models": residual_models,
        "train_bounds": (np.min(X, axis=0), np.max(X, axis=0)),
        "num_records": len(records),
    }
    art_path = Path("akasic/planner/alqp_v2/empirical_model.pkl")
    with art_path.open("wb") as f:
        pickle.dump(artifact, f)

    win_counts = {s: sum(1 for r in records if r["winner"] == s) for s in ("A", "B", "C")}
    print(json.dumps({"train_records": len(records), "winner_distribution": win_counts, "artifact": str(art_path)}, indent=2))


if __name__ == "__main__":
    main()
