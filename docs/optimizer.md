# Adaptive Learned Query Planner (ALQP)

Akasic-Hybrid addresses the **"unhappy middle"** of filtered vector search: when global predicate selectivity $\sigma_g$ does not reflect local selectivity $\sigma_l$ near the query vector $\mathbf{q}$.

## Planner Variants

| Planner | Status | Location | Description |
|---|---|---|---|
| **ALQP v1** | **Default** | `akasic/planner/` | Distance-computation-equivalent cost model, 32-sample ECQO micro-prober, and decision-tree router. |
| **ALQP v2** | **Selectable** | `akasic/planner/alqp_v2/planner.py` | Scale-aware millisecond proxy cost model, probe gating & 512-entry cache, Wilson-score progressive probing (8/16/32/64), OOD/margin fallbacks, and execution feedback scaling. |
| **Gated Cost v2** | Benchmark / Policy | `akasic/planner/alqp_v2/cost_model_v2.py` | Uses ALQP v2 probe gating and scale-aware cost model directly without router overrides. |
| **Empirical Tree / Residual Cost** | **Experimental** | `akasic/planner/alqp_v2/empirical.py` | Decision tree trained on measured latencies (`empirical_model.pkl`) and log-residual Ridge correction. |

## Core Metrics & Formulas

### Global-Local Selectivity (GLS)
Given $v$ valid rows among $n$ sampled vectors near $\mathbf{q}$, the Laplace-smoothed local selectivity and GLS skew metric are:

$$\sigma_l = \frac{v + 1}{n + 2}, \qquad \mathrm{GLS} = \log_2\left(\frac{\sigma_l}{\sigma_g}\right)$$

- $\mathrm{GLS} \approx 0$: predicate and vector neighborhood are uncorrelated.
- $\mathrm{GLS} \gg 0$: valid vectors cluster near $\mathbf{q}$.
- $\mathrm{GLS} \ll 0$: valid vectors are sparse near $\mathbf{q}$ ("GLS trap").

### Adaptive Progressive Probing (ALQP v2)
ALQP v2 skips probing when the cost margin exceeds `0.30`, reuses a 512-entry cache, or samples $n \in \{8, 16, 32, 64\}$ vectors until the Wilson score interval width at $z = 1.96$ is narrower than `0.14`:

$$w = \frac{2z\sqrt{\frac{p(1-p) + z^2/(4n)}{n}}}{1 + z^2/n}, \qquad p = \frac{v}{n}$$

### Scale-Aware Cost Model (ALQP v2)
For row count $N$, predicate columns $c$, candidate count $\mathrm{cand}$, LSM segments $S$, dimension $d$, HNSW degree $M$, and layers $L$:

$$\mathrm{Cost}_A = \frac{N \cdot c \cdot u_{\mathrm{scan}} + \mathrm{cand} \cdot S \cdot u_{\mathrm{lookup}} + \mathrm{cand} \cdot u_{\mathrm{dist}}(d)}{1000}$$

$$\mathrm{visits} = \min\!\left(N,\; \frac{ef \cdot \max(2, M/2)}{\max(0.05, \sqrt{\sigma_l})}\right), \qquad \mathrm{Cost}_B = \frac{\big((M/2)\cdot L + \mathrm{visits}\cdot S\big)\cdot\big(u_{\mathrm{hop}} + u_{\mathrm{dist}}(d)\big)}{1000}$$

### Declarative Recall (`WITH RECALL r*`)
For target recall $r > 0.5$ (otherwise $\max(k, 10)$):

$$ef_0 = \mathrm{clamp}\!\left(\left\lfloor k + 11\sqrt{\frac{d}{32}} \cdot \big(-\ln \max(1 - r, 0.002)\big)\right\rfloor,\; k,\; 128\right)$$

Under selective filters, search breadth expands to $\min(512, \max(ef_0, \lfloor ef_0 / \max(0.04, s) \rfloor))$. Note that `WITH RECALL` guides search breadth and early termination; it is not a hard recall guarantee.

## Execution Strategies

| Strategy | Name | When Preferred | Execution Mechanism |
|---|---|---|---|
| **A** | Exact Pre-Filter & Score | Restrictive predicates / small candidate sets | Evaluates relational/graph bitmask first, then scores surviving vectors exactly. |
| **B** | Filtered HNSW Traversal | Permissive predicates / dense local neighborhoods | Searches HNSW-LSM segments with inline bitmask filtering (`ef` capped at 512). |
| **C** | Graph Navigation / Post-Filter | Sparse valid neighborhoods (negative GLS) | Navigates proximity graph to reach valid candidates when inline filtering stalls. |

## Safety & Fallback Guards (ALQP v2)
The decision-tree router (max depth 5, min 8 samples/leaf, trained with regret-based sample weights) is overruled by the minimum-cost strategy whenever:
- Inputs are out-of-distribution (OOD),
- The router confidence margin is below `0.15`, or
- The router's chosen strategy has estimated cost $> 2.5\times$ the minimum-cost strategy.
