# 09 — Graph Engine Report (Phase 3)

## 1. Graph Storage & Dynamic Mutations (`akasic/storage/graph/`)

- **Representation:** Forward and reverse Compressed Sparse Row (CSR) base arrays paired with snapshot-aware `EdgeDeltaBuffer` (`delta.py`) for dynamic edge insertions and deletions.
- **Public DML Support:** `INSERT EDGE <type> FROM <src> TO <dst>` and `DELETE EDGE <type> FROM <src> TO <dst>` are wired through `grammar.py`, `validator.py`, `bridge.py`, WAL (`DELETE_EDGE` replay in `recovery.py`), and MVCC transactions.

---

## 2. Graph Algorithms & Triangle Join (`akasic/execution/wco_join/leapfrog.py`)

- **Traversals:** Bounded multi-hop BFS and Dijkstra shortest paths (`traversal.py`) operate over merged base CSR + snapshot-visible delta edges.
- **Worst-Case Optimal Triangle Join (`MATCH_TRIANGLES`):**
  - `leapfrog_intersect` and `find_triangles_wco` were accelerated with a Numba `@njit` helper `_intersect_two_sorted_njit`.
  - **Measured Ablation (`AKASIC_PHASE_3/benchmarks/wco_triangles_phase3.json`):**
    - `|V|=100, |E|=1216, triangles=1832`: WCO `507.285 ms` (cold JIT compilation) vs Naive `2.912 ms` (`0.01x`)
    - `|V|=200, |E|=4794, triangles=13853`: WCO `62.832 ms` vs Naive `14.415 ms` (`0.23x`)
    - `|V|=300, |E|=10738, triangles=45787`: WCO `21.472 ms` vs Naive `49.929 ms` (**`2.33x` speedup**)

---

## 3. Generalized Graph-Relational Joins (`akasic/api/planner_bridge/bridge.py`)

- Graph-relational joins were decoupled from hardcoded EV table/column names by keying predicates via `preds_by_alias`.
- Verified in `tests/test_graph_csr.py` and `tests/test_phase3_engine_completion.py` on University prerequisite graphs and E-Commerce product graphs.
