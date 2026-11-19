# Akasic-Hybrid: Known Limitations & Future Work

**Course**: Database Management Systems (CD252IA), RV College of Engineering, Bengaluru  
**Department**: Computer Science & Engineering  
**Project**: *Akasic-Hybrid: A Native Spatial-Temporal Vector-Relational-Graph Engine with an Adaptive Learned Query Planner for Next-Generation RAG Workloads*  
**Team**: Revanth Vishnu Reddy C B (1RV24CS227), Punith A M (1RV24CS208), Revanasiddha Bagali (1RV24CS226)  
**Date**: November 19, 2026  

---

## 1. Architectural & Engineering Limitations

In accordance with academic rigor, this document details the true, honest boundaries of the current Akasic-Hybrid engine implementation (v1.1-verified).

### 1.1 Single-Node Architecture
- **Current State**: Akasic-Hybrid is architected as an embedded, single-node database execution engine (similar to DuckDB or Kuzu). It shares memory, a unified 8KB buffer manager, and local SSD storage across its relational, graph, and vector stores.
- **Limitation**: The engine does not provide distributed clustering, Raft consensus for multi-master replication, or distributed query partitioning across multiple physical machines.
- **Future Work**: Implement a shared-nothing distributed coordinator using consistent hashing over the 64-bit Entity ID space (`table_id:16 | partition_id:16 | offset:32`).

### 1.2 Host-Language Execution Boundary (Python / Numba JIT)
- **Current State**: Performance-critical inner loops (Cosine/L2 distances, SIMD predicate evaluation, bitwise bitmap intersection, Haversine distances, 3D Morton Z-order encoding) are JIT-compiled to native machine code using Numba LLVM (`nopython=True, fastmath=True`).
- **Limitation**: The query parser, AST construction, planner router, and Leapfrog Triejoin iterator dispatch run in CPython bytecode. On small vertex sets ($|V| \le 300$), iterator method dispatch introduces slight overhead compared to hand-tuned C++ loops.
- **Future Work**: Port the query compilation pipeline to generate C/LLVM bytecode for the entire operator pipeline (push-based morsel-driven execution).

### 1.3 SQL & Cypher Language Coverage
- **Current State**: Supports hybrid SQL/Cypher statements mixing relational projections, Cypher path traversals (`MATCH (v)-[:ROUTE*1..3]->(c)`), vector similarity ranking (`ORDER BY distance(...)`), declarative recall bounds (`WITH RECALL r*`), and temporal travel (`AS OF SNAPSHOT t`).
- **Limitation**: Complex SQL features such as recursive CTEs (`WITH RECURSIVE`), analytical window functions (`OVER (PARTITION BY ...)`), arbitrary correlated subqueries, and Cypher graph mutation operations (`MERGE`, `DETACH DELETE`) are not supported.
- **Future Work**: Integrate Apache Calcite or extend the Lark LALR(1) grammar to cover full ANSI SQL:2016 and openCypher 9.0 standards.

### 1.4 HNSW Structural Mutability
- **Current State**: Vector modifications use LSM append-only MemTables and tombstones. Deletions do not immediately rewire HNSW graph edges; instead, dead nodes are filtered during traversal and physical graph repair occurs during background compaction (`VectorCompactor`).
- **Limitation**: If deletion volume is extremely high ($> 50\%$ of vectors) and compaction is delayed, HNSW graph search may traverse through dead paths before encountering valid nodes, causing temporary latency degradation.
- **Future Work**: Implement incremental local re-wiring of HNSW neighbor lists during deletion (in-place edge patching).

### 1.5 Spatial Indexing Dimension
- **Current State**: Spatial filtering utilizes 3D Morton (Z-order) space-filling curves and vectorized Haversine bounding-box pruning over columnar zone maps.
- **Limitation**: Complex polygon spatial queries (e.g., polygon intersection, convex hull, non-rectangular geofencing) are currently filtered via bounding-box coarse scan followed by point-in-polygon verification, rather than native R*-tree spatial indexing.
- **Future Work**: Incorporate native Hilbert R-Tree pages within the unified 8KB buffer manager.

---

## 2. Future Work Roadmap

```mermaid
flowchart LR
    A["v1.1 (Current)
    Native Tripartite Engine
    ALQP Optimizer
    Unified 8KB Buffer"] --> B["v1.2 (Next)
    Push-Based JIT Morsel Engine
    In-Place HNSW Rewiring
    Hilbert R-Tree Pages"]
    B --> C["v2.0 (Long-Term)
    Distributed Sharding (Raft)
    Multi-GPU SIMD Vector Scans
    Full ANSI SQL + openCypher"]
```

1. **Push-Based Morsel-Driven Engine**: Replace iterator-based Volcano pipelines with morsel-driven vectorized pipelines compiled directly to native machine code.
2. **Product Quantization (PQ / ScaNN)**: Integrate asymmetric distance computation (ADC) directly into the buffer manager frames for sub-millisecond multi-million vector search.
3. **Decentralized Multi-Raft Cluster**: Distribute 64-bit entity IDs across an elastic cluster of Akasic storage nodes.
