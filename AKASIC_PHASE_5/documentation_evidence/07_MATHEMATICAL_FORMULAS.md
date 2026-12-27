# 07 — Mathematical Formulas (Extracted from Source)

1. **Global Selectivity (`akasic/planner/cost_model/gls.py:17-21`):**
   $$\sigma_g = \operatorname{clip}\left(\frac{\text{valid\_count}}{\text{total\_count}}, 10^{-6}, 1.0\right) \quad (\text{0.0 if } \text{total\_count} \le 0)$$
2. **Global-Local Skew (`akasic/planner/cost_model/gls.py:46-55`):**
   $$\text{GLS} = \log_2\left(\frac{\max(\hat{\sigma}_l, 10^{-6})}{\max(\sigma_g, 10^{-6})}\right)$$
3. **Wilson Score Smoothed Local Selectivity (`akasic/planner/alqp_v2/prober_v2.py`):**
   $$\hat{\sigma}_l = \frac{v + 1}{n + 2}, \quad w_{\text{CI}} = \frac{2 z \sqrt{\frac{\hat{p}(1-\hat{p}) + z^2/(4n)}{n}}}{1 + z^2/n} \quad (z = 1.96, \hat{p} = v/n)$$
4. **Scale-Aware Cost Model (`akasic/planner/alqp_v2/cost_model_v2.py`):**
   - $\text{Cost}_A = \frac{N \cdot c_{\text{cols}} \cdot u_{\text{scan}} + \text{cand} \cdot S \cdot u_{\text{lookup}} + \text{cand} \cdot u_{\text{dist}}(d)}{1000}$ (ms)
   - $\text{Cost}_B = \frac{\left(\frac{M}{2} L + \min\left(N, \frac{ef \cdot \max(2, M/2)}{\max(0.05, \sqrt{\hat{\sigma}_l})}\right) S\right) \cdot (u_{\text{hop}} + u_{\text{dist}}(d))}{1000}$ (ms)
5. **Declarative Recall Initial `ef_search` (`akasic/planner/recall/predictor.py:38-48`):**
   $$ef_0 = \operatorname{clamp}\left(\left\lfloor k + 11.0 \sqrt{\frac{d}{32}} \left(-\ln(\max(1 - r^*, 0.002))\right) \right\rfloor, k, 128\right)$$
   Expanded dynamically in `strategy_runners.py` under selective filters: $ef_{\text{eff}} = \min(512, \max(ef_0, \lfloor ef_0 / \max(0.04, \text{est\_sel}) \rfloor))$.
6. **Quality-Aware Regret (`AKASIC_PHASE_5/benchmarks/run_phase5_benchmarks.py`):**
   $$\text{Regret}(q, p, r^*) = \frac{T_{\text{plan}}(q, p) + T_{\text{exec}}(q, s_p)}{\min_{s \in \{A, B, C\} : \text{Recall}(q, s) \ge r^*} T_{\text{exec}}(q, s)}$$
