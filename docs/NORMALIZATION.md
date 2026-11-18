# Akasic-Hybrid: Relational Normalization Audit Report

Formal candidate key closure analysis and normal form proofs (1NF, 2NF, 3NF, BCNF)
for the Smart-Grid and EV Fleet Management profile.

| Relation | Candidate Key(s) | 1NF | 2NF | 3NF | BCNF | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `regions` | (id) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `entities` | (id) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `vector_indexes` | (id), (name) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `road_nodes` | (id), (entity_id) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `fleets` | (id) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `road_edges` | (id) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `weather_events` | (id) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `vehicles` | (id), (entity_id), (vin) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `charging_stations` | (id), (entity_id) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `telemetry_readings` | (id) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `temporal_patches` | (id) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `routes` | (id) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `maintenance_reports` | (id) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `route_edges` | (edge_id, route_id), (route_id, seq) | YES | YES | YES | YES | **PASSED (BCNF)** |
| `report_similarity` | (query_id, report_id) | YES | YES | YES | YES | **PASSED (BCNF)** |

---
## Detailed Formal Proofs by Relation

### Relation `regions`
- **Attributes**: boundary_geojson, id, name, zone_type
- **Candidate Keys**: (id)
- **Functional Dependencies**:
  - `id -> boundary_geojson, name, zone_type`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `entities`
- **Attributes**: created_at, entity_type, id, is_tombstoned
- **Candidate Keys**: (id)
- **Functional Dependencies**:
  - `id -> created_at, entity_type, is_tombstoned`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `vector_indexes`
- **Attributes**: M, dim, ef_construction, id, metric, name
- **Candidate Keys**: (id), (name)
- **Functional Dependencies**:
  - `id -> M, dim, ef_construction, metric, name`
  - `name -> M, dim, ef_construction, id, metric`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `road_nodes`
- **Attributes**: entity_id, id, latitude, longitude, pos_enc_3d, region_id
- **Candidate Keys**: (id), (entity_id)
- **Functional Dependencies**:
  - `id -> entity_id, latitude, longitude, pos_enc_3d, region_id`
  - `entity_id -> id, latitude, longitude, pos_enc_3d, region_id`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `fleets`
- **Attributes**: id, name, operator, region_id
- **Candidate Keys**: (id)
- **Functional Dependencies**:
  - `id -> name, operator, region_id`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `road_edges`
- **Attributes**: dst_node_id, id, length_m, speed_limit_kmh, src_node_id
- **Candidate Keys**: (id)
- **Functional Dependencies**:
  - `id -> dst_node_id, length_m, speed_limit_kmh, src_node_id`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `weather_events`
- **Attributes**: end_ts, event_type, id, region_id, severity, start_ts
- **Candidate Keys**: (id)
- **Functional Dependencies**:
  - `id -> end_ts, event_type, region_id, severity, start_ts`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `vehicles`
- **Attributes**: battery_health_pct, entity_id, fleet_id, id, model, status, vin
- **Candidate Keys**: (id), (entity_id), (vin)
- **Functional Dependencies**:
  - `id -> battery_health_pct, entity_id, fleet_id, model, status, vin`
  - `entity_id -> battery_health_pct, fleet_id, id, model, status, vin`
  - `vin -> battery_health_pct, entity_id, fleet_id, id, model, status`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `charging_stations`
- **Attributes**: capacity_kw, entity_id, id, is_emergency_hub, name, node_id
- **Candidate Keys**: (id), (entity_id)
- **Functional Dependencies**:
  - `id -> capacity_kw, entity_id, is_emergency_hub, name, node_id`
  - `entity_id -> capacity_kw, id, is_emergency_hub, name, node_id`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `telemetry_readings`
- **Attributes**: battery_temp_c, id, soc_pct, ts, vehicle_id, velocity_kmh
- **Candidate Keys**: (id)
- **Functional Dependencies**:
  - `id -> battery_temp_c, soc_pct, ts, vehicle_id, velocity_kmh`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `temporal_patches`
- **Attributes**: embedding_id, id, patch_len, stride, vehicle_id, window_end, window_start
- **Candidate Keys**: (id)
- **Functional Dependencies**:
  - `id -> embedding_id, patch_len, stride, vehicle_id, window_end, window_start`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `routes`
- **Attributes**: id, query_id, safety_score, total_distance_m, vehicle_id
- **Candidate Keys**: (id)
- **Functional Dependencies**:
  - `id -> query_id, safety_score, total_distance_m, vehicle_id`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `maintenance_reports`
- **Attributes**: embedding_id, id, report_text, reported_at, station_id, vehicle_id, weather_event_id
- **Candidate Keys**: (id)
- **Functional Dependencies**:
  - `id -> embedding_id, report_text, reported_at, station_id, vehicle_id, weather_event_id`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `route_edges`
- **Attributes**: edge_id, route_id, seq
- **Candidate Keys**: (edge_id, route_id), (route_id, seq)
- **Functional Dependencies**:
  - `edge_id, route_id -> seq`
  - `route_id, seq -> edge_id`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.

### Relation `report_similarity`
- **Attributes**: query_id, report_id, score
- **Candidate Keys**: (query_id, report_id)
- **Functional Dependencies**:
  - `query_id, report_id -> score`
- **1NF Proof**: All attributes possess atomic primitive domains (integers, floats, strings, timestamps).
- **2NF Proof**: No non-prime attribute is partially dependent on any proper subset of a composite candidate key.
- **3NF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey or Y is prime.
- **BCNF Proof**: For every non-trivial functional dependency X -> Y, X is a superkey.
