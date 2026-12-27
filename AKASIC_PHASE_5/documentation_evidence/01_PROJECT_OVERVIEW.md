# 01 — Project Overview

- **Project Title:** Akasic-Hybrid: A Single-Node Multi-Model Database Engine with Adaptive Learned Query Optimization
- **Problem Statement:** Modern analytical and intelligent workloads increasingly combine structured relational filtering, multi-hop graph traversal, and high-dimensional vector similarity search. Traditional decoupled stacks (e.g., PostgreSQL + Neo4j + Qdrant) incur cross-process serialization, network round-trips, and split transaction/snapshot boundaries.
- **Objectives:** Unify columnar relational storage, CSR+delta graph storage, and HNSW-LSM vector indexing inside a single-node Python/NumPy/Numba engine with unified Snapshot Isolation, WAL crash recovery, and adaptive selectivity-aware query planning.
- **Scope & Intended Users:** Research-grade single-node database prototype for academic evaluation, hybrid workload experimentation, and DBMS practical demonstration on ordinary CPU hardware (Windows 11, Python 3.12, 16 GB RAM).
- **Verified Contributions:** Unified Snapshot Isolation across 3 stores; `ref_set` + `_commit_lock` commit-time referential integrity; Kleene 3-valued SQL NULL semantics; Numba-accelerated WCO Leapfrog triangle joins; and ALQP 2.0 gated multi-segment adaptive query optimization.
- **Limitations:** Snapshot Isolation with write-write conflict detection (not full SSI write-skew prevention); single-node in-process prototype; subset of SQL/Cypher rather than full SQL-92.
