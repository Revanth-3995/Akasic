# 12 — Advanced Execution Operators Report (Phase 3)

## 1. Sideways Information Passing (`akasic/execution/operators/sip.py`)

- `SIPContext` was enhanced with bitmask and offset intersection support and wired into `strategy_runners.py` so selective relational/graph predicates push candidate constraints into downstream operators without redundant full scans.

---

## 2. Worst-Case Optimal Triangle Join (`akasic/execution/wco_join/leapfrog.py`)

- `leapfrog_intersect` and `find_triangles_wco` were optimized with Numba `@njit` `_intersect_two_sorted_njit` and exposed declaratively via `MATCH_TRIANGLES` in `grammar.py`, `validator.py`, and `bridge.py`.
- **Ablation (`AKASIC_PHASE_3/benchmarks/wco_triangles_phase3.json`):**
  - `|V|=100, |E|=1216, triangles=1832`: WCO `507.285 ms` (cold JIT) vs Naive `2.912 ms` (`0.01x`)
  - `|V|=200, |E|=4794, triangles=13853`: WCO `62.832 ms` vs Naive `14.415 ms` (`0.23x`)
  - `|V|=300, |E|=10738, triangles=45787`: WCO `21.472 ms` vs Naive `49.929 ms` (`2.33x` speedup)

---

## 3. Relational Execution Operators (`grammar.py`, `bridge.py`)

- Recursive-descent Boolean evaluation (`BoolAnd`, `BoolOr`, `BoolNot`, `BoolPred`) supporting `OR`, `NOT`, and grouped parentheses.
- `INNER JOIN` and `LEFT [OUTER] JOIN` with unmatched NULL preservation.
- `GROUP BY` + `HAVING` filtering, `DISTINCT` deduplication, multi-column `ORDER BY`, `LIMIT`, and `OFFSET`.
