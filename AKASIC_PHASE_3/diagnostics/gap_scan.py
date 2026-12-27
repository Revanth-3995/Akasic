import os

hits = []
for root, _, files in os.walk("akasic"):
    for fn in files:
        if not fn.endswith(".py"):
            continue
        p = os.path.join(root, fn)
        with open(p, encoding="utf-8") as f:
            lines = f.readlines()
        for i, l in enumerate(lines, 1):
            s = l.strip()
            if any(k in l for k in ["TODO", "FIXME", "NotImplementedError"]):
                hits.append(f"MARKER {p}:{i}: {s}")
            if "datagen" not in p and "demo" not in p and "scenarios" not in p:
                for ev in ["vehicles", "charging_stations", "incident_reports", "CAN_REACH", "road_edges", "battery_soc", "battery_health_pct"]:
                    if ev in l and not s.startswith("#") and not s.startswith('"'):
                        hits.append(f"EV_ASSUMPTION {p}:{i}: {s}")
                        break

with open("AKASIC_PHASE_3/diagnostics/gap_scan.txt", "w", encoding="utf-8") as out:
    out.write("\n".join(hits) + f"\nTOTAL_HITS: {len(hits)}\n")

print(f"TOTAL_HITS: {len(hits)}")
for h in hits[:40]:
    print(h)
