"""
Smoke test suite for Akasic-Hybrid FastAPI Endpoints.
Starts a live HTTP server in a daemon thread, executes real HTTP requests over TCP,
validates schemas/status codes, and logs raw audit results to docs/evidence/api_smoke.log.
"""

from __future__ import annotations
import json
import time
import threading
import urllib.request
import urllib.error
from pathlib import Path
import uvicorn

from akasic.api.server.app import app

LOG_FILE = Path("docs/evidence/api_smoke.log")
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

PORT = 8008
BASE_URL = f"http://127.0.0.1:{PORT}"

audit_lines = []

def log_test(endpoint: str, method: str, status_code: int, response_data: any, passed: bool, notes: str = ""):
    ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    status_str = "PASS" if passed else "FAIL"
    entry = {
        "timestamp": ts,
        "method": method,
        "endpoint": endpoint,
        "status_code": status_code,
        "result": status_str,
        "notes": notes,
        "response_sample": response_data if isinstance(response_data, (dict, list)) else str(response_data)[:200]
    }
    audit_lines.append(entry)
    print(f"[{status_str}] {method} {endpoint} -> HTTP {status_code} {notes}")

def http_request(method: str, path: str, payload: dict | None = None) -> tuple[int, any, dict]:
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    
    try:
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            code = resp.status
            content_type = resp.headers.get("Content-Type", "")
            raw = resp.read()
            if "application/json" in content_type:
                res_data = json.loads(raw.decode("utf-8"))
            else:
                res_data = raw.decode("utf-8", errors="replace")
            return code, res_data, dict(resp.headers)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            res_data = json.loads(raw.decode("utf-8"))
        except Exception:
            res_data = raw.decode("utf-8", errors="replace")
        return e.code, res_data, dict(e.headers)
    except Exception as e:
        return 500, str(e), {}

def run_all_smoke_tests():
    print(f"=== Akasic-Hybrid API Live Smoke Test Suite on {BASE_URL} ===")
    
    # 1. Start live server
    config = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning")
    server = uvicorn.Server(config)
    srv_thread = threading.Thread(target=server.run, daemon=True)
    srv_thread.start()

    # Wait for server to bind
    for _ in range(50):
        try:
            time.sleep(0.1)
            code, data, _ = http_request("GET", "/health")
            if code == 200:
                break
        except Exception:
            pass

    all_ok = True

    # 1. GET /health
    code, data, _ = http_request("GET", "/health")
    passed = code == 200 and isinstance(data, dict) and data.get("status") in ("healthy", "ok")
    log_test("/health", "GET", code, data, passed)
    if not passed: all_ok = False

    # 2. GET /stats
    code, data, _ = http_request("GET", "/stats")
    passed = code == 200 and isinstance(data, dict) and data.get("status") == "online"
    log_test("/stats", "GET", code, data, passed)
    if not passed: all_ok = False

    # 3. GET /api/stats/buffer
    code, data, _ = http_request("GET", "/api/stats/buffer")
    passed = code == 200 and isinstance(data, dict) and "pool_size_frames" in data
    log_test("/api/stats/buffer", "GET", code, data, passed)
    if not passed: all_ok = False

    # 4. GET /api/stats/vector
    code, data, _ = http_request("GET", "/api/stats/vector")
    passed = code == 200 and isinstance(data, dict) and isinstance(data.get("vector_indexes"), dict)
    log_test("/api/stats/vector", "GET", code, data, passed)
    if not passed: all_ok = False

    # 5. GET /api/stats/graph
    code, data, _ = http_request("GET", "/api/stats/graph")
    passed = code == 200 and isinstance(data, dict) and "graph_topology" in data
    log_test("/api/stats/graph", "GET", code, data, passed)
    if not passed: all_ok = False

    # 6. GET /schema
    code, data, _ = http_request("GET", "/schema")
    passed = code == 200 and isinstance(data, dict)
    log_test("/schema", "GET", code, {"num_tables": len(data.get("tables", {}))}, passed)
    if not passed: all_ok = False

    # 7. GET /telemetry
    code, data, _ = http_request("GET", "/telemetry")
    passed = code == 200 and isinstance(data, dict) and "recent_plans" in data
    log_test("/telemetry", "GET", code, {"num_plans": len(data.get("recent_plans", []))}, passed)
    if not passed: all_ok = False

    # 8. POST /query (DDL)
    code, data, _ = http_request("POST", "/query", {"sql": "CREATE NODE TABLE smoke_live_nodes (id INT64 PRIMARY KEY, label STRING);"})
    passed = code == 200 and isinstance(data, dict) and data.get("status") == "success"
    log_test("/query [CREATE TABLE]", "POST", code, data, passed)
    if not passed: all_ok = False

    # 9. POST /query (DML INSERT)
    node_id = int(time.time() * 1000) % 10000000
    code, data, _ = http_request("POST", "/query", {"sql": f"INSERT INTO smoke_live_nodes (id, label) VALUES ({node_id}, 'Live Node');"})
    passed = code == 200 and isinstance(data, dict) and data.get("status") == "success"
    log_test("/query [INSERT]", "POST", code, data, passed)
    if not passed: all_ok = False

    # 10. POST /query (SELECT)
    code, data, _ = http_request("POST", "/query", {"sql": "SELECT n.id, n.label FROM smoke_live_nodes n LIMIT 5;"})
    passed = code == 200 and isinstance(data, dict) and data.get("status") == "success" and "rows" in data
    log_test("/query [SELECT]", "POST", code, {"rows_returned": len(data.get("rows", [])) if isinstance(data, dict) else 0}, passed)
    if not passed: all_ok = False

    # 11. POST /explain
    code, data, _ = http_request("POST", "/explain", {"sql": "SELECT n.id FROM smoke_live_nodes n WHERE n.id > 0 LIMIT 5;"})
    passed = code == 200 and isinstance(data, dict) and data.get("status") == "success" and "explain_text" in data
    log_test("/explain", "POST", code, {"has_report": "AKASIC-HYBRID" in data.get("explain_text", "") if isinstance(data, dict) else False}, passed)
    if not passed: all_ok = False

    # 12. POST /checkpoint
    code, data, _ = http_request("POST", "/checkpoint")
    passed = code == 200 and isinstance(data, dict) and data.get("status") == "checkpoint_flushed"
    log_test("/checkpoint", "POST", code, data, passed)
    if not passed: all_ok = False

    # 13. POST /compact
    code, data, _ = http_request("POST", "/compact")
    passed = code == 200 and isinstance(data, dict) and data.get("status") in ("compaction_complete", "compaction_completed")
    log_test("/compact", "POST", code, data, passed)
    if not passed: all_ok = False

    # 14. GET /api/scenarios/predictive_safety
    code, data, _ = http_request("GET", "/api/scenarios/predictive_safety")
    passed = code == 200 and isinstance(data, dict) and data.get("status") == "success"
    log_test("/api/scenarios/predictive_safety", "GET", code, {"recs": len(data.get("recommendations", [])) if isinstance(data, dict) else 0}, passed)
    if not passed: all_ok = False

    # 15. GET / (Dashboard HTML index)
    code, data, headers = http_request("GET", "/")
    passed = code == 200 and "text/html" in headers.get("content-type", "")
    log_test("/ (Dashboard Index)", "GET", code, "HTML page served", passed)
    if not passed: all_ok = False

    # 16. GET /styles.css
    code, data, headers = http_request("GET", "/styles.css")
    passed = code == 200 and ("text/css" in headers.get("content-type", "") or len(data) > 100)
    log_test("/styles.css", "GET", code, "CSS stylesheet served", passed)
    if not passed: all_ok = False

    # 17. GET /app.js
    code, data, headers = http_request("GET", "/app.js")
    passed = code == 200 and ("javascript" in headers.get("content-type", "") or len(data) > 100)
    log_test("/app.js", "GET", code, "JS controller served", passed)
    if not passed: all_ok = False

    # 18. POST /v1/query (Alias route with 'query' key)
    code, data, _ = http_request("POST", "/v1/query", {"query": "SELECT n.id FROM smoke_live_nodes n LIMIT 1;"})
    passed = code == 200 and isinstance(data, dict) and data.get("status") == "success"
    log_test("/v1/query", "POST", code, data, passed)
    if not passed: all_ok = False

    # 19. GET /design-system.css
    code, data, headers = http_request("GET", "/design-system.css")
    passed = code == 200 and "text/css" in headers.get("content-type", "")
    log_test("/design-system.css", "GET", code, "Design system CSS served", passed)
    if not passed: all_ok = False

    # 20. GET /charts.js
    code, data, headers = http_request("GET", "/charts.js")
    passed = code == 200 and "javascript" in headers.get("content-type", "")
    log_test("/charts.js", "GET", code, "Charts JS served", passed)
    if not passed: all_ok = False

    # 20b. GET /ds.css
    code, data, headers = http_request("GET", "/ds.css")
    passed = code == 200 and "text/css" in headers.get("content-type", "")
    log_test("/ds.css", "GET", code, "SaaS Design System CSS served", passed)
    if not passed: all_ok = False

    # 20c. GET /ds.js
    code, data, headers = http_request("GET", "/ds.js")
    passed = code == 200 and "javascript" in headers.get("content-type", "")
    log_test("/ds.js", "GET", code, "SaaS Design System JS served", passed)
    if not passed: all_ok = False

    # 20d. GET /illustrations.js
    code, data, headers = http_request("GET", "/illustrations.js")
    passed = code == 200 and "javascript" in headers.get("content-type", "")
    log_test("/illustrations.js", "GET", code, "Illustrations JS served", passed)
    if not passed: all_ok = False

    # 21. GET /docs/figures/er_diagram.png
    code, data, headers = http_request("GET", "/docs/figures/er_diagram.png")
    passed = code == 200 and "image" in headers.get("content-type", "")
    log_test("/docs/figures/er_diagram.png", "GET", code, "ER diagram image served", passed)
    if not passed: all_ok = False

    # Write log file
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        f.write("# Akasic-Hybrid API Smoke Test Verification Log\n")
        f.write(f"# Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())}\n\n")
        f.write(json.dumps(audit_lines, indent=2))
        f.write("\n")

    print(f"\nAudit results saved to {LOG_FILE}")
    print(f"Overall Result: {'ALL ENDPOINTS GREEN' if all_ok else 'SOME CHECKS FAILED'}")
    
    server.should_exit = True
    return all_ok

if __name__ == "__main__":
    import sys
    success = run_all_smoke_tests()
    sys.exit(0 if success else 1)
