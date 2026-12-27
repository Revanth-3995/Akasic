# 07 — Adaptive Probing and Gating

Implemented in `akasic/planner/alqp_v2/prober_v2.py`:
- **Gating (`decide_probe`):** Avoids probing on empty candidate sets, small candidate sets (`<= max(64, 4*k)` or `N <= 400`), or clear cost-margin regimes.
- **Measured Impact (`alqp2_summary.json`):** Probe avoidance rate improved from `0.0%` (`B7_alqp_v1`) to **`83.33%`** (`B8_alqp_v2`) and **`95.83%`** (`A2_cost_v2_gated`), cutting mean planning time from `0.6473 ms` (`A4_alqp_v2_nogate`) to `0.1717–0.3235 ms`.
- **Sequential Schedule:** `8 -> 16 -> 32 -> 64` samples, stopping early when `ci_width <= 0.14` and the chosen strategy has stabilized across consecutive rounds.
