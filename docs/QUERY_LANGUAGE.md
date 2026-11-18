# Akasic-Hybrid: Unified SQL/Cypher Query Language Reference

**Course**: Database Management Systems (CD252IA), RV College of Engineering, Bengaluru  
**Grammar**: Unified Relational-Graph-Vector SQL/Cypher Extension  

---

## 1. Syntax Overview & Grammar Extensions

Akasic-Hybrid extends standard ANSI SQL with Cypher-style graph path patterns, vector distance operators, temporal snapshot modifiers, and declarative recall clauses:

```sql
SELECT select_expression_list
FROM table_reference [AS OF SNAPSHOT snapshot_ts]
[MATCH | JOIN] graph_path_pattern
[WHERE predicate_expression]
[ORDER BY distance_expression]
[LIMIT k]
[WITH RECALL r_star];
```

### Key Extensions
1. **Graph Path Traversals**: Bounded $k$-hop path expressions integrated directly into `JOIN` / `MATCH`:
   `(node1)-[:RELATIONSHIP_TYPE*min_hops..max_hops]->(node2)`
2. **Vector Distance Metric**: Embedded distance function for similarity ranking:
   `distance(table.vector_column, $query_vector)`
3. **Declarative Recall Clause**:
   `WITH RECALL r*` where $r^* \in (0.0, 1.0]$. When omitted, the engine defaults to `0.95`.
4. **Time-Travel Snapshot Isolation**:
   `FROM table AS OF SNAPSHOT timestamp`
5. **EXPLAIN / EXPLAIN ANALYZE**: Prefix statement to inspect logical plans, physical strategies, cost estimates, and runtime telemetry.

---

## 2. Fifteen Executable Query Examples

### Query 1: Predictive-Safety & Emergency-Reroute Pipeline (Part A11 Benchmark)
```sql
SELECT v.id, v.model, c.station_name, distance(i.embedding, $fault_vector) AS sim
FROM vehicles v
JOIN charging_stations c ON (v)-[:CAN_REACH*1..3]->(c)
JOIN incident_reports i ON i.vehicle_id = v.id
WHERE v.battery_soc < 0.20 
  AND c.operational_status = 'AVAILABLE'
ORDER BY distance(i.embedding, $fault_vector)
LIMIT 10
WITH RECALL 0.95;
```

### Query 2: Factorized Traversal-Join over 2-Hop Road Network
```sql
SELECT v.id, r.zone_name, c.station_name
FROM vehicles v
MATCH (v)-[:ROAD_SEGMENT*1..2]->(r:road_nodes)-[:SERVED_BY]->(c:charging_stations)
WHERE v.battery_health_pct > 85.0
LIMIT 20;
```

### Query 3: Declarative High-Recall Failure Mode Retrieval
```sql
SELECT i.id, i.fault_code, i.severity, i.narrative
FROM incident_reports i
WHERE i.severity = 'HIGH'
ORDER BY distance(i.embedding, $query_vector)
LIMIT 5
WITH RECALL 0.99;
```

### Query 4: Worst-Case Optimal (WCO) Triangle Query (Grid Feeders)
```sql
SELECT s.id, t.id, c.id
FROM grid_substations s
MATCH (s)-[:FEEDER]->(t:dist_transformers)-[:POWERS]->(c:charging_stations)-[:TIED_TO]->(s)
LIMIT 50;
```

### Query 5: MVCC Time-Travel Historical Audit
```sql
SELECT v.id, v.battery_soc, v.status
FROM vehicles v AS OF SNAPSHOT 1000
WHERE v.status = 'IN_SERVICE';
```

### Query 6: Spatial Bounding Box & Power Capacity Filter
```sql
SELECT c.id, c.station_name, c.max_power_kw
FROM charging_stations c
WHERE c.latitude BETWEEN 12.92 AND 12.98
  AND c.longitude BETWEEN 77.55 AND 77.62
  AND c.max_power_kw >= 50.0;
```

### Query 7: EXPLAIN Plan Inspection for "Unhappy Middle" Strategy Choice
```sql
EXPLAIN
SELECT v.id, v.model
FROM vehicles v
WHERE v.battery_health_pct > 90.0
ORDER BY distance(v.embedding, $target_vector)
LIMIT 10;
```

### Query 8: EXPLAIN ANALYZE Runtime Telemetry & Micro-Probe Output
```sql
EXPLAIN ANALYZE
SELECT i.id, i.narrative
FROM incident_reports i
WHERE i.fault_code LIKE 'BAT_ERR%'
ORDER BY distance(i.embedding, $telemetry_vector)
LIMIT 10
WITH RECALL 0.90;
```

### Query 9: Vehicle Point Lookup by 48-Bit Offset
```sql
SELECT v.id, v.vin, v.model, v.battery_soc
FROM vehicles v
WHERE v.id = 105;
```

### Query 10: Transformer Sliding Window Load Telemetry
```sql
SELECT t.id, t.serial_number, l.active_power_kw, l.load_margin_pct
FROM dist_transformers t
JOIN transformer_load_log l ON l.transformer_id = t.id
WHERE l.load_margin_pct < 20.0
ORDER BY l.timestamp DESC
LIMIT 10;
```

### Query 11: Candidate Bitset Pushdown via Sideways Information Passing (SIP)
```sql
SELECT c.id, c.station_name
FROM charging_stations c
WHERE c.operational_status = 'AVAILABLE'
  AND c.num_ports >= 4
ORDER BY distance(c.embedding, $hub_profile_vector)
LIMIT 5;
```

### Query 12: Reverse Graph Traversal (Upstream Substation Tracing)
```sql
SELECT c.id, t.id, s.name
FROM charging_stations c
MATCH (c)<-[:POWERS]-(t:dist_transformers)<-[:FEEDER]-(s:grid_substations)
WHERE c.id = 502;
```

### Query 13: Strict Vector Similarity Thresholding with Relational Projection
```sql
SELECT i.vehicle_id, i.fault_code, distance(i.embedding, $q) AS dist
FROM incident_reports i
WHERE distance(i.embedding, $q) < 0.25
ORDER BY dist ASC
LIMIT 10;
```

### Query 14: Relational Columnar Aggregation (Zone Map Accelerated)
```sql
SELECT COUNT(*) AS available_count, AVG(battery_soc) AS mean_soc
FROM vehicles
WHERE battery_soc > 0.50
  AND status = 'AVAILABLE';
```

### Query 15: Cross-Model Multi-Hop Path with Spatial Radius
```sql
SELECT v.id, c.station_name, distance(i.embedding, $q) AS score
FROM vehicles v
MATCH (v)-[:ROAD_SEGMENT*1..2]->(r:road_nodes)-[:SERVED_BY]->(c:charging_stations)
JOIN incident_reports i ON i.vehicle_id = v.id
WHERE v.current_lat BETWEEN 12.90 AND 13.00
  AND v.current_lon BETWEEN 77.50 AND 77.60
ORDER BY distance(i.embedding, $q)
LIMIT 10
WITH RECALL 0.95;
```

