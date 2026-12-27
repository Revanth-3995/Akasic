# 08 — Complete Feature Inventory

| Feature | Implementation | Runtime Access | Status |
|---|---|---|---|
| Columnar Storage + RLE + Zone Maps | `akasic/storage/relational/store.py` | SQL `SELECT`/`INSERT`/`UPDATE`/`DELETE` | **Implemented & Verified** |
| Secondary Hash Indexes | `SecondaryHashIndex` (`store.py`) | `create_secondary_index()` + `scan()` | **Implemented & Verified** |
| Buffer Manager (8 KB Clock-Sweep) | `BufferManager` (`pool.py`, `store.py`) | Automatic on numeric `RAW` chunks | **Implemented (Numeric Chunks)** |
| CSR + Delta Graph + BFS/Dijkstra | `csr.py`, `delta.py`, `traversal.py` | `MATCH`, `INSERT/DELETE EDGE`, `dijkstra_distance` | **Implemented & Verified** |
| WCO Leapfrog Triangle Join | `leapfrog.py`, `bridge.py` | `MATCH (x)-[:R]->(y)-[:R]->(z)-[:R]->(x)` | **Implemented & Verified** |
| HNSW + LSM + Compaction | `hnsw.py`, `lsm.py`, `compactor.py` | `CREATE VECTOR INDEX`, `ORDER BY distance(...)` | **Implemented & Verified** |
| MVCC Snapshot Isolation + `ref_set` | `mvcc.py`, `bridge.py`, `store.py`, `delta.py`, `hnsw.py` | `BEGIN`/`COMMIT`/`ROLLBACK` & autocommit | **Implemented & Verified** |
| CRC32 WAL & Crash Recovery | `wal.py`, `recovery.py` | Automatic on open & mutations | **Implemented & Verified** |
| SQL 3VL (`NULL`, `OR`, `NOT`, `JOIN`, `HAVING`) | `grammar.py`, `validator.py`, `bridge.py` | `conn.execute(...)` | **Implemented & Verified** |
| ALQP 1.0 & ALQP 2.0 + Empirical | `akasic/planner/alqp_v2/`, `gbdt/`, `ecqo/` | `planner_mode = "alqp_v1" \| "alqp_v2"` | **Implemented & Verified** |
| Database Consistency Checker | `akasic/catalog/consistency.py` | `check_database_consistency(coordinator)` | **Implemented & Verified** |
