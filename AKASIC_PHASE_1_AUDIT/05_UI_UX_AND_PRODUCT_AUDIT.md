# 05 — UI/UX and Product Exploration Audit

> **Live Target:** `http://127.0.0.1:8000` | **Host-Verified Origin:** `http://127.0.0.1:8000`  
> **Viewports Tested:** `1920x1080`, `1536x864`, `1366x768`, plus narrow split-pane (`~790–847px`)  
> **Screenshot Evidence:** `evidence/screenshots/browser_final_step_90.png`

---

## 1. Console Errors & Failed Network Requests

| Type | Location / Endpoint | Observed Error / Behavior | UX Impact |
|---|---|---|---|
| **Console Error (4x)** | `web/app.js:152, 153, 1125, 1127` | `Error: <svg> attribute height: Expected length, "auto".` | Recurring console error on page/widget render. |
| **HTTP 404** | `POST /api/connectors/conn_pg_01/test` | Triggered by clicking **Test** on PostgreSQL in `#/app/connect`. | **Misleading UX:** UI displays green success toast `"PostgreSQL ping verified (local port check)"` despite 404. |
| **HTTP 422** | `POST /api/import/execute` | Triggered by clicking **2. Execute WAL-Logged Import** in `#/app/import`. | **Misleading UX:** UI renders `100%`, `"IMPORT VERIFIED"`, and success toast `"Batch WAL-logged import completed (300 entities committed)!"` despite 422. |
| **HTTP 400** | `POST /api/demo/run` | Triggered during **2-Min Tour** in `#/demo` on `WCO Leapfrog Triangles`. | `Unsupported SQL/Cypher statement: MATCH (a:Station)-[:GRID_LINK]->(b:Station)...` breaks the guided tour. |

---

## 2. Complete UI Control Inventory & Surface Evaluation

### Surface A: Technical Landing Page (`#/`)
- **Splash Screen**: `"INITIALIZING REPOSITORY SUBSTRATE"` overlay blocks interaction briefly on load.
- **Top Nav**: Brand link, 4 anchor links (`Product`, `How it works`, `Proof`, `FAQ`), status chip (`RESEARCH PROTOTYPE`), `Watch demo`, `Try this product →`.
- **Hero & `LIVE ENGINE CONSOLE`**: `Run it` button executes `POST /api/demo/run` live (`739.09 ms • ZERO IPC`, `Strategy A` on first cold run). **Visual issue:** `"Ask across three models"` wraps 1 word per line at all viewports, and the card occludes the concentric `TABLES / GRAPHS / VECTORS` ring behind it.
- **Interactive Sections**: `One Engine` toggle (`[The usual way | With Akasic]`), `The Loop` 4-step stepper, `#proof` SVG chart (`"Show simulation"` checkbox), and 6-item FAQ accordion all function interactively.
- **Visual Defects on `#/`**: Chart X-axis `"0ms"`/`"1ms"` overlap (`"01ms"`), red bar value `"881.63..."` clips on right, missing color legend, typo `"months ."`, two `<main>` elements in DOM.

### Surface B: Product Workspace App (`#/app`)
- **Responsive Shell**:
  - `1920x1080`: All 9 nav items + `ENGINE LIVE` + `REAL STACK OFF` + `Demo` fit cleanly.
  - **`1536x864` (Severe Collision)**: `"ENGINE LIVE"` overlaps and clips `"About"` (`"Abc..."`).
  - `1366x768`: `Compare`, `History`, `Help`, `About` collapse cleanly into `"More"`.
- **Routes Explored**:
  1. **Home (`#/app/home`)**: Workflow cards + `"AKASIC CONTROL CENTER"`. Narrow (~847px) squeezes text into ~12-char column.
  2. **Connect (`#/app/connect`)**: 3 DB cards (`PostgreSQL`, `Neo4j`, `Qdrant`), 3 file cards (`CSV`, `SQLite 3NF`, `NumPy`), `Use Local Sample Stack` button. `Test` button hits 404 + fake success toast.
  3. **Import (`#/app/import`)**: 3 single-option `<select>` dropdowns, `1. Dry-Run Plan`, `2. Execute WAL-Logged Import` (hits 422 + fake success toast).
  4. **Data (`#/app/data`)**: **Hardcoded/Static** — 3 summary cards (`vehicles`, `road_network`, `incident_reports`) with unequal heights and zero interactive row/graph/vector inspection.
  5. **Ask (`#/app/ask`)**: Preset `<select>`, SQL `<textarea>`, `Execute Query`, `Export CSV`, results table, `HOW IT RAN (ALQP PLAN)`.
     - **Critical Defect 1 (Hardcoded Plan)**: `HOW IT RAN` always shows `STRATEGY B`, `σ̂_l = 0.060`, `Micro-probe 12 vectors` (`web/app.js:816, 854-862`), even for pure relational SQL!
     - **Critical Defect 2 (Stale CSV Export)**: After running custom SQL (`id, model, battery_soc`), `Export CSV` still exports the previous preset's columns (`vehicle_id, model, charging_hub, similarity_score`).
  6. **Compare (`#/app/compare`)**: Network RTT slider (`0–50 ms`) dynamically recalculates `T_compute + 4 * RTT`, **but** `/api/compare/run` discards live latency on the backend (`app.py:482-503`) and raw LaTeX `\(T_{\text{total}} = ...\)` renders unparsed as literal text.
  7. **History (`#/app/history`)**: 6-column execution log works at `1366x768+`; overflows at ~847px.
  8. **Help & About**: Static documentation cards.

### Surface C: Presenter Demo Studio (`#/demo`)
- **Header**: `ENGINE LIVE (LSN 2395)`, `2-Min Tour`, `Presentation (P)` (120% scale), `Reset DB (<10s)`, `Close (Esc)`.
- **17-Command Catalog**: Flat list (no category headers; only green `chip-live` pills, no `CACHED`/`DESIGN`/`PROJECTION` tags). `"EXPLAIN ANALYZE Cost Model"` truncates to `"Cost M..."` (`max-width: 180px`).
- **Stopwatch Cards**: Only **2 cards** render (`AKASIC-HYBRID` `LIVE` and `REAL PRODUCTION STACK` `REAL STACK`), not 3.
- **2-Min Tour**: Fails with HTTP 400 on `WCO Leapfrog Triangles`, and sequential toasts stack over stopwatch cards.
- **Live Crash Test & Speaker Notes**: `Trigger Crash Test` and `PRESENTER TALKING POINTS (N)` present cleanly.

---

## 3. UI/UX Assessment & High-Value Opportunities
- **Strongest UI Aspects**: Warm editorial paper aesthetic (`#ecebe2`, `#f5f3ea`, Newsreader + Inter + JetBrains Mono, zero-CDN offline fonts), clean `1366x768` `"More"` collapse, interactive `Compare` RTT slider, and `#/demo` 120% Presentation Mode (`P`).
- **Biggest Weaknesses**: Fake success toasts hiding 404/422 errors, hardcoded ALQP plan panel in Ask, stale `Export CSV` state, `1536x864` nav collision, static `#/app/data` browser, and broken `2-Min Tour` command.
- **Under-Communicated Backend Capabilities**: Live `/stats`, `/api/stats/buffer`, `/api/stats/vector`, `/api/stats/graph`, `/telemetry`, `/explain`, and `/api/scenarios/predictive_safety` exist in `app.py` but are **never fetched** by `web/app.js`.
