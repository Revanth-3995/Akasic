"""
Smart-Grid and EV Fleet Management Workload Generator for Akasic-Hybrid.

Generates realistic multimodal spatial-temporal operational data:
- Road network graph (nodes with lat/lon + 3D positional encodings, edges with length/speed limits)
- EV Fleets & Vehicles with coordinates, road_node_id, battery health, and correlated cluster embeddings
- Persistent telemetry time series logged durably through the WAL
- Semantic maintenance and incident reports with deterministic text embeddings
- Charging stations with coordinates, operational status, and emergency hub designations
- Reachability CSR graph CAN_REACH (vehicles -> charging_stations)
"""

from __future__ import annotations

import hashlib
import math
import time
from pathlib import Path

import numpy as np

import akasic
from akasic.catalog.entity_id import pack_entity_id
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
    clean_text = text.lower().strip()
    ngrams = [clean_text[i:i+3] for i in range(len(clean_text) - 2)]
    if not ngrams:
        ngrams = [clean_text]

    hash_dim = 512
    sparse_vec = np.zeros(hash_dim, dtype=np.float32)
    for ng in ngrams:
        h = int(hashlib.md5(ng.encode("utf-8")).hexdigest()[:8], 16)
        sparse_vec[h % hash_dim] += 1.0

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
    Generate seeded synthetic EV Smart-Grid dataset and store into Akasic-Hybrid engine.
    Presets:
      - 'tiny': 50 vehicles, 20 road nodes, 5 stations, 60 reports, 100 telemetry readings
      - 'demo': 300 vehicles, 80 road nodes, 15 stations, 180 reports, 200 telemetry readings
      - 'bench': 2000 vehicles, 500 road nodes, 40 stations, 1000 reports, 500 telemetry readings
    """
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(random_seed)

    if preset == "tiny":
        num_vehicles = 50
        num_nodes = 20
        num_stations = 5
        num_reports = 60
        num_telemetry = 100
    elif preset == "bench":
        num_vehicles = 2000
        num_nodes = 500
        num_stations = 40
        num_reports = 1000
        num_telemetry = 500
    else:  # demo
        num_vehicles = 300
        num_nodes = 80
        num_stations = 15
        num_reports = 180
        num_telemetry = 200

    conn = akasic.connect(out_path)
    coord = conn.coordinator

    print(f"[INFO] Initializing EV Smart-Grid schema for preset '{preset}'...")

    # 1. Create tables and indexes
    schema_sql = [
        "CREATE NODE TABLE regions (id INT64 PRIMARY KEY, name STRING, boundary_geojson STRING, zone_type STRING);",
        "CREATE NODE TABLE road_nodes (id INT64 PRIMARY KEY, latitude FLOAT64, longitude FLOAT64, pos_enc_3d STRING, region_id INT64);",
        "CREATE REL TABLE road_edges (FROM road_nodes TO road_nodes, id INT64 PRIMARY KEY, length_m FLOAT32, speed_limit_kmh INT32);",
        "CREATE NODE TABLE fleets (id INT64 PRIMARY KEY, name STRING, operator STRING, region_id INT64);",
        "CREATE NODE TABLE vehicles (id INT64 PRIMARY KEY, vin STRING, model STRING, status STRING, battery_soc FLOAT32, battery_health_pct FLOAT32, fleet_id INT64, road_node_id INT64, latitude FLOAT64, longitude FLOAT64);",
        "CREATE VECTOR INDEX vehicle_embeddings ON vehicles(embedding) METRIC cosine DIM 64;",
        "CREATE NODE TABLE charging_stations (id INT64 PRIMARY KEY, name STRING, station_name STRING, capacity_kw FLOAT32, operational_status STRING, is_emergency_hub BOOL, node_id INT64, latitude FLOAT64, longitude FLOAT64);",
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

    # 4. Populate Road Nodes & Road Edges (Connected Perturbed Grid Graph)
    nodes_coords = []
    cols_per_row = max(5, int(math.sqrt(num_nodes)))
    for n_id in range(num_nodes):
        lat_offset = (n_id // cols_per_row) * 0.009 + float(rng.uniform(-0.001, 0.001))
        lon_offset = (n_id % cols_per_row) * 0.009 + float(rng.uniform(-0.001, 0.001))
        lat = ANCHOR_LAT + lat_offset - 0.03
        lon = ANCHOR_LON + lon_offset - 0.03
        pos_3d = compute_3d_positional_encoding(lat, lon)
        reg_id = (n_id % 4) + 1
        nodes_coords.append((lat, lon))
        conn.execute(f"INSERT INTO road_nodes (id, latitude, longitude, pos_enc_3d, region_id) VALUES ({n_id}, {lat:.6f}, {lon:.6f}, '{pos_3d}', {reg_id});")

    # Guarantee connected backbone + grid edges
    edge_id = 1
    edge_list = []
    added_pairs: set[tuple[int, int]] = set()

    def _add_undirected(u: int, v: int):
        nonlocal edge_id
        if u == v or (u, v) in added_pairs:
            return
        added_pairs.add((u, v))
        added_pairs.add((v, u))
        lat1, lon1 = nodes_coords[u]
        lat2, lon2 = nodes_coords[v]
        d_lat = (lat2 - lat1) * 111000.0
        d_lon = (lon2 - lon1) * 111000.0 * math.cos(math.radians(ANCHOR_LAT))
        len_m = max(50.0, math.sqrt(d_lat * d_lat + d_lon * d_lon))
        speed = int(rng.choice([30, 40, 50, 60]))
        edge_list.append((u, v, edge_id, {"length_m": len_m, "speed_limit_kmh": speed}))
        edge_list.append((v, u, edge_id + 1, {"length_m": len_m, "speed_limit_kmh": speed}))
        edge_id += 2

    for i in range(num_nodes - 1):
        # Connect linear spine so graph is guaranteed connected
        if (i + 1) % cols_per_row != 0:
            _add_undirected(i, i + 1)
        if i + cols_per_row < num_nodes:
            _add_undirected(i, i + cols_per_row)
        # Diagonal / extra arterial edges
        if i + 2 < num_nodes and rng.random() < 0.35:
            _add_undirected(i, i + 2)
    # Connect row boundaries into contiguous ring
    for i in range(cols_per_row - 1, num_nodes - 1, cols_per_row):
        _add_undirected(i, i + 1)

    coord.graph_csrs["road_edges"] = CSRGraph.from_edges(num_nodes=num_nodes, edges=edge_list)

    # 5. Charging Stations (placed on distinct road nodes)
    hub_names = [
        "Indiranagar Hub #02",
        "Koramangala Station #07",
        "MG Road FastCharge Hub",
        "Jayanagar 4th Block",
        "Whitefield Hub #04",
        "Hebbal Substation Hub",
        "HSR Layout Sector 2",
        "Silk Board Rapid Depot",
    ]
    for s_id in range(num_stations):
        n_id = (s_id * max(1, num_nodes // num_stations)) % num_nodes
        is_emerg = (s_id % 3 == 0)
        cap = float(rng.choice([50.0, 120.0, 250.0, 350.0]))
        base_nm = hub_names[s_id] if s_id < len(hub_names) else f"GridHub Station #{s_id + 1}"
        name = f"{base_nm} ({'EMERGENCY' if is_emerg else 'STANDARD'})"
        op_stat = "AVAILABLE" if (s_id % 5 != 0) else "OFFLINE"
        s_lat, s_lon = nodes_coords[n_id]
        conn.execute(
            f"INSERT INTO charging_stations (id, name, station_name, capacity_kw, operational_status, is_emergency_hub, node_id, latitude, longitude) "
            f"VALUES ({s_id}, '{name}', '{base_nm}', {cap}, '{op_stat}', {is_emerg}, {n_id}, {s_lat:.6f}, {s_lon:.6f});"
        )

    # 6. Weather Events (fixed epoch base for reproducible demo queries)
    base_epoch = 1795400000
    weather_types = ["Heavy Monsoon Rain", "Urban Heatwave", "Severe Thunderstorm", "Dense Fog"]
    for w_id in range(4):
        w_type = weather_types[w_id]
        sev = int(w_id + 2)
        start_ts = base_epoch - (w_id * 3600 * 2)
        end_ts = start_ts + 7200
        reg_id = (w_id % 4) + 1
        conn.execute(f"INSERT INTO weather_events (id, event_type, severity, start_ts, end_ts, region_id) VALUES ({w_id}, '{w_type}', {sev}, {start_ts}, {end_ts}, {reg_id});")

    # 7. Vehicles with Correlated Vector Embeddings (for real GLS / Unhappy Middle behavior!)
    centroids = rng.normal(size=(4, 64)).astype(np.float32)
    centroids /= np.linalg.norm(centroids, axis=1, keepdims=True)
    statuses = ["available", "charging", "in_service", "maintenance", "offline"]
    models = ["Tesla Model 3", "Rivian R1T", "BYD Atto 3", "Hyundai Ioniq 5", "Tata Nexon EV"]

    for v_id in range(num_vehicles):
        vin = f"AKASIC-VIN-{v_id:05d}"
        model = models[v_id % len(models)]
        stat = "available" if (v_id % 10 < 6) else statuses[(v_id % 4) + 1]
        bat_health = float(np.clip(rng.normal(loc=88.0, scale=8.0), 65.0, 100.0))
        # ~15% low battery SoC (< 0.20) concentrated near cluster 1 when fleet_id == 2 -> GLS != 0!
        is_low = (v_id % 7 == 0)
        bat_soc = float(0.11 + 0.04 * (v_id % 2)) if is_low else float(np.clip(rng.uniform(0.35, 0.96), 0.25, 1.0))
        f_id = 2 if (is_low and v_id % 14 == 0) else ((v_id % 4) + 1)
        r_node = (v_id * 3) % num_nodes
        n_lat, n_lon = nodes_coords[r_node]
        v_lat = n_lat + float(rng.uniform(-0.0012, 0.0012))
        v_lon = n_lon + float(rng.uniform(-0.0012, 0.0012))

        c_idx = 1 if (is_low and f_id == 2) else (0 if stat == "available" else (2 + (v_id % 2)))
        vec = centroids[c_idx] + rng.normal(scale=0.18, size=64).astype(np.float32)
        vec /= max(np.linalg.norm(vec), 1e-9)

        conn.execute(
            f"INSERT INTO vehicles (id, vin, model, status, battery_soc, battery_health_pct, fleet_id, road_node_id, latitude, longitude, embedding) "
            f"VALUES ({v_id}, '{vin}', '{model}', '{stat}', {bat_soc:.2f}, {bat_health:.2f}, {f_id}, {r_node}, {v_lat:.6f}, {v_lon:.6f}, $vec);",
            params={"vec": vec.tolist()},
        )

    # 8. Telemetry Readings (durably persisted via WAL in one atomic batch!)
    t_store = coord.relational_stores["telemetry_readings"]
    txn_tel = coord.txn_manager.begin()
    tel_ts = coord.txn_manager.commit(txn_tel)
    tel_tid = t_store.table_def.table_id
    for t_id in range(num_telemetry):
        v_id = t_id % num_vehicles
        soc = float(max(10.0, 90.0 - (t_id % 10) * 4.5))
        vel = float(rng.uniform(20.0, 75.0))
        temp = float(rng.uniform(28.0, 44.0))
        ts = base_epoch - 3600 + (t_id * 15)
        row_t = {
            "id": t_id,
            "ts": ts,
            "soc_pct": soc,
            "velocity_kmh": vel,
            "battery_temp_c": temp,
            "vehicle_id": v_id,
        }
        off_t = t_store.insert(row_t, commit_ts=tel_ts)
        eid_t = pack_entity_id(tel_tid, off_t)
        coord.wal_manager.append(
            txn_id=txn_tel.txn_id,
            op_type="INSERT_REL",
            entity_id=eid_t,
            store_tag="REL",
            payload={"table": "telemetry_readings", "row": row_t},
            commit_ts=tel_ts,
        )
    coord.wal_manager.append(
        txn_id=txn_tel.txn_id,
        op_type="COMMIT",
        entity_id=0,
        store_tag="SYS",
        payload={},
        commit_ts=tel_ts,
    )
    t_store.flush()

    # 9. Maintenance Reports and Incident Reports with REAL Semantic Embeddings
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
        vec_m = embed_text_deterministic(text, dim=64, seed=42)

        conn.execute(
            f"INSERT INTO maintenance_reports (id, report_text, vehicle_id, station_id, weather_event_id, embedding) "
            f"VALUES ({m_id}, '{text}', {v_id}, {s_id}, {w_id}, $emb);",
            params={"emb": vec_m.tolist()},
        )
        f_code = f"FLT-{400 + (m_id % 15)}"
        conn.execute(
            f"INSERT INTO incident_reports (id, vehicle_id, fault_code, narrative, embedding) "
            f"VALUES ({m_id}, {v_id}, '{f_code}', '{text}', $emb);",
            params={"emb": vec_m.tolist()},
        )

    # 10. Graph Edges: CAN_REACH reachability between vehicles and charging stations
    can_reach_edges = []
    e_id = 1
    for v_id in range(num_vehicles):
        for offset_s in range(1, min(num_stations, 4) + 1):
            s_id = (v_id + offset_s) % num_stations
            hops = 1 + ((v_id + s_id) % 3)
            can_reach_edges.append((v_id, s_id, e_id, {"hops": hops, "energy_cost": round(1.5 * hops, 2)}))
            e_id += 1
    coord.graph_csrs["CAN_REACH"] = CSRGraph.from_edges(num_nodes=max(num_vehicles, num_stations) + 1, edges=can_reach_edges)

    # Flush all memtables into immutable segments
    for tree in coord.vector_trees.values():
        tree.flush_memtable(flushed_lsn=coord.wal_manager.current_lsn)
    for store in coord.relational_stores.values():
        store.flush()

    conn.save_state() if hasattr(conn, "save_state") else None
    coord.catalog.save(conn.catalog_path)
    conn.close()
    print(f"[OK] EV Smart-Grid workload '{preset}' successfully loaded into {out_path}!")
    return akasic.connect(out_path)
