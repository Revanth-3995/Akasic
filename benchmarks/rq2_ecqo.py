"""
RQ2 Benchmark: ECQO Micro-Probe Accuracy and Latency Overhead.
Evaluates:
- q-error vs true local selectivity sigma_l across probe budgets m in [8, 16, 32, 64]
- Micro-probe overhead as percentage of total query latency
- Convergence of Beta prior and momentum smoothing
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
from akasic.execution.strategies.strategy_runners import run_strategy_b_factorized_join
from akasic.planner.ecqo.prober import ECQOMicroProber
from akasic.storage.relational.store import RelationalTableStore
from akasic.storage.vector.distance import batch_compute_distance
from akasic.storage.vector.lsm import HNSWLSMTree


def run_rq2_benchmark(
    n_samples: int = 1200,
    dim: int = 32,
    sample_sizes: list[int] | None = None,
    num_queries: int = 15,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """
    Measure ECQO q-error and overhead across different micro-probe budgets.
    """
    if sample_sizes is None:
        sample_sizes = [8, 16, 32, 64]
    gen = CorrelatedWorkloadGenerator(
        num_objects=n_samples,
        dim=dim,
        num_clusters=4,
        random_seed=seed,
    )
    dataset = gen.generate(rho=0.6)
    vectors = dataset.vectors
    attrs = dataset.attributes["battery_health_pct"]

    # Select threshold for 15% global selectivity
    thresh = float(np.quantile(attrs, 0.15))
    matching_mask = (attrs <= thresh)

    t_def = TableDef(
        table_id=1,
        name="ecqo_test_tbl",
        columns={
            "id": ColumnDef(name="id", data_type="int64", is_pk=True),
            "battery_health_pct": ColumnDef(name="battery_health_pct", data_type="float64"),
        },
        primary_key=["id"],
    )
    store = RelationalTableStore(table_def=t_def)
    for i in range(n_samples):
        store.insert(
            row={"id": i, "battery_health_pct": float(attrs[i])},
            commit_ts=1,
        )

    vec_tree = HNSWLSMTree(dim=dim, metric="cosine", memtable_max_size=n_samples + 10)
    for i in range(n_samples):
        vec_tree.insert(vectors[i], entity_offset=i, lsn=1)

    prober = ECQOMicroProber(default_samples=32)

    results: list[dict[str, Any]] = []
    predicates = [("battery_health_pct", "<=", thresh, None)]

    # Query vectors
    queries = [dataset.centroids[0]]
    for _ in range(num_queries - 1):
        v = np.random.randn(dim).astype(np.float32)
        v /= np.linalg.norm(v)
        queries.append(v)

    print(f"[RQ2] Evaluating ECQO micro-prober across sample sizes: {sample_sizes}...")

    for m in sample_sizes:
        q_errors = []
        probe_latencies = []
        exec_latencies = []
        overheads = []

        for q_idx in range(num_queries):
            q_vec = queries[q_idx]

            # Compute True Local Selectivity in top-m true Cosine neighbors
            all_dists = batch_compute_distance(q_vec, vectors, metric="cosine")
            top_m_indices = np.argsort(all_dists)[:m]
            true_matching_count = int(np.sum(matching_mask[top_m_indices]))
            true_sigma_l = float(true_matching_count / m)

            # Measure ECQO Micro-Probe
            t0 = time.perf_counter()
            probe_res = prober.probe(
                vector_tree=vec_tree,
                table_store=store,
                query_vector=q_vec,
                predicates=predicates,
                n_samples=m,
            )
            probe_ms = (time.perf_counter() - t0) * 1000.0

            # Measure Execution Latency with Strategy B
            t_exec0 = time.perf_counter()
            run_strategy_b_factorized_join(
                table_store=store,
                vector_tree=vec_tree,
                query_vector=q_vec,
                predicates=predicates,
                k=10,
            )
            exec_ms = (time.perf_counter() - t_exec0) * 1000.0

            total_ms = probe_ms + exec_ms
            overhead_pct = (probe_ms / total_ms) * 100.0 if total_ms > 0 else 0.0

            # Calculate q-error
            eps = 1e-4
            s_est = max(probe_res.sigma_l_hat, eps)
            s_true = max(true_sigma_l, eps)
            q_err = float(max(s_est / s_true, s_true / s_est))

            q_errors.append(q_err)
            probe_latencies.append(probe_ms)
            exec_latencies.append(exec_ms)
            overheads.append(overhead_pct)

            results.append({
                "sample_size_m": m,
                "query_idx": q_idx,
                "true_sigma_l": round(true_sigma_l, 4),
                "est_sigma_l": round(probe_res.sigma_l_hat, 4),
                "q_error": round(q_err, 3),
                "ci_width": round(probe_res.confidence_width, 4),
                "probe_latency_ms": round(probe_ms, 3),
                "exec_latency_ms": round(exec_ms, 3),
                "overhead_pct": round(overhead_pct, 2),
            })

        print(
            f"  m={m:3d} | Mean q-error: {np.mean(q_errors):.2f} "
            f"| Mean Probe: {np.mean(probe_latencies):.3f}ms "
            f"| Overhead: {np.mean(overheads):.1f}%"
        )

    return results


def save_rq2_results(
    results: list[dict[str, Any]],
    csv_path: str = "results/rq2_ecqo_microprobe.csv",
    json_path: str = "results/rq2_ecqo_microprobe.json",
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
    res = run_rq2_benchmark(n_samples=1000, num_queries=10)
    save_rq2_results(res)
    print("Saved RQ2 results.")
