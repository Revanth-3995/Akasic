# 04 — Query Pipeline, ALQP & Research Audit

> **Evidence Artifacts:** `evidence/query_traces/traces.json`, `evidence/diagnostics/alqp_analysis.json`, `analyze_alqp.py`.

---

## 1. Query Language & Execution Pipeline (`akasic/api/`)

### 1.1 Supported Subset & Architecture
- **Parser (`akasic/api/parser/grammar.py`)**: Regex/string-splitting parser (`HybridParser.parse`, `L76-173`). Supports `SELECT`, `FROM [AS OF SNAPSHOT ts]`, `JOIN`/`CROSS JOIN`, `MATCH`, `WHERE` (`AND`-only conjunctions, `=`, `!=`, `<>`, `<`, `<=`, `>`, `>=`, `BETWEEN`, `LIKE 'p%'`, `IS [NOT] NULL`, `IN (...)`, `WITHIN_RADIUS`), `GROUP BY`, `ORDER BY`, `LIMIT`, `WITH RECALL`, `INSERT`/`UPDATE`/`DELETE`, `CREATE [NODE|REL] TABLE`, `CREATE VECTOR INDEX`, `BEGIN`/`COMMIT`/`ROLLBACK`, `EXPLAIN [ANALYZE]`, `SHOW TABLES|STATS|SEGMENTS|BUFFER|WAL`.
- **Unsupported**: `OR`, `NOT` (except `IS NOT NULL`), parentheses in `WHERE`, `HAVING`, `DISTINCT`, `UNION`, `LEFT/RIGHT/OUTER JOIN`, subqueries/CTEs, `ALTER`/`DROP`, `EXPLAIN VERBOSE`, query cancellation.
- **Critical Parser Bug (`grammar.py:461`)**: `r"\((?::([a-zA-Z0-9_]+)|([a-zA-Z0-9_]+))?"` uses alternation `|`, so `(cs:charging_stations)` (alias + label together) **silently fails to match**, leaving `ast.graph_pattern = None` and `ast.joins = []`.
- **Empty Binder (`akasic/api/binder/__init__.py`)**: 0 bytes. Missing columns silently evaluate to `None` (`bridge.py:836-852`).
- **Unwired Execution Modules**: `execution/operators/engine.py`, `sip.py`, `wco_join/leapfrog.py`, and `factorized/tree.py` (type-hint only) are **never executed** by `EngineCoordinator`.

### 1.2 10-Workflow Diagnostic Traces (`traces.json`)

| # | Workflow | Status | Key Observed Telemetry & Findings |
|---|---|---|---|
| 1 | Pure Relational | `ok` | `total_count=0` (seed uses `'in_service'`), `planning_time_ms=683.94` (Mode 1 erroneously includes scan/join time in `planning_time_ms`). |
| 2 | Pure Graph (`MATCH (v)-[:CAN_REACH*1..2]->(cs:charging_stations)`) | `ok` (buggy) | `graph_pattern=null` due to `(cs:charging_stations)` regex bug -> `cs.name=null`. |
| 3 | Pure Vector | `ok` | `chosen_strategy="B"`, `ef_search=51`, `distance_computations=58`, `9.09 ms`. |
| 4 | Relational + Vector | `ok` | `sigma_g=1.0`, `sigma_l_hat=0.9762`, `gls=-0.0348`, `chosen_strategy="B"`. |
| 5 | Graph + Vector | `ok` (buggy) | `graph_pattern=null` (same `(cs:charging_stations)` bug), `chosen_strategy="B"`. |
| 6 | 3-Model Hybrid (Rel+Graph+Vec+Spatial) | `ok` (buggy) | `WITHIN_RADIUS` parsed, `graph_pattern=null` (same bug), `chosen_strategy="B"`. |
| 7 | Predictive Safety (`execute_emergency_reroute`) | `ok` | `4` recommendations in `3.5 ms` (imperative Python pipeline, not parsed SQL). |
| 8 | Declarative Recall (`0.80` vs `0.99`) | `ok` | `predict_initial_ef` scaled `ef_search=30` (`0.80`) vs `76` (`0.99`). |
| 9 | Invalid Syntax / Missing Table | `ValueError` | Raised cleanly at `grammar.py:173` and `bridge.py:903`. |
| 10 | Zero-Result Query | `ok` | `sigma_g=1e-6`, `sigma_l_hat=0.0238` (Beta prior `1/42`), `gls=+14.54` artifact, `chosen_strategy="A"`. |

---

## 2. Adaptive Learned Query Planner (ALQP) Mathematical Audit

1. **Global Selectivity (`gls.py:17-21`)**: $\sigma_g(P) = \text{clip}(|\{e \in E : P(e)\}| / |E|, 10^{-6}, 1.0)$.
2. **GLS Divergence (`gls.py:46-55`)**: $\text{GLS} = \log_2(\max(\sigma_l, 10^{-6}) / \max(\sigma_g, 10^{-6}))$.
3. **ECQO Micro-Probing (`prober.py:65-196`)**: Greedy descent + layer-0 BFS up to $n_s=40$ on `segments[0]` only (`L83-86`).
   - Beta prior: $\hat{\sigma}_{l,\text{raw}} = (v + 1) / (n_s + 2)$.
   - 95% CI width: $w = 1.96 \sqrt{\hat{\sigma}_{l,\text{raw}}(1 - \hat{\sigma}_{l,\text{raw}}) / \max(1, n_s)}$.
   - Momentum cache (keyed by predicate fingerprint only, **omitting query vector/cluster**): $\delta_t = \eta_t(\hat{\sigma}_{l,\text{raw}} - \hat{\sigma}_{l,t-1}) + 0.8\delta_{t-1}$, $\eta_{t+1} = \max(0.05, 0.95\eta_t)$.
4. **Hardware Calibration (`model.py:43-68`, `pool.py:196-212`)**: $c_{\text{dist}} = 1.0$, $c_{\text{scan}} = \text{clip}(t_{\text{scan}}/t_{\text{dist}}, 10^{-4}, 0.05)$, $c_{\text{pred}} = \text{clip}(3 c_{\text{scan}}, 5\times 10^{-4}, 0.10)$.
5. **Analytical Cost Model (`model.py:70-175`)**:
   - $C_A = c_{\text{scan}} \cdot N \cdot |\text{cols}(P)| + \max(1, \lfloor N \sigma_g \rfloor)$
   - $C_{\text{trav}} = M \cdot \max(1, L)$, $C_{\text{bot},B} = \min(N, (M \cdot \text{ef})/\max(\hat{\sigma}_l, 0.01))$, $C_B = C_{\text{trav}} + C_{\text{bot},B}(1 + c_{\text{pred}})$
   - $C_C$: penalizes $C_{\text{bot},B}$ by $1.15\times$ when $\text{GLS} \ge -0.5$, or $1.25 M \cdot \text{ef}(1 + 0.25|\text{GLS}|)$ when $\text{GLS} < -0.5$.
6. **Strategy Router (`router.py:29-235`)**: Actually a **`DecisionTreeClassifier(max_depth=5)`** (not GBDT) over 12 features, trained at `total_objects=20,000` with a hardcoded rule `if sg >= 0.20 and abs(gls) <= 0.5: label = "B"` (`L106-107`). Influences live execution (`bridge.py:1139`). In `alqp_analysis.json`, only 3/12 features had non-zero importance (`sigma_l_hat: 0.424`, `sigma_g: 0.314`, `gls: 0.263`).
7. **Declarative Recall (`predictor.py:27-83`)**: $\text{ef} = \text{clip}(\lfloor k + 11\sqrt{d/32}(-\ln(\max(1-r^*, 0.002))) \rfloor, k, 128)$. `estimate_recall` and `should_terminate` early-stopping are **dead code** (never called in `bridge.py`).

---

## 3. Root-Cause Analysis: Why Simpler Variants Beat Full ALQP in `results/`

In `results/gap_alqp_ablation.json`:
- **Cost model only:** Median `1.10x`, Mean `3.06x`
- **No probing:** Median `1.16x`, Mean `3.12x`
- **Full ALQP:** Median `1.34x`, Mean `3.68x`
- **Static 5% rule:** Median `1.79x`, Mean `3.78x`

**Three verified root causes** (`evidence/diagnostics/alqp_analysis.json`):
1. **Scale Mismatch + Hardcoded Override in `router.py:106,159`**: `GBDTStrategyRouter` is trained at `N=20,000` (forcing `sg >= 0.20 -> B`), whereas `rq1_alqp_comparison.json` evaluates at `n_samples=800` where Strategy A is the oracle on **42/48 (87.5%)** queries. Full ALQP matches the oracle on only **36/48 (75.0%)** queries (mis-routing 12 queries, e.g., row 25 to Strategy C at `52.40 ms` vs `3.28 ms` oracle = `15.97x` regret), while `Cost-Model only` (`N=1200`) matches **42/48 (87.5%)**.
2. **Inverted `compute_gls` Arguments (`benchmarks/rq1_planner.py:182`)**: Calls `compute_gls(sg, probe_res.sigma_l_hat)` instead of `compute_gls(sigma_l, sigma_g)`, flipping the sign of `measured_gls` in `rq1_alqp_comparison.csv`.
3. **Planning Overhead + Cold-Start JIT + Hardcoded Ablation Constants**:
   - Row 0 cold Numba JIT (`lat_A_ms=699.89 ms` vs `7.37 ms` oracle) adds `~+2.0` to mean regret across all variants.
   - `mean_plan_ms = 1.013 ms` on top of `median_oracle = 3.234 ms` adds `+0.34x` median regret (`exec_only_median = 1.00x`).
   - `gap_experiments.py:358-370` hardcodes `+0.5 ms` (`No probing`) and `+0.3 ms` (`Cost-Model only`, even while reusing `sl` from the full ~1 ms probe!).

**Evidence-Justified Optimization Opportunities:**
1. **Selective Probe Gating**: Skip ECQO probing when $\sigma_g$ is extreme (e.g., $\sigma_g < 0.02$ or $\sigma_g > 0.60$) or when $N$ is small enough that Strategy A is cheaper than probing (`plan_ms < 0.2 ms`).
2. **Scale-Aware Cost-Sensitive Routing**: Pass actual `total_objects` into the router/cost model and remove the hardcoded `sg >= 0.20 -> B` override.
3. **Fix `compute_gls` Argument Order & Multi-Segment Probing**: Fix `rq1_planner.py:182` and probe across active `VectorSegment`s + `VectorMemTable` (not just `segments[0]`).
4. **Vector/Cluster-Aware Probe Cache**: Include quantized query-vector / cluster ID in `ECQOMicroProber` cache keys.
