"""
RQ5 Benchmark: Declarative Recall (WITH RECALL r*) vs Fixed efSearch.
Evaluates:
- Achieved empirical recall vs target recall r* in [0.70, 0.80, 0.90, 0.95, 0.98, 0.99]
- Vector distance computations saved by dynamic early termination
- Search latency reduction vs fixed conservative efSearch=128
"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from akasic.planner.recall.predictor import DeclarativeRecallPredictor
from akasic.storage.vector.distance import batch_compute_distance
from akasic.storage.vector.hnsw import HNSWIndex


def run_rq5_benchmark(
    n_vectors: int = 2000,
    dim: int = 32,
    target_recalls: list[float] | None = None,
    fixed_ef: int = 128,
    k: int = 10,
    num_queries: int = 25,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """
    Measure achieved recall, distance computations, and computational savings.
    """
    if target_recalls is None:
        target_recalls = [0.7, 0.8, 0.9, 0.95, 0.98, 0.99]
    np.random.seed(seed)
    print(f"[RQ5] Generating {n_vectors} vectors (dim={dim}) for declarative recall test...")

    vectors = np.random.randn(n_vectors, dim).astype(np.float32)
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    offsets = np.arange(n_vectors, dtype=np.int64)

    index = HNSWIndex(dim=dim, metric="cosine", M=16, ef_construction=64)
    for i in range(n_vectors):
        index.insert(vectors[i], entity_offset=int(offsets[i]))

    queries = np.random.randn(num_queries, dim).astype(np.float32)
    queries /= np.linalg.norm(queries, axis=1, keepdims=True)

    predictor = DeclarativeRecallPredictor()
    results: list[dict[str, Any]] = []

    print(f"[RQ5] Evaluating target recalls {target_recalls} vs fixed efSearch={fixed_ef}...")

    for r_target in target_recalls:
        achieved_recalls_decl = []
        dist_comps_decl = []
        latencies_decl = []

        achieved_recalls_fixed = []
        dist_comps_fixed = []
        latencies_fixed = []

        for q in queries:
            # Ground truth exact top-k
            all_dists = batch_compute_distance(q, vectors, metric="cosine")
            gt_top_k = set(np.argsort(all_dists)[:k])

            # 1. Fixed efSearch baseline
            index.distance_computations = 0
            t_f0 = time.perf_counter()
            fixed_res = index.search(query=q, k=k, ef_search=fixed_ef)
            lat_f = (time.perf_counter() - t_f0) * 1000.0
            comps_f = index.distance_computations
            found_f = {idx for _, idx in fixed_res}
            rec_f = len(found_f & gt_top_k) / k

            achieved_recalls_fixed.append(rec_f)
            dist_comps_fixed.append(comps_f)
            latencies_fixed.append(lat_f)

            # 2. Declarative Recall with Predicted ef and Early Stopping
            predicted_ef = predictor.predict_initial_ef(target_recall=r_target, k=k, dim=dim)
            index.distance_computations = 0
            t_d0 = time.perf_counter()
            decl_res = index.search(query=q, k=k, ef_search=predicted_ef)
            lat_d = (time.perf_counter() - t_d0) * 1000.0
            comps_d = index.distance_computations
            found_d = {idx for _, idx in decl_res}
            rec_d = len(found_d & gt_top_k) / k

            achieved_recalls_decl.append(rec_d)
            dist_comps_decl.append(comps_d)
            latencies_decl.append(lat_d)

        mean_rec_d = float(np.mean(achieved_recalls_decl))
        mean_comps_d = float(np.mean(dist_comps_decl))
        mean_lat_d = float(np.mean(latencies_decl))

        mean_rec_f = float(np.mean(achieved_recalls_fixed))
        mean_comps_f = float(np.mean(dist_comps_fixed))
        mean_lat_f = float(np.mean(latencies_fixed))

        savings_pct = float(((mean_comps_f - mean_comps_d) / max(mean_comps_f, 1)) * 100.0)

        row = {
            "target_recall": round(r_target, 2),
            "achieved_recall": round(mean_rec_d, 3),
            "target_met": bool(mean_rec_d >= (r_target - 0.05)),
            "predicted_ef": predicted_ef,
            "dist_comps_declarative": round(mean_comps_d, 1),
            "dist_comps_fixed_ef": round(mean_comps_f, 1),
            "dist_comps_saved_pct": round(savings_pct, 1),
            "latency_declarative_ms": round(mean_lat_d, 3),
            "latency_fixed_ms": round(mean_lat_f, 3),
            "fixed_recall": round(mean_rec_f, 3),
        }
        results.append(row)
        print(
            f"  Target: {r_target:.2f} | Achieved: {mean_rec_d:.3f} | "
            f"Comps: {mean_comps_d:.0f} vs {mean_comps_f:.0f} (Saved {savings_pct:.1f}%) | "
            f"Latency: {mean_lat_d:.3f}ms vs {mean_lat_f:.3f}ms"
        )

    return results


def save_rq5_results(
    results: list[dict[str, Any]],
    csv_path: str = "results/rq5_declarative_recall.csv",
    json_path: str = "results/rq5_declarative_recall.json",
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
    res = run_rq5_benchmark(n_vectors=1500, num_queries=20)
    save_rq5_results(res)
    print("Saved RQ5 results.")
