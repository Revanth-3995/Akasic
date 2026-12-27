"""
Phase 1 Storage and Indexing Diagnostic Script for Akasic-Hybrid.
Tests relational, graph, vector, entity ID, spatial, and temporal subsystems
in an isolated temporary directory without modifying any repository state.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

# Ensure repo root is on sys.path
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from akasic.catalog.entity_id import (
    MAX_OFFSET,
    MAX_TABLE_ID,
    entity_offset,
    entity_table_id,
    pack_entity_id,
    pack_entity_ids_vectorized,
    unpack_entity_id,
    unpack_entity_ids_vectorized,
)
from akasic.catalog.schema import Catalog, ColumnDef
from akasic.spatial.encoding import (
    BoundingBox,
    haversine_distance,
    lat_lon_to_cartesian_3d,
    morton_decode_3d,
    morton_encode_3d,
)
from akasic.storage.graph.csr import CSRGraph
from akasic.storage.graph.delta import EdgeDeltaBuffer
from akasic.storage.graph.traversal import bfs_k_hop, dijkstra_shortest_path, is_connected
from akasic.storage.relational import kernels
from akasic.storage.relational.store import ColumnChunk, IntegrityError, RelationalTableStore
from akasic.storage.vector.compactor import VectorCompactor
from akasic.storage.vector.distance import batch_compute_distance, compute_distance
from akasic.storage.vector.hnsw import HNSWIndex
from akasic.storage.vector.lsm import HNSWLSMTree
from akasic.temporal.patch import TemporalPatchEngine


def run_diagnostics() -> dict:
    tmp_dir = tempfile.mkdtemp(prefix="akasic_diag_storage_")
    results: dict = {"tmp_dir": tmp_dir, "tests": {}}

    try:
        # 1. Empty DB
        cat = Catalog()
        t_def = cat.create_node_table(
            "items",
            [
                ColumnDef("id", "int64", nullable=False, is_pk=True),
                ColumnDef("code", "string", is_unique=True),
                ColumnDef("score", "float64", check_expr="score >= 0 AND score <= 100"),
                ColumnDef("tag", "string", nullable=True),
            ],
        )
        rel_store = RelationalTableStore(t_def, row_group_size=16)
        empty_offs, empty_cols = rel_store.scan()
        empty_csr = CSRGraph.from_edges(0, [])
        empty_lsm = HNSWLSMTree(dim=8, metric="cosine", memtable_max_size=10)
        empty_vec_res = empty_lsm.search(np.ones(8, dtype=np.float32), k=5)
        results["tests"]["empty_db"] = {
            "rel_total_rows": rel_store.total_rows,
            "rel_active_rows": rel_store.active_row_count(),
            "rel_scan_len": int(len(empty_offs)),
            "csr_num_nodes": empty_csr.num_nodes,
            "csr_out_neighbors_0": empty_csr.out_neighbors(0).tolist(),
            "lsm_search_len": len(empty_vec_res),
        }

        # 2. Single Record
        off0 = rel_store.insert({"id": 1, "code": "A1", "score": 85.5, "tag": "alpha"}, commit_ts=1)
        single_offs, single_cols = rel_store.scan(predicates=[("score", ">", 50.0, None)])
        single_lookup = rel_store.get_row_by_offset(off0)
        v0 = np.array([1, 0, 0, 0, 0, 0, 0, 0], dtype=np.float32)
        empty_lsm.insert(v0, entity_offset=off0, lsn=1)
        single_vec_res = empty_lsm.search(v0, k=5)  # also tests k > available (k=5, available=1)
        results["tests"]["single_record"] = {
            "offset": off0,
            "scan_offsets": single_offs.tolist(),
            "lookup_id": int(single_lookup["id"]) if single_lookup else None,
            "lsm_search_k5_on_1": [(round(d, 6), int(o)) for d, o in single_vec_res],
        }

        # 3. Duplicate IDs & Constraints
        dup_pk_err = None
        try:
            rel_store.insert({"id": 1, "code": "A2", "score": 10.0}, commit_ts=2)
        except IntegrityError as e:
            dup_pk_err = str(e)

        dup_uniq_err = None
        try:
            rel_store.insert({"id": 2, "code": "A1", "score": 10.0}, commit_ts=2)
        except IntegrityError as e:
            dup_uniq_err = str(e)

        check_err = None
        try:
            rel_store.insert({"id": 3, "code": "A3", "score": 150.0}, commit_ts=2)
        except IntegrityError as e:
            check_err = str(e)

        null_pk_err = None
        try:
            rel_store.insert({"id": None, "code": "A4", "score": 10.0}, commit_ts=2)
        except IntegrityError as e:
            null_pk_err = str(e)

        # Duplicate entity_offset in HNSWIndex
        dup_hnsw = HNSWIndex(dim=4, metric="l2", M=4, ef_construction=10)
        dup_hnsw.insert(np.array([1, 0, 0, 0], dtype=np.float32), entity_offset=99)
        dup_hnsw.insert(np.array([0, 1, 0, 0], dtype=np.float32), entity_offset=99)
        dup_hnsw_search = dup_hnsw.search(np.array([1, 0, 0, 0], dtype=np.float32), k=5)
        results["tests"]["duplicate_ids_and_constraints"] = {
            "dup_pk_error": dup_pk_err,
            "dup_unique_error": dup_uniq_err,
            "check_error": check_err,
            "null_pk_error": null_pk_err,
            "hnsw_len_after_dup_offset": len(dup_hnsw),
            "hnsw_offset_to_node_99": dup_hnsw.offset_to_node.get(99),
            "hnsw_search_dup_offset": [(round(float(d), 6), int(o)) for d, o in dup_hnsw_search],
        }

        # 4. Deleted Entities & MVCC Snapshot Visibility
        off1 = rel_store.insert({"id": 10, "code": "B1", "score": 40.0, "tag": None}, commit_ts=5)
        del_ok = rel_store.delete_row(off1, commit_ts=10)
        vis_before = rel_store.get_row_by_offset(off1, snapshot_ts=7)
        vis_after = rel_store.get_row_by_offset(off1, snapshot_ts=10)
        # Re-insert same PK after delete
        reinsert_ok = True
        try:
            off2 = rel_store.insert({"id": 10, "code": "B1", "score": 55.0, "tag": "re"}, commit_ts=11)
        except IntegrityError:
            reinsert_ok = False
            off2 = -1
        # Delete in HNSWLSMTree
        empty_lsm.delete(off0)
        vec_after_del = empty_lsm.search(v0, k=5)
        results["tests"]["deleted_entities"] = {
            "delete_ok": del_ok,
            "visible_at_ts7": vis_before is not None,
            "visible_at_ts10": vis_after is not None,
            "reinsert_after_delete_ok": reinsert_ok,
            "reinsert_offset": off2,
            "lsm_search_after_delete_len": len(vec_after_del),
        }

        # 5. Repeated Updates in RelationalTableStore
        u_store = RelationalTableStore(t_def, row_group_size=4)
        u_off = u_store.insert({"id": 100, "code": "U0", "score": 10.0, "tag": "v0"}, commit_ts=1)
        offsets_history = [u_off]
        for step in range(1, 10):
            u_off = u_store.update_row(u_off, {"score": 10.0 + step, "tag": f"v{step}"}, commit_ts=1 + step)
            offsets_history.append(u_off)
        u_scan_offs, u_scan_cols = u_store.scan()
        results["tests"]["repeated_updates"] = {
            "offsets_history": [int(x) for x in offsets_history if x is not None],
            "total_rows_physical": u_store.total_rows,
            "active_row_count": u_store.active_row_count(),
            "row_groups_count": len(u_store.row_groups),
            "scan_active_offsets": u_scan_offs.tolist(),
            "scan_active_scores": u_scan_cols["score"].tolist(),
        }

        # 6. ZoneMap Pruning, Dictionary Encoding, RLE, Numba Kernels
        zm_store = RelationalTableStore(t_def, row_group_size=20)
        for i in range(40):
            zm_store.insert({"id": i, "code": f"C{i}", "score": float(i), "tag": "catA" if i < 20 else "catB"}, commit_ts=1)
        zm_store.flush()
        zm_store.stats = {"chunks_checked": 0, "chunks_skipped": 0, "rows_scanned": 0}
        zm_offs, _ = zm_store.scan(predicates=[("score", ">=", 25.0, None)])
        rg0_tag_chunk = zm_store.row_groups[0].columns["tag"]
        results["tests"]["relational_features"] = {
            "num_row_groups": len(zm_store.row_groups),
            "rg0_tag_encoding": rg0_tag_chunk.encoding,
            "rg0_score_zonemap": {
                "min": float(zm_store.row_groups[0].columns["score"].zone_map.min_val),
                "max": float(zm_store.row_groups[0].columns["score"].zone_map.max_val),
            },
            "scan_ge_25_count": int(len(zm_offs)),
            "stats": dict(zm_store.stats),
            "numba_kernels_available": kernels.NUMBA_AVAILABLE,
        }

        # 7. Disconnected Graphs & Graph Cycles + Persistence
        # Component A (cycle): 0 -> 1 -> 2 -> 0, plus self-loop 1 -> 1
        # Component B (disconnected): 3 -> 4
        edges = [
            (0, 1, 101, {"length_m": 10.0}),
            (1, 2, 102, {"length_m": 20.0}),
            (2, 0, 103, {"length_m": 5.0}),
            (1, 1, 104, {"length_m": 1.0}),
            (3, 4, 105, {"length_m": 7.0}),
        ]
        csr = CSRGraph.from_edges(num_nodes=5, edges=edges)
        delta = EdgeDeltaBuffer()
        # Add dynamic edge 2 -> 3 in delta, then test before and after merge
        bfs_disconnected = bfs_k_hop(csr, delta, start_nodes=[0], max_hops=5)
        dijk_disconnected = dijkstra_shortest_path(csr, delta, src=0, dst=4, weight_prop="length_m")
        conn_disconnected = is_connected(csr, delta, src=0, dst=4, max_hops=10)
        dijk_cycle = dijkstra_shortest_path(csr, delta, src=0, dst=2, weight_prop="length_m")

        # Save and reload CSR
        csr_path = Path(tmp_dir) / "test_csr.npz"
        csr.save_npz(csr_path)
        csr_reloaded = CSRGraph.load_npz(csr_path)

        # Merge delta edge
        delta.insert_edge(106, 2, 3, props={"length_m": 3.0}, commit_ts=2)
        conn_with_delta = is_connected(csr, delta, src=0, dst=4, max_hops=10)
        dijk_with_delta = dijkstra_shortest_path(csr, delta, src=0, dst=4, weight_prop="length_m")
        merged_csr = delta.merge_into_csr(csr)
        dijk_after_merge = dijkstra_shortest_path(merged_csr, None, src=0, dst=4, weight_prop="length_m")

        results["tests"]["graph_cycles_and_disconnected"] = {
            "bfs_from_0_disconnected": {str(k): v for k, v in bfs_disconnected.items()},
            "dijkstra_0_to_4_disconnected": [
                None if np.isinf(dijk_disconnected[0]) else dijk_disconnected[0],
                dijk_disconnected[1],
                dijk_disconnected[2],
            ],
            "is_connected_0_to_4_disconnected": conn_disconnected,
            "dijkstra_0_to_2_cycle": [dijk_cycle[0], dijk_cycle[1], dijk_cycle[2]],
            "csr_reload_num_nodes": csr_reloaded.num_nodes,
            "csr_reload_out_0": csr_reloaded.out_neighbors(0).tolist(),
            "is_connected_with_delta": conn_with_delta,
            "dijkstra_with_delta": [dijk_with_delta[0], dijk_with_delta[1], dijk_with_delta[2]],
            "dijkstra_after_merge": [dijk_after_merge[0], dijk_after_merge[1], dijk_after_merge[2]],
            "delta_len_after_merge": len(delta),
        }

        # 8. Brute-force vs HNSW Recall@k, k > available, and Repeated Compaction
        rng = np.random.default_rng(12345)
        dim = 32
        n_vecs = 250
        vecs = rng.normal(size=(n_vecs, dim)).astype(np.float32)
        queries = rng.normal(size=(20, dim)).astype(np.float32)

        hnsw = HNSWIndex(dim=dim, metric="cosine", M=16, ef_construction=100, random_seed=42)
        for i in range(n_vecs):
            hnsw.insert(vecs[i], entity_offset=i)

        k_eval = 10
        recalls = []
        for q in queries:
            exact_dists = batch_compute_distance(q, vecs, metric="cosine")
            exact_topk = set(np.argsort(exact_dists)[:k_eval].tolist())
            ann_res = hnsw.search(q, k=k_eval, ef_search=50)
            ann_topk = {off for _, off in ann_res}
            recalls.append(len(exact_topk & ann_topk) / k_eval)

        # k > available on HNSWIndex
        small_hnsw = HNSWIndex(dim=4, metric="l2", M=4, ef_construction=10)
        for i in range(3):
            small_hnsw.insert(rng.normal(size=4).astype(np.float32), entity_offset=i)
        k_gt_avail = small_hnsw.search(rng.normal(size=4).astype(np.float32), k=10)

        # LSM + Repeated Compaction
        lsm = HNSWLSMTree(dim=dim, metric="cosine", memtable_max_size=50)
        for i in range(n_vecs):
            lsm.insert(vecs[i], entity_offset=i, lsn=i + 1)
        # Flush remaining memtable if any
        if len(lsm.memtable) > 0:
            lsm.flush_memtable(flushed_lsn=n_vecs + 1)
        segs_before_compact = len(lsm.segments)

        # Delete 60 vectors (24%)
        deleted_ids = set(range(0, 60))
        for did in deleted_ids:
            lsm.delete(did)

        compactor = VectorCompactor(tombstone_ratio_threshold=0.20)
        job1 = compactor.compact(lsm, force=False)
        segs_after_job1 = len(lsm.segments)
        job2 = compactor.compact(lsm, force=False)  # should be None (not needed)
        job3 = compactor.compact(lsm, force=True)   # forced repeated compaction
        segs_after_job3 = len(lsm.segments)

        # Recall@10 after compaction on surviving vectors
        surviving_mask = np.array([i not in deleted_ids for i in range(n_vecs)])
        surviving_vecs = vecs[surviving_mask]
        surviving_offs = np.arange(n_vecs)[surviving_mask]
        lsm_recalls = []
        lsm_returned_deleted = 0
        for q in queries:
            exact_dists = batch_compute_distance(q, surviving_vecs, metric="cosine")
            exact_topk = set(surviving_offs[np.argsort(exact_dists)[:k_eval]].tolist())
            ann_res = lsm.search(q, k=k_eval, ef_search=50)
            ann_topk = {off for _, off in ann_res}
            if ann_topk & deleted_ids:
                lsm_returned_deleted += 1
            lsm_recalls.append(len(exact_topk & ann_topk) / k_eval)

        results["tests"]["vector_hnsw_lsm_compaction"] = {
            "hnsw_mean_recall_at_10": round(float(np.mean(recalls)), 4),
            "hnsw_min_recall_at_10": round(float(np.min(recalls)), 4),
            "k_gt_available_returned": len(k_gt_avail),
            "segs_before_compact": segs_before_compact,
            "job1": {
                "triggered": job1 is not None,
                "segments_merged": job1.segments_merged if job1 else 0,
                "tombstones_pruned": job1.tombstones_pruned if job1 else 0,
                "segs_after": segs_after_job1,
            },
            "job2_unforced_triggered": job2 is not None,
            "job3_forced_triggered": job3 is not None,
            "segs_after_job3": segs_after_job3,
            "lsm_post_compact_mean_recall_at_10": round(float(np.mean(lsm_recalls)), 4),
            "lsm_returned_deleted_count": lsm_returned_deleted,
        }

        # 9. Entity ID Packing/Unpacking & Bounds
        eid_max = pack_entity_id(MAX_TABLE_ID, MAX_OFFSET)
        t_unp, o_unp = unpack_entity_id(eid_max)
        vec_eids = pack_entity_ids_vectorized(np.array([1, 2]), np.array([10, 20]))
        vec_t, vec_o = unpack_entity_ids_vectorized(vec_eids)
        results["tests"]["entity_id"] = {
            "max_table_id": MAX_TABLE_ID,
            "max_offset": MAX_OFFSET,
            "eid_max_hex": hex(eid_max),
            "unpacked_max": [t_unp, o_unp],
            "vectorized_roundtrip": [vec_t.tolist(), vec_o.tolist()],
        }

        # 10. Spatial & Temporal
        d_km = float(haversine_distance(37.7749, -122.4194, 37.8044, -122.2712))
        cart = lat_lon_to_cartesian_3d(37.7749, -122.4194, 0.0)
        m_code = morton_encode_3d(37.7749, -122.4194, 100.0)
        m_dec = morton_decode_3d(m_code)
        tpe = TemporalPatchEngine(window_size_seconds=60)
        tpe.append(1, 100, {"temp": 20.0})
        tpe.append(1, 120, {"temp": 30.0})
        tpe.append(1, 140, {"temp": 40.0})
        as_of_125 = tpe.get_as_of(1, 125)
        agg = tpe.compute_window_aggregates(1, 140, "temp", duration_seconds=60)
        results["tests"]["spatial_and_temporal"] = {
            "haversine_sf_oakland_km": round(d_km, 3),
            "cartesian_norm": round(float(np.linalg.norm(cart)), 6),
            "morton_roundtrip": [round(x, 4) for x in m_dec],
            "temporal_as_of_125": as_of_125.values if as_of_125 else None,
            "temporal_agg": agg,
        }

    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return results


if __name__ == "__main__":
    out_path = Path(__file__).resolve().parent / "diag_storage_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    res = run_diagnostics()
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    print(json.dumps(res, indent=2))
