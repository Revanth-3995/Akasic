import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from benchmarks.hardware import get_hardware_info
from benchmarks.ablations import run_zero_copy_ablation, run_wco_triangles_ablation
from benchmarks.rq1_planner import run_rq1_grid
from benchmarks.rq3_lsm import run_rq3_benchmark
from benchmarks.rq4_decoupled import run_rq4_benchmark
from benchmarks.rq5_recall import run_rq5_benchmark

OUT_DIR = Path(__file__).resolve().parent

def main():
    t_start = time.perf_counter()

    hw = get_hardware_info()
    (OUT_DIR / "hardware_snapshot.json").write_text(json.dumps(hw, indent=2), encoding="utf-8")

    zc = run_zero_copy_ablation(n_iterations=5000, vec_dim=64, seed=42)
    wco = run_wco_triangles_ablation(vertex_counts=[40, 80], edge_density=0.12, seed=42)
    (OUT_DIR / "ablation_repro.json").write_text(json.dumps({"zero_copy": zc, "wco_triangles": wco}, indent=2), encoding="utf-8")

    rq1 = run_rq1_grid(
        n_samples=600,
        sigma_g_values=[0.01, 0.20],
        gls_targets=[0.2, 1.5],
        num_queries_per_cell=2,
        seed=42,
    )
    (OUT_DIR / "rq1_repro.json").write_text(json.dumps(rq1, indent=2), encoding="utf-8")

    rq3 = run_rq3_benchmark(initial_vectors=400, streaming_batches=2, batch_size=100, seed=42)
    (OUT_DIR / "rq3_repro.json").write_text(json.dumps(rq3, indent=2), encoding="utf-8")

    rq4 = run_rq4_benchmark(dataset_sizes=[500, 1000], num_queries=10, seed=42)
    (OUT_DIR / "rq4_repro.json").write_text(json.dumps(rq4, indent=2), encoding="utf-8")

    rq5 = run_rq5_benchmark(n_vectors=500, num_queries=10, target_recalls=[0.70, 0.90, 0.95], seed=42)
    (OUT_DIR / "rq5_repro.json").write_text(json.dumps(rq5, indent=2), encoding="utf-8")

    elapsed = round(time.perf_counter() - t_start, 2)
    print(f"Repro suite completed in {elapsed}s")

if __name__ == "__main__":
    main()
