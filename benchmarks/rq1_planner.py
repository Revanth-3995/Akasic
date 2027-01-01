"""
RQ1 Benchmark: ALQP vs Static 5% Threshold vs Fixed Strategies (A, B, C).
Evaluates execution latency, QPS, Recall@10, and Regret (ratio to oracle best)
across a 2D grid of Global Selectivity (sigma_g) x Global-Local Selectivity Divergence (GLS).
"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from akasic.catalog.schema import ColumnDef, TableDef
from akasic.datagen.generator import CorrelatedWorkloadGenerator
from akasic.execution.strategies.strategy_runners import (
    run_exact_ground_truth,
    run_strategy_a_simd_prefilter,
    run_strategy_b_factorized_join,
    run_strategy_c_adaptive_navigation,
)
from akasic.planner.cost_model.gls import compute_gls
from akasic.planner.cost_model.model import AnalyticalCostModel
from akasic.planner.ecqo.prober import ECQOMicroProber
from akasic.planner.gbdt.router import GBDTStrategyRouter, RouterFeatures
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.vector.lsm import HNSWLSMTree


def run_rq1_grid(
    n_samples: int = 1000,
    dim: int = 32,
    sigma_g_values: list[float] | None = None,
    gls_targets: list[float] | None = None,
    num_queries_per_cell: int = 3,
    k: int = 10,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """
    Execute benchmark across sigma_g x GLS grid.
    """
    if gls_targets is None:
        gls_targets = [0.2, 0.8, 1.5, 2.5]
    if sigma_g_values is None:
        sigma_g_values = [0.01, 0.05, 0.2, 0.6]
    results: list[dict[str, Any]] = []

    # Initialize ALQP components
    cost_model = AnalyticalCostModel()
    router = GBDTStrategyRouter(cost_model=cost_model)
    prober = ECQOMicroProber(default_samples=32)

    print(f"[RQ1] Starting grid evaluation: {len(sigma_g_values)} x {len(gls_targets)} cells...")

    for sg in sigma_g_values:
        for gls_tgt in gls_targets:
            corr = float(np.clip((gls_tgt - 1.0) / 1.5, -0.85, 0.85))
            gen = CorrelatedWorkloadGenerator(
                num_objects=n_samples,
                dim=dim,
                num_clusters=4,
                random_seed=seed,
            )
            dataset = gen.generate(rho=corr)
            vectors = dataset.vectors
            attrs = dataset.attributes["battery_health_pct"]

            # Select threshold for target global selectivity sg
            thresh = float(np.quantile(attrs, sg))
            matching_mask = (attrs <= thresh)

            # Build relational store
            t_def = TableDef(
                table_id=1,
                name="benchmark_tbl",
                columns={
                    "id": ColumnDef(name="id", data_type="int64", is_pk=True),
                    "battery_health_pct": ColumnDef(name="battery_health_pct", data_type="float64"),
                    "status": ColumnDef(name="status", data_type="string"),
                },
                primary_key=["id"],
            )
            store = RelationalTableStore(table_def=t_def)
            for i in range(n_samples):
                store.insert(
                    row={
                        "id": i,
                        "battery_health_pct": float(attrs[i]),
                        "status": str(dataset.attributes["status"][i]),
                    },
                    commit_ts=1,
                )

            # Build vector LSM
            vec_tree = HNSWLSMTree(dim=dim, metric="cosine", memtable_max_size=n_samples + 10)
            for i in range(n_samples):
                vec_tree.insert(vectors[i], entity_offset=i, lsn=1)

            # Generate query vectors: mix cluster centroid and random points
            test_queries = []
            test_queries.append(dataset.centroids[0])
            for _ in range(num_queries_per_cell - 1):
                rand_vec = np.random.randn(dim).astype(np.float32)
                rand_vec /= np.linalg.norm(rand_vec)
                test_queries.append(rand_vec)

            # Warmup Numba JIT & caches once before timed grid queries
            if not results and test_queries:
                _w_preds = [("battery_health_pct", "<=", thresh, None)]
                run_strategy_a_simd_prefilter(table_store=store, vector_tree=vec_tree, query_vector=test_queries[0], predicates=_w_preds, k=k)
                run_strategy_b_factorized_join(table_store=store, vector_tree=vec_tree, query_vector=test_queries[0], predicates=_w_preds, k=k)
                run_strategy_c_adaptive_navigation(table_store=store, vector_tree=vec_tree, query_vector=test_queries[0], predicates=_w_preds, k=k)
                prober.probe(vector_tree=vec_tree, table_store=store, query_vector=test_queries[0], predicates=_w_preds, n_samples=16)

            # Evaluate test queries
            for q_idx, q_vec in enumerate(test_queries):
                predicates = [("battery_health_pct", "<=", thresh, None)]

                # True valid offsets
                valid_offsets = set(np.flatnonzero(matching_mask))

                # Ground truth
                gt_results = run_exact_ground_truth(
                    vectors=vectors,
                    all_offsets=np.arange(n_samples, dtype=np.int64),
                    valid_offsets=valid_offsets,
                    query=q_vec,
                    k=k,
                    metric="cosine",
                )
                gt_set = {idx for _, idx in gt_results}

                # 1. Run Strategy A
                res_a = run_strategy_a_simd_prefilter(
                    table_store=store,
                    vector_tree=vec_tree,
                    query_vector=q_vec,
                    predicates=predicates,
                    k=k,
                )
                recall_a = len({idx for _, idx in res_a.results} & gt_set) / max(len(gt_set), 1)

                # 2. Run Strategy B
                res_b = run_strategy_b_factorized_join(
                    table_store=store,
                    vector_tree=vec_tree,
                    query_vector=q_vec,
                    predicates=predicates,
                    k=k,
                )
                recall_b = len({idx for _, idx in res_b.results} & gt_set) / max(len(gt_set), 1)

                # 3. Run Strategy C
                res_c = run_strategy_c_adaptive_navigation(
                    table_store=store,
                    vector_tree=vec_tree,
                    query_vector=q_vec,
                    predicates=predicates,
                    k=k,
                )
                recall_c = len({idx for _, idx in res_c.results} & gt_set) / max(len(gt_set), 1)

                # Determine Oracle Best
                cands = [("A", res_a.latency_ms, recall_a), ("B", res_b.latency_ms, recall_b), ("C", res_c.latency_ms, recall_c)]
                valid_cands = [c for c in cands if c[2] >= 0.80]
                if not valid_cands:
                    valid_cands = cands
                valid_cands.sort(key=lambda x: x[1])
                oracle_strat, oracle_lat, oracle_rec = valid_cands[0]
                oracle_lat = max(oracle_lat, 0.001)

                # 4. Evaluate Static Threshold (5% rule: if sigma_g < 0.05 -> A, else -> B)
                static_strat = "A" if sg < 0.05 else "B"
                static_res = res_a if static_strat == "A" else res_b
                static_rec = recall_a if static_strat == "A" else recall_b
                static_regret = static_res.latency_ms / oracle_lat

                # 5. Evaluate ALQP Router
                t_plan_start = time.perf_counter()
                probe_res = prober.probe(
                    vector_tree=vec_tree,
                    table_store=store,
                    query_vector=q_vec,
                    predicates=predicates,
                    n_samples=32,
                )
                measured_gls = compute_gls(probe_res.sigma_l_hat, sg)
                feats = RouterFeatures(
                    sigma_l_hat=probe_res.sigma_l_hat,
                    ci_width=probe_res.confidence_width,
                    gls=measured_gls,
                    sigma_g=sg,
                    num_pred_cols=1,
                    k=k,
                    target_recall=0.95,
                )
                route_decision = router.route(feats, total_objects=n_samples)
                alqp_plan_time_ms = (time.perf_counter() - t_plan_start) * 1000.0

                alqp_strat = route_decision.strategy
                if alqp_strat == "A":
                    alqp_exec_res = res_a
                    alqp_rec = recall_a
                elif alqp_strat == "B":
                    alqp_exec_res = res_b
                    alqp_rec = recall_b
                else:
                    alqp_exec_res = res_c
                    alqp_rec = recall_c

                alqp_total_lat = alqp_exec_res.latency_ms + alqp_plan_time_ms
                alqp_regret = alqp_total_lat / oracle_lat

                row = {
                    "sigma_g": round(sg, 4),
                    "target_gls": round(gls_tgt, 2),
                    "measured_gls": round(measured_gls, 3),
                    "sigma_l_est": round(probe_res.sigma_l_hat, 4),
                    "oracle_strategy": oracle_strat,
                    "oracle_latency_ms": round(oracle_lat, 3),
                    "oracle_recall": round(oracle_rec, 3),
                    "static_strategy": static_strat,
                    "static_latency_ms": round(static_res.latency_ms, 3),
                    "static_recall": round(static_rec, 3),
                    "static_regret": round(static_regret, 3),
                    "alqp_strategy": alqp_strat,
                    "alqp_latency_ms": round(alqp_total_lat, 3),
                    "alqp_plan_ms": round(alqp_plan_time_ms, 3),
                    "alqp_recall": round(alqp_rec, 3),
                    "alqp_regret": round(alqp_regret, 3),
                    "lat_A_ms": round(res_a.latency_ms, 3),
                    "lat_B_ms": round(res_b.latency_ms, 3),
                    "lat_C_ms": round(res_c.latency_ms, 3),
                }
                results.append(row)

    print(f"[RQ1] Completed {len(results)} query evaluations.")
    return results


def save_rq1_results(
    results: list[dict[str, Any]],
    csv_path: str = "results/rq1_alqp_comparison.csv",
    json_path: str = "results/rq1_alqp_comparison.json",
):
    Path(csv_path).parent.mkdir(parents=True, exist_ok=True)
    if results:
        keys = list(results[0].keys())
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(results)

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    res = run_rq1_grid(n_samples=800, num_queries_per_cell=2)
    save_rq1_results(res)
    print("Saved RQ1 results.")
