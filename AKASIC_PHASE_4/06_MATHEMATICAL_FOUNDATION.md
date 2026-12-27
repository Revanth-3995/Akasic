# 06 — Mathematical Foundation

- **Global Selectivity:** $\sigma_g = \text{clip}(\text{candidate\_count} / \max(1, N), 10^{-6}, 1.0)$ (returns `0.0` if `N <= 0`).
- **Wilson Score Smoothed Local Selectivity (`AdaptiveProberV2._wilson_ci_width`):**
  $$\hat{\sigma}_l = \frac{v + 1}{n + 2}, \quad w_{\text{CI}} = \frac{2 z \sqrt{\frac{\hat{p}(1-\hat{p}) + z^2/(4n)}{n}}}{1 + z^2/n}, \quad z = 1.96$$
- **Global-Local Skew:** $\text{GLS} = \log_2\left(\frac{\max(\hat{\sigma}_l, 10^{-6})}{\max(\sigma_g, 10^{-6})}\right)$.
- **Probe Gating Margin & EVOI:** Skip probing if `candidate_count <= max(64, 4*k)` or `N <= 400`, or if `(second_cost - best_cost) / best_cost >= 0.30` and `best_cost <= 2.5 * probe_est_ms`, or if `cost_A < 0.65 * min(cost_B, cost_C)`.
- **Regret Definition:** $\text{Regret}(q, p) = \frac{T_{\text{plan}}(q, p) + T_{\text{exec}}(q, s_p)}{\min_{s \in \{A, B, C\}} T_{\text{exec}}(q, s)}$.
