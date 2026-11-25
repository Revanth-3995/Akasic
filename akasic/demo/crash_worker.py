"""
Real OS child-process crash simulator (`os._exit(1)` mid-transaction) for both
Akasic-Hybrid (single WAL) and the simulated Conventional Stack (SQLite + separate stores).

Executed as a child process by /api/demo/crash so the kill is an authentic OS termination.
"""

from __future__ import annotations

import argparse
import os
import pickle
import sqlite3
import sys
from pathlib import Path

import numpy as np

import akasic
from akasic.catalog.entity_id import pack_entity_id


def run_akasic_crash(sandbox_dir: Path, entity_id_num: int):
    conn = akasic.connect(str(sandbox_dir))
    coord = conn.coordinator

    v_store = coord.relational_stores["vehicles"]
    vec = np.ones(64, dtype=np.float32) / np.sqrt(64.0)
    txn = coord.txn_manager.begin()
    write_ts = txn.snapshot_ts

    row = {
        "id": entity_id_num,
        "vin": f"CRASH-{entity_id_num}",
        "model": "CrashTest EV",
        "status": "available",
        "battery_soc": 0.14,
        "battery_health_pct": 91.0,
        "fleet_id": 2,
        "road_node_id": 0,
        "latitude": 12.9716,
        "longitude": 77.5946,
    }
    off = v_store.insert(row, commit_ts=write_ts)
    eid = pack_entity_id(v_store.table_def.table_id, off)

    coord.wal_manager.append(
        txn_id=txn.txn_id,
        op_type="BEGIN",
        entity_id=0,
        store_tag="SYS",
        payload={},
        commit_ts=write_ts,
    )
    coord.wal_manager.append(
        txn_id=txn.txn_id,
        op_type="INSERT_REL",
        entity_id=eid,
        store_tag="REL",
        payload={"table": "vehicles", "row": row},
        commit_ts=write_ts,
    )
    coord.wal_manager.append(
        txn_id=txn.txn_id,
        op_type="INSERT_EDGE",
        entity_id=eid,
        store_tag="GRAPH",
        payload={"rel_table": "CAN_REACH", "edge_id": 99999, "src": entity_id_num, "dst": 1, "props": {"hops": 1}},
        commit_ts=write_ts,
    )
    coord.wal_manager.append(
        txn_id=txn.txn_id,
        op_type="INSERT_VEC",
        entity_id=eid,
        store_tag="VEC",
        payload={"index_name": "vehicle_embeddings", "vector": vec.tolist()},
        commit_ts=write_ts,
    )

    # Flush WAL bytes to OS disk intentionally WITHOUT writing COMMIT record, then crash immediately!
    if coord.wal_manager._file:
        coord.wal_manager._file.flush()
        os.fsync(coord.wal_manager._file.fileno())

    print(
        f"CRASHING_MID_TXN pid={os.getpid()} txn_id={txn.txn_id} lsn={coord.wal_manager.current_lsn}",
        flush=True,
    )
    os._exit(1)


def run_conventional_crash(sqlite_path: Path, graph_snap: Path, vector_snap: Path, entity_id_num: int):
    # Step 1: Commit to SQLite (first autonomous store succeeds & fsyncs)
    sq = sqlite3.connect(str(sqlite_path))
    sq.execute("DELETE FROM vehicles WHERE id = ?", (entity_id_num,))
    sq.execute(
        "INSERT INTO vehicles (id, vin, model, status, battery_soc, battery_health_pct, fleet_id, road_node_id, latitude, longitude) "
        "VALUES (?, ?, 'CrashTest EV', 'available', 0.14, 91.0, 2, 0, 12.9716, 77.5946)",
        (entity_id_num, f"CRASH-{entity_id_num}"),
    )
    sq.commit()
    sq.close()

    # Step 2: Process dies BEFORE Graph worker and Vector worker receive the update (no 2PC)!
    print(
        f"CRASHING_AFTER_SQLITE_COMMIT pid={os.getpid()} sqlite_row_id={entity_id_num}",
        flush=True,
    )
    os._exit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["akasic", "conventional"], required=True)
    ap.add_argument("--sandbox", required=True)
    ap.add_argument("--entity-id", type=int, default=8888)
    args = ap.parse_args()

    sbox = Path(args.sandbox)
    if args.mode == "akasic":
        run_akasic_crash(sbox, args.entity_id)
    else:
        run_conventional_crash(
            sbox / "sqlite.db",
            sbox / "graph_snapshot.pkl",
            sbox / "vector_snapshot.pkl",
            args.entity_id,
        )


if __name__ == "__main__":
    main()
