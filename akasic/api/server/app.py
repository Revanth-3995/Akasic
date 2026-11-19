"""
FastAPI HTTP Backend Server for Akasic-Hybrid.

Provides REST APIs:
- POST /query: Execute hybrid SQL/Cypher statements
- POST /explain: Retrieve EXPLAIN / EXPLAIN ANALYZE execution plan breakdown
- GET /schema: Inspect catalog tables, columns, constraints, and indexes
- GET /stats: Retrieve real-time engine statistics (buffer pool, WAL, LSM segments)
- GET /telemetry: Retrieve execution audit records and historical queries
- POST /compact: Trigger background LSM compaction pass
- POST /checkpoint: Trigger durable WAL checkpoint
- GET /api/scenarios/predictive_safety: Run predictive-safety end-to-end scenario
- Static assets serving for single-page dashboard (/web)
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import akasic
import numpy as np
from akasic.catalog.schema import asdict

ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
DB_DIR = ROOT_DIR / "data" / "demo_db"
WEB_DIR = ROOT_DIR / "web"

app = FastAPI(title="Akasic-Hybrid Database API", version="0.1.0")


def clean_json(val: Any) -> Any:
    """Recursively convert NumPy scalars and arrays to native Python types for JSON serialization."""
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating,)):
        return float(val)
    if isinstance(val, (np.bool_,)):
        return bool(val)
    if isinstance(val, np.ndarray):
        return val.tolist()
    if isinstance(val, dict):
        return {str(k): clean_json(v) for k, v in val.items()}
    if isinstance(val, (list, tuple)):
        return [clean_json(x) for x in val]
    return val

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global database connection instance
_conn: akasic.Connection | None = None


def get_conn() -> akasic.Connection:
    global _conn
    if _conn is None:
        _conn = akasic.connect(DB_DIR)
    return _conn


class QueryRequest(BaseModel):
    sql: str | None = None
    query: str | None = None
    params: dict[str, Any] | None = None

    def get_sql(self) -> str:
        s = self.sql or self.query
        if not s:
            raise ValueError("Query string must be provided via 'sql' or 'query' field.")
        return s


@app.post("/query")
def execute_query(req: QueryRequest):
    conn = get_conn()
    try:
        query_sql = req.get_sql()
        res = conn.execute(query_sql, params=req.params)
        return {
            "status": "success",
            "columns": res.columns,
            "rows": clean_json(res.rows),
            "total_count": int(res.total_count),
            "execution_time_ms": float(res.execution_time_ms),
            "explain_output": res.explain_output,
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/v1/query")
def execute_query_v1(req: QueryRequest):
    return execute_query(req)


@app.post("/explain")
def explain_query(req: QueryRequest):
    conn = get_conn()
    try:
        sql = req.get_sql().strip()
        if not sql.upper().startswith("EXPLAIN"):
            sql = "EXPLAIN ANALYZE " + sql
        res = conn.execute(sql, params=req.params)
        plan_dict = clean_json(asdict(res.plan_record)) if res.plan_record else {}
        return {
            "status": "success",
            "explain_text": res.explain_output,
            "plan_record": plan_dict,
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/v1/explain")
def explain_query_v1(req: QueryRequest):
    return explain_query(req)


@app.get("/schema")
def get_schema():
    conn = get_conn()
    return conn.coordinator.catalog.to_dict()


@app.get("/stats")
def get_engine_stats():
    conn = get_conn()
    coord = conn.coordinator

    # Relational row counts
    table_stats = {t: s.total_rows for t, s in coord.relational_stores.items()}
    # Vector segments count
    vec_stats = {}
    for v_name, tree in coord.vector_trees.items():
        vec_stats[v_name] = {
            "memtable_count": len(tree.memtable),
            "segments_count": len(tree.segments),
            "total_vectors": len(tree.memtable) + sum(s.num_vectors for s in tree.segments),
            "total_tombstones": sum(s.tombstone_count for s in tree.segments),
        }

    # Buffer pool
    bm = coord.buffer_manager
    bm_stats = dict(bm.stats)
    bm_stats["hit_rate"] = bm.hit_rate
    bm_stats["pool_size_frames"] = bm.pool_size
    bm_stats["allocated_pages"] = len(bm.page_table)

    # Hardware snapshot
    hw = bm.calibrate_hardware_state()

    return {
        "status": "online",
        "wal_lsn": coord.wal_manager.current_lsn,
        "active_transactions": len(coord.txn_manager.active_transactions),
        "tables": table_stats,
        "vector_indexes": vec_stats,
        "buffer_manager": bm_stats,
        "hardware": hw,
    }


@app.get("/health")
def get_health():
    """Health check endpoint for container orchestrators and monitoring probes."""
    return {
        "status": "healthy",
        "engine": "Akasic-Hybrid",
        "version": "0.1.0",
        "timestamp": time.time(),
    }


@app.get("/api/stats/buffer")
def get_buffer_stats():
    """Detailed buffer pool frames and hit rate metrics."""
    conn = get_conn()
    bm = conn.coordinator.buffer_manager
    return {
        "hit_rate": bm.hit_rate,
        "pool_size_frames": bm.pool_size,
        "allocated_pages": len(bm.page_table),
        "stats": bm.stats,
        "frames": bm.get_sys_buffer_frames(),
    }


@app.get("/api/stats/vector")
def get_vector_stats():
    """Vector LSM-tree segments, tombstones, and dimension telemetry."""
    conn = get_conn()
    vec_stats = {}
    for name, tree in conn.coordinator.vector_trees.items():
        vec_stats[name] = {
            "dim": tree.dim,
            "metric": tree.metric,
            "memtable_vectors": len(tree.memtable),
            "segments_count": len(tree.segments),
            "total_tombstones": sum(s.tombstone_count for s in tree.segments) + len(tree.memtable.tombstones),
            "segments": [
                {
                    "segment_id": s.segment_id,
                    "level": s.level,
                    "num_vectors": s.num_vectors,
                    "tombstones": s.tombstone_count,
                }
                for s in tree.segments
            ],
        }
    return {"vector_indexes": vec_stats}


@app.get("/api/stats/graph")
def get_graph_stats():
    """Graph topology stats for CSR and edge delta buffers."""
    conn = get_conn()
    graph_stats = {}
    for name, csr in conn.coordinator.graph_csrs.items():
        delta = conn.coordinator.graph_deltas.get(name)
        graph_stats[name] = {
            "num_nodes": csr.num_nodes,
            "static_edges": len(csr.fwd_indices),
            "delta_edges": len(delta) if delta else 0,
        }
    return {"graph_topology": graph_stats}



@app.get("/telemetry")
def get_telemetry():
    conn = get_conn()
    return {
        "recent_plans": [asdict(p) for p in conn.coordinator.telemetry_logger.query_plans[-50:]],
        "exec_telemetry": conn.coordinator.telemetry_logger.sys_exec_telemetry[-50:],
    }


@app.post("/compact")
def trigger_compaction():
    conn = get_conn()
    from akasic.storage.vector.compactor import VectorCompactor
    compactor = VectorCompactor()
    results = []
    for tree in conn.coordinator.vector_trees.values():
        job = compactor.compact(tree, force=True)
        if job:
            results.append(asdict(job))
    return {"status": "compaction_complete", "jobs": results}


@app.post("/checkpoint")
def trigger_checkpoint():
    conn = get_conn()
    coord = conn.coordinator
    txn = coord.txn_manager.begin()
    commit_ts = coord.txn_manager.commit(txn)
    rec = coord.wal_manager.append(
        txn_id=txn.txn_id,
        op_type="CHECKPOINT",
        entity_id=0,
        store_tag="SYS",
        payload={"flushed_pages": len(coord.buffer_manager.page_table)},
        commit_ts=commit_ts,
    )
    coord.buffer_manager.flush_all()
    return {"status": "checkpoint_flushed", "checkpoint_lsn": rec.lsn}


@app.get("/api/scenarios/predictive_safety")
def run_predictive_safety_scenario():
    """Runs the Part A11 Predictive-Safety multi-modal query."""
    from akasic.api.scenarios.predictive_safety import execute_predictive_safety_pipeline
    conn = get_conn()
    res = execute_predictive_safety_pipeline(conn)
    return res


# Mount static assets if directories exist
if (ROOT_DIR / "docs" / "figures").exists():
    app.mount("/docs/figures", StaticFiles(directory=str(ROOT_DIR / "docs" / "figures")), name="figures")

if (ROOT_DIR / "results").exists():
    app.mount("/results", StaticFiles(directory=str(ROOT_DIR / "results")), name="results")

if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

    @app.get("/styles.css")
    def serve_styles():
        css_file = WEB_DIR / "styles.css"
        if css_file.exists():
            return FileResponse(css_file, media_type="text/css")
        raise HTTPException(status_code=404, detail="styles.css not found")

    @app.get("/app.js")
    def serve_app_js():
        js_file = WEB_DIR / "app.js"
        if js_file.exists():
            return FileResponse(js_file, media_type="application/javascript")
        raise HTTPException(status_code=404, detail="app.js not found")

    @app.get("/")
    def serve_index():
        index_file = WEB_DIR / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        return JSONResponse({"status": "Akasic-Hybrid API running. Frontend pending build."})

