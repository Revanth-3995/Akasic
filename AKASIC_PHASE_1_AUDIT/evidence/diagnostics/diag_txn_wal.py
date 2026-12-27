"""
Phase 1 Audit Diagnostic Script: Transactions, MVCC, WAL Recovery, and Buffer Manager.
Runs exclusively in temporary directories (tempfile.mkdtemp()) without touching workspace data.
"""

from __future__ import annotations

import json
import os
import shutil
import struct
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

import akasic
from akasic.catalog.entity_id import pack_entity_id
from akasic.storage.buffer_manager.pool import BufferManager, PAGE_SIZE
from akasic.storage.txn.mvcc import TransactionManager, WriteConflictError
from akasic.storage.wal.wal import WALManager


def run_diagnostics() -> dict[str, Any]:
    results: dict[str, Any] = {}
    tmp_root = Path(tempfile.mkdtemp(prefix="akasic_audit_"))

    try:
        # 1. BufferManager isolation vs EngineCoordinator usage
        bm_dir = tmp_root / "bm_isolated"
        bm = BufferManager(pool_size_frames=3, data_dir=bm_dir, copy_mode=False)
        f1 = bm.pin_page(1)
        view = bm.get_float32_view(f1, offset_bytes=0, count=4)
        view[:] = [1.5, 2.5, 3.5, 4.5]
        bm.unpin_page(1, is_dirty=True)
        bm.pin_page(2)
        bm.pin_page(3)
        bm.unpin_page(2)
        bm.pin_page(4)  # triggers clock-sweep eviction of page 1 (or 2)
        bm.flush_all()
        page_files = sorted(p.name for p in bm_dir.glob("page_*.bin"))

        # Check EngineCoordinator buffer_manager usage
        coord_bm_dir = tmp_root / "coord_bm"
        conn_bm = akasic.connect(coord_bm_dir)
        conn_bm.execute("CREATE NODE TABLE items (id INT64 PRIMARY KEY, val FLOAT32);")
        conn_bm.execute("CREATE VECTOR INDEX item_vec ON items(embedding) METRIC cosine DIM 4;")
        conn_bm.execute("CREATE REL TABLE links (FROM items TO items, id INT64 PRIMARY KEY, w FLOAT32);")
        for i in range(10):
            conn_bm.execute(
                f"INSERT INTO items (id, val, embedding) VALUES ({i}, {float(i)}, $v);",
                params={"v": [1.0, 0.0, 0.0, 0.0]},
            )
        conn_bm.execute("SELECT id, val FROM items WHERE val >= 5;")
        bm_in_coord = conn_bm.coordinator.buffer_manager
        coord_bm_stats = {
            "page_table_len": len(bm_in_coord.page_table),
            "page_hits": bm_in_coord.stats["page_hits"],
            "page_misses": bm_in_coord.stats["page_misses"],
            "bytes_read": bm_in_coord.stats["bytes_read"],
            "bytes_written": bm_in_coord.stats["bytes_written"],
            "hit_rate": bm_in_coord.hit_rate,
            "pages_dir_files": len(list((coord_bm_dir / "pages").glob("*"))) if (coord_bm_dir / "pages").exists() else 0,
        }
        conn_bm.close()

        results["buffer_manager"] = {
            "isolated_pool_size_bytes": 3 * PAGE_SIZE,
            "isolated_stats": dict(bm.stats),
            "isolated_flushed_files": page_files,
            "coordinator_bm_after_ddl_dml_select": coord_bm_stats,
        }

        # 2. Explicit Transaction Lifecycle & Rollback (INSERT, UPDATE, DELETE, Cross-Store)
        txn_dir = tmp_root / "txn_lifecycle"
        conn_txn = akasic.connect(txn_dir)
        conn_txn.execute("CREATE NODE TABLE vehicles (id INT64 PRIMARY KEY, vin STRING, soc FLOAT32);")
        conn_txn.execute("CREATE VECTOR INDEX v_emb ON vehicles(embedding) METRIC cosine DIM 4;")
        conn_txn.execute(
            "INSERT INTO vehicles (id, vin, soc, embedding) VALUES (1, 'VIN-1', 80.0, $v);",
            params={"v": [1.0, 0.0, 0.0, 0.0]},
        )

        # 2a. INSERT + ROLLBACK (cross-store REL + VEC)
        conn_txn.execute("BEGIN;")
        conn_txn.execute(
            "INSERT INTO vehicles (id, vin, soc, embedding) VALUES (2, 'VIN-2', 50.0, $v);",
            params={"v": [0.0, 1.0, 0.0, 0.0]},
        )
        res_mid_ins = conn_txn.execute("SELECT id FROM vehicles;").total_count
        conn_txn.execute("ROLLBACK;")
        res_post_ins_rb = conn_txn.execute("SELECT id FROM vehicles;").total_count
        vtree = conn_txn.coordinator.vector_trees["v_emb"]
        vec_hits_after_ins_rb = len(vtree.search(np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float32), k=5))

        # 2b. UPDATE + ROLLBACK
        conn_txn.execute("BEGIN;")
        conn_txn.execute("UPDATE vehicles SET soc = 10.0 WHERE id = 1;")
        soc_mid_upd = conn_txn.execute("SELECT soc FROM vehicles WHERE id = 1;").rows[0]["soc"]
        conn_txn.execute("ROLLBACK;")
        rows_post_upd_rb = conn_txn.execute("SELECT id, soc FROM vehicles WHERE id = 1;").rows

        # 2c. DELETE + ROLLBACK
        conn_txn.execute("BEGIN;")
        conn_txn.execute("DELETE FROM vehicles WHERE id = 1;")
        cnt_mid_del = conn_txn.execute("SELECT id FROM vehicles;").total_count
        conn_txn.execute("ROLLBACK;")
        cnt_post_del_rb = conn_txn.execute("SELECT id FROM vehicles;").total_count
        vec_hits_after_del_rb = len(vtree.search(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), k=5))

        conn_txn.close()

        results["explicit_txn_rollback"] = {
            "insert_rollback": {
                "count_during_txn": res_mid_ins,
                "count_after_rollback": res_post_ins_rb,
                "vec_hits_after_rollback": vec_hits_after_ins_rb,
                "passed": (res_mid_ins == 2 and res_post_ins_rb == 1 and vec_hits_after_ins_rb == 1),
            },
            "update_rollback": {
                "soc_during_txn": float(soc_mid_upd),
                "rows_after_rollback": rows_post_upd_rb,
                "passed": (len(rows_post_upd_rb) == 1 and float(rows_post_upd_rb[0]["soc"]) == 80.0),
            },
            "delete_rollback": {
                "count_during_txn": cnt_mid_del,
                "count_after_rollback": cnt_post_del_rb,
                "vec_hits_after_rollback": vec_hits_after_del_rb,
                "passed": (cnt_post_del_rb == 1 and vec_hits_after_del_rb == 1),
            },
        }

        # 3. MVCC Conflict Detection (Unit vs EngineCoordinator)
        tm = TransactionManager()
        t1 = tm.begin()
        t2 = tm.begin()
        tm.record_write(t1, 42)
        tm.record_write(t2, 42)
        c1_ts = tm.commit(t1)
        conflict_caught = False
        try:
            tm.commit(t2)
        except WriteConflictError as e:
            conflict_caught = True
            conflict_msg = str(e)

        # Check via EngineCoordinator
        mvcc_dir = tmp_root / "mvcc_coord"
        conn_mvcc = akasic.connect(mvcc_dir)
        conn_mvcc.execute("CREATE NODE TABLE accounts (id INT64 PRIMARY KEY, bal FLOAT32);")
        conn_mvcc.execute("INSERT INTO accounts (id, bal) VALUES (1, 100.0);")
        # Start explicit txn, then another txn updates same row, then explicit txn updates same row and commits
        conn_mvcc.execute("BEGIN;")
        tx_a = conn_mvcc.coordinator._explicit_txn
        # Simulate concurrent txn_b via coordinator.txn_manager
        tx_b = conn_mvcc.coordinator.txn_manager.begin()
        ts_b = conn_mvcc.coordinator.txn_manager.commit(tx_b)
        conn_mvcc.coordinator.relational_stores["accounts"].update_row(0, {"bal": 200.0}, commit_ts=ts_b)
        # Now tx_a updates id=1 and commits
        conn_mvcc.execute("UPDATE accounts SET bal = 300.0 WHERE id = 1;")
        coord_conflict_caught = False
        try:
            conn_mvcc.execute("COMMIT;")
        except WriteConflictError:
            coord_conflict_caught = True
        final_bal = conn_mvcc.execute("SELECT bal FROM accounts WHERE id = 1;").rows[0]["bal"]
        tx_a_write_set_len = len(tx_a.write_set)
        conn_mvcc.close()

        results["mvcc_conflict_detection"] = {
            "unit_tm_first_committer_wins": {
                "t1_commit_ts": c1_ts,
                "t2_conflict_caught": conflict_caught,
                "error": conflict_msg if conflict_caught else None,
            },
            "coordinator_sql_path": {
                "tx_a_write_set_len": tx_a_write_set_len,
                "coord_conflict_caught": coord_conflict_caught,
                "final_bal": float(final_bal),
            },
        }

        # 4. WAL Crash Recovery, Truncated Tail, Cross-Store Atomicity, and Idempotence
        wal_dir = tmp_root / "wal_crash"
        conn_w = akasic.connect(wal_dir)
        conn_w.execute("CREATE NODE TABLE nodes (id INT64 PRIMARY KEY, name STRING);")
        conn_w.execute("CREATE VECTOR INDEX n_emb ON nodes(embedding) METRIC cosine DIM 4;")
        conn_w.execute("CREATE REL TABLE edges (FROM nodes TO nodes, id INT64 PRIMARY KEY, weight FLOAT32);")

        # Committed cross-store txn 1
        conn_w.execute("BEGIN;")
        conn_w.execute(
            "INSERT INTO nodes (id, name, embedding) VALUES (1, 'committed_node', $v);",
            params={"v": [1.0, 0.0, 0.0, 0.0]},
        )
        # Also append a committed graph edge to WAL
        tx1 = conn_w.coordinator._explicit_txn
        conn_w.coordinator.wal_manager.append(
            txn_id=tx1.txn_id,
            op_type="INSERT_EDGE",
            entity_id=pack_entity_id(3, 1),
            store_tag="GRAPH",
            payload={"rel_table": "edges", "edge_id": 101, "src": 1, "dst": 2, "props": {"weight": 2.5}},
            commit_ts=tx1.snapshot_ts,
        )
        conn_w.execute("COMMIT;")

        # Uncommitted crash txn 2 (no COMMIT record)
        conn_w.execute("BEGIN;")
        conn_w.execute(
            "INSERT INTO nodes (id, name, embedding) VALUES (2, 'uncommitted_node', $v);",
            params={"v": [0.0, 1.0, 0.0, 0.0]},
        )
        tx2 = conn_w.coordinator._explicit_txn
        conn_w.coordinator.wal_manager.append(
            txn_id=tx2.txn_id,
            op_type="INSERT_EDGE",
            entity_id=pack_entity_id(3, 2),
            store_tag="GRAPH",
            payload={"rel_table": "edges", "edge_id": 102, "src": 2, "dst": 3, "props": {"weight": 9.9}},
            commit_ts=tx2.snapshot_ts,
        )
        # Flush WAL and save catalog, then simulate crash (close without COMMIT/ROLLBACK)
        conn_w.coordinator.wal_manager.flush()
        conn_w.coordinator.catalog.save(conn_w.catalog_path)
        conn_w.coordinator.wal_manager.close()

        # Append a truncated partial WAL record at the tail
        wal_file = wal_dir / "akasic.wal"
        with open(wal_file, "ab") as f:
            f.write(struct.pack(">I", 200) + b'{"lsn": 999, "partial": true')

        # Reopen 1 (Crash Recovery)
        conn_r1 = akasic.connect(wal_dir)
        r1_nodes = conn_r1.execute("SELECT id, name FROM nodes;").rows
        r1_vec_len = len(conn_r1.coordinator.vector_trees["n_emb"].memtable) + sum(
            s.num_vectors for s in conn_r1.coordinator.vector_trees["n_emb"].segments
        )
        r1_graph_delta_len = len(conn_r1.coordinator.graph_deltas["edges"])
        r1_lsn = conn_r1.coordinator.wal_manager.current_lsn
        conn_r1.close()

        # Reopen 2 (Idempotence check)
        conn_r2 = akasic.connect(wal_dir)
        r2_nodes = conn_r2.execute("SELECT id, name FROM nodes;").rows
        r2_vec_len = len(conn_r2.coordinator.vector_trees["n_emb"].memtable) + sum(
            s.num_vectors for s in conn_r2.coordinator.vector_trees["n_emb"].segments
        )
        r2_graph_delta_len = len(conn_r2.coordinator.graph_deltas["edges"])
        conn_r2.close()

        results["wal_crash_recovery"] = {
            "reopen_1": {
                "nodes": r1_nodes,
                "vec_count": r1_vec_len,
                "graph_delta_count": r1_graph_delta_len,
                "recovered_lsn": r1_lsn,
            },
            "reopen_2_idempotence": {
                "nodes": r2_nodes,
                "vec_count": r2_vec_len,
                "graph_delta_count": r2_graph_delta_len,
                "graph_delta_idempotent": (r1_graph_delta_len == r2_graph_delta_len),
            },
        }

        # 5. WAL Replay with UPDATE_REL + DELETE_REL
        upd_wal_dir = tmp_root / "wal_upd_del"
        conn_u = akasic.connect(upd_wal_dir)
        conn_u.execute("CREATE NODE TABLE t (id INT64 PRIMARY KEY, v INT32);")
        conn_u.execute("INSERT INTO t (id, v) VALUES (1, 10);")
        conn_u.execute("UPDATE t SET v = 20 WHERE id = 1;")
        conn_u.execute("DELETE FROM t WHERE id = 1;")
        live_before_close = conn_u.execute("SELECT id, v FROM t;").rows
        conn_u.close()

        conn_u2 = akasic.connect(upd_wal_dir)
        live_after_reopen = conn_u2.execute("SELECT id, v FROM t;").rows
        conn_u2.close()

        results["wal_update_delete_replay"] = {
            "rows_before_close": live_before_close,
            "rows_after_reopen": live_after_reopen,
            "consistent": (live_before_close == live_after_reopen),
        }

        return results
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    out_path = Path(__file__).parent / "diag_txn_wal_results.json"
    res = run_diagnostics()
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, default=str)
    print(json.dumps(res, indent=2, default=str))
