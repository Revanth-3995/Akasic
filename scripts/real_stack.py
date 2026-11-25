"""
Local Real Conventional Stack Lifecycle Manager for Windows:
  - PostgreSQL 17.4 (127.0.0.1:15432)
  - Neo4j Community 5.26.0 + Portable JDK 21 (Bolt 127.0.0.1:17687 / HTTP 127.0.0.1:17474)
  - Qdrant Latest Windows Binary (HTTP 127.0.0.1:16333 / gRPC 127.0.0.1:16334)

Commands:
  python scripts/real_stack.py install
  python scripts/real_stack.py start
  python scripts/real_stack.py stop
  python scripts/real_stack.py status
  python scripts/real_stack.py seed
  python scripts/real_stack.py reset
  python scripts/real_stack.py logs [--lines 40]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
STACK_DIR = ROOT_DIR / "data" / "real_stack"
DL_DIR = STACK_DIR / "downloads"
TOOLS_DIR = STACK_DIR / "tools"
LOGS_DIR = STACK_DIR / "logs"
PGDATA_DIR = STACK_DIR / "pgdata"
QDRANT_DATA_DIR = STACK_DIR / "qdrant_data"
PIDS_FILE = STACK_DIR / "pids.json"
INSTALL_LOG = ROOT_DIR / "docs" / "evidence" / "connector_installs.log"

PG_PORT = 15432
NEO4J_BOLT_PORT = 17687
NEO4J_HTTP_PORT = 17474
QDRANT_HTTP_PORT = 16333
QDRANT_GRPC_PORT = 16334

ARTIFACTS = {
    "pgsql": {
        "url": "https://get.enterprisedb.com/postgresql/postgresql-17.4-1-windows-x64-binaries.zip",
        "zip": "postgresql-17.4-1-windows-x64-binaries.zip",
        "target_sub": "pgsql",
        "marker": "pgsql/bin/pg_ctl.exe",
    },
    "jdk21": {
        "url": "https://api.adoptium.net/v3/binary/latest/21/ga/windows/x64/jdk/hotspot/normal/eclipse?project=jdk",
        "zip": "temurin-jdk21-win64.zip",
        "target_sub": "jdk21",
        "marker": "bin/java.exe",
    },
    "neo4j": {
        "url": "https://neo4j.com/artifact.php?name=neo4j-community-5.26.0-windows.zip",
        "zip": "neo4j-community-5.26.0-windows.zip",
        "target_sub": "neo4j",
        "marker": "bin/neo4j.bat",
    },
    "qdrant": {
        "url": "https://github.com/qdrant/qdrant/releases/latest/download/qdrant-x86_64-pc-windows-msvc.zip",
        "zip": "qdrant-win64.zip",
        "target_sub": "qdrant",
        "marker": "qdrant.exe",
    },
}


def _append_install_log(msg: str):
    INSTALL_LOG.parent.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    with open(INSTALL_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def _find_subdir_with_marker(base: Path, marker_rel: str) -> Path | None:
    if (base / marker_rel).exists():
        return base
    if not base.exists():
        return None
    for child in base.iterdir():
        if child.is_dir() and (child / marker_rel).exists():
            return child
    return None


def _pg_home() -> Path:
    d = _find_subdir_with_marker(TOOLS_DIR / "pgsql", "bin/pg_ctl.exe")
    if d:
        return d
    p = TOOLS_DIR / "pgsql" / "pgsql"
    return p


def _jdk_home() -> Path:
    d = _find_subdir_with_marker(TOOLS_DIR / "jdk21", "bin/java.exe")
    if not d:
        raise FileNotFoundError("Portable JDK 21 not installed under data/real_stack/tools/jdk21")
    return d


def _neo4j_home() -> Path:
    d = _find_subdir_with_marker(TOOLS_DIR / "neo4j", "bin/neo4j.bat")
    if not d:
        raise FileNotFoundError("Neo4j Community not installed under data/real_stack/tools/neo4j")
    return d


def _qdrant_exe() -> Path:
    d = _find_subdir_with_marker(TOOLS_DIR / "qdrant", "qdrant.exe")
    if not d:
        raise FileNotFoundError("qdrant.exe not installed under data/real_stack/tools/qdrant")
    return d / "qdrant.exe"


def _download_file(url: str, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 1_000_000:
        _append_install_log(f"Using cached archive {dest.name} ({dest.stat().st_size:,} bytes)")
        return
    _append_install_log(f"Downloading {url} -> {dest.name} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "Akasic-Installer/1.0"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=180) as resp, open(dest, "wb") as out:
        shutil.copyfileobj(resp, out, length=1024 * 1024)
    _append_install_log(f"Downloaded {dest.name} ({dest.stat().st_size:,} bytes in {time.perf_counter() - t0:.1f}s)")


def _extract_zip(zip_path: Path, dest_dir: Path):
    _append_install_log(f"Extracting {zip_path.name} -> {dest_dir} ...")
    dest_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(dest_dir)


def _port_open(port: int, timeout: float = 0.5) -> bool:
    s = socket.socket()
    s.settimeout(timeout)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def _configure_neo4j(n4j_dir: Path):
    conf_file = n4j_dir / "conf" / "neo4j.conf"
    lines = conf_file.read_text(encoding="utf-8").splitlines() if conf_file.exists() else []
    overrides = {
        "server.default_listen_address": "127.0.0.1",
        "server.bolt.listen_address": f"127.0.0.1:{NEO4J_BOLT_PORT}",
        "server.http.listen_address": f"127.0.0.1:{NEO4J_HTTP_PORT}",
        "server.https.enabled": "false",
        "dbms.security.auth_enabled": "false",
        "server.memory.heap.initial_size": "256m",
        "server.memory.heap.max_size": "512m",
        "server.memory.pagecache.size": "128m",
    }
    filtered = [l for l in lines if not any(l.strip().startswith(k + "=") or l.strip().startswith("#" + k + "=") for k in overrides)]
    for k, v in overrides.items():
        filtered.append(f"{k}={v}")
    conf_file.write_text("\n".join(filtered) + "\n", encoding="utf-8")


def _configure_qdrant():
    QDRANT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    cfg = STACK_DIR / "qdrant_config.yaml"
    cfg.write_text(
        f"storage:\n  storage_path: {QDRANT_DATA_DIR.as_posix()}/storage\n"
        f"  snapshots_path: {QDRANT_DATA_DIR.as_posix()}/snapshots\n"
        f"service:\n  host: 127.0.0.1\n  http_port: {QDRANT_HTTP_PORT}\n  grpc_port: {QDRANT_GRPC_PORT}\n"
        f"telemetry_disabled: true\n",
        encoding="utf-8",
    )
    return cfg


def cmd_install():
    STACK_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    for key, spec in ARTIFACTS.items():
        target = TOOLS_DIR / spec["target_sub"]
        already = _find_subdir_with_marker(target, spec["marker"])
        if already or (key == "pgsql" and (target / "pgsql" / "bin" / "pg_ctl.exe").exists()):
            _append_install_log(f"{key} already extracted at {target}")
        else:
            zip_dest = DL_DIR / spec["zip"]
            _download_file(spec["url"], zip_dest)
            _extract_zip(zip_dest, target)

    # Initialize PostgreSQL cluster if not already initialized
    pg_bin = _pg_home() / "bin"
    if not (PGDATA_DIR / "PG_VERSION").exists():
        if PGDATA_DIR.exists():
            shutil.rmtree(PGDATA_DIR)
        _append_install_log(f"Initializing PostgreSQL cluster in {PGDATA_DIR} ...")
        subprocess.run(
            [str(pg_bin / "initdb.exe"), "-D", str(PGDATA_DIR), "-U", "postgres", "-A", "trust", "-E", "UTF8"],
            check=True,
            capture_output=True,
            text=True,
        )
        pg_conf = PGDATA_DIR / "postgresql.conf"
        txt = pg_conf.read_text(encoding="utf-8")
        txt += f"\nlisten_addresses = '127.0.0.1'\nport = {PG_PORT}\n"
        pg_conf.write_text(txt, encoding="utf-8")

    # Configure Neo4j & Qdrant
    _configure_neo4j(_neo4j_home())
    _configure_qdrant()
    _append_install_log("Real conventional stack installation & configuration completed.")


def _load_pids() -> dict[str, int]:
    if PIDS_FILE.exists():
        try:
            return json.loads(PIDS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _save_pids(pids: dict[str, int]):
    PIDS_FILE.write_text(json.dumps(pids, indent=2), encoding="utf-8")


def cmd_start(timeout_s: float = 45.0):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    pids = _load_pids()
    no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    detach_flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | (no_win or getattr(subprocess, "DETACHED_PROCESS", 0))

    # 1. Start PostgreSQL (never capture_output on Windows pg_ctl or child postgres.exe keeps pipe open!)
    pg_bin = _pg_home() / "bin"
    if not _port_open(PG_PORT):
        pg_log = LOGS_DIR / "postgres.log"
        stale_pid = PGDATA_DIR / "postmaster.pid"
        if stale_pid.exists():
            try:
                stale_pid.unlink()
            except Exception:
                pass
        with open(pg_log, "ab") as p_out:
            pg_proc = subprocess.Popen(
                [
                    str(pg_bin / "postgres.exe"),
                    "-D",
                    str(PGDATA_DIR),
                    "-p",
                    str(PG_PORT),
                    "-h",
                    "127.0.0.1",
                ],
                stdin=subprocess.DEVNULL,
                stdout=p_out,
                stderr=p_out,
                creationflags=detach_flags,
            )
            pids["postgres"] = pg_proc.pid
    for _ in range(30):
        if _port_open(PG_PORT):
            break
        time.sleep(0.25)

    import psycopg
    with psycopg.connect(f"host=127.0.0.1 port={PG_PORT} user=postgres dbname=postgres", autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname='akasic_demo';").fetchone()
        if not exists:
            conn.execute("CREATE DATABASE akasic_demo;")

    # 2. Start Qdrant
    if not _port_open(QDRANT_HTTP_PORT):
        cfg = _configure_qdrant()
        with open(LOGS_DIR / "qdrant.log", "ab") as q_log:
            q_proc = subprocess.Popen(
                [str(_qdrant_exe()), "--config-path", str(cfg)],
                stdin=subprocess.DEVNULL,
                stdout=q_log,
                stderr=q_log,
                cwd=str(QDRANT_DATA_DIR),
                creationflags=detach_flags,
            )
            pids["qdrant"] = q_proc.pid

    # 3. Start Neo4j directly via Java / CommunityEntryPoint with JDK 21
    if not _port_open(NEO4J_BOLT_PORT):
        n4j_dir = _neo4j_home()
        jdk_dir = _jdk_home()
        _configure_neo4j(n4j_dir)
        env = os.environ.copy()
        env["JAVA_HOME"] = str(jdk_dir)
        env["PATH"] = str(jdk_dir / "bin") + os.pathsep + env.get("PATH", "")
        with open(LOGS_DIR / "neo4j.log", "ab") as n_log:
            cp = str(n4j_dir / "lib" / "*") + os.pathsep + str(n4j_dir / "plugins" / "*")
            n_proc = subprocess.Popen(
                [
                    str(jdk_dir / "bin" / "java.exe"),
                    "-Xms256m",
                    "-Xmx512m",
                    "-XX:+UseG1GC",
                    "--add-opens=java.base/java.nio=ALL-UNNAMED",
                    "--add-opens=java.base/java.io=ALL-UNNAMED",
                    "--add-opens=java.base/sun.nio.ch=ALL-UNNAMED",
                    "-Djdk.tls.ephemeralDHKeySize=2048",
                    "-cp",
                    cp,
                    "org.neo4j.server.CommunityEntryPoint",
                    f"--home-dir={n4j_dir}",
                    f"--config-dir={n4j_dir / 'conf'}",
                ],
                stdin=subprocess.DEVNULL,
                stdout=n_log,
                stderr=n_log,
                env=env,
                cwd=str(n4j_dir),
                creationflags=detach_flags,
            )
            pids["neo4j"] = n_proc.pid

    _save_pids(pids)

    # Wait until all 3 ports accept real driver connections
    deadline = time.perf_counter() + timeout_s
    while time.perf_counter() < deadline:
        if _port_open(PG_PORT) and _port_open(QDRANT_HTTP_PORT) and _port_open(NEO4J_BOLT_PORT):
            st = cmd_status(verbose=False)
            if st["all_ready"]:
                print(json.dumps(st, indent=2))
                return
        time.sleep(0.5)
    st = cmd_status(verbose=False)
    print(json.dumps(st, indent=2))
    if not st["all_ready"]:
        raise RuntimeError("One or more real stack servers did not pass readiness check within timeout.")


def cmd_stop():
    pids = _load_pids()
    pg_bin = _pg_home() / "bin" / "pg_ctl.exe"
    if pg_bin.exists() and (PGDATA_DIR / "postmaster.pid").exists():
        subprocess.run([str(pg_bin), "-D", str(PGDATA_DIR), "-m", "fast", "stop"], capture_output=True)
    for name in ("qdrant", "neo4j", "postgres"):
        pid = pids.get(name)
        if pid:
            try:
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
            except Exception:
                pass
    _save_pids({})
    print("[OK] Stopped real conventional stack servers.")


def cmd_status(verbose: bool = True) -> dict[str, Any]:
    out: dict[str, Any] = {"postgres": {}, "neo4j": {}, "qdrant": {}, "all_ready": False}

    # PostgreSQL
    t0 = time.perf_counter()
    try:
        import psycopg
        with psycopg.connect(f"host=127.0.0.1 port={PG_PORT} user=postgres dbname=akasic_demo", connect_timeout=3) as conn:
            ver = conn.execute("SHOW server_version;").fetchone()[0]
            tbls = conn.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='public';").fetchone()[0]
        out["postgres"] = {"connected": True, "port": PG_PORT, "version": ver, "tables": tbls, "ping_ms": round((time.perf_counter() - t0) * 1000, 2)}
    except Exception as e:
        out["postgres"] = {"connected": False, "port": PG_PORT, "error": str(e)}

    # Neo4j
    t0 = time.perf_counter()
    try:
        from neo4j import GraphDatabase
        driver = GraphDatabase.driver(f"bolt://127.0.0.1:{NEO4J_BOLT_PORT}", auth=None)
        try:
            driver.verify_connectivity()
            with driver.session() as s:
                nodes = s.run("MATCH (n) RETURN count(n) AS c").single()["c"]
                rels = s.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
            out["neo4j"] = {"connected": True, "port": NEO4J_BOLT_PORT, "nodes": nodes, "relationships": rels, "ping_ms": round((time.perf_counter() - t0) * 1000, 2)}
        finally:
            driver.close()
    except Exception as e:
        out["neo4j"] = {"connected": False, "port": NEO4J_BOLT_PORT, "error": str(e)}

    # Qdrant
    t0 = time.perf_counter()
    try:
        from qdrant_client import QdrantClient
        qc = QdrantClient(host="127.0.0.1", port=QDRANT_HTTP_PORT, timeout=3.0)
        cols = qc.get_collections().collections
        col_counts = {}
        for c in cols:
            info = qc.get_collection(c.name)
            col_counts[c.name] = info.points_count
        out["qdrant"] = {"connected": True, "port": QDRANT_HTTP_PORT, "collections": col_counts, "ping_ms": round((time.perf_counter() - t0) * 1000, 2)}
    except Exception as e:
        out["qdrant"] = {"connected": False, "port": QDRANT_HTTP_PORT, "error": str(e)}

    out["all_ready"] = bool(out["postgres"].get("connected") and out["neo4j"].get("connected") and out["qdrant"].get("connected"))
    if verbose:
        print(json.dumps(out, indent=2))
    return out


def cmd_seed():
    from akasic.demo.real_stack_adapter import seed_real_stack_from_akasic
    summary = seed_real_stack_from_akasic(ROOT_DIR / "data" / "demo_pristine")
    print(json.dumps(summary, indent=2))


def cmd_logs(lines_n: int = 30):
    for name in ("postgres.log", "neo4j.log", "qdrant.log"):
        p = LOGS_DIR / name
        print(f"=== {name} ===")
        if p.exists():
            txt = p.read_text(encoding="utf-8", errors="ignore").splitlines()[-lines_n:]
            print("\n".join(txt))
        else:
            print("(no log yet)")


def cmd_serve():
    """Start all 3 servers and stay alive as a supervisor loop (clean for daemon execution)."""
    cmd_start()
    print("[SERVE] All 3 real servers active. Supervisor holding process group.", flush=True)
    try:
        while True:
            time.sleep(5.0)
            if not (_port_open(PG_PORT) and _port_open(QDRANT_HTTP_PORT) and _port_open(NEO4J_BOLT_PORT)):
                print("[SERVE] One of the real stack ports closed; restarting missing server(s)...", flush=True)
                try:
                    cmd_start()
                except Exception as exc:
                    print(f"[SERVE] Restart attempt error: {exc}", flush=True)
    except KeyboardInterrupt:
        cmd_stop()


def main():
    ap = argparse.ArgumentParser(description="Manage local real conventional DB stack (PostgreSQL + Neo4j + Qdrant)")
    ap.add_argument("action", choices=["install", "start", "serve", "stop", "status", "seed", "reset", "logs"])
    ap.add_argument("--lines", type=int, default=30)
    args = ap.parse_args()

    if args.action == "install":
        cmd_install()
    elif args.action == "start":
        cmd_start()
    elif args.action == "serve":
        cmd_serve()
    elif args.action == "stop":
        cmd_stop()
    elif args.action == "status":
        cmd_status()
    elif args.action in ("seed", "reset"):
        cmd_seed()
    elif args.action == "logs":
        cmd_logs(args.lines)


if __name__ == "__main__":
    main()
