# UI3 Audit & Migration Plan: SaaS-Grade Bright Front End

**Target Version**: v2.0-saas  
**Date**: November 2026  
**Architecture**: Front-End Only Overhaul (Backend Frozen). Zero external CDN, 100% offline, vanilla HTML5 / CSS3 / ES2022 + SVG.

---

## 1. Inventory of Existing Web Assets (`web/`)

| File | Size | Role | Key Functions / Elements |
| :--- | :--- | :--- | :--- |
| `web/index.html` | ~24.5 KB | Shell HTML | Single-page shell with 10 tab views: `studio`, `overview`, `query`, `planner`, `storage`, `map`, `benchmarks`, `verification`, `schema`, `workspace`. |
| `web/app.js` | ~72 KB | Application Logic | State machine (`state`), API client (`apiJson`), Demo Catalog runner (`renderCatalog`, `executeStudioCommand`), 3-way head-to-head comparator, crash recovery trigger (`triggerCrashTest`), guided tour engine (`startTour`, `showTourStep`), workspace connectors (`loadWorkspaceView`, import dry-run & execute), palette (`openPalette`). |
| `web/styles.css` | ~5.8 KB | Base Layout & Dark Mode | Base CSS, grid layouts, scrollbars, responsive containers. |
| `web/design-system.css` | ~13 KB | Dark Design Tokens | Dark theme tokens (`--bg-primary`, `--bg-surface`, `--accent-primary`, `--color-strategy-*`), card styles, badge styles, modal drawers. |
| `web/charts.js` | ~20 KB | SVG Charting Module | Pure SVG renderers: `renderBarChart`, `renderGroupedBar`, `renderLineChart`, `renderWaterfall`, `renderHeatmap`. |

---

## 2. API Endpoints Referenced in UI

Every existing backend endpoint remains active and supported:

| Endpoint | Method | Role | Target Surface |
| :--- | :--- | :--- | :--- |
| `/api/demo/preflight` | `GET` | Health checks, DB readiness, TCP socket statuses | Nav / Demo HUD |
| `/api/demo/catalog` | `GET` | 17 verified commands across 10 categories | Demo Studio / Guided Tour |
| `/api/demo/state` | `GET` | Live WAL LSN, buffer pool hit rate, entity counts | Nav HUD / App Top Bar |
| `/api/demo/run` | `POST` | Executes query across Akasic, Simulated, and Real stacks | Demo Studio & App Compare |
| `/api/demo/crash` | `POST` | Triggers atomic mid-write `os._exit(1)` crash | Demo Crash Durability Panel |
| `/api/demo/reset` | `POST` | Resets database to pristine snapshot in < 10s | Demo Reset Action |
| `/api/demo/map_data` | `GET` | CSR road graph nodes, edges, charging hubs, weather | App Data / Map Inspector |
| `/api/connectors` | `GET`, `POST`, `DELETE` | List, upsert, test, introspect external databases | App Connect / Onboarding |
| `/api/import/plan` | `POST` | Dry-run import schema mapping & entity count plan | App Map & Import Stepper |
| `/api/import/execute` | `POST` | Ingests data from PostgreSQL, Neo4j, Qdrant into Akasic | App Map & Import Stepper |
| `/api/workspace/schema` | `GET` | Introspects tables, columns, row counts in workspace | App Data Browser |
| `/api/workspace/query` | `POST` | Executes ad-hoc hybrid SQL/Cypher in workspace | App Query Workspace |
| `/api/workspace/reset` | `POST` | Clears workspace database | App Settings |
| `/api/planner/simulate` | `POST` | Simulates ALQP cost model and strategy selection | Landing & App "How it ran" |
| `/api/stats/buffer` | `GET` | 256-frame buffer manager residency breakdown | App Storage & System view |
| `/api/stats/vector` | `GET` | HNSW-LSM levels, segments, tombstone telemetry | App Storage & System view |
| `/api/evidence/summary` | `GET` | RQ1–RQ5 raw verification test evidence | Landing Compare & App Evidence |

---

## 3. Screen Mapping to New Structure

| Existing Screen / Feature | New Destination | Presentation & Experience |
| :--- | :--- | :--- |
| *(New)* **Landing Page** | Route `#/` | **SaaS Homepage**: Clean white/neutral palette, animated store-merging hero SVG, "The usual way" problem cards, interactive 3-step timeline, feature showcases with animated SVGs, real measured comparison with provenance badges, FAQ accordion, prominent [Try this product] and [Watch demo] CTAs. |
| **Workspace Mode (Connectors)** | Route `#/app` (Connect) | **3-Step Onboarding Stepper**: Large connector cards (PostgreSQL, Neo4j, Qdrant + CSV, SQLite, NumPy) with real logos, test/connect feedback, "Use sample data" shortcut, interactive schema mapping tree, animated import progress bar, and verification report. |
| **Workspace Query Console** | Route `#/app` (Query) | **SaaS Query Workspace**: Fast code editor with syntax highlighting, parameter controls, tabular output with sorting and CSV export, visual "How it ran" execution tree, ALQP strategy card (A/B/C with reason), selectivity gauge. |
| **Schema Browser & Map** | Route `#/app` (Data) | **Data Explorer**: Clean entity cards with column schemas, primary/foreign keys, live row counts, and embedded SVG relationship diagram + road graph topology. |
| **Command Studio Head-to-Head** | Route `#/app` (Compare) | **Interactive Compare Page**: Real-stack vs. Akasic side-by-side execution lanes, per-stage latency waterfall, wire serialization bytes, IPC network hops, and PROJECTION network RTT slider. |
| **Demo Studio & Guided Tours** | `[Demo]` Button / Route `#/demo` | **Presenter Overlay**: Compact pill button always accessible from Nav and App header. Opens 2-min Quick Demo, 8-min Full Demo, or Free Exploration. Features 17-command catalog, live crash panel, Reset (< 10s), presenter notes (`N`), and Presentation Mode (`P`). |
| **Storage & Buffer Lab** | App System Modal / Drawer | Clean inspectable modal for buffer frames, WAL tail, LSM segments, and tombstone compaction. |
| **Benchmarks & Verification** | Landing Compare / App Evidence | Reusable SVG benchmark charts with provenance badges and verification checklist. |

---

## 4. Functions & Logic Preserved from `web/app.js`

1. **State Machine**: Active route, active tab, connected system statuses, selected catalog command, current run results, workspace connector configs, active tour state.
2. **API Communication**: `apiJson` with proper error handling, toast notifications, and retry logic.
3. **Execution Pipelines**:
   - `executeStudioCommand()`: Dispatches to `POST /api/demo/run` with `three_way`, `real`, or `simulated` baselines.
   - `triggerCrashTest()`: Calls `POST /api/demo/crash` and verifies atomic rollback vs. decoupled orphan records.
   - `triggerResetDemo()`: Calls `POST /api/demo/reset` and refreshes engine telemetry.
4. **Workspace Import Flow**:
   - `testConnector()`, `introspectConnector()`, `planImport()`, `executeImport()`.
5. **Presentation Mode**:
   - Font scale expansion (`>= 20px`), chrome toggle, keyboard shortcuts (`Space`, `Right`, `Left`, `E`, `R`, `Esc`, `N`, `P`).
6. **Provenance Tagging**:
   - Every metric displays `LIVE`, `CACHED` (with hover source), `DESIGN`, or `PROJECTION`.

---

## 5. Migration Execution Strategy

1. **Step 0**: Backup current `web/` to `web_old/` (archived for reference; deleted at end of Step 5).
2. **Step 1**: Construct `web/ds.css` and `web/ds.js` featuring the bright, calm, light design system (white `#FFFFFF`, surface `#F7F8FA`, text `#0B1220`, accent `#2563EB`, zero purple/indigo, pure SVG charts).
3. **Step 2**: Build the full-length Landing Page (`#/`) with hero animation, problem cards, features, and honest measured comparisons.
4. **Step 3**: Build the Product App (`#/app`) with onboarding stepper, query studio, data browser, and compare view.
5. **Step 4**: Implement the compact `[Demo]` pill and presenter overlay with quick (2 min) and full (8 min) tours.
6. **Step 5**: Polish transitions, responsiveness, WCAG AA compliance, cleanup `web_old/`, and run identity scrubs.
7. **Step 6**: Run unit tests, verification gates, CDP screenshot walkthroughs, soak tests, and document.
