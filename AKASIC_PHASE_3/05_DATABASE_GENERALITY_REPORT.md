# 05 — Database Generality Report (Phase 3)

## 1. Objective

Determine whether Akasic-Hybrid functions as a general-purpose single-node multi-model engine independent of its original EV smart-grid workload, and verify that separate database directories remain isolated.

---

## 2. Residual EV-Specific Audit (`gap_scan.py`)

`AKASIC_PHASE_3/diagnostics/gap_scan.py` scanned the repository (`TOTAL_HITS: 14`). Observed EV references in `bridge.py:945,955,961`, `app.py`, and `client.py` docstrings were confined to demo/UI helper defaults and comments rather than hardcoding core relational, graph, or vector execution. Graph-relational join execution in `bridge.py` was generalized using `preds_by_alias` rather than relying on EV-specific table names.

---

## 3. Independent Multi-Model Workloads Verified (`tests/test_phase3_engine_completion.py`)

Two completely independent, non-EV workloads were created in isolated disposable directories and tested end-to-end:

1. **Workload A — University Database (128-dimensional embeddings):**
   - Entities: `departments`, `courses`, `students`, `enrolments`, prerequisite graph edges, and 128-d course embeddings.
   - Verified: DDL (`CREATE TABLE` with `FOREIGN KEY`), `INSERT`, `UPDATE`, `DELETE`, `INNER JOIN`, `LEFT JOIN`, `GROUP BY` + `HAVING`, `ORDER BY` + `LIMIT` + `OFFSET`, `DISTINCT`, `OR`/`NOT` predicates, `INSERT EDGE`/`DELETE EDGE`, `MATCH` traversal, and 128-d vector search.
2. **Workload B — E-Commerce Database (32-dimensional embeddings):**
   - Entities: `categories`, `products`, `customers`, `orders`, product graph edges, and 32-d product embeddings.
   - Verified: Independent schema creation, constraint enforcement, graph edges, and 32-d vector search.

---

## 4. Cross-Database Isolation

Verified in `tests/test_phase3_engine_completion.py`:
- University (128d) and E-Commerce (32d) instances opened on separate paths do **not** share schemas, rows, secondary indexes, graph edges, vector dimensions, or transaction state.
- Differential checks against Python's `sqlite3` confirmed identical relational result sets across `JOIN`, `GROUP BY`, `HAVING`, `OR`/`NOT`, `ORDER BY`, `DISTINCT`, `LIMIT`, and `OFFSET`.
