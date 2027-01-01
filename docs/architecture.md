# System Architecture

Akasic-Hybrid is a single-node multi-model database engine written in Python 3.12 with NumPy and optional Numba kernels. It unifies **columnar relational tables**, **compressed sparse row (CSR) property graphs**, and **HNSW-LSM vector indexes** under a shared 64-bit entity ID space, a single query interface, a shared write-ahead log (WAL), and multi-version concurrency control (MVCC).

## Architectural Overview

```mermaid
flowchart TB
    subgraph Client["Client & Interface Layer"]
        UI["8-Tab Web Dashboard (FastAPI + Static UI)"]
        CLI["Typer CLI / REPL"]
        PY["Python DBAPI (akasic.connect)"]
    end

    subgraph Query["Unified Query Tier"]
        PARSER["Lark SQL/Cypher Parser & AST"]
        BINDER["Catalog Binder & Type/Constraint Validator"]
        PLANNER["Adaptive Learned Query Planner (ALQP v1 / v2)"]
        EXEC["Vectorized Execution Engine (SIP Bitmasks, Factorized Joins, WCO Leapfrog)"]
    end

    subgraph Storage["Tripartite Storage Substrate (64-bit Entity ID: table_id:16 | offset:48)"]
        REL["Columnar Relational Store\n(Row Chunks, Zone Maps, RLE, Hash Indexes)"]
        GRAPH["Graph Store\n(Fwd/Bwd CSR Adjacency, Edge Delta Buffer, BFS/Dijkstra)"]
        VEC["Vector Store (HNSW-LSM)\n(VectorMemTable, Immutable Segments, Tombstones)"]
    end

    subgraph Services["Shared Engine Services"]
        BUF["8 KB Page Buffer Pool (Clock-Sweep, Zero-Copy NumPy Views)"]
        WAL["Shared CRC32 WAL & Redo Recovery"]
        MVCC["MVCC Snapshot Isolation & First-Committer-Wins"]
    end

    Client --> PARSER --> BINDER --> PLANNER --> EXEC
    EXEC --> REL & GRAPH & VEC
    REL --> BUF
    REL & GRAPH & VEC --> WAL
    REL & GRAPH & VEC --> MVCC
```

## Storage Engines

### 1. Packed 64-Bit Entity Identifiers
Every entity across all three models is addressed by a single 64-bit integer:
```
entity_id = (table_id << 48) | row_offset
```
- **16-bit `table_id`**: up to 65,536 tables.
- **48-bit `row_offset`**: up to 281 trillion rows per table.

### 2. Columnar Relational Store (`akasic/storage/relational/`)
- **Column Chunks**: Fixed-size columnar chunks with per-chunk `min`/`max` zone maps for constant-time range pruning.
- **Run-Length Encoding (RLE)**: Applied when a chunk has more than 16 values and its run count is at most 40% of the value count.
- **Buffer Pool (`akasic/storage/buffer_manager/pool.py`)**: Fixed 8 KB frames with pinning, dirty tracking, and clock-sweep eviction for numeric column chunks, exposing pinned frames as zero-copy `np.frombuffer` views.
- **Vectorized Kernels (`akasic/storage/relational/kernels.py`)**: NumPy-backed with optional Numba JIT acceleration and automatic NumPy fallback.

### 3. Property Graph Store (`akasic/storage/graph/`)
- **CSR Adjacency (`csr.py`)**: Forward and backward Compressed Sparse Row arrays with edge-property columns.
- **Edge Delta Buffer (`delta.py`)**: Buffers recent edge inserts and tombstones with MVCC commit timestamps before merging into CSR.
- **Traversals (`traversal.py`)**: Bounded k-hop BFS ($O(V + E)$), Dijkstra shortest path ($O((V + E)\log V)$), and Worst-Case Optimal Leapfrog Triejoin (`akasic/execution/wco_join/leapfrog.py`).

### 4. HNSW-LSM Vector Store (`akasic/storage/vector/`)
- **Write Path**: Vectors enter a `VectorMemTable` (default capacity 1,000 entries), which freezes and flushes into immutable `VectorSegment` HNSW graphs when full.
- **Delete & Compaction**: Deletes set MVCC-aware tombstones. Explicit compaction (`VectorCompactor`) merges segments while preserving active snapshots.
- **Metrics**: Cosine distance/similarity, L2, and inner product with normalized vector scoring.

## Transaction Management & Recovery

- **MVCC (`akasic/storage/txn/mvcc.py`)**: Snapshot reads using transaction start timestamps and first-committer-wins conflict detection protected by a writer lock.
- **Write-Ahead Log (`akasic/storage/wal/wal.py`, `recovery.py`)**: Append-only `akasic.wal` with monotonically increasing LSNs and CRC32 checksums per record. On `connect()`, committed records are replayed idempotently; mid-log corruption raises an error.
- **Schema Constraints**: Enforces `PRIMARY KEY`, `UNIQUE` (including composite), `NOT NULL`, `CHECK`, `DEFAULT`, and `REFERENCES` (foreign keys), plus graph endpoint validation and vector dimension checks.
- **Known Concurrency Limitation**: While invalid statements and conflicting writes are rejected before commit, multi-row publication across stores is not atomic to concurrent readers (a concurrent reader can observe a partially published multi-row insert). See [README Limitations](../README.md#limitations).
