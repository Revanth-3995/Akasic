import re

with open("web/index.html", "r", encoding="utf-8") as f:
    html = f.read()

print("--- Scene Containers ---")
for s in range(1, 10):
    match = f'id="sceneContainer-{s}"' in html
    print(f"sceneContainer-{s}: {match}")

print("\n--- Tab Panes ---")
tabs = [
    "demo", "overview", "query-console", "planner-lab",
    "storage-lab", "fleet-map", "benchmarks", "verification", "schema"
]
for t in tabs:
    match = f'id="tab-{t}"' in html
    print(f"tab-{t}: {match}")

print("\n--- Key Nav Links ---")
for t in tabs:
    match = f'data-tab="{t}"' in html
    print(f'data-tab="{t}": {match}')
