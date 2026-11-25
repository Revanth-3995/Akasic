"""
Simulated Conventional Multi-Store Stack for Head-to-Head Comparison:
  SQLite (file-backed local DB)
  + Isolated Graph Worker (OS subprocess over 127.0.0.1 TCP + pickle IPC)
  + Isolated Vector Worker (OS subprocess over 127.0.0.1 TCP + pickle IPC; hnswlib if installed else HNSWIndex)

Every timing, byte count, and IPC round-trip is measured live during execution.
"""

from __future__ import annotations

import atexit
import os
import pickle
import shutil
import socket
import sqlite3
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np

from akasic.datagen.ev_workload import embed_text_deterministic
from akasic.storage.graph.delta import INF_TS


def _py_scalar(val: Any) -> Any:
    if hasattr(val, "item"):
        return val.item()
    return val


class _TCPWorkerClient:
    """Thread-safe persistent client for a single subprocess TCP pickle worker."""

    def __init__(self, mode: str, snapshot_path: Path):
        self.mode = mode
        self.snapshot_path = snapshot_path
        self.proc: subprocess.Popen[str] | None = None
        self.port: int | None = None
        self.pid: int | None = None
        self.backend: str = mode
        self._sock: socket.socket | None = None
        self._lock = threading.Lock()

    def is_alive(self) -> bool:
        with self._lock:
            return self.proc is not None and self.proc.poll() is None and self._sock is not None

    def reload_or_start(self, timeout_s: float = 15.0):
        if self.is_alive():
            try:
                resp, _, _ = self.call({"op": "reload"})
                if resp.get("ok"):
                    return
            except Exception:
                pass
        self.start(timeout_s=timeout_s)

    def start(self, timeout_s: float = 15.0):
        with self._lock:
            self.stop_unlocked()
            worker_script = Path(__file__).resolve().parent / "worker_proc.py"
            cmd = [
                sys.executable,
                "-u",
                str(worker_script),
                "--mode",
                self.mode,
                "--snapshot",
                str(self.snapshot_path),
                "--host",
                "127.0.0.1",
                "--port",
                "0",
            ]
            self.proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                cwd=str(Path(__file__).resolve().parents[2]),
            )
            self.pid = self.proc.pid
            deadline = time.perf_counter() + timeout_s
            ready_port = None
            while time.perf_counter() < deadline:
                if self.proc.poll() is not None:
                    err = self.proc.stderr.read() if self.proc.stderr else ""
                    raise RuntimeError(f"{self.mode} worker exited prematurely: {err}")
                line = self.proc.stdout.readline() if self.proc.stdout else ""
                if line.startswith("READY "):
                    ready_port = int(line.split()[1])
                    break
            if ready_port is None:
                self.stop_unlocked()
                raise TimeoutError(f"Timed out starting {self.mode} TCP worker")
            self.port = ready_port
            self._sock = socket.create_connection(("127.0.0.1", self.port), timeout=10.0)
            pong, _ = self._rpc_unlocked({"op": "ping"})
            self.backend = pong.get("backend", self.mode)
            if pong.get("pid"):
                self.pid = int(pong["pid"])

    def _recv_exact_unlocked(self, n: int) -> bytes | None:
        assert self._sock is not None
        buf = bytearray()
        while len(buf) < n:
            chunk = self._sock.recv(n - len(buf))
            if not chunk:
                return None
            buf.extend(chunk)
        return bytes(buf)

    def _rpc_unlocked(self, payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
        if self._sock is None or self.proc is None or self.proc.poll() is not None:
            raise ConnectionError(f"{self.mode} worker socket is not connected")
        raw_req = pickle.dumps(payload, protocol=pickle.HIGHEST_PROTOCOL)
        frame_req = struct.pack("!I", len(raw_req)) + raw_req
        self._sock.sendall(frame_req)

        hdr = self._recv_exact_unlocked(4)
        if hdr is None:
            raise ConnectionError(f"{self.mode} worker closed connection")
        (resp_len,) = struct.unpack("!I", hdr)
        raw_resp = self._recv_exact_unlocked(resp_len)
        if raw_resp is None:
            raise ConnectionError(f"{self.mode} worker truncated response")
        resp = pickle.loads(raw_resp)
        total_wire_bytes = len(frame_req) + 4 + resp_len
        return resp, total_wire_bytes

    def call(self, payload: dict[str, Any]) -> tuple[dict[str, Any], int, float]:
        with self._lock:
            if self._sock is None or self.proc is None or self.proc.poll() is not None:
                raise ConnectionError(f"{self.mode} worker offline")
            t0 = time.perf_counter()
            resp, wire_bytes = self._rpc_unlocked(payload)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return resp, wire_bytes, elapsed_ms

    def stop_unlocked(self):
        if self._sock is not None:
            try:
                raw_req = pickle.dumps({"op": "shutdown"})
                self._sock.sendall(struct.pack("!I", len(raw_req)) + raw_req)
            except Exception:
                pass
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
        if self.proc is not None:
            try:
                self.proc.wait(timeout=2.0)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
            self.proc = None
        self.port = None
        self.pid = None

    def stop(self):
        with self._lock:
            self.stop_unlocked()


class ConventionalStack:
    """
    Real SQLite + TCP Graph Worker + TCP Vector Worker simulator.
    Synchronizes data cleanly from Akasic's active database state.
    """

    def __init__(self, work_dir: str | Path):
        self.work_dir = Path(work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.sqlite_path = self.work_dir / "sqlite.db"
        self.graph_snap = self.work_dir / "graph_snapshot.pkl"
        self.vector_snap = self.work_dir / "vector_snapshot.pkl"

        self._lock = threading.RLock()
        self.sq: sqlite3.Connection | None = None
        self.graph_worker = _TCPWorkerClient("graph", self.graph_snap)
        self.vector_worker = _TCPWorkerClient("vector", self.vector_snap)
        self._started = False
        self.crash_history: list[dict[str, Any]] = []

        atexit.register(self.stop)

    def _open_sqlite(self):
        if self.sq is not None:
            try:
                self.sq.close()
            except Exception:
                pass
        self.sq = sqlite3.connect(str(self.sqlite_path), check_same_thread=False)
        self.sq.row_factory = sqlite3.Row
        self.sq.execute("PRAGMA journal_mode=WAL;")
        self.sq.execute("PRAGMA synchronous=NORMAL;")

    def sync_from_coordinator(self, coord: Any) -> dict[str, Any]:
        """Materialize active tables/CSR/vectors from Akasic into SQLite + TCP worker snapshots."""
        with self._lock:
            if self.sq is not None:
                try:
                    self.sq.close()
                except Exception:
                    pass
                self.sq = None
            if self.sqlite_path.exists():
                self.sqlite_path.unlink()
            for suffix in ("-wal", "-shm"):
                p = Path(str(self.sqlite_path) + suffix)
                if p.exists():
                    p.unlink()

            self._open_sqlite()
            assert self.sq is not None

            # 1. Copy relational tables cleanly
            type_map = {
                "int32": "INTEGER",
                "int64": "INTEGER",
                "timestamp": "INTEGER",
                "float32": "REAL",
                "float64": "REAL",
                "bool": "INTEGER",
                "string": "TEXT",
            }
            rel_counts: dict[str, int] = {}
            for t_name, store in coord.relational_stores.items():
                cols_sql = []
                col_names = list(store.table_def.columns.keys())
                for cname, cdef in store.table_def.columns.items():
                    sql_t = type_map.get(cdef.data_type.lower(), "TEXT")
                    pk_s = " PRIMARY KEY" if cdef.is_pk else ""
                    cols_sql.append(f'"{cname}" {sql_t}{pk_s}')
                self.sq.execute(f'CREATE TABLE "{t_name}" ({", ".join(cols_sql)});')

                placeholders = ", ".join(["?"] * len(col_names))
                quoted_cols = ", ".join([f'"{c}"' for c in col_names])
                batch = []
                for off in range(store.total_rows):
                    row = store.get_row_by_offset(off, snapshot_ts=INF_TS)
                    if row is None:
                        continue
                    vals = []
                    for c in col_names:
                        v = _py_scalar(row.get(c))
                        if isinstance(v, bool):
                            v = int(v)
                        vals.append(v)
                    batch.append(tuple(vals))
                if batch:
                    self.sq.executemany(
                        f'INSERT INTO "{t_name}" ({quoted_cols}) VALUES ({placeholders});',
                        batch,
                    )
                rel_counts[t_name] = len(batch)

                # Helpful secondary indexes matching common joins/filters
                for idx_col in ("vehicle_id", "station_id", "fleet_id", "node_id", "road_node_id", "status", "operational_status"):
                    if idx_col in col_names:
                        self.sq.execute(f'CREATE INDEX "idx_{t_name}_{idx_col}" ON "{t_name}"("{idx_col}");')

            self.sq.commit()
            self.sq.execute("PRAGMA wal_checkpoint(TRUNCATE);")

            # 2. Export Graph Adjacency Snapshot
            graphs_out: dict[str, dict[int, list[tuple[int, dict[str, Any]]]]] = {}
            for g_name, csr in coord.graph_csrs.items():
                delta = coord.graph_deltas.get(g_name)
                adj: dict[int, list[tuple[int, dict[str, Any]]]] = {}
                for u in range(csr.num_nodes):
                    if delta is not None:
                        nbrs, props_list, _ = delta.out_neighbors(csr, u, snapshot_ts=INF_TS)
                    else:
                        nbrs = csr.out_neighbors(u)
                        s_ptr = csr.fwd_indptr[u] if u < csr.num_nodes else 0
                        props_list = [{k: arr[s_ptr + i] for k, arr in csr.edge_properties.items()} for i in range(len(nbrs))]
                    if len(nbrs) > 0:
                        adj[int(u)] = [
                            (int(nbr), {k: _py_scalar(v) for k, v in (props_list[i] if i < len(props_list) else {}).items()})
                            for i, nbr in enumerate(nbrs)
                        ]
                if delta is not None:
                    # Also handle any nodes beyond csr.num_nodes
                    for u in delta.fwd_delta.keys():
                        if u >= csr.num_nodes:
                            nbrs, props_list, _ = delta.out_neighbors(csr, u, snapshot_ts=INF_TS)
                            if len(nbrs) > 0:
                                adj[int(u)] = [
                                    (int(nbr), {k: _py_scalar(v) for k, v in props_list[i].items()})
                                    for i, nbr in enumerate(nbrs)
                                ]
                graphs_out[g_name] = adj

            with open(self.graph_snap, "wb") as f:
                pickle.dump({"graphs": graphs_out}, f, protocol=pickle.HIGHEST_PROTOCOL)

            # 3. Export Vector Snapshot (respecting relational active rows / LSM tombstones)
            vecs_out: dict[str, dict[str, Any]] = {}
            for v_name, v_def in coord.catalog.vector_indexes.items():
                tree = coord.vector_trees.get(v_name)
                t_store = coord.relational_stores.get(v_def.table_name)
                if tree is None:
                    continue
                items: list[tuple[int, list[float]]] = []
                seen_offs: set[int] = set()
                # Check active memtable + segments
                all_indexes = [tree.memtable] + list(tree.segments)
                for seg in all_indexes:
                    for off, nid in seg.index.offset_to_node.items():
                        oi = int(off)
                        if oi in seen_offs:
                            continue
                        if oi in tree.memtable.tombstones:
                            continue
                        if any(oi in s.tombstones for s in tree.segments):
                            continue
                        if t_store is not None and t_store.get_row_by_offset(oi, snapshot_ts=INF_TS) is None:
                            continue
                        vec = seg.index.vectors[nid] if 0 <= nid < len(seg.index.vectors) else None
                        if vec is not None:
                            seen_offs.add(oi)
                            items.append((oi, vec.tolist()))
                vecs_out[v_name] = {"dim": v_def.dim, "metric": v_def.metric, "vectors": items}

            with open(self.vector_snap, "wb") as f:
                pickle.dump({"indexes": vecs_out}, f, protocol=pickle.HIGHEST_PROTOCOL)

            # 4. Reload running workers or start independent OS worker processes
            self.graph_worker.reload_or_start()
            self.vector_worker.reload_or_start()
            self._started = True

            return self.status()

    def ensure_ready(self, coord: Any) -> dict[str, Any]:
        with self._lock:
            if (
                not self._started
                or self.sq is None
                or not self.sqlite_path.exists()
                or self.graph_worker.proc is None
                or self.graph_worker.proc.poll() is not None
                or self.vector_worker.proc is None
                or self.vector_worker.proc.poll() is not None
            ):
                return self.sync_from_coordinator(coord)
            return self.status()

    def stop(self):
        with self._lock:
            self.graph_worker.stop()
            self.vector_worker.stop()
            if self.sq is not None:
                try:
                    self.sq.close()
                except Exception:
                    pass
                self.sq = None
            self._started = False

    def status(self) -> dict[str, Any]:
        with self._lock:
            g_ok = False
            g_meta = {}
            v_ok = False
            v_meta = {}
            try:
                resp, _, _ = self.graph_worker.call({"op": "ping"})
                g_ok = bool(resp.get("ok"))
                g_meta = resp
            except Exception:
                pass
            try:
                resp, _, _ = self.vector_worker.call({"op": "ping"})
                v_ok = bool(resp.get("ok"))
                v_meta = resp
            except Exception:
                pass
            sq_ok = self.sq is not None and self.sqlite_path.exists()
            return {
                "ready": bool(sq_ok and g_ok and v_ok),
                "label": f"Conventional stack (local simulation: SQLite + graph worker + {self.vector_worker.backend})",
                "sqlite": {
                    "connected": sq_ok,
                    "path": str(self.sqlite_path),
                    "version": sqlite3.sqlite_version,
                },
                "graph_worker": {
                    "connected": g_ok,
                    "pid": self.graph_worker.pid,
                    "port": self.graph_worker.port,
                    "transport": "127.0.0.1 TCP (pickle)",
                    "graphs": g_meta.get("graphs", {}),
                },
                "vector_worker": {
                    "connected": v_ok,
                    "pid": self.vector_worker.pid,
                    "port": self.vector_worker.port,
                    "backend": self.vector_worker.backend,
                    "transport": "127.0.0.1 TCP (pickle)",
                    "indexes": v_meta.get("indexes", {}),
                },
            }

    def execute_recipe(
        self,
        recipe: str,
        sql: str = "",
        params: dict[str, Any] | None = None,
        coord: Any = None,
    ) -> dict[str, Any]:
        """Execute the real conventional multi-store recipe and return measured latencies, wire bytes, and rows."""
        params = params or {}
        with self._lock:
            if coord is not None:
                self.ensure_ready(coord)
            assert self.sq is not None

            t_all0 = time.perf_counter()
            stages: list[dict[str, Any]] = []
            wire_bytes_total = 0
            ipc_hops = 0
            processes_crossed = 1
            rows_out: list[dict[str, Any]] = []
            note = ""

            if recipe == "explore_tables":
                t0 = time.perf_counter()
                names = [r[0] for r in self.sq.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;").fetchall()]
                for nm in names:
                    cnt = self.sq.execute(f'SELECT COUNT(*) FROM "{nm}";').fetchone()[0]
                    rows_out.append({"table_name": nm, "row_count": cnt})
                stages.append({"stage": "SQLite Catalog Query", "system": "SQLite", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": f"{len(names)} relational tables"})
                g_resp, g_bytes, g_ms = self.graph_worker.call({"op": "ping"})
                wire_bytes_total += g_bytes
                ipc_hops += 1
                processes_crossed = 2
                for g_nm, g_cnt in g_resp.get("graphs", {}).items():
                    rows_out.append({"table_name": g_nm, "row_count": g_cnt})
                stages.append({"stage": "Graph Worker Ping", "system": "Graph Worker", "ms": round(g_ms, 3), "detail": f"{len(g_resp.get('graphs', {}))} separate graph stores"})

            elif recipe == "explore_describe":
                t0 = time.perf_counter()
                info = self.sq.execute("PRAGMA table_info('vehicles');").fetchall()
                rows_out = [{"column": r["name"], "type": r["type"], "pk": bool(r["pk"])} for r in info]
                stages.append({"stage": "SQLite PRAGMA", "system": "SQLite", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": f"{len(rows_out)} columns"})

            elif recipe == "explore_stats":
                t0 = time.perf_counter()
                sq_cnt = self.sq.execute("SELECT COUNT(*) FROM vehicles;").fetchone()[0]
                stages.append({"stage": "SQLite Stat", "system": "SQLite", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": f"{sq_cnt} vehicles"})
                g_resp, g_bytes, g_ms = self.graph_worker.call({"op": "ping"})
                wire_bytes_total += g_bytes
                ipc_hops += 1
                stages.append({"stage": "Graph Worker Ping", "system": "Graph Worker", "ms": round(g_ms, 3), "detail": f"PID {g_resp.get('pid')} edges={sum(g_resp.get('graphs', {}).values())}"})
                v_resp, v_bytes, v_ms = self.vector_worker.call({"op": "ping"})
                wire_bytes_total += v_bytes
                ipc_hops += 1
                processes_crossed = 3
                stages.append({"stage": "Vector Worker Ping", "system": "Vector Worker", "ms": round(v_ms, 3), "detail": f"PID {v_resp.get('pid')} vectors={sum(v_resp.get('indexes', {}).values())}"})
                rows_out = [
                    {"metric": "sqlite_vehicles", "value": sq_cnt},
                    {"metric": "graph_edges_total", "value": sum(g_resp.get("graphs", {}).values())},
                    {"metric": "vector_items_total", "value": sum(v_resp.get("indexes", {}).values())},
                ]

            elif recipe == "relational_filter":
                t0 = time.perf_counter()
                cur = self.sq.execute(
                    "SELECT id, model, battery_soc, status FROM vehicles "
                    "WHERE battery_soc < 0.20 AND status = 'available';"
                )
                rows_out = [
                    {"v.id": r["id"], "id": r["id"], "v.model": r["model"], "v.battery_soc": round(r["battery_soc"], 4), "v.status": r["status"]}
                    for r in cur.fetchall()
                ]
                stages.append({"stage": "SQLite C Scan", "system": "SQLite", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": f"{len(rows_out)} rows (pure relational — SQLite single-process C speed)"})

            elif recipe == "relational_groupby":
                t0 = time.perf_counter()
                cur = self.sq.execute(
                    "SELECT status, COUNT(*) AS vehicle_count, AVG(battery_soc) AS avg_soc "
                    "FROM vehicles GROUP BY status ORDER BY vehicle_count DESC;"
                )
                rows_out = [
                    {"v.status": r["status"], "vehicle_count": r["vehicle_count"], "avg_soc": round(float(r["avg_soc"]), 4)}
                    for r in cur.fetchall()
                ]
                stages.append({"stage": "SQLite GroupBy", "system": "SQLite", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": f"{len(rows_out)} status buckets"})

            elif recipe == "graph_can_reach":
                processes_crossed = 2
                t0 = time.perf_counter()
                veh = self.sq.execute("SELECT id FROM vehicles WHERE id = 0;").fetchall()
                avail_st = {
                    r["id"]: dict(r)
                    for r in self.sq.execute("SELECT id, station_name, operational_status FROM charging_stations WHERE operational_status = 'AVAILABLE';").fetchall()
                }
                stages.append({"stage": "SQLite Filter", "system": "SQLite", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": f"1 source vehicle, {len(avail_st)} available stations"})

                g_resp, g_bytes, g_ms = self.graph_worker.call({
                    "op": "can_reach",
                    "src_ids": [r["id"] for r in veh],
                    "min_hops": 1,
                    "max_hops": 3,
                })
                wire_bytes_total += g_bytes
                ipc_hops += 1
                stages.append({"stage": "Graph TCP Worker (pickle)", "system": "Graph Worker", "ms": round(g_ms, 3), "detail": f"{g_bytes:,} bytes over 127.0.0.1:{self.graph_worker.port}"})

                t_j = time.perf_counter()
                for m in g_resp.get("matches", []):
                    st = avail_st.get(m["dst_id"])
                    if st:
                        rows_out.append({
                            "c.id": st["id"],
                            "id": st["id"],
                            "c.station_name": st["station_name"],
                            "c.operational_status": st["operational_status"],
                        })
                stages.append({"stage": "App Glue Hash-Join", "system": "App Layer", "ms": round((time.perf_counter() - t_j) * 1000, 3), "detail": f"{len(rows_out)} reachable hubs"})

            elif recipe == "graph_dijkstra":
                processes_crossed = 2
                t0 = time.perf_counter()
                src_row = self.sq.execute("SELECT id FROM road_nodes WHERE id = 1;").fetchone()
                avail_st = [
                    dict(r)
                    for r in self.sq.execute("SELECT id, station_name, node_id FROM charging_stations WHERE operational_status = 'AVAILABLE';").fetchall()
                ]
                stages.append({"stage": "SQLite Nodes+Stations", "system": "SQLite", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": f"{len(avail_st)} candidate stations"})

                if src_row and avail_st:
                    g_resp, g_bytes, g_ms = self.graph_worker.call({
                        "op": "dijkstra",
                        "graph": "road_edges",
                        "src_id": int(src_row["id"]),
                        "dst_ids": [int(s["node_id"]) for s in avail_st],
                        "weight_prop": "length_m",
                    })
                    wire_bytes_total += g_bytes
                    ipc_hops += 1
                    stages.append({"stage": "Graph TCP Dijkstra", "system": "Graph Worker", "ms": round(g_ms, 3), "detail": f"{g_bytes:,} bytes, {len(avail_st)} targets"})

                    t_j = time.perf_counter()
                    paths = g_resp.get("paths", {})
                    for s in avail_st:
                        p = paths.get(int(s["node_id"]))
                        if p:
                            rows_out.append({
                                "from_node": int(src_row["id"]),
                                "station_id": int(s["id"]),
                                "c.station_name": s["station_name"],
                                "distance_m": p["distance_m"],
                            })
                    rows_out.sort(key=lambda r: r["distance_m"])
                    rows_out = rows_out[:5]
                    stages.append({"stage": "App Join & Top-5 Sort", "system": "App Layer", "ms": round((time.perf_counter() - t_j) * 1000, 3), "detail": f"{len(rows_out)} shortest routes"})

            elif recipe == "vector_topk":
                processes_crossed = 2
                q_text = params.get("_query_text", "High battery cell temperature anomaly monsoon rain")
                q_vec = params.get("q") or embed_text_deterministic(q_text, dim=64, seed=42).tolist()
                v_resp, v_bytes, v_ms = self.vector_worker.call({
                    "op": "search",
                    "index": "report_embeddings",
                    "query_vec": q_vec,
                    "k": 5,
                    "ef": 64,
                })
                wire_bytes_total += v_bytes
                ipc_hops += 1
                stages.append({"stage": "Vector TCP Search", "system": "Vector Worker", "ms": round(v_ms, 3), "detail": f"{v_bytes:,} bytes over TCP"})

                t0 = time.perf_counter()
                hits = v_resp.get("hits", [])
                ids = [h["id"] for h in hits]
                dist_map = {h["id"]: h["dist"] for h in hits}
                if ids:
                    ph = ",".join("?" * len(ids))
                    by_id = {
                        r["id"]: dict(r)
                        for r in self.sq.execute(f"SELECT id, report_text FROM maintenance_reports WHERE id IN ({ph});", ids).fetchall()
                    }
                    for oid in ids:
                        rr = by_id.get(oid)
                        if rr:
                            rows_out.append({
                                "m.id": rr["id"],
                                "id": rr["id"],
                                "m.report_text": rr["report_text"],
                                "dist": dist_map[oid],
                            })
                stages.append({"stage": "SQLite Hydration (IN ...)", "system": "SQLite", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": f"Hydrated {len(rows_out)} rows from IDs"})

            elif recipe == "hybrid_safety":
                processes_crossed = 3
                q_vec = params.get("fault") or embed_text_deterministic("High battery cell temperature anomaly monsoon rain", dim=64, seed=42).tolist()

                # Step 1: SQLite filters
                t0 = time.perf_counter()
                v_rows = {
                    r["id"]: dict(r)
                    for r in self.sq.execute("SELECT id, model, battery_soc, status FROM vehicles WHERE battery_soc < 0.20 AND status = 'available';").fetchall()
                }
                s_rows = {
                    r["id"]: dict(r)
                    for r in self.sq.execute("SELECT id, station_name, operational_status FROM charging_stations WHERE operational_status = 'AVAILABLE';").fetchall()
                }
                stages.append({"stage": "SQLite Filters (V + S)", "system": "SQLite", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": f"{len(v_rows)} vehicles x {len(s_rows)} stations"})

                # Step 2: Graph Worker CAN_REACH
                g_resp, g_bytes, g_ms = self.graph_worker.call({
                    "op": "can_reach",
                    "src_ids": list(v_rows.keys()),
                    "min_hops": 1,
                    "max_hops": 3,
                })
                wire_bytes_total += g_bytes
                ipc_hops += 1
                stages.append({"stage": "Graph TCP Join (CAN_REACH)", "system": "Graph Worker", "ms": round(g_ms, 3), "detail": f"{g_bytes:,} bytes IPC"})

                reach_map: dict[int, dict[str, Any]] = {}
                for m in g_resp.get("matches", []):
                    if m["dst_id"] in s_rows and m["src_id"] not in reach_map:
                        reach_map[m["src_id"]] = s_rows[m["dst_id"]]

                # Step 3: SQLite fetch incident_reports for reachable vehicles
                t2 = time.perf_counter()
                inc_by_id: dict[int, dict[str, Any]] = {}
                if reach_map:
                    vids = list(reach_map.keys())
                    ph = ",".join("?" * len(vids))
                    for r in self.sq.execute(f"SELECT id, vehicle_id, fault_code, narrative FROM incident_reports WHERE vehicle_id IN ({ph});", vids).fetchall():
                        inc_by_id[int(r["id"])] = dict(r)
                stages.append({"stage": "SQLite Fetch Incidents", "system": "SQLite", "ms": round((time.perf_counter() - t2) * 1000, 3), "detail": f"{len(inc_by_id)} candidate reports serialized"})

                # Step 4: Vector Worker filtered search (ships candidate ID list across TCP)
                v_resp, v_bytes, v_ms = self.vector_worker.call({
                    "op": "search",
                    "index": "incident_reports_embedding",
                    "query_vec": q_vec,
                    "k": 5,
                    "mode": "prefilter_exact",
                    "filter_ids": list(inc_by_id.keys()),
                })
                wire_bytes_total += v_bytes
                ipc_hops += 1
                stages.append({"stage": "Vector TCP Pre-Filter", "system": "Vector Worker", "ms": round(v_ms, 3), "detail": f"{v_bytes:,} bytes (sent {len(inc_by_id)} IDs + 64D vec)"})

                # Step 5: App glue assembly
                t3 = time.perf_counter()
                for h in v_resp.get("hits", []):
                    ir = inc_by_id.get(h["id"])
                    if not ir:
                        continue
                    vr = v_rows.get(ir["vehicle_id"])
                    sr = reach_map.get(ir["vehicle_id"])
                    if vr and sr:
                        rows_out.append({
                            "v.id": vr["id"],
                            "id": vr["id"],
                            "v.model": vr["model"],
                            "c.station_name": sr["station_name"],
                            "c.operational_status": sr["operational_status"],
                            "sim": h["dist"],
                        })
                stages.append({"stage": "App Glue Merge", "system": "App Layer", "ms": round((time.perf_counter() - t3) * 1000, 3), "detail": f"Assembled {len(rows_out)} final records"})

            elif recipe in ("unhappy_middle_a", "unhappy_middle_b", "unhappy_middle_c", "declarative_recall"):
                processes_crossed = 2
                where_sql = params.get("_sqlite_where", "status = 'available'")
                ef_val = int(params.get("_conv_ef", 50))
                q_vec = params.get("q") or embed_text_deterministic("High battery cell temperature anomaly monsoon rain", dim=64, seed=42).tolist()

                t0 = time.perf_counter()
                valid_ids = {
                    int(r["id"]): dict(r)
                    for r in self.sq.execute(f"SELECT id, model, battery_soc, status, fleet_id FROM vehicles WHERE {where_sql};").fetchall()
                }
                stages.append({"stage": "SQLite Predicate Scan", "system": "SQLite", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": f"{len(valid_ids)} surviving IDs"})

                # Naive static router tries vector post-filter first if >5% else exact pre-filter ID list
                sel_est = len(valid_ids) / max(1, self.sq.execute("SELECT COUNT(*) FROM vehicles;").fetchone()[0])
                if sel_est < 0.05:
                    v_resp, v_bytes, v_ms = self.vector_worker.call({
                        "op": "search",
                        "index": "vehicle_embeddings",
                        "query_vec": q_vec,
                        "k": 5,
                        "mode": "prefilter_exact",
                        "filter_ids": list(valid_ids.keys()),
                    })
                    wire_bytes_total += v_bytes
                    ipc_hops += 1
                    stages.append({"stage": "Vector Pre-Filter RPC", "system": "Vector Worker", "ms": round(v_ms, 3), "detail": f"Static <5% branch ({v_bytes:,} bytes)"})
                else:
                    # Naive post-filter top-ef over TCP, then retry exact if < 5 survive!
                    v_resp, v_bytes, v_ms = self.vector_worker.call({
                        "op": "search",
                        "index": "vehicle_embeddings",
                        "query_vec": q_vec,
                        "k": ef_val,
                        "ef": ef_val,
                        "mode": "ann",
                    })
                    wire_bytes_total += v_bytes
                    ipc_hops += 1
                    stages.append({"stage": "Vector Post-Filter RPC (Blind)", "system": "Vector Worker", "ms": round(v_ms, 3), "detail": f"Fetched top-{ef_val} blindly ({v_bytes:,} bytes)"})
                    surv = [h for h in v_resp.get("hits", []) if h["id"] in valid_ids]
                    if len(surv) < 5:
                        # Retry with candidate ID list (classic unhappy middle double-trip penalty!)
                        v_resp2, v_bytes2, v_ms2 = self.vector_worker.call({
                            "op": "search",
                            "index": "vehicle_embeddings",
                            "query_vec": q_vec,
                            "k": 5,
                            "mode": "prefilter_exact",
                            "filter_ids": list(valid_ids.keys()),
                        })
                        wire_bytes_total += v_bytes2
                        ipc_hops += 1
                        v_resp = v_resp2
                        note = f"Post-filter starved ({len(surv)}/5 hits); required fallback retry round-trip!"
                        stages.append({"stage": "Unhappy Middle Fallback Retry", "system": "Vector Worker", "ms": round(v_ms2, 3), "detail": note})
                    else:
                        v_resp["hits"] = surv[:5]

                for h in v_resp.get("hits", [])[:5]:
                    vr = valid_ids.get(h["id"])
                    if vr:
                        rows_out.append({
                            "v.id": vr["id"],
                            "id": vr["id"],
                            "v.model": vr["model"],
                            "v.battery_soc": round(float(vr["battery_soc"]), 4),
                            "dist": h["dist"],
                        })

            elif recipe == "tx_rollback":
                t0 = time.perf_counter()
                self.sq.execute("BEGIN;")
                self.sq.execute(
                    "INSERT INTO vehicles (id, vin, model, status, battery_soc, battery_health_pct, fleet_id, road_node_id, latitude, longitude) "
                    "VALUES (9001, 'TMP-9001', 'TestEV', 'available', 0.50, 95.0, 1, 0, 12.97, 77.59);"
                )
                self.sq.execute("ROLLBACK;")
                cnt = self.sq.execute("SELECT COUNT(*) FROM vehicles WHERE id = 9001;").fetchone()[0]
                stages.append({"stage": "SQLite Single-DB Rollback", "system": "SQLite", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": f"SQLite rolled back cleanly; Graph/Vector lack cross-DB 2PC"})
                rows_out = [{"id_9001_count": cnt, "cross_store_2pc": "Unsupported (requires app compensation)"}]

            elif recipe == "time_travel":
                t0 = time.perf_counter()
                note = "Conventional SQLite + external Graph/Vector workers lack unified MVCC snapshot isolation (`AS OF SNAPSHOT`)."
                stages.append({"stage": "Unsupported Across 3 Stores", "system": "Conventional Stack", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": note})
                rows_out = [{"supported": False, "reason": note}]

            elif recipe == "maintenance_compact":
                processes_crossed = 2
                t0 = time.perf_counter()
                self.sq.execute("PRAGMA wal_checkpoint(PASSIVE);")
                stages.append({"stage": "SQLite WAL Checkpoint", "system": "SQLite", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": "Passive SQLite checkpoint"})
                v_resp, v_bytes, v_ms = self.vector_worker.call({"op": "compact"})
                wire_bytes_total += v_bytes
                ipc_hops += 1
                stages.append({"stage": "Vector Worker Compact RPC", "system": "Vector Worker", "ms": round(v_ms, 3), "detail": f"reclaimed={v_resp.get('reclaimed', 0)}"})
                rows_out = [{"sqlite": "CHECKPOINT_OK", "vector_reclaimed": v_resp.get("reclaimed", 0)}]

            elif recipe == "explain_plan":
                t0 = time.perf_counter()
                cur = self.sq.execute("EXPLAIN QUERY PLAN SELECT id, model FROM vehicles WHERE battery_soc < 0.20 AND status = 'available';").fetchall()
                plan_lines = [r["detail"] for r in cur]
                stages.append({"stage": "SQLite EXPLAIN QUERY PLAN", "system": "SQLite", "ms": round((time.perf_counter() - t0) * 1000, 3), "detail": "Blind to Graph Worker & Vector Worker cost"})
                rows_out = [{"plan_fragment": l} for l in plan_lines]

            total_ms = (time.perf_counter() - t_all0) * 1000.0
            return {
                "label": f"Conventional stack (local simulation: SQLite + graph worker + {self.vector_worker.backend})",
                "recipe": recipe,
                "measured_total_ms": round(total_ms, 3),
                "bytes_transferred": wire_bytes_total,
                "ipc_round_trips": ipc_hops,
                "processes_crossed": processes_crossed,
                "stages": stages,
                "rows": rows_out,
                "note": note,
                "provenance": "LIVE",
            }

    def run_real_crash_test(self, pristine_dir: Path) -> dict[str, Any]:
        """
        Execute an authentic OS child-process `os._exit(1)` mid-transaction crash
        on both Akasic-Hybrid (single WAL) and the Conventional Stack (SQLite commit before RPC).
        """
        with self._lock:
            run_id = len(self.crash_history) + 1
            entity_num = 8880 + run_id
            sandbox_root = self.work_dir.parent / "crash_sandbox"
            aka_sbox = sandbox_root / "akasic"
            conv_sbox = sandbox_root / "conv"

            if sandbox_root.exists():
                shutil.rmtree(sandbox_root)
            shutil.copytree(pristine_dir, aka_sbox)
            conv_sbox.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.sqlite_path, conv_sbox / "sqlite.db")
            shutil.copy2(self.graph_snap, conv_sbox / "graph_snapshot.pkl")
            shutil.copy2(self.vector_snap, conv_sbox / "vector_snapshot.pkl")

            repo_root = str(Path(__file__).resolve().parents[2])

            # 1. Crash Akasic child process mid-transaction (uncommitted WAL records -> os._exit(1))
            t_a0 = time.perf_counter()
            proc_a = subprocess.run(
                [sys.executable, "-m", "akasic.demo.crash_worker", "--mode", "akasic", "--sandbox", str(aka_sbox), "--entity-id", str(entity_num)],
                capture_output=True,
                text=True,
                cwd=repo_root,
                timeout=20,
            )
            # Reopen via real RecoveryManager and inspect relational, graph, vector stores!
            import akasic as _ak
            conn_a = _ak.connect(str(aka_sbox))
            try:
                coord_a = conn_a.coordinator
                v_store_a = coord_a.relational_stores["vehicles"]
                rel_rows = conn_a.execute(f"SELECT id FROM vehicles WHERE id = {entity_num};").total_count
                edge_delta = coord_a.graph_deltas["CAN_REACH"].fwd_delta.get(entity_num, [])
                vec_mem = coord_a.vector_trees["vehicle_embeddings"].memtable.index.offset_to_node
                vec_cnt = sum(1 for off in vec_mem if off >= v_store_a.total_rows)
                wal_recs = coord_a.wal_manager.read_all_records()
                uncommitted = [r for r in wal_recs if str(entity_num) in str(r.payload)]
                lsn_after = coord_a.wal_manager.current_lsn
            finally:
                conn_a.close()
            aka_ms = round((time.perf_counter() - t_a0) * 1000.0, 2)

            # 2. Crash Conventional child process after SQLite commit BEFORE Graph/Vector writes
            t_c0 = time.perf_counter()
            proc_c = subprocess.run(
                [sys.executable, "-m", "akasic.demo.crash_worker", "--mode", "conventional", "--sandbox", str(conv_sbox), "--entity-id", str(entity_num)],
                capture_output=True,
                text=True,
                cwd=repo_root,
                timeout=20,
            )
            sq_check = sqlite3.connect(str(conv_sbox / "sqlite.db"))
            try:
                sq_orphan_cnt = sq_check.execute("SELECT COUNT(*) FROM vehicles WHERE id = ?", (entity_num,)).fetchone()[0]
            finally:
                sq_check.close()
            with open(conv_sbox / "graph_snapshot.pkl", "rb") as fg:
                g_data = pickle.load(fg)
            with open(conv_sbox / "vector_snapshot.pkl", "rb") as fv:
                v_data = pickle.load(fv)
            g_edge_cnt = len(g_data.get("graphs", {}).get("CAN_REACH", {}).get(entity_num, []))
            v_vec_cnt = sum(1 for off, _ in v_data.get("indexes", {}).get("vehicle_embeddings", {}).get("vectors", []) if off == entity_num)
            conv_ms = round((time.perf_counter() - t_c0) * 1000.0, 2)

            entry = {
                "run_id": run_id,
                "entity_id": entity_num,
                "timestamp": time.strftime("%H:%M:%S"),
                "akasic": {
                    "exit_code": proc_a.returncode,
                    "stdout": proc_a.stdout.strip(),
                    "recovery_ms": aka_ms,
                    "lsn_after_recovery": lsn_after,
                    "uncommitted_wal_records_discarded": len(uncommitted),
                    "relational_rows_found": rel_rows,
                    "graph_edges_found": len(edge_delta),
                    "vectors_found": vec_cnt,
                    "orphans_found": rel_rows + len(edge_delta) + vec_cnt,
                    "status": "CONSISTENT (ATOMIC ROLLBACK)" if (rel_rows == 0 and len(edge_delta) == 0) else "CHECK",
                    "provenance": "LIVE",
                },
                "conventional": {
                    "exit_code": proc_c.returncode,
                    "stdout": proc_c.stdout.strip(),
                    "inspect_ms": conv_ms,
                    "sqlite_rows_committed": sq_orphan_cnt,
                    "graph_edges_found": g_edge_cnt,
                    "vectors_found": v_vec_cnt,
                    "orphans_found": int(sq_orphan_cnt > 0 and g_edge_cnt == 0),
                    "status": "CORRUPTED (PARTIAL WRITE WITHOUT 2PC)" if sq_orphan_cnt > 0 and g_edge_cnt == 0 else "CONSISTENT",
                    "provenance": "LIVE",
                },
            }
            self.crash_history.insert(0, entry)
            self.crash_history = self.crash_history[:25]
            return entry
