# Akasic-Hybrid: Database Schema & Physical Data Dictionary

**Course**: Database Management Systems (CD252IA), RV College of Engineering, Bengaluru  
**Application Domain**: Spatial-Temporal Electric Vehicle (EV) Fleet & Smart-Grid Cyber-Physical Infrastructure  
**Normalization Compliance**: 3NF & BCNF Verified (Zero Anomalies, Zero Functional Dependency Violations)  

---

## 1. Schema Design Philosophy

Akasic-Hybrid uses an **ISA Specialization Model** rooted in a single unified identity table (`entities`). Every cyber-physical object—whether a vehicle, a road node, a charging station, or a power transformer—is assigned a unique 64-bit global entity ID:
$$\text{Entity ID} = (\text{table\_id} \ll 48) \mid \text{offset}$$

All subtype tables reference `entities.id` as both their Primary Key and a Foreign Key with `ON DELETE CASCADE`.

---

## 2. Relational Table Definitions (23 Relations)

### 2.1 Identity Root Relation

#### `entities`
The root identity table for all nodes in the hybrid system.
| Column | Data Type | Nullable | Constraints | Description |
|---|---|:---:|---|---|
| `id` | `INT64` | NO | `PRIMARY KEY` | 64-bit global entity identifier |
| `entity_type` | `VARCHAR(32)` | NO | `CHECK IN ('VEHICLE', ...)` | Discriminator subtype string |
| `created_at` | `TIMESTAMP` | NO | `DEFAULT CURRENT_TIMESTAMP` | Entity registration timestamp |
| `status` | `VARCHAR(16)` | NO | `DEFAULT 'ACTIVE'` | Lifecycle status |

---

### 2.2 Core Entity Subtypes (ISA Specialization)

#### `vehicles`
Electric vehicle operational status and battery hardware specs.
| Column | Data Type | Nullable | Constraints | Description |
|---|---|:---:|---|---|
| `id` | `INT64` | NO | `PRIMARY KEY, REFERENCES entities(id)` | Vehicle entity ID |
| `vin` | `VARCHAR(17)` | NO | `UNIQUE` | Vehicle Identification Number |
| `model` | `VARCHAR(64)` | NO | | Vehicle manufacturer and model |
| `battery_capacity_kwh` | `FLOAT64` | NO | `CHECK > 0.0` | Nameplate battery capacity |
| `battery_soc` | `FLOAT64` | NO | `CHECK BETWEEN 0.0 AND 1.0` | Current state of charge |
| `battery_health_pct` | `FLOAT64` | NO | `CHECK BETWEEN 0.0 AND 100.0` | State of health (SOH) |
| `status` | `VARCHAR(16)` | NO | `CHECK IN ('AVAILABLE', ...)` | Dispatch availability status |
| `current_lat` | `FLOAT64` | NO | `CHECK BETWEEN -90 AND 90` | Current WGS84 latitude |
| `current_lon` | `FLOAT64` | NO | `CHECK BETWEEN -180 AND 180`| Current WGS84 longitude |
| `road_node_id` | `INT64` | NO | `REFERENCES road_nodes(id)` | Nearest road network intersection |

#### `road_nodes`
Intersections and waypoints in the road network graph.
| Column | Data Type | Nullable | Constraints | Description |
|---|---|:---:|---|---|
| `id` | `INT64` | NO | `PRIMARY KEY, REFERENCES entities(id)` | Road node entity ID |
| `latitude` | `FLOAT64` | NO | `CHECK BETWEEN -90 AND 90` | Latitude coordinate |
| `longitude` | `FLOAT64` | NO | `CHECK BETWEEN -180 AND 180`| Longitude coordinate |
| `elevation_m` | `FLOAT64` | NO | | Altitude in meters |
| `zone_name` | `VARCHAR(64)` | NO | | Municipal/traffic sector name |
| `is_intersection` | `BOOL` | NO | `DEFAULT TRUE` | Major road junction flag |

#### `charging_stations`
Physical EV charging stations across the urban grid.
| Column | Data Type | Nullable | Constraints | Description |
|---|---|:---:|---|---|
| `id` | `INT64` | NO | `PRIMARY KEY, REFERENCES entities(id)` | Station entity ID |
| `station_name` | `VARCHAR(128)`| NO | | Commercial hub identifier |
| `latitude` | `FLOAT64` | NO | | WGS84 latitude |
| `longitude` | `FLOAT64` | NO | | WGS84 longitude |
| `max_power_kw` | `FLOAT64` | NO | `CHECK > 0.0` | Nameplate total station power |
| `num_ports` | `INT32` | NO | `CHECK > 0` | Available physical dispensers |
| `operational_status` | `VARCHAR(16)`| NO | `CHECK IN ('AVAILABLE', ...)` | Grid operational state |
| `road_node_id` | `INT64` | NO | `REFERENCES road_nodes(id)` | Connected road intersection |
| `transformer_id` | `INT64` | NO | `REFERENCES dist_transformers(id)`| Feeding distribution transformer |

#### `dist_transformers`
Local distribution transformers supplying power to charging hubs.
| Column | Data Type | Nullable | Constraints | Description |
|---|---|:---:|---|---|
| `id` | `INT64` | NO | `PRIMARY KEY, REFERENCES entities(id)` | Transformer entity ID |
| `serial_number` | `VARCHAR(64)` | NO | `UNIQUE` | Utility equipment serial number |
| `rated_capacity_kva` | `FLOAT64` | NO | `CHECK > 0.0` | Apparent power rating |
| `primary_voltage_kv` | `FLOAT64` | NO | | Primary distribution voltage (e.g. 11kV) |
| `secondary_voltage_v`| `FLOAT64` | NO | | Secondary utilization voltage (e.g. 415V) |
| `substation_id` | `INT64` | NO | `REFERENCES grid_substations(id)`| Feeding primary substation |

#### `grid_substations`
Bulk transmission-to-distribution substations.
| Column | Data Type | Nullable | Constraints | Description |
|---|---|:---:|---|---|
| `id` | `INT64` | NO | `PRIMARY KEY, REFERENCES entities(id)` | Substation entity ID |
| `name` | `VARCHAR(128)`| NO | | Substation utility name |
| `grid_zone` | `VARCHAR(64)` | NO | | Electrical grid control area |
| `capacity_mva` | `FLOAT64` | NO | `CHECK > 0.0` | Total installed MVA capacity |

---

### 2.3 Vector-Indexed Incident Narratives

#### `incident_reports`
Unstructured technical failure reports, battery thermal events, and maintenance logs.
| Column | Data Type | Nullable | Constraints | Description |
|---|---|:---:|---|---|
| `id` | `INT64` | NO | `PRIMARY KEY, REFERENCES entities(id)` | Incident entity ID |
| `vehicle_id` | `INT64` | NO | `REFERENCES vehicles(id)` | Subject vehicle |
| `timestamp` | `TIMESTAMP` | NO | | Event observation timestamp |
| `severity` | `VARCHAR(16)` | NO | `CHECK IN ('LOW', 'MED', 'HIGH')` | Incident severity rating |
| `fault_code` | `VARCHAR(32)` | NO | | Diagnostic trouble code (DTC) |
| `narrative` | `TEXT` | NO | | Unstructured fault narrative |
| `embedding` | `VECTOR(32)` | NO | `HNSW (metric='cosine', M=16)` | 32-dim semantic embedding |

---

### 2.4 Graph Relationship Tables (Stored in CSR Arrays)

#### `road_segments`
Road network edges connecting intersections.
- **Physical Representation**: Forward and backward CSR index arrays (`fwd_indptr`, `fwd_indices`, `bwd_indptr`, `bwd_indices`).
- **Columns**: `src_node_id (FK)`, `dst_node_id (FK)`, `length_km (FLOAT64)`, `speed_limit_kmh (INT32)`, `one_way (BOOL)`.

#### `grid_feeders`
Medium-voltage power feeder lines connecting substations to transformers.
- **Columns**: `substation_id (FK)`, `transformer_id (FK)`, `feeder_code (VARCHAR)`, `resistance_ohms (FLOAT64)`.

---

### 2.5 Time-Series Telemetry Patches (Sliding Windows)

#### `vehicle_telemetry_patches`
High-frequency vehicle sensor streams.
- **Columns**: `id (PK)`, `vehicle_id (FK)`, `timestamp (INT64)`, `battery_temp_c (FLOAT64)`, `voltage_v (FLOAT64)`, `current_a (FLOAT64)`, `soc (FLOAT64)`.

#### `transformer_load_log`
Transformer 15-minute sliding window load metrics.
- **Columns**: `id (PK)`, `transformer_id (FK)`, `timestamp (INT64)`, `active_power_kw (FLOAT64)`, `load_margin_pct (FLOAT64)`.

---

## 3. Physical Storage & Index Structures

1. **Relational Columnar Storage**:
   - Stored in uniform 8 KB pages in `pages/` directory.
   - Column values encoded with Zone Maps (min/max), RLE, and dictionary encodings.
2. **CSR Graph Storage**:
   - `fwd_indptr` and `fwd_indices` mapped to memory as 64-bit integer arrays.
   - Zero pointer-chasing: $O(1)$ contiguous neighbor slices.
3. **HNSW-LSM Vector Storage**:
   - Level 0: In-memory mutable HNSW index (`VectorMemTable`).
   - Level 1..L: Flushed immutable segments on 8 KB pages with Copy-On-Write compaction.

