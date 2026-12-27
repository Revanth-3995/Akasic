# 14 — Datasets and Workloads (Phase 4)

1. **Stratified 24-Workload Synthetic Grid (`run_alqp2_benchmarks.py`):**
   - Scales & Dimensions: `(N=500, d=32)`, `(N=2000, d=64)`, `(N=5000, d=64)`, `(N=2000, d=128)` with multi-segment `HNSWLSMTree(memtable_max_size=500, M=16, ef_construction=64)`.
   - Scenarios per config: uniform selectivities (`1%`, `5%`, `20%`, `60%`) plus skewed two-cluster embeddings (`skew_pos_gls`, `skew_neg_gls`).
2. **Domain Workloads:** Existing EV Smart-Grid (`run.py verify`), University (`128d`), and E-Commerce (`32d`) workloads (`test_phase3_engine_completion.py`).
