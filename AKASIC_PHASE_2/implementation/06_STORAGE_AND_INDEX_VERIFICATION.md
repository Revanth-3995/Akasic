# 06 — Storage and Index Verification

- **Relational (`store.py`, `kernels.py`):** `RowGroup`s (`2048` rows), `ZoneMap` pruning, `DICTIONARY` encoding, `PK`/`UNIQUE`/composite `UNIQUE`/`NOT NULL`/`CHECK` (strict), and `restore_deleted_row()` all verified.
- **Graph (`csr.py`, `delta.py`, `traversal.py`):** Dual-direction CSR + `EdgeDeltaBuffer` (`INF_TS` visibility fixed, `tombstone_edge()` added) + `bfs_k_hop` + `dijkstra_shortest_path` verified.
- **Vector (`hnsw.py`, `lsm.py`, `compactor.py`):** Duplicate `entity_offset` superseding, full `delete(off)` tombstoning across versions, `M`/`ef_construction` propagation into `VectorMemTable` and `VectorCompactor`, and `Recall@10 = 1.0` verified.
- **Buffer Manager (`pool.py`):** Zero-access `hit_rate == 0.0` and `total_accesses == 0` verified.
