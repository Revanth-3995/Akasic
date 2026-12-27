# 05 — ER Modeling and Normalization Analysis

## 1. Distinction from Legacy Report Claims
The earlier academic report referenced 23 relations and blanket BCNF compliance. In the verified runtime engine:
- The engine supports arbitrary user-defined schemas via `CREATE [NODE] TABLE` and `CREATE REL TABLE (... FROM <src> TO <dst>)`.
- The EV workload's active runtime population consists of the core EV tables (`vehicles`, `hubs`, `charging_stations`, `road_nodes`, `road_edges`, `CAN_REACH`, etc.), not 23 simultaneously populated physical tables.

## 2. Normalization Status (1NF / 2NF / 3NF / BCNF)
- **1NF:** Enforced—relational columns store atomic scalar types (`int64`, `float32`, `float64`, `bool`, `string`, `timestamp`); vector embeddings are indexed in `HNSWLSMTree` rather than nested repeating groups.
- **2NF & 3NF:** Base entity tables (`vehicles`, `hubs`, `departments`, `courses`, `products`, `categories`) use single-column surrogate/natural primary keys (`id`), eliminating partial dependencies; foreign keys normalize many-to-one relationships.
- **BCNF & Controlled Denormalization:** Pure entity tables with single-column PKs and no non-key functional dependencies satisfy BCNF; graph adjacency (`CSRGraph` / `EdgeDeltaBuffer`) and `SecondaryHashIndex` represent controlled redundant access paths maintained transactionally under MVCC + WAL.
