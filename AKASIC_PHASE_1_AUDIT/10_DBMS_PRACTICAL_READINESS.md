# 10 — DBMS Practical Examination Readiness

> **Tentative Exam Date:** 30 December 2026 (3 days from audit date 2026-12-27)

---

## 1. DBMS Concept Coverage Matrix

| DBMS Concept | Classification | Evidence & Viva Reality |
|---|---|---|
| **ER Modelling & Relational Mapping** | **Theoretically documented** (with schema drift) | ER/schema docs exist (`docs/SCHEMA.md`, `sql/schema_ev.sql`), but counts/names diverge (`23` claimed vs `27` in SQL vs `11` at runtime). |
| **Keys & Constraints** | **Partially supported** | `PRIMARY KEY`, `NOT NULL`, single-col `UNIQUE`, `CHECK` enforced in `store.py`; **Foreign Keys (`REFERENCES`) NOT enforced**. |
| **Functional Dependencies & Normalization** | **Theoretically documented** | `docs/NORMALIZATION.md` proves 1NF–BCNF for 15 relations (`scripts/check_normal_forms.py`). |
| **SQL / Hybrid Query Language** | **Implemented internally** (subset) | Custom regex parser supports `SELECT`, `JOIN`, `MATCH`, `WHERE (AND)`, `GROUP BY`, `ORDER BY`, `LIMIT`, `WITH RECALL`. **Bug:** `(alias:Label)` fails. |
| **DDL & DML** | **Implemented internally** | `CREATE [NODE\|REL] TABLE`, `CREATE VECTOR INDEX`, `INSERT`, `UPDATE`, `DELETE` work live. No `ALTER`/`DROP`. |
| **Transactions & ACID Properties** | **Partially supported** | WAL crash recovery (`os._exit(1)`) is genuinely atomic across stores; **but** SQL `ROLLBACK` fails on `DELETE`, MVCC `record_write()` is bypassed in SQL, and WAL-before-write order is inverted. |
| **Concurrency Control** | **Partially supported** | Global `RLock` in FastAPI serializes requests; `TransactionManager` has First-Committer-Wins logic, but `bridge.py` doesn't call `record_write()`. |
| **Indexing (Vector, Graph, ZoneMap)** | **Directly demonstrated** | Native HNSW-LSM, dual-direction CSR graph, and columnar ZoneMaps all run live. |
| **Query Processing & Optimization** | **Directly demonstrated** | ECQO micro-probing, GLS, Cost Model, Decision-Tree Router (A/B/C), and `EXPLAIN ANALYZE` run live (though Ask UI currently hardcodes the plan panel). |
| **Storage & Buffer Management** | **Implemented internally (Disconnected)** | `RowGroup`s work; `BufferManager` (8 KB clock-sweep) is implemented and unit-tested but **never called by the 3 stores**. |
| **Crash Recovery (WAL)** | **Directly demonstrated** | CRC32 WAL + `fsync` + 2-pass Analysis/Redo + live `os._exit(1)` crash demo (`#/demo`). |
| **Joins & Aggregation** | **Implemented internally** | Equi-join, CSR graph join (`CAN_REACH`), `GROUP BY` + `COUNT/SUM/AVG/MIN/MAX` work live. |
| **Views, Triggers, Stored Procedures** | **Absent** | Not implemented (not compulsory for a custom multi-model engine, unless claimed). |

---

## 2. High-Risk Examiner Questions & Misleading Claims to Avoid

1. **"Show me a Foreign Key violation being rejected."** -> *Risk:* Currently `store.py` does NOT enforce `ColumnDef.references`. (Fixable in P1-4, or acknowledge honestly).
2. **"Why does your paper say 23 relations in BCNF, `schema_ev.sql` have 27 tables, and the running DB have 11?"** -> *Defense:* Clearly distinguish the conceptual/reference DDL (`schema_ev.sql`) from the active EV demo workload (`ev_workload.py`).
3. **"Does your 8 KB BufferManager actually page your Relational/Graph/Vector data?"** -> *Risk:* Claiming "yes" is false; stores live in Python/NumPy memory and `BufferManager` is only microbenchmarked. Be honest or wire RowGroups before the viva.
4. **"Why did `ROLLBACK` not restore the row I just `DELETE`d?"** -> *Risk:* Confirmed bug in `bridge.py:546-593` (**Must fix in P0-3**).
5. **"Why does Ask Console always say `STRATEGY B` even for a simple `SELECT`?"** -> *Risk:* Hardcoded in `web/app.js:816` (**Must fix in P1-1**).
6. **"Why does your `Full ALQP` have higher regret than `Cost-model only` in Table 1?"** -> *Defense:* Fixed probing overhead (~1 ms) on small `N=800` queries + `N=20,000` training scale mismatch (addressed by selective probe gating in P1-3).

---

## 3. Verified Live Demonstration Plans (Fallback-Safe)

### 3-Minute Project Demonstration
1. **Problem & Architecture (`#/`):** Show the "Three Islands" problem and run the Hero `LIVE ENGINE CONSOLE` widget (warmed up beforehand!).
2. **Live Hybrid Query (`#/app/ask` or `#/demo`):** Run `Regime B (Graph-Guided)` or `Flagship 3-Model Join` showing Relational + Graph CSR + Vector HNSW in one query.
3. **Live OS Crash Recovery (`#/demo`):** Click `Trigger Crash Test` (`os._exit(1)` mid-transaction) -> show `0 Orphans` in Akasic single-WAL vs `1 Orphan` in SQLite. *(Fallback: `python -m pytest tests/test_crash_process.py -v`).*

### 5-Minute Technical Demonstration
- Add to 3-min plan:
  - Run `Regime A (Inline Filter)` vs `Regime C (GLS Trap)` in `#/demo` to show ALQP switching strategies based on Global-Local Skew.
  - Run `MVCC As-Of Time Travel` (`AS OF SNAPSHOT`) and `Single-WAL Rollback` (after fixing P0-3!).

### 10-Minute Advanced Demonstration
- Add to 5-min plan:
  - Show `EXPLAIN ANALYZE Cost Model` and `Declarative Recall 0.90` vs `0.99` (`ef_search` scaling).
  - Show `HNSW-LSM Tier Compaction` (`SHOW SEGMENTS` -> `COMPACT` -> `SHOW WAL TAIL 5`).
  - Run `python run.py verify` in terminal showing all 9 verification gates passing (`72 passed`).
