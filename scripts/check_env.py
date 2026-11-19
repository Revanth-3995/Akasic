"""
Environment, Dependency and JIT Kernel Verification Script.
Records Python, Numba, NumPy, scikit-learn environment and proves Numba JIT activity.
"""

from __future__ import annotations
import os
import platform
import subprocess
import sys
from pathlib import Path

# Ensure root is in path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import numpy as np

try:
    import numba
    from numba.core.dispatcher import Dispatcher
    HAVE_NUMBA = True
except ImportError:
    HAVE_NUMBA = False

import akasic
import akasic.storage.relational.kernels as rel_kernels
import akasic.storage.vector.distance as dist_kernels


def check_environment():
    lines = []
    lines.append("=== AKASIC-HYBRID ENVIRONMENT & JIT AUDIT ===")
    lines.append(f"Timestamp: {platform.node()} - Windows PowerShell")
    lines.append(f"Python: {sys.version} ({sys.executable})")
    lines.append(f"Platform: {platform.platform()} on {platform.machine()}")
    lines.append(f"NumPy Version: {np.__version__}")
    if HAVE_NUMBA:
        lines.append(f"Numba Version: {numba.__version__}")
    else:
        lines.append("Numba: NOT INSTALLED")

    # Run pip check
    lines.append("\n--- PIP CHECK ---")
    res = subprocess.run([sys.executable, "-m", "pip", "check"], capture_output=True, text=True)
    lines.append(f"Return code: {res.returncode}")
    lines.append(res.stdout.strip() if res.stdout.strip() else "(No dependency conflicts found)")
    if res.stderr.strip():
        lines.append(f"STDERR: {res.stderr.strip()}")

    # Check imported dependencies
    deps = [
        "numpy", "numba", "sklearn", "psutil", "pytest", "hypothesis",
        "pytest_cov", "matplotlib", "fastapi", "uvicorn"
    ]
    lines.append("\n--- DEPENDENCY IMPORT STATUS ---")
    for d in deps:
        try:
            mod = __import__(d)
            ver = getattr(mod, "__version__", "installed")
            lines.append(f"[OK] {d:<15} : {ver}")
        except ImportError as e:
            lines.append(f"[FAIL] {d:<15} : {e}")

    # Inspect Numba JIT status on distance kernels
    lines.append("\n--- NUMBA JIT DISTANCE KERNELS AUDIT ---")
    dist_funcs = [
        ("l2_distance_squared_numba", dist_kernels.l2_distance_squared_numba),
        ("inner_product_numba", dist_kernels.inner_product_numba),
        ("cosine_distance_numba", dist_kernels.cosine_distance_numba),
    ]

    for name, fn in dist_funcs:
        is_jit = isinstance(fn, Dispatcher) if HAVE_NUMBA else False
        lines.append(f"Kernel '{name}': Dispatcher={is_jit}")
        # Run test computation to trigger JIT compilation
        u = np.array([1.0, 2.0, 3.0], dtype=np.float32)
        v = np.array([4.0, 5.0, 6.0], dtype=np.float32)
        val = fn(u, v)
        lines.append(f"  Test output on {u.shape}: {val:.4f}")
        if is_jit:
            signatures = fn.signatures
            lines.append(f"  Compiled signatures: {signatures}")

    # Inspect relational kernels
    lines.append("\n--- NUMBA JIT RELATIONAL KERNELS AUDIT ---")
    rel_funcs = [
        ("_between_numeric_numba", rel_kernels._between_numeric_numba),
        ("_bit_and_numba", rel_kernels._bit_and_numba),
        ("_bit_or_numba", rel_kernels._bit_or_numba),
        ("_bit_not_numba", rel_kernels._bit_not_numba),
    ]
    for name, fn in rel_funcs:
        is_jit = isinstance(fn, Dispatcher) if HAVE_NUMBA else False
        lines.append(f"Kernel '{name}': Dispatcher={is_jit}")
        if name == "_between_numeric_numba":
            arr = np.array([10.0, 20.0, 30.0, 40.0], dtype=np.float64)
            mask = fn(arr, 15.0, 35.0)
            lines.append(f"  Test output: {mask}")
        else:
            m1 = np.array([True, False, True], dtype=np.bool_)
            m2 = np.array([False, True, True], dtype=np.bool_)
            if name == "_bit_not_numba":
                mask = fn(m1)
            else:
                mask = fn(m1, m2)
            lines.append(f"  Test output: {mask}")
        if is_jit:
            lines.append(f"  Compiled signatures: {fn.signatures}")

    # Check fallback paths in codebase
    lines.append("\n--- ACTIVE FALLBACK PATHS ---")
    lines.append(f"Distance Kernels Fallback Active: {dist_kernels.NUMBA_AVAILABLE is False}")
    lines.append(f"Relational Kernels Fallback Active: {rel_kernels.NUMBA_AVAILABLE is False}")

    out_text = "\n".join(lines)
    print(out_text)

    out_path = ROOT_DIR / "docs" / "evidence" / "env_check.log"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(out_text)
    print(f"\nSaved environment audit to {out_path}")


if __name__ == "__main__":
    check_environment()
