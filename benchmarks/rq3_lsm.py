"""
RQ3 Benchmark: HNSW-LSM Streaming Read/Write Ingestion vs In-Place Updates.
Evaluates:
- Streaming ingestion throughput (vectors/second)
- Read query latency percentiles (p50, p95, p99) under concurrent ingestion
- Recall drift as updates and tombstones accumulate
- Background compaction impact (latency recovery, segment consolidation, memory reclaimed)
"""

from __future__ import annotations
import csv
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple
import numpy as np

from akasic.storage.vector.compactor import VectorCompactor
from akasic.storage.vector.distance import batch_compute_distance
from akasic.storage.vector.lsm import HNSWLSMTree


def run_rq3_benchmark(
    initial_vectors: int = 1000,
    streaming_batches: int = 4,
    batch_size: int = 150,
    dim: int = 32,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Measure streaming ingestion, query latency percentiles, recall drift, and compaction impact.
    """
    np.random.seed(seed)
    print(f"[RQ3] Initializing HNSW-LSM with {initial_vectors} vectors (dim={dim})...")

    # 1. Initial bulk load into Level 0/1
    init_vecs = np.random.randn(initial_vectors, dim).astype(np.float32)
    init_vecs /= np.linalg.norm(init_vecs, axis=1, keepdims=True)
    init_offsets = np.arange(initial_vectors, dtype=np.int64)

    # Small MemTable (200) so flushing occurs naturally into segments
    lsm = HNSWLSMTree(dim=dim, metric="cosine", memtable_max_size=200)
    t0 = time.perf_counter()
    for i in range(initial_vectors):
        lsm.insert(init_vecs[i], entity_offset=int(init_offsets[i]), lsn=10)
    init_duration = time.perf_counter() - t0
    init_throughput = initial_vectors / max(init_duration, 0.001)

    # Active ground truth set
    all_active_vecs = dict(zip(init_offsets.tolist(), init_vecs))

    # Hold test queries
    n_queries = 20
    test_queries = np.random.randn(n_queries, dim).astype(np.float32)
    test_queries /= np.linalg.norm(test_queries, axis=1, keepdims=True)

    def measure_queries() -> Tuple[float, float, float, float]:
        """Returns (p50_ms, p95_ms, p99_ms, mean_recall)."""
        latencies = []
        recalls = []
        for q in test_queries:
            active_ids = list(all_active_vecs.keys())
            active_mat = np.array([all_active_vecs[i] for i in active_ids])
            dists = batch_compute_distance(q, active_mat, metric="cosine")
            gt_top_k = set([active_ids[idx] for idx in np.argsort(dists)[:10]])

            t_q0 = time.perf_counter()
            res = lsm.search(q, k=10, ef_search=50)
            lat = (time.perf_counter() - t_q0) * 1000.0
            latencies.append(lat)

            found_ids = set(idx for _, idx in res)
            rec = len(found_ids & gt_top_k) / max(len(gt_top_k), 1)
            recalls.append(rec)

        p50 = float(np.percentile(latencies, 50))
        p95 = float(np.percentile(latencies, 95))
        p99 = float(np.percentile(latencies, 99))
        mean_rec = float(np.mean(recalls))
        return p50, p95, p99, mean_rec

    timeline: List[Dict[str, Any]] = []

    def get_tombstones_count() -> int:
        return sum(len(s.tombstones) for s in lsm.segments) + len(lsm.memtable.tombstones)

    # Baseline before streaming updates
    p50, p95, p99, rec = measure_queries()
    timeline.append({
        "stage": "baseline",
        "total_vectors": len(all_active_vecs),
        "segments_count": len(lsm.segments),
        "memtable_size": len(lsm.memtable),
        "tombstones_count": get_tombstones_count(),
        "ingest_throughput_vps": round(init_throughput, 1),
        "p50_latency_ms": round(p50, 3),
        "p95_latency_ms": round(p95, 3),
        "p99_latency_ms": round(p99, 3),
        "recall_at_10": round(rec, 3),
    })

    current_max_offset = initial_vectors
    current_ts = 20

    # 2. Streaming batches with interleaved inserts and updates/deletions
    for b_idx in range(streaming_batches):
        current_ts += 10
        batch_vecs = np.random.randn(batch_size, dim).astype(np.float32)
        batch_vecs /= np.linalg.norm(batch_vecs, axis=1, keepdims=True)

        t_batch0 = time.perf_counter()
        for i in range(batch_size // 2):
            # New insert
            new_off = current_max_offset
            current_max_offset += 1
            lsm.insert(batch_vecs[i], entity_offset=new_off, lsn=current_ts)
            all_active_vecs[new_off] = batch_vecs[i]

        for i in range(batch_size // 2, batch_size):
            # Update existing vector (tombstone old + insert new)
            existing_off = int(np.random.choice(list(all_active_vecs.keys())))
            lsm.delete(existing_off)
            lsm.insert(batch_vecs[i], entity_offset=existing_off, lsn=current_ts)
            all_active_vecs[existing_off] = batch_vecs[i]

        batch_duration = time.perf_counter() - t_batch0
        batch_throughput = batch_size / max(batch_duration, 0.001)

        p50, p95, p99, rec = measure_queries()
        timeline.append({
            "stage": f"stream_batch_{b_idx + 1}",
            "total_vectors": len(all_active_vecs),
            "segments_count": len(lsm.segments),
            "memtable_size": len(lsm.memtable),
            "tombstones_count": get_tombstones_count(),
            "ingest_throughput_vps": round(batch_throughput, 1),
            "p50_latency_ms": round(p50, 3),
            "p95_latency_ms": round(p95, 3),
            "p99_latency_ms": round(p99, 3),
            "recall_at_10": round(rec, 3),
        })

    # 3. Compaction Impact
    print("[RQ3] Triggering vector compaction...")
    t_comp0 = time.perf_counter()
    compactor = VectorCompactor(tombstone_ratio_threshold=0.01)
    seg_before = len(lsm.segments)
    comp_job = compactor.compact(lsm, force=True)
    comp_duration_ms = (time.perf_counter() - t_comp0) * 1000.0

    p50_post, p95_post, p99_post, rec_post = measure_queries()
    pruned_count = comp_job.tombstones_pruned if comp_job else 0
    timeline.append({
        "stage": "post_compaction",
        "total_vectors": len(all_active_vecs),
        "segments_count": len(lsm.segments),
        "memtable_size": len(lsm.memtable),
        "tombstones_count": get_tombstones_count(),
        "ingest_throughput_vps": 0.0,
        "p50_latency_ms": round(p50_post, 3),
        "p95_latency_ms": round(p95_post, 3),
        "p99_latency_ms": round(p99_post, 3),
        "recall_at_10": round(rec_post, 3),
    })

    print(
        f"[RQ3] Post-compaction: Segments {seg_before} -> {len(lsm.segments)} | "
        f"Tombstones pruned: {pruned_count} | "
        f"Compaction time: {comp_duration_ms:.2f}ms"
    )

    out = {
        "timeline": timeline,
        "compaction_summary": {
            "duration_ms": round(comp_duration_ms, 2),
            "segments_before": seg_before,
            "segments_after": len(lsm.segments),
            "tombstones_pruned": pruned_count,
            "vectors_retained": len(all_active_vecs),
        },
    }
    return out


def save_rq3_results(
    data: Dict[str, Any],
    csv_path: str = "results/rq3_hnsw_lsm_streaming.csv",
    json_path: str = "results/rq3_hnsw_lsm_streaming.json",
):
    Path(csv_path).parent.mkdir(parents=True, exist_ok=True)
    timeline = data.get("timeline", [])
    if timeline:
        keys = list(timeline[0].keys())
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(timeline)

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


if __name__ == "__main__":
    res = run_rq3_benchmark(initial_vectors=800, streaming_batches=3, batch_size=100)
    save_rq3_results(res)
    print("Saved RQ3 results.")
