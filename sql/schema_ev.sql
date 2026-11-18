-- ============================================================================
-- Akasic-Hybrid: Physical Relational Schema (EV Smart-Grid Profile)
-- Course: Database Management Systems (CD252IA), RV College of Engineering
-- Authors: Revanth Vishnu Reddy C B, Punith A M, Revanasiddha Bagali
-- ============================================================================

-- 1. Regions / Zones
CREATE TABLE regions (
    id INT64 PRIMARY KEY,
    name STRING NOT NULL,
    boundary_geojson STRING,
    zone_type STRING NOT NULL DEFAULT 'commercial'
);

-- 2. Master Entity Identity Substrate
CREATE TABLE entities (
    id INT64 PRIMARY KEY,
    entity_type STRING NOT NULL,
    created_at TIMESTAMP NOT NULL,
    is_tombstoned BOOL NOT NULL DEFAULT FALSE
);

-- 3. Vector Indexes Catalog
CREATE TABLE vector_indexes (
    id INT64 PRIMARY KEY,
    name STRING NOT NULL UNIQUE,
    dim INT32 NOT NULL,
    metric STRING NOT NULL DEFAULT 'cosine',
    M INT32 NOT NULL DEFAULT 16,
    ef_construction INT32 NOT NULL DEFAULT 100
);

-- 4. Road Nodes (Geospatial Graph Vertices)
CREATE TABLE road_nodes (
    id INT64 PRIMARY KEY,
    entity_id INT64 NOT NULL UNIQUE REFERENCES entities(id),
    region_id INT64 NOT NULL REFERENCES regions(id),
    latitude FLOAT64 NOT NULL CHECK (latitude >= -90.0 AND latitude <= 90.0),
    longitude FLOAT64 NOT NULL CHECK (longitude >= -180.0 AND longitude <= 180.0),
    pos_enc_3d STRING
);

-- 5. Fleets
CREATE TABLE fleets (
    id INT64 PRIMARY KEY,
    region_id INT64 NOT NULL REFERENCES regions(id),
    name STRING NOT NULL,
    operator STRING NOT NULL
);

-- 6. Road Edges (Graph Topology)
CREATE TABLE road_edges (
    id INT64 PRIMARY KEY,
    src_node_id INT64 NOT NULL REFERENCES road_nodes(id),
    dst_node_id INT64 NOT NULL REFERENCES road_nodes(id),
    length_m FLOAT32 NOT NULL CHECK (length_m > 0),
    speed_limit_kmh INT32 NOT NULL CHECK (speed_limit_kmh > 0)
);

-- 7. Weather Events
CREATE TABLE weather_events (
    id INT64 PRIMARY KEY,
    region_id INT64 NOT NULL REFERENCES regions(id),
    event_type STRING NOT NULL,
    severity INT32 NOT NULL CHECK (severity >= 1 AND severity <= 5),
    start_ts INT64 NOT NULL,
    end_ts INT64 NOT NULL CHECK (start_ts <= end_ts)
);

-- 8. Vehicles (Entity Subtype)
CREATE TABLE vehicles (
    id INT64 PRIMARY KEY,
    entity_id INT64 NOT NULL UNIQUE REFERENCES entities(id),
    fleet_id INT64 NOT NULL REFERENCES fleets(id),
    vin STRING NOT NULL UNIQUE,
    status STRING NOT NULL CHECK (status IN ('available', 'charging', 'in_service', 'maintenance', 'offline')),
    model STRING NOT NULL,
    battery_health_pct FLOAT32 NOT NULL CHECK (battery_health_pct >= 0.0 AND battery_health_pct <= 100.0)
);

-- 9. Charging Stations (Entity Subtype)
CREATE TABLE charging_stations (
    id INT64 PRIMARY KEY,
    entity_id INT64 NOT NULL UNIQUE REFERENCES entities(id),
    node_id INT64 NOT NULL REFERENCES road_nodes(id),
    name STRING NOT NULL,
    capacity_kw FLOAT32 NOT NULL CHECK (capacity_kw > 0),
    is_emergency_hub BOOL NOT NULL DEFAULT FALSE
);

-- 10. LSM Segments
CREATE TABLE lsm_segments (
    id INT64 PRIMARY KEY,
    index_id INT64 NOT NULL REFERENCES vector_indexes(id),
    level INT32 NOT NULL DEFAULT 1,
    state STRING NOT NULL DEFAULT 'ACTIVE',
    tombstone_count INT32 NOT NULL DEFAULT 0
);

-- 11. Embeddings Catalog
CREATE TABLE embeddings (
    id INT64 PRIMARY KEY,
    index_id INT64 NOT NULL REFERENCES vector_indexes(id),
    entity_id INT64 NOT NULL REFERENCES entities(id),
    segment_id INT64 NOT NULL REFERENCES lsm_segments(id),
    vector_ref STRING NOT NULL
);

-- 12. WAL Records Manifest
CREATE TABLE wal_records (
    id INT64 PRIMARY KEY,
    segment_id INT64 REFERENCES lsm_segments(id),
    entity_id INT64 REFERENCES entities(id),
    lsn INT64 NOT NULL,
    op_type STRING NOT NULL
);

-- 13. Queries Log
CREATE TABLE queries (
    id INT64 PRIMARY KEY,
    query_text STRING NOT NULL,
    target_recall FLOAT32 NOT NULL DEFAULT 0.95,
    submitted_at TIMESTAMP NOT NULL
);

-- 14. GBDT Models
CREATE TABLE gbdt_models (
    id INT64 PRIMARY KEY,
    kind STRING NOT NULL CHECK (kind IN ('router', 'recall')),
    version STRING NOT NULL,
    trained_at TIMESTAMP NOT NULL
);

-- 15. Strategies
CREATE TABLE strategies (
    id INT64 PRIMARY KEY,
    code STRING NOT NULL UNIQUE CHECK (code IN ('A', 'B', 'C')),
    name STRING NOT NULL
);

-- 16. Telemetry Readings
CREATE TABLE telemetry_readings (
    id INT64 PRIMARY KEY,
    vehicle_id INT64 NOT NULL REFERENCES vehicles(id),
    ts INT64 NOT NULL,
    soc_pct FLOAT32 NOT NULL CHECK (soc_pct >= 0.0 AND soc_pct <= 100.0),
    velocity_kmh FLOAT32 NOT NULL CHECK (velocity_kmh >= 0.0),
    battery_temp_c FLOAT32 NOT NULL
);

-- 17. Temporal Patches
CREATE TABLE temporal_patches (
    id INT64 PRIMARY KEY,
    vehicle_id INT64 NOT NULL REFERENCES vehicles(id),
    embedding_id INT64 NOT NULL REFERENCES embeddings(id),
    window_start INT64 NOT NULL,
    window_end INT64 NOT NULL CHECK (window_start <= window_end),
    stride INT32 NOT NULL CHECK (stride > 0),
    patch_len INT32 NOT NULL CHECK (patch_len > 0)
);

-- 18. Routes
CREATE TABLE routes (
    id INT64 PRIMARY KEY,
    query_id INT64 NOT NULL REFERENCES queries(id),
    vehicle_id INT64 NOT NULL REFERENCES vehicles(id),
    safety_score FLOAT32 NOT NULL,
    total_distance_m FLOAT32 NOT NULL CHECK (total_distance_m >= 0)
);

-- 19. Maintenance Reports
CREATE TABLE maintenance_reports (
    id INT64 PRIMARY KEY,
    vehicle_id INT64 NOT NULL REFERENCES vehicles(id),
    station_id INT64 REFERENCES charging_stations(id),
    weather_event_id INT64 REFERENCES weather_events(id),
    embedding_id INT64 NOT NULL REFERENCES embeddings(id),
    report_text STRING NOT NULL,
    reported_at TIMESTAMP NOT NULL
);

-- 20. Micro Probes
CREATE TABLE micro_probes (
    id INT64 PRIMARY KEY,
    query_id INT64 NOT NULL REFERENCES queries(id),
    index_id INT64 NOT NULL REFERENCES vector_indexes(id),
    probe_depth INT32 NOT NULL,
    local_selectivity FLOAT32 NOT NULL,
    gls_metric FLOAT32 NOT NULL
);

-- 21. Query Plans
CREATE TABLE query_plans (
    id INT64 PRIMARY KEY,
    query_id INT64 NOT NULL UNIQUE REFERENCES queries(id),
    strategy_id INT64 NOT NULL REFERENCES strategies(id),
    model_id INT64 REFERENCES gbdt_models(id),
    est_cost FLOAT32 NOT NULL,
    actual_latency_ms FLOAT32
);

-- 22. Route Edges (Composite Ordered Junction)
CREATE TABLE route_edges (
    route_id INT64 NOT NULL REFERENCES routes(id) ON DELETE CASCADE,
    edge_id INT64 NOT NULL REFERENCES road_edges(id) ON DELETE CASCADE,
    seq INT32 NOT NULL,
    PRIMARY KEY (route_id, edge_id),
    UNIQUE (route_id, seq)
);

-- 23. Report Similarity (Composite Score Junction)
CREATE TABLE report_similarity (
    query_id INT64 NOT NULL REFERENCES queries(id) ON DELETE CASCADE,
    report_id INT64 NOT NULL REFERENCES maintenance_reports(id) ON DELETE CASCADE,
    score FLOAT32 NOT NULL CHECK (score >= 0.0 AND score <= 1.0),
    PRIMARY KEY (query_id, report_id)
);

-- 24. Hardware Snapshots
CREATE TABLE hardware_snapshots (
    id INT64 PRIMARY KEY,
    plan_id INT64 NOT NULL REFERENCES query_plans(id),
    l3_saturation FLOAT32 NOT NULL,
    mem_bandwidth_gbps FLOAT32 NOT NULL
);

-- B2 Additions: Drivers, Feedback, Substations
CREATE TABLE drivers (
    id INT64 PRIMARY KEY,
    entity_id INT64 NOT NULL UNIQUE REFERENCES entities(id),
    name STRING NOT NULL,
    license_no STRING NOT NULL UNIQUE
);

CREATE TABLE driver_feedback (
    id INT64 PRIMARY KEY,
    driver_id INT64 NOT NULL REFERENCES drivers(id),
    text STRING NOT NULL,
    embedding_id INT64 REFERENCES embeddings(id),
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE grid_substations (
    id INT64 PRIMARY KEY,
    node_id INT64 NOT NULL REFERENCES road_nodes(id),
    capacity_kw FLOAT32 NOT NULL,
    current_load_kw FLOAT32 NOT NULL
);

