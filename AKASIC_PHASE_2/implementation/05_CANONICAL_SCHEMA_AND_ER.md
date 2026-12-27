# 05 — Canonical Schema and ER Model

## 1. Resolution of Schema Definitions
- **Canonical Runtime EV Schema (`akasic/datagen/ev_workload.py`):** **11 runtime tables** (9 node tables: `regions`, `road_nodes`, `fleets`, `vehicles`, `charging_stations`, `weather_events`, `telemetry_readings`, `incident_reports`, `maintenance_reports`; 2 CSR relationship tables: `road_edges`, `CAN_REACH`) + **3 vector indexes** (`vehicle_embeddings`, `incident_reports_embedding`, `report_embeddings`).
- **Reference / Documentation Schemas (Preserved):** `sql/schema_ev.sql` (27 static SQL tables), `docs/NORMALIZATION.md` (15 proven tables), `docs/SCHEMA.md` (11 documented tables). Runtime schema metadata is dynamically served by `Catalog.to_dict()` via `GET /schema`.

## 2. Runtime ER Diagram

```mermaid
erDiagram
    regions ||--o{ road_nodes : "region_id"
    regions ||--o{ weather_events : "region_id"
    road_nodes ||--o{ road_edges : "CSR"
    road_nodes ||--o{ charging_stations : "nearest_node_id"
    fleets ||--o{ vehicles : "fleet_id"
    vehicles ||--o{ telemetry_readings : "vehicle_id"
    vehicles ||--o{ incident_reports : "vehicle_id"
    vehicles ||--o{ maintenance_reports : "vehicle_id"
    vehicles }o--o{ charging_stations : "CAN_REACH (CSR)"
```
*(Note: `ev_workload.py` DDL does not declare SQL `REFERENCES` clauses on its `CREATE NODE TABLE` statements; FK enforcement is active whenever `REFERENCES` is declared in `CREATE TABLE` or `ColumnDef`.)*
