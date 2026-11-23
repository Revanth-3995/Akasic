"""
Smart-Grid and EV Fleet Management Workload Generator for Akasic-Hybrid.

Generates realistic multimodal spatial-temporal operational data:
- Road network graph (nodes with lat/lon + 3D positional encodings, edges with length/speed limits)
- EV Fleets & Vehicles with battery health and status distributions
- High-frequency telemetry time series with sliding-window temporal patches
- Unstructured narrative maintenance reports and driver feedback embedded via deterministic local embedder
- Charging stations with emergency hub designations
- Weather events with geospatial severity windows
"""

from __future__ import annotations

import hashlib
import math
import time
from pathlib import Path

import numpy as np

import akasic
from akasic.storage.graph.csr import CSRGraph

# Reference coordinate anchor (Bengaluru Central: ~12.9716 N, 77.5946 E)
ANCHOR_LAT = 12.9716
ANCHOR_LON = 77.5946


def compute_3d_positional_encoding(lat_deg: float, lon_deg: float) -> str:
    """Compute (x, y, z) on unit sphere from latitude and longitude."""
    lat_rad = math.radians(lat_deg)
    lon_rad = math.radians(lon_deg)
    x = math.cos(lat_rad) * math.cos(lon_rad)
    y = math.cos(lat_rad) * math.sin(lon_rad)
    z = math.sin(lat_rad)
    return f"{x:.6f},{y:.6f},{z:.6f}"


def embed_text_deterministic(text: str, dim: int = 64, seed: int = 42) -> np.ndarray:
    """
    Deterministic offline text embedding generator using hashed character 3-grams
    and random Gaussian projection. 100% self-contained, no external API or model download.
    """
    # 1. Extract 3-grams
    clean_text = text.lower().strip()
    ngrams = [clean_text[i:i+3] for i in range(len(clean_text) - 2)]
    if not ngrams:
        ngrams = [clean_text]

    # 2. Hash n-grams into a 512-dim sparse vector
    hash_dim = 512
    sparse_vec = np.zeros(hash_dim, dtype=np.float32)
    for ng in ngrams:
        h = int(hashlib.md5(ng.encode("utf-8")).hexdigest()[:8], 16)
        sparse_vec[h % hash_dim] += 1.0

    # 3. Random Gaussian projection down to dim
    rng = np.random.default_rng(seed)
    proj_matrix = rng.normal(scale=1.0 / math.sqrt(hash_dim), size=(hash_dim, dim)).astype(np.float32)
    dense_vec = np.dot(sparse_vec, proj_matrix)
    norm = np.linalg.norm(dense_vec)
    return dense_vec / norm if norm > 1e-12 else dense_vec


def generate_ev_workload(
    preset: str = "demo",
    output_dir: str | Path = "./data/demo_db",
    random_seed: int = 42,
) -> akasic.Connection:
    """
    Generate synthetic EV Smart-Grid dataset and store into Akasic-Hybrid engine.
    Presets:
      - 'tiny': 50 vehicles, 20 road nodes (loads in ~2s)
      - 'demo': 500 vehicles, 150 road nodes, 350 edges (loads in ~10s)
      - 'bench': 5000 vehicles, 1000 road nodes, 3000 edges
    """
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(random_seed)

    if preset == "tiny":
        num_vehicles = 50
        num_nodes = 20
        num_stations = 5
        num_reports = 60
        num_readings_per_vehicle = 10
    elif preset == "bench":
        num_vehicles = 2000
        num_nodes = 500
        num_stations = 40
        num_reports = 1500
        num_readings_per_vehicle = 25
    else:  # demo
        num_vehicles = 300
        num_nodes = 80
        num_stations = 15
        num_reports = 300
        num_readings_per_vehicle = 15

    conn = akasic.connect(out_path)
    coord = conn.coordinator

    print(f"[INFO] Initializing EV Smart-Grid schema for preset '{preset}'...")

    # 1. Create tables and indexes
    schema_sql = [
        "CREATE NODE TABLE regions (id INT64 PRIMARY KEY, name STRING, boundary_geojson STRING, zone_type STRING);",
        "CREATE NODE TABLE road_nodes (id INT64 PRIMARY KEY, latitude FLOAT64, longitude FLOAT64, pos_enc_3d STRING, region_id INT64);",
        "CREATE REL TABLE road_edges (FROM road_nodes TO road_nodes, id INT64 PRIMARY KEY, length_m FLOAT32, speed_limit_kmh INT32);",
        "CREATE NODE TABLE fleets (id INT64 PRIMARY KEY, name STRING, operator STRING, region_id INT64);",
        "CREATE NODE TABLE vehicles (id INT64 PRIMARY KEY, vin STRING, model STRING, status STRING, battery_soc FLOAT32, battery_health_pct FLOAT32, fleet_id INT64);",
        "CREATE VECTOR INDEX vehicle_embeddings ON vehicles(embedding) METRIC cosine DIM 64;",
        "CREATE NODE TABLE charging_stations (id INT64 PRIMARY KEY, name STRING, station_name STRING, capacity_kw FLOAT32, operational_status STRING, is_emergency_hub BOOL, node_id INT64);",
        "CREATE NODE TABLE weather_events (id INT64 PRIMARY KEY, event_type STRING, severity INT32, start_ts INT64, end_ts INT64, region_id INT64);",
        "CREATE NODE TABLE telemetry_readings (id INT64 PRIMARY KEY, ts INT64, soc_pct FLOAT32, velocity_kmh FLOAT32, battery_temp_c FLOAT32, vehicle_id INT64);",
        "CREATE NODE TABLE incident_reports (id INT64 PRIMARY KEY, vehicle_id INT64, fault_code STRING, narrative STRING);",
        "CREATE VECTOR INDEX incident_reports_embedding ON incident_reports(embedding) METRIC cosine DIM 64;",
        "CREATE NODE TABLE maintenance_reports (id INT64 PRIMARY KEY, report_text STRING, vehicle_id INT64, station_id INT64, weather_event_id INT64);",
        "CREATE VECTOR INDEX report_embeddings ON maintenance_reports(embedding) METRIC cosine DIM 64;",
        "CREATE REL TABLE CAN_REACH (FROM vehicles TO charging_stations, id INT64 PRIMARY KEY, hops INT32, energy_cost FLOAT32);",
    ]
    for s in schema_sql:
        conn.execute(s)

    # 2. Populate Regions
    regions = [
        (1, "Downtown Commercial Zone", "commercial"),
        (2, "North Industrial Corridor", "industrial"),
        (3, "South Tech Hub", "tech_park"),
        (4, "West Residential Sector", "residential"),
    ]
    for r_id, r_name, z_type in regions:
        conn.execute(f"INSERT INTO regions (id, name, zone_type) VALUES ({r_id}, '{r_name}', '{z_type}');")

    # 3. Populate Fleets
    fleets = [
        (1, "UrbanDelivery Express", "UrbanLogistics Corp", 1),
        (2, "MetroE-Transit", "Bengaluru Smart Transit", 1),
        (3, "GreenRide EV Taxi", "GreenRide Mobility", 3),
        (4, "CargoVolt Fleet", "CargoVolt India", 2),
    ]
    for f_id, f_name, op, r_id in fleets:
        conn.execute(f"INSERT INTO fleets (id, name, operator, region_id) VALUES ({f_id}, '{f_name}', '{op}', {r_id});")

    # 4. Populate Road Nodes & Road Edges (Perturbed Grid Graph)
    nodes_coords = []
    for n_id in range(num_nodes):
        lat_offset = (n_id // 10) * 0.008 + rng.uniform(-0.001, 0.001)
        lon_offset = (n_id % 10) * 0.008 + rng.uniform(-0.001, 0.001)
        lat = ANCHOR_LAT + lat_offset
        lon = ANCHOR_LON + lon_offset
        pos_3d = compute_3d_positional_encoding(lat, lon)
        reg_id = (n_id % 4) + 1
        nodes_coords.append((lat, lon))
        conn.execute(f"INSERT INTO road_nodes (id, latitude, longitude, pos_enc_3d, region_id) VALUES ({n_id}, {lat:.6f}, {lon:.6f}, '{pos_3d}', {reg_id});")

    # Graph Edges: connect nearest neighbors on grid
    edge_id = 1
    edge_list = []
    for i in range(num_nodes):
        for j in range(i + 1, min(i + 5, num_nodes)):
            if rng.random() < 0.65:
                lat1, lon1 = nodes_coords[i]
                lat2, lon2 = nodes_coords[j]
                # approx distance in meters
                d_lat = (lat2 - lat1) * 111000.0
                d_lon = (lon2 - lon1) * 111000.0 * math.cos(math.radians(ANCHOR_LAT))
                len_m = max(50.0, math.sqrt(d_lat * d_lat + d_lon * d_lon))
                speed = int(rng.choice([30, 40, 50, 60]))

                edge_list.append((i, j, edge_id, {"length_m": len_m, "speed_limit_kmh": speed}))
                # Bidirectional road
                edge_list.append((j, i, edge_id + 1, {"length_m": len_m, "speed_limit_kmh": speed}))
                edge_id += 2

    # Build CSR graph
    coord.graph_csrs["road_edges"] = CSRGraph.from_edges(num_nodes=num_nodes, edges=edge_list)

    # 5. Charging Stations
    for s_id in range(num_stations):
        n_id = s_id % num_nodes
        is_emerg = (s_id % 4 == 0)
        cap = float(rng.choice([50.0, 120.0, 250.0, 350.0]))
        name = f"GridHub Station #{s_id + 1} ({'EMERGENCY' if is_emerg else 'STANDARD'})"
        s_name = "Indiranagar Hub #02" if s_id == 1 else f"GridHub Station #{s_id + 1}"
        op_stat = "AVAILABLE" if (s_id % 5 != 0) else "OFFLINE"
        conn.execute(f"INSERT INTO charging_stations (id, name, station_name, capacity_kw, operational_status, is_emergency_hub, node_id) VALUES ({s_id}, '{name}', '{s_name}', {cap}, '{op_stat}', {is_emerg}, {n_id});")

    # 6. Weather Events
    weather_types = ["Heavy Monsoon Rain", "Urban Heatwave", "Severe Thunderstorm", "Dense Fog"]
    for w_id in range(4):
        w_type = weather_types[w_id]
        sev = int(w_id + 2)
        start_ts = int(time.time()) - (w_id * 3600 * 2)
        end_ts = start_ts + 7200
        reg_id = (w_id % 4) + 1
        conn.execute(f"INSERT INTO weather_events (id, event_type, severity, start_ts, end_ts, region_id) VALUES ({w_id}, '{w_type}', {sev}, {start_ts}, {end_ts}, {reg_id});")

    # 7. Vehicles with Vector Embeddings
    coord.vector_trees["vehicle_embeddings"]
    statuses = ["available", "charging", "in_service", "maintenance", "offline"]
    models = ["Tesla Model 3", "Rivian R1T", "BYD Atto 3", "Hyundai Ioniq 5", "Tata Nexon EV"]

    for v_id in range(num_vehicles):
        vin = f"AKASIC-VIN-{v_id:05d}"
        model = models[v_id % len(models)]
        # 60% available, others distributed
        stat = "available" if (v_id % 10 < 6) else statuses[(v_id % 4) + 1]
        bat_health = float(np.clip(rng.normal(loc=88.0, scale=8.0), 65.0, 100.0))
        # 15% low battery SoC (< 0.20) for selective query benchmarks
        bat_soc = float(0.12 + 0.05 * (v_id % 2)) if (v_id % 7 == 0) else float(np.clip(rng.uniform(0.40, 0.95), 0.25, 1.0))
        f_id = (v_id % 4) + 1

        conn.execute(f"INSERT INTO vehicles (id, vin, model, status, battery_soc, battery_health_pct, fleet_id) VALUES ({v_id}, '{vin}', '{model}', '{stat}', {bat_soc:.2f}, {bat_health:.2f}, {f_id});")

    # 8. Telemetry Readings
    t_id = 0
    t_store = coord.relational_stores["telemetry_readings"]
    base_ts = int(time.time()) - 3600
    for v_id in range(min(num_vehicles, 100)):
        soc = float(rng.uniform(40.0, 95.0))
        for step in range(num_readings_per_vehicle):
            soc = max(10.0, soc - rng.uniform(0.1, 0.5))
            vel = float(rng.uniform(20.0, 75.0))
            temp = float(rng.uniform(28.0, 42.0))
            ts = base_ts + (step * 60)
            t_store.insert({
                "id": t_id,
                "ts": ts,
                "soc_pct": soc,
                "velocity_kmh": vel,
                "battery_temp_c": temp,
                "vehicle_id": v_id,
            }, commit_ts=ts)
            t_id += 1
    t_store.flush()

    # 9. Maintenance Reports and Incident Reports with Vector Embeddings
    coord.vector_trees["report_embeddings"]
    fault_scenarios = [
        "High battery cell temperature anomaly during high-speed highway transit amidst heavy monsoon rain.",
        "Rapid state of charge drop observed after emergency rapid charging cycle at downtown hub.",
        "Regenerative braking inverter warning triggered during urban stop-and-go gridlock under high ambient temperature.",
        "Minor cooling pump flow rate divergence detected during scheduled battery conditioning diagnostic.",
        "Successful routine inspection: cell voltages balanced, thermal dissipation within optimal thresholds.",
    ]

    for m_id in range(num_reports):
        v_id = m_id % num_vehicles
        s_id = m_id % num_stations
        w_id = m_id % 4
        text = fault_scenarios[m_id % len(fault_scenarios)] + f" Incident log ref #{m_id + 500}."

        conn.execute(f"INSERT INTO maintenance_reports (id, report_text, vehicle_id, station_id, weather_event_id) VALUES ({m_id}, '{text}', {v_id}, {s_id}, {w_id});")
        f_code = f"FLT-{400 + (m_id % 15)}"
        conn.execute(f"INSERT INTO incident_reports (id, vehicle_id, fault_code, narrative) VALUES ({m_id}, {v_id}, '{f_code}', '{text}');")

    # 10. Graph Edges: CAN_REACH reachability between vehicles and stations
    can_reach_edges = []
    e_id = 1
    for v_id in range(num_vehicles):
        for s_id in range(min(num_stations, 8)):
            if (v_id + s_id) % 3 == 0:
                can_reach_edges.append((v_id, s_id, e_id, {"hops": 1 + (v_id % 3), "energy_cost": 2.5}))
                e_id += 1
    coord.graph_csrs["CAN_REACH"] = CSRGraph.from_edges(num_nodes=max(num_vehicles, num_stations) + 1, edges=can_reach_edges)

    # Flush all memtables into immutable segments
    for tree in coord.vector_trees.values():
        tree.flush_memtable()
    for store in coord.relational_stores.values():
        store.flush()

    conn.close()
    print(f"[OK] EV Smart-Grid workload '{preset}' successfully loaded into {out_path}!")
    return akasic.connect(out_path)
