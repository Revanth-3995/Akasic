# Akasic-Hybrid UI Audit & Provenance Specification

## 1. Executive Summary & Scene Classification
Every visual element, measurement, metric card, and latency figure displayed on the Akasic-Hybrid database dashboard must carry a transparent provenance tag:
- **`LIVE`**: Measured directly from the running engine in the current session (via `/stats`, `/v1/query`, `/explain`, or new `/api/*` endpoints).
- **`CACHED`**: Measured from a reproducible benchmark run stored in `results/` or `docs/evidence/` (tooltips display exact file path).
- **`DESIGN`**: A structural architectural property of the system (e.g. 1 process vs 3 processes, 64-bit entity ID layout).
- **`SIMULATION`**: An illustrative client-side model (clearly labeled with warning caveats, never presented as raw measurements).

### Demo Scenes Classification
| Scene | Title | Prior Status | New Status | Provenance & Data Source |
|---|---|---|---|---|
| **Scene 1** | Tripartite Storage Substrate | Simulated latencies (0.74 ms) | **REAL / LIVE** | Live query execution via `/v1/query` and `/explain`; real operator breakdown |
| **Scene 2** | Two Worlds Comparison | Static table lookup (25.5 ms, 7631 B) | **REAL / CACHED fallback** | Live benchmark execution via `/api/compare/run`, fallback to `results/rq4_unified_vs_decoupled.json` tagged `CACHED` |
| **Scene 3** | The Unhappy Middle | Disconnected sliders / static math | **REAL / LIVE** | Dynamic routing and cost evaluation via new backend `/api/planner/simulate` |
| **Scene 4** | Declarative Recall | Hard-coded lookup array | **REAL / CACHED** | Model prediction from ALQP recall model via `/api/planner/simulate` + `results/rq5_declarative_recall.json` |
| **Scene 5** | LSM Ingestion & Compaction | Static client-side segment state | **REAL / LIVE** | Live engine calls to `/ingest` and `/compact`, reading actual segments from `/stats` |
| **Scene 6** | Crash & WAL Recovery | Pure `setTimeout` text simulation | **REAL / LIVE** | Real subprocess crash trigger (`/api/crash/test` or CLI verify) showing WAL records scanned/applied |
| **Scene 7** | Predictive Safety Mission | Hard-coded EV #104 path | **REAL / LIVE** | Live pipeline execution via `/api/scenarios/predictive_safety` with real Bengaluru road graph |
| **Scene 8** | Why It Is Correct | Instant checkmarks | **REAL / LIVE** | Live execution of soundness verification queries against running catalog |
| **Scene 9** | Interactive Command Bench | Mock output for some commands | **REAL / LIVE** | 100% routed through engine execution (`conn.execute`) with real error handling |

---

## 2. Hard-Coded Numbers & Buzzword Audit

| File & Line | Target String / Number | Prior Issue | Target Source | Action Taken |
|---|---|---|---|---|
| `web/index.html:122` | `LSN 1482` | Hard-coded in HTML header | `/stats` (`LIVE`) | Replaced with dynamic poll; default `-` until live response received. |
| `web/index.html:127` | `95.6% HIT` | Hard-coded buffer hit rate | `/stats` (`LIVE`) | Removed unnecessary top pill; hit rate accessible in Storage Lab. |
| `web/index.html:132` | `ALQP: STRATEGY B` | Static pill in top bar | `/stats` (`LIVE`) | Removed from top bar per Rule 1.3 (kept only status dot, LSN, theme, present). |
| `web/app.js:17-22` | `wal_lsn: 1482`, `hits: 9140` | Hard-coded mock state object | `/stats` (`LIVE`) | Initialized to `null`/`-`, populated on first `/stats` poll. |
| `web/index.html:252` | `0.74 ms` End-to-End Latency | Hard-coded telemetry in Scene 1 | `/v1/query` (`LIVE`) | Dynamically populated from actual query execution time. |
| `web/app.js:671` | `25.50 ms`, `7631 Bytes` | Hard-coded race data map | `/api/compare/run` or `results/rq4*.json` (`CACHED`) | Sourced from `/api/compare/run` with explicit `CACHED` badge linking `results/rq4_unified_vs_decoupled.json`. |
| `web/index.html:366` | `3.81x Regret` | Hard-coded static regret badge | `/api/planner/simulate` (`LIVE`) | Dynamic calculation matching cost model and measured `results/rq1_alqp_comparison.csv`. |
| `web/index.html:619` | `8-Core NVMe Workstation` | Speculative hardware text | `results/system_hardware.json` (`CACHED`) | Sourced directly from hardware profile JSON file. |
| `web/index.html:712` | `Verified in CI` | Untrue claim (no CI server) | `docs/evidence/final_verify.log` (`CACHED`) | Removed "CI" phrasing; replaced with "Locally Verified Definition-of-Done Test Suite". |
| `web/index.html:715` | `<10 ms SLA` | Promotional marketing phrase | Technical spec (`DESIGN`) | Replaced with exact measured latencies and distribution bounds. |
| `web/index.html:720` | `Mathematically certified` | Exaggerated terminology | Formal audit report (`CACHED`) | Replaced with "Soundness Audit: WCO AGM-bound verification & 3NF functional dependency check". |
| `web/app.js:117` | `(\(\sigma_g\))` | Leaking raw LaTeX string | HTML Entities | Converted to `σ<sub>g</sub>` and `σ<sub>l</sub>` throughout all UI templates. |
| `web/app.js:827` | `ef: 42, saved: 43.7%` | Static array for recall slider | `results/rq5_declarative_recall.json` (`CACHED`) | Loaded from raw JSON or queried from recall predictor. |

---

## 3. Provenance Badge Rendering Standard
All key numeric displays render a companion `<span class="badge badge-prov badge-prov-{live|cached|design|sim}">` with tooltip support:
- `LIVE`: Green badge (`#10b981`), indicates active socket/HTTP fetch from the local Akasic engine.
- `CACHED`: Blue badge (`#06b6d4`), title contains relative file path to source artifact in `results/`.
- `DESIGN`: Purple badge (`#8b5cf6`), denotes invariant system architecture property.
- `SIMULATION`: Amber badge (`#f59e0b`), indicates browser-side parameter illustration.
