# 04 — Database Schema Catalogue & Domain Schemas

## 1. Engine Catalog Metadata (`akasic/catalog/schema.py`)
Akasic separates its internal `Catalog` (`TableDef`, `ColumnDef`, `VectorIndexDef`, `table_id`, `primary_key`, `unique_constraints`) from application workloads. Schemas are persisted per database directory (`catalog.json`) and never leak across independent database paths.

## 2. Verified Application Workloads
- **EV Smart-Grid Workload (`akasic/datagen/ev_workload.py`, `sql/schema_ev.sql`):**
  - Runtime tables include `vehicles`, `hubs`, `charging_stations`, `road_nodes`, `incident_reports`, etc., plus graph relations (`CAN_REACH`, `road_edges`) and vector indexes (`veh_emb`, etc.).
- **University Workload (`tests/test_phase3_engine_completion.py`):**
  - `departments(id PK, name)`, `courses(id PK, dept_id FK->departments.id, title, credits, emb[128])`, `students(id PK, dept_id FK, gpa)`, `enrolments(id PK, student_id FK, course_id FK)`, `PREREQ` graph edges.
- **E-Commerce Workload (`tests/test_phase3_engine_completion.py`):**
  - `categories(id PK, name)`, `products(id PK, cat_id FK, price, emb[32])`, `customers(id PK, tier)`, `orders(id PK, cust_id FK, prod_id FK, qty)`, `CO_PURCHASE` graph edges.
- **Supported Constraints:** `PRIMARY KEY`, `UNIQUE` (single and composite, SQL `NULLS DISTINCT`), `NOT NULL`, `CHECK`, `DEFAULT`, `FOREIGN KEY` (`REFERENCES` with `RESTRICT`), and graph `FROM <src_tbl> TO <dst_tbl>` endpoint integrity.
