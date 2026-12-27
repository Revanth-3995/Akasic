# 13 — Hybrid Query Correctness Report (Phase 3)

## 1. End-to-End Hybrid Semantics

Phase 3 ensures that relational, graph, and vector stages all participate in query execution without silently dropping clauses:
- `grammar.py` & `validator.py` validate all tables, aliases, joins, graph patterns, hop bounds, vector dimensions, and recall targets before execution.
- `bridge.py` and `strategy_runners.py` execute generalized graph-relational joins (`preds_by_alias`), `SIPContext` filtering, and `recall_predictor` early-stopping.

---

## 2. Differential & Multi-Model Verification

- **Relational Differential Equivalence:** `tests/test_phase3_engine_completion.py` cross-checked Akasic `SELECT` queries (`OR`, `NOT`, `INNER JOIN`, `LEFT JOIN`, `GROUP BY`, `HAVING`, `DISTINCT`, multi-column `ORDER BY`, `LIMIT`, `OFFSET`) against `sqlite3` on identical datasets and confirmed matching results.
- **Multi-Model Workloads:** Verified relational + graph + vector queries across both the University (128d) and E-Commerce (32d) databases, plus the existing EV smart-grid suite (`run.py verify` 9/9 gates passed).
- **Negative & Edge Cases:** `tests/test_phase2_correctness.py` (6/6 passed) and `tests/test_phase3_engine_completion.py` (6/6 passed) verified explicit error raising on invalid syntax, unknown columns/tables, invalid vector dimensions, and non-finite vectors.
