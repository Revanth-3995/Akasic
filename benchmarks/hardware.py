"""
Hardware Environment Profiler for Akasic-Hybrid Benchmarks.
Captures CPU, RAM, SIMD instructions, OS, and Python environment details.
"""

from __future__ import annotations
import json
import os
import platform
import sys
from pathlib import Path
from typing import Any, Dict
import psutil
import numpy as np


def get_hardware_info() -> Dict[str, Any]:
    """Capture comprehensive hardware and software execution environment."""
    freq = psutil.cpu_freq()
    vm = psutil.virtual_memory()

    # Detect SIMD features if available via numpy or platform
    simd_features = []
    try:
        # NumPy 1.20+ has __cpu_features__
        if hasattr(np, "__cpu_features__"):
            simd_features = [k for k, v in np.__cpu_features__.items() if v]
    except Exception:
        pass

    info: Dict[str, Any] = {
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "processor": platform.processor(),
        },
        "cpu": {
            "physical_cores": psutil.cpu_count(logical=False) or 1,
            "logical_cores": psutil.cpu_count(logical=True) or 1,
            "current_freq_mhz": freq.current if freq else 0.0,
            "min_freq_mhz": freq.min if freq else 0.0,
            "max_freq_mhz": freq.max if freq else 0.0,
            "simd_features": simd_features,
        },
        "memory": {
            "total_bytes": vm.total,
            "total_gb": round(vm.total / (1024**3), 2),
            "available_gb": round(vm.available / (1024**3), 2),
            "ram_used_pct": vm.percent,
        },
        "python": {
            "version": sys.version,
            "implementation": platform.python_implementation(),
            "compiler": platform.python_compiler(),
            "executable": sys.executable,
        },
        "akasic_engine": {
            "page_size_bytes": 8192,
            "simd_batch_size": 2048,
            "vector_metric": "cosine",
            "default_recall_target": 0.95,
        },
    }
    return info


def save_hardware_info(output_path: str | Path = "results/system_hardware.json") -> Path:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    info = get_hardware_info()
    with open(out, "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2)
    return out


if __name__ == "__main__":
    p = save_hardware_info()
    print(f"Hardware profile saved to {p}")

