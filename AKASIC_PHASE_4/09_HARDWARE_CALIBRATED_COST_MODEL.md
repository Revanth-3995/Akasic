# 09 — Hardware-Calibrated Cost Model

`ScaleAwareCostModel` (`akasic/planner/alqp_v2/cost_model_v2.py`) models all three strategies in millisecond-proxy units:
- **Strategy A:** `(N * num_pred_cols * us_per_scan_row + cand * num_segments * us_per_offset_lookup + cand * dist_unit_us(dim)) / 1000.0`.
- **Strategy B:** `(upper_comps + min(N, ef_search * max(2, M//2) / max(0.05, sqrt(sigma_l))) * num_segments) * (us_per_hnsw_hop + dist_unit_us(dim)) / 1000.0`.
- **Strategy C:** Same scale-aware layer model with `hop_factor = 1.12` when `gls >= -0.3` and `0.88 + 0.08 * min(3.0, abs(gls))` when `gls < -0.3`, removing ALQP 1.0's hardcoded `1.15x` penalty and hardcoded `M=16, ef=50, layers=4`.
