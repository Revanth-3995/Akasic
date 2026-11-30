#!/usr/bin/env python3
"""
Akasic-Hybrid Unified Runner Script
Usage:
    python run.py setup
    python run.py demo
    python run.py real-stack [install|start|serve|stop|status|seed|reset|logs]
    python run.py test
    python run.py bench [--quick | --full]
    python run.py verify
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
VENV_PYTHON = ROOT_DIR / ".venv" / ("Scripts" if os.name == "nt" else "bin") / ("python.exe" if os.name == "nt" else "python")
PYTHON_EXE = str(VENV_PYTHON) if VENV_PYTHON.exists() else sys.executable


def run_cmd(cmd: list[str], check: bool = True) -> int:
    print(f"[RUN] {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=str(ROOT_DIR))
    if check and res.returncode != 0:
        print(f"[ERROR] Command failed with exit code {res.returncode}")
        sys.exit(res.returncode)
    return res.returncode


def cmd_setup():
    print("=== Akasic-Hybrid Setup ===")
    # Check dependencies
    run_cmd([PYTHON_EXE, "-m", "pip", "install", "-r", "requirements.txt"])
    # Verify Numba
    try:
        import numba
        print(f"[OK] Numba installed version: {numba.__version__}")
    except ImportError:
        print("[WARN] Numba not installed or failed to import. Falling back to NumPy.")
    print("[OK] Setup completed successfully.")


def cmd_test():
    print("=== Akasic-Hybrid Test Suite ===")
    res = run_cmd([PYTHON_EXE, "-m", "pytest", "tests", "-v", "-m", "not slow"], check=False)
    sys.exit(res)


def cmd_bench(quick: bool = True):
    print(f"=== Akasic-Hybrid Benchmarks ({'QUICK' if quick else 'FULL'}) ===")
    from benchmarks.suite import run_full_suite
    run_full_suite(fast_mode=quick)


def cmd_demo():
    print("=== Akasic-Hybrid Demo Server ===")
    demo_db_path = ROOT_DIR / "data" / "demo_db"
    pristine_path = ROOT_DIR / "data" / "demo_pristine"
    if not (demo_db_path / "akasic.wal").exists() or not (pristine_path / "akasic.wal").exists():
        print("[INFO] Generating pristine demo snapshot and warming kernels...")
        from scripts.init_pristine_demo import init_pristine_demo
        init_pristine_demo(ROOT_DIR)
    else:
        print("[INFO] Running silent preflight warmup...")
        import akasic as _ak
        c = _ak.connect(str(demo_db_path))
        try:
            c.execute("SHOW TABLES;")
            c.execute("SELECT v.id, v.battery_soc FROM vehicles v WHERE v.battery_soc < 0.20 LIMIT 5;")
        finally:
            c.close()

    # Launch uvicorn server
    print("[INFO] Launching Akasic-Hybrid Interactive Web Dashboard...")
    print("Local URL:   http://127.0.0.1:8000")
    print("Network URL: http://0.0.0.0:8000")
    run_cmd([PYTHON_EXE, "-m", "uvicorn", "akasic.api.server.app:app", "--host", "0.0.0.0", "--port", "8000"])


def cmd_verify():
    print("=== Akasic-Hybrid Verification Suite ===")
    from scripts.verify_all import run_all_verification_gates
    success = run_all_verification_gates()
    sys.exit(0 if success else 1)


def cmd_real_stack(action: str, lines: int = 30):
    print(f"=== Akasic-Hybrid Real Stack ({action}) ===")
    res = run_cmd([PYTHON_EXE, "scripts/real_stack.py", action, "--lines", str(lines)], check=False)
    sys.exit(res)


def main():
    parser = argparse.ArgumentParser(description="Akasic-Hybrid Control Script")
    subparsers = parser.add_subparsers(dest="command", help="Subcommand to run")

    subparsers.add_parser("setup", help="Install dependencies and prepare environment")
    subparsers.add_parser("demo", help="Generate demo data and launch web dashboard")
    subparsers.add_parser("test", help="Execute unit and integration tests")
    
    bench_parser = subparsers.add_parser("bench", help="Run experimental benchmarks")
    bench_parser.add_argument("--quick", action="store_true", default=True, help="Quick benchmark run (fewer reps)")
    bench_parser.add_argument("--full", action="store_true", help="Full comprehensive benchmark run")

    subparsers.add_parser("verify", help="Run all verification gates and print status table")

    rs_parser = subparsers.add_parser("real-stack", help="Manage local PostgreSQL + Neo4j + Qdrant servers")
    rs_parser.add_argument("action", choices=["install", "start", "serve", "stop", "status", "seed", "reset", "logs"])
    rs_parser.add_argument("--lines", type=int, default=30)

    args = parser.parse_args()

    if args.command == "setup":
        cmd_setup()
    elif args.command == "demo":
        cmd_demo()
    elif args.command == "test":
        cmd_test()
    elif args.command == "bench":
        cmd_bench(quick=not args.full)
    elif args.command == "verify":
        cmd_verify()
    elif args.command == "real-stack":
        cmd_real_stack(args.action, args.lines)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

