"""
Quick Benchmark Verification Test for Akasic-Hybrid.
Tagged as slow; executes benchmark pipelines in fast mode to verify data generation and plotting.
"""

import pytest

from benchmarks.ablations import run_wco_triangles_ablation, run_zero_copy_ablation
from benchmarks.hardware import get_hardware_info, save_hardware_info


@pytest.mark.slow
def test_benchmarks_quick_smoke():
    # 1. Hardware snapshot
    hw_info = get_hardware_info()
    assert "cpu" in hw_info
    assert "memory" in hw_info
    hw_path = save_hardware_info()
    assert hw_path.exists()

    # 2. Fast ablation checks
    zc_res = run_zero_copy_ablation(n_iterations=1000, vec_dim=32)
    assert zc_res["speedup_factor"] > 0.0

    wco_res = run_wco_triangles_ablation(vertex_counts=[20, 30], edge_density=0.15)
    assert len(wco_res) == 2
    assert "triangles_found" in wco_res[0]
    assert wco_res[0]["triangles_found"] >= 0
