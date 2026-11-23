# Akasic-Hybrid UI Audit & Baseline Assessment

**Date:** 2026-11-23  
**Auditor:** Autonomous Technical Lead  
**Target:** RVCE DBMS Major Project (CD252IA) Final Viva Presentation Console  
**Current Baseline Commit:** `08411c6` (Tag: `ui-0`)

---

## 1. Executive Summary

The current web dashboard served by FastAPI at `http://127.0.0.1:8000` is functionally operational and passes basic API smoke checks. However, from a user experience, aesthetic, and architectural standpoint, it presents as an early prototype or slide deck rather than a unified, mission-critical database management console (e.g., Linear, Vercel, Grafana). 

Crucially, it lacks a dedicated **Demo Studio** for the live professor viva, has fragmented information architecture, relies on static images for benchmark evidence, and lacks designed loading, empty, and error states.

---

## 2. Current Architecture & Inventory

### 2.1 File Structure
```
web/
├── index.html        (327 lines, ~18.8 KB)
├── styles.css        (426 lines, ~7.8 KB)
└── app.js            (703 lines, ~23.3 KB)
```

### 2.2 Existing Tab Inventory (8 Flat Tabs)
| Tab ID | Title | Purpose | Current Implementation Quality |
|---|---|---|---|
| `tab-overview` | 1. Overview & Arch | Executive summary, 4 stat cards, architecture diagram | Basic stat tiles, static PNG image |
| `tab-query-console` | 2. Query Console | Hybrid query editor, presets, results table | Functional, but results table is basic; EXPLAIN is unformatted JSON |
| `tab-planner-lab` | 3. Planner Lab | "Unhappy Middle" cost model sliders & 2D canvas | Synthetic client-side formula; does not reflect empirical `rq1_alqp_comparison.csv` |
| `tab-storage-lab` | 4. Storage Lab & LSM | MemTable progress, segments list, crash recovery button | Simulated segment array, basic DOM progress bar |
| `tab-buffer-manager` | 5. Buffer Pool | 128-frame grid, clock hand advance button | Simulated client-side frames; separated from storage architecture |
| `tab-fleet-map` | 6. EV Fleet Map | HTML5 Canvas map of Bengaluru EVs and chargers | Interactive click-to-reroute, but separated from main demo story |
| `tab-benchmarks` | 7. Benchmarks | 6 static benchmark figures (RQ1-RQ5 + WCO) | Static PNGs only; no raw data, filterable cards, or honest caveats |
| `tab-schema` | 8. Schema & 3NF Proofs | Static ER diagram PNG + 4 bullet points of 3NF | Static PNG and text; no interactive relational catalog browser |

### 2.3 DOM Element ID Inventory
Verified via `scripts/ui_static_checker.py` (35 elements):
`brand-section`, `brand-titles`, `btnBufferSweep`, `btnExplainQuery`, `btnRunQuery`, `btnSimulateCrash`, `btnTriggerCompact`, `bufferFrameGrid`, `bufferHitRateBadge`, `crashStatusText`, `fleetCanvas`, `fleetEventLog`, `localSelectivityText`, `lsmSegmentsContainer`, `plannerCostCanvas`, `predictedStrategyBadge`, `presetQueries`, `queryInput`, `queryLatencyBadge`, `queryOutputJson`, `queryResultTable`, `sliderCacheSat`, `sliderGLS`, `sliderSigmaG`, `staticChoiceBadge`, `tab-benchmarks`, `tab-buffer-manager`, `tab-fleet-map`, `tab-overview`, `tab-planner-lab`, `tab-query-console`, `tab-schema`, `tab-storage-lab`, `valCacheSat`, `valGLS`, `valSigmaG`, `walLsnBadge`.

---

## 3. Critical Gaps & Required Upgrades

### 3.1 Missing "Demo Studio"
- **Deficiency:** In tomorrow's viva, the student must show live proof across 9 distinct scenarios. Currently, the presenter must manually jump across disconnected tabs, explain synthetic math, and verbally narrate what happens under the hood.
- **Required:** A full-screen **Demo Studio** with:
  1. **Scene 1 (One Engine, 3 Models):** Visual execution pipeline with live AST parsing, relational filter, CSR traversal, and vector scoring.
  2. **Scene 2 (Unified vs Decoupled Race):** Side-by-side live execution against local decoupled simulation baseline with IPC and serialization counters.
  3. **Scene 3 (The Unhappy Middle):** Empirical regret curves showing why static 5% threshold fails at high GLS.
  4. **Scene 4 (Declarative Recall):** Live `WITH RECALL r*` slider showing dynamic early termination and distance budget savings.
  5. **Scene 5 (Ingestion & Compaction):** Streaming insert visualizer with segment merging and tombstone reclamation.
  6. **Scene 6 (Crash & Recover):** Atomic WAL recovery with CRC32 verification and snapshot durability.
  7. **Scene 7 (Predictive Safety Pipeline):** End-to-end multi-modal query execution on Bengaluru EV telemetry.
  8. **Scene 8 (Correctness Audit):** Live micro-tests for WCO join equivalence, MVCC snapshot isolation, and BCNF normalization.
  9. **Scene 9 (Free Command Bench):** Interactive terminal REPL with presets for live evaluation.
  - Plus: **Presentation Mode** (hotkeys 1–9, arrow keys), **Auto-Play Tour**, and **Presenter Notes Drawer** with anticipated viva questions and answers.

### 3.2 Information Architecture Flaws
- **Deficiency:** Top horizontal tab navigation wastes vertical screen real estate, wraps awkwardly on smaller screens, and lacks clear cognitive hierarchy.
- **Required:** Left navigation rail with collapsible icon+text layout grouped into 4 distinct workflows:
  - **PRESENT:** Demo Studio, Architecture Overview
  - **EXPLORE:** Query Console, Planner Lab, Storage Lab (with unified Buffer Pool frames), Fleet Map (with Predictive Safety)
  - **EVIDENCE:** Benchmarks (RQ1–RQ5 with honest caveats and raw data), Verification (Gates, coverage, traceability)
  - **REFERENCE:** Schema (Interactive table and relational graph browser)

### 3.3 Visual & Design Deficiencies
- **Deficiency:** Generic dark styling (`#0b0f19`) with flat borders, harsh contrast, inconsistent spacing, no typography hierarchy, and no light theme support.
- **Required:** Modern engineering design system (`web/design-system.css`) inspired by Linear/Vercel/Grafana:
  - Dark technical palette: `#0B0F14` canvas, `#11161D` card surface, `#171D26` raised borders, subtle 1px glow highlights.
  - Semantic strategy colors: Strategy A (teal `#14b8a6`), Strategy B (indigo `#6366f1`), Strategy C (amber `#f59e0b`).
  - Strict typography tokens with monospace tabular numbers for telemetry.
  - Top status bar: project identity, live engine status dot, WAL LSN counter, buffer hit rate pill, active strategy badge, theme toggle, and `Ctrl+K` command palette shortcut.

### 3.4 Missing States
- **Deficiency:** Loading spinners, empty collection states, and error alerts are completely absent (`ui_static_checker.py` reported `NONE` for both loading and error indicators).
- **Required:** Reusable UI components for Skeleton Loaders, Empty States with action triggers, and Error Banners with error recovery details.

---

## 4. API & Backend Route Mapping

| Frontend Need | Current Endpoint | Status | Notes |
|---|---|---|---|
| Engine Health & Stats | `GET /stats` | Live HTTP 200 | Returns memtable size, segments, WAL LSN |
| Buffer Pool Frames | `GET /api/stats/buffer` | Live HTTP 200 | Returns pool size, frames, hit/miss stats |
| Vector Index Stats | `GET /api/stats/vector` | Live HTTP 200 | Returns level distributions, vector counts |
| Graph CSR Stats | `GET /api/stats/graph` | Live HTTP 200 | Returns node count, edge count, CSR size |
| Relational Schema | `GET /schema` | Live HTTP 200 | Returns table names, columns, types |
| Query Execution | `POST /v1/query`, `POST /query` | Live HTTP 200 | Accepts SQL / Cypher / Vector hybrid syntax |
| Plan Telemetry | `POST /explain` | Live HTTP 200 | Accepts query, returns plan & micro-probe |
| Compaction Trigger | `POST /compact` | Live HTTP 200 | Triggers segment merge and purge |
| Checkpoint Trigger | `POST /checkpoint` | Live HTTP 200 | Flushes dirty pages, advances WAL checkpoint |
| Scenario Data | `GET /api/scenarios/predictive_safety` | Live HTTP 200 | Returns EV points, charging stations, routes |
| Static Benchmark Figures | `GET /docs/figures/{name}` | Live HTTP 200 | Mounted directly from project `docs/figures/` |
| Raw Benchmark CSV/JSON | `GET /results/{name}` | Live HTTP 200 | Mounted directly from project `results/` |

---

## 5. Implementation Roadmap

- [x] **Step 0 (Tag `ui-0`):** Audit current UI, build static integrity checker, generate baseline audit log.
- [ ] **Step 1 (Tag `ui-1`):** Design System (`web/design-system.css`), tokens, dark/light themes, dependency-free SVG chart module (`web/charts.js`).
- [ ] **Step 2 (Tag `ui-2`):** App Shell & Information Architecture (left nav rail, top status bar, deep-link hash router, command palette).
- [ ] **Step 3 (Tag `ui-3`):** Demo Studio (Scenes 1–9, presentation mode, auto-play, presenter notes drawer).
- [ ] **Step 4 (Tag `ui-4`):** Redesign Explore, Evidence & Reference tabs (Query Console, Planner Lab, Storage Lab, Fleet Map, Benchmarks, Verification, Schema).
- [ ] **Step 5 (Tag `ui-5`, `v1.2-ui`):** Static verification, performance audit, documentation updates (`docs/DEMO.md`, `README.md`).
