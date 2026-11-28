"""
Comprehensive Verification Gate Suite for Akasic-Hybrid.
Runs automated checks across all architecture layers and prints a formatted PASS/FAIL summary table.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def run_gate(gate_name: str, test_files: list[str]) -> tuple[bool, str, float]:
    """Run specific pytest test files or checks and measure latency."""
    t0 = time.perf_counter()
    venv_py = ROOT_DIR / ".venv" / ("Scripts" if sys.platform == "win32" else "bin") / ("python.exe" if sys.platform == "win32" else "python")
    python_exe = str(venv_py) if venv_py.exists() else sys.executable

    cmd = [python_exe, "-m", "pytest"] + test_files + ["-q"]
    res = subprocess.run(cmd, cwd=str(ROOT_DIR), capture_output=True, text=True)
    duration = time.perf_counter() - t0

    if res.returncode == 0:
        return True, "PASSED", duration
    else:
        err = res.stdout.strip().split("\n")[-1] if res.stdout else "Failed"
        return False, f"FAILED ({err})", duration


def verify_files_exist(file_paths: list[str]) -> tuple[bool, str, float]:
    t0 = time.perf_counter()
    for f in file_paths:
        p = ROOT_DIR / f
        if not p.exists() or p.stat().st_size == 0:
            return False, f"Missing {f}", time.perf_counter() - t0
    return True, "PASSED", time.perf_counter() - t0


def run_all_verification_gates() -> bool:
    print("=" * 85)
    print("AKASIC-HYBRID COMPREHENSIVE DEFINITION-OF-DONE VERIFICATION")
    print("=" * 85)

    gates = [
        ("Phase 1: Catalog & Relational Columnar Store", ["tests/test_catalog.py", "tests/test_relational.py", "tests/test_relational_kernels.py"]),
        ("Phase 2: HNSW-LSM Vector Storage & Compactor", ["tests/test_vector_hnsw.py", "tests/test_vector_lsm.py", "tests/test_vector_compactor.py"]),
        ("Phase 3: Graph CSR, Traversal, WAL & MVCC", ["tests/test_graph_csr.py", "tests/test_graph_traversal.py", "tests/test_wal_recovery.py", "tests/test_mvcc_txn.py", "tests/test_buffer_manager.py"]),
        ("Phase 4: Execution Operators & WCO Leapfrog", ["tests/test_execution_operators.py", "tests/test_execution_strategies.py", "tests/test_factorized.py", "tests/test_wco_join.py"]),
        ("Phase 5: ALQP Optimizer, GBDT & Recall Predictor", ["tests/test_planner_cost.py", "tests/test_planner_ecqo.py", "tests/test_planner_gbdt.py", "tests/test_planner_recall.py", "tests/test_datagen.py"]),
        ("Phase 6: Unified Query Language & APIs", ["tests/test_parser_binder.py", "tests/test_server_api.py"]),
        ("Phase 7: Schema Constraints & 3NF/BCNF Normalization", ["tests/test_schema_constraints.py", "tests/test_normalization.py"]),
    ]

    all_passed = True
    results = []

    for name, files in gates:
        passed, status, dur = run_gate(name, files)
        if not passed:
            all_passed = False
        results.append((name, status, dur))

    # Phase 8: Benchmarks & Results Artifacts
    res_passed, res_status, res_dur = verify_files_exist([
        "results/rq1_alqp_comparison.csv",
        "results/rq2_ecqo_microprobe.csv",
        "results/rq3_hnsw_lsm_streaming.csv",
        "results/rq4_unified_vs_decoupled.csv",
        "results/rq5_declarative_recall.csv",
        "results/ablation_zerocopy.csv",
        "results/ablation_wco_triangles.csv",
        "results/system_hardware.json",
        "docs/RESULTS.md",
        "docs/figures/architecture.png",
        "docs/figures/er_diagram.png",
        "docs/figures/rq1_planner_regret.png",
        "docs/figures/rq2_ecqo_accuracy.png",
        "docs/figures/rq3_lsm_ingestion.png",
        "docs/figures/rq4_unified_vs_decoupled.png",
        "docs/figures/rq5_declarative_recall.png",
        "docs/figures/ablation_zero_copy.png",
        "docs/figures/ablation_wco_triangles.png",
    ])
    if not res_passed:
        all_passed = False
    results.append(("Phase 8: Empirical Benchmarks & Publication Figures", res_status, res_dur))

    # Phase 9: Web Dashboard
    web_passed, web_status, web_dur = verify_files_exist([
        "web/index.html",
        "web/styles.css",
        "web/app.js",
    ])
    if not web_passed:
        all_passed = False
    results.append(("Phase 9: Interactive Web Dashboard (8 Tabs)", web_status, web_dur))

    print("\n" + "-" * 85)
    print(f"{'Gate / Subsystem':<55} | {'Status':<15} | {'Duration':<10}")
    print("-" * 85)
    for name, status, dur in results:
        status_color = "\033[92m" if "PASSED" in status else "\033[91m"
        reset_color = "\033[0m"
        print(f"{name:<55} | {status_color}{status:<15}{reset_color} | {dur:6.2f}s")
    print("-" * 85)

    if all_passed:
        print("\n\033[92m[SUCCESS] ALL DEFINITION-OF-DONE GATES PASSED! SYSTEM IS 100% DEMO-READY.\033[0m\n")
    else:
        print("\n\033[91m[FAILURE] ONE OR MORE VERIFICATION GATES FAILED.\033[0m\n")

    return all_passed


if __name__ == "__main__":
    success = run_all_verification_gates()
    sys.exit(0 if success else 1)

