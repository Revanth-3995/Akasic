# Akasic-Hybrid UI Progress & Release Tracker

**Project:** Akasic-Hybrid DBMS Console & Live Demo Studio  
**Course:** CD252IA (Database Management Systems), RV College of Engineering  
**Authors:** Revanth Vishnu Reddy C B (1RV24CS227), Punith A M (1RV24CS208), Revanasiddha Bagali (1RV24CS226)  
**Last Updated:** 2026-11-23  

---

## 1. Release Milestone Tracker

| Phase / Step | Git Tag | Description | Status | Verification Evidence |
|---|---|---|---|---|
| **Step 0** | `ui-0` | UI Audit, Static DOM/API Checker, Baseline Assessment | **DONE** | `docs/evidence/ui_static_check.log` (GREEN) |
| **Step 1** | `ui-1` | Design System (`web/design-system.css`), Tokens, SVG Charts (`web/charts.js`) | **DONE** | Validated via `scripts/ui_static_checker.py` |
| **Step 2** | `ui-2` | Information Architecture, Left Nav Rail, Top Status Bar, Deep-Link Hash Routing | **DONE** | Hash navigation, keyboard shortcuts (1-9, P, N) |
| **Step 3** | `ui-3` | Demo Studio (Scenes 1–9, Presentation Mode, Auto-Play Tour, Notes Drawer) | **DONE** | Live interactive scenes, empirical models |
| **Step 4** | `ui-4` | Redesigned Explore, Evidence & Reference Pages | **DONE** | Query console CSV export, heatmap, buffer grid |
| **Step 5** | `ui-5` / `v1.2-ui` | Final Verification, Quality Bar, Documentation, Demo Script | **DONE** | `scripts/verify_all.py` (ALL GATES PASSED), `scripts/smoke_api.py` (21/21 GREEN) |

---

## 2. Architecture & Deliverables Summary

### 2.1 Information Architecture (`ui-2`)
- **Left Nav Rail (240px)** with 4 grouped workflows:
  1. **PRESENT:** Demo Studio (`#/demo`), Overview & Arch (`#/overview`)
  2. **EXPLORE:** Query Console (`#/query`), Planner Lab (`#/planner`), Storage & Buffer (`#/storage`), EV Fleet Map (`#/fleet`)
  3. **EVIDENCE:** Benchmarks (`#/benchmarks`), Verification & Gates (`#/verification`)
  4. **REFERENCE:** Schema & 3NF (`#/schema`)
- **Persistent Top Status Bar**:
  - Live engine status dot + pill with shared WAL LSN (`ENGINE LIVE - LSN 1482`).
  - 8KB Unified Buffer Pool hit rate pill (`95.6% HIT`).
  - Active physical strategy badge (`ALQP: STRATEGY B`).
  - Command Palette trigger (`Ctrl+K`).
  - Presentation Mode toggle (`[P] Present`).
  - Presenter Notes drawer toggle (`[N] Notes`).
  - Theme toggle (Dark / Light).

### 2.2 Live Demo Studio (`ui-3`)
- **Scene 1 (Tripartite Unification):** Interactive 5-stage pipeline DAG (AST &rarr; ALQP &rarr; Columnar &rarr; CSR &rarr; HNSW) with live execution, 0-byte IPC guarantee, and 64-bit packed pointer addressing.
- **Scene 2 (Live Race vs Decoupled 3-System):** Side-by-side execution against local decoupled simulation baseline with candidate size selector (500, 1000, 2000, 3000), showing crossover at N=3,000 (25.5 ms vs 26.8 ms) and 7,631 bytes saved. Includes atomic cross-store rollback simulation.
- **Scene 3 (The Unhappy Middle):** Empirical regret demonstration. Sliders for $\sigma_g$ (0.1%-50%) and GLS (-2.5 to +2.5). Proves why static 5% rule suffers 3.81x regret while ALQP ECQO micro-probing achieves 1.00x optimal.
- **Scene 4 (Declarative Recall):** Slider for `WITH RECALL r*` from 0.70 to 0.99. Predicts dynamic beam width and early-termination threshold, demonstrating up to 61.6% distance computation savings vs fixed $efSearch$.
- **Scene 5 (Ingestion & Compaction):** Continuous streaming vector insertion into Level 0 MemTable with out-of-place tombstone updates, followed by geometric segment consolidation and physical tombstone purging.
- **Scene 6 (Crash & Recovery):** Subprocess hard crash (SIGKILL) simulation with live step-by-step WAL replay progress bar, verifying CRC32 checksums and snapshot isolation.
- **Scene 7 (Predictive Safety Real-Time Mission):** Real-time Bengaluru map routing EV #112 (14% SoC alert) to Indiranagar Hub #02 in 0.74 ms with query stage latency waterfall.
- **Scene 8 (Why It Is Correct):** Live soundness checks verifying WCO Leapfrog Triejoin equivalence (AGM bound safe), MVCC snapshot reads, and 3NF/BCNF normalization.
- **Scene 9 (Free Command Bench):** Interactive REPL console with preset shortcuts (`SHOW TABLES`, `EXPLAIN`, `CHECKPOINT`, `COMPACT`).
- **Presentation Features:** Presentation Mode (hotkey P), Auto-Play 9-Scene Tour, Presenter Notes Drawer with viva Q&A (hotkey N).

### 2.3 Redesigned Core Pages (`ui-4`)
- **Query Console:** Preset picker, code editor, live execution/EXPLAIN, structured table with CSV export.
- **Planner Lab:** 2D cost curves canvas + 48-cell empirical regret matrix heatmap from `results/rq1_alqp_comparison.csv`.
- **Storage & Buffer Lab:** Unified storage lab with HNSW-LSM geometric segments, live WAL stream viewer, and 256-frame Buffer Pool with clock-sweep eviction visualizer.
- **EV Fleet Map:** Interactive canvas map of Bengaluru with 50 connected EVs and 5 hubs.
- **Benchmarks (RQ1-5):** Clean visual cards for all research questions with honest caveats.
- **Verification:** Live 10-Gate compliance board.
- **Schema:** 23 relation catalog with 3NF and BCNF normalization audit.

---

## 3. Verification & Evidence Status
- **`scripts/ui_static_checker.py`**: GREEN (128 DOM IDs mapped, 5 fetch routes validated, loading & error states confirmed).
- **`scripts/smoke_api.py`**: GREEN (All 21 endpoints returning HTTP 200).
- **`scripts/verify_all.py`**: GREEN (All Definition-of-Done gates passed: Phase 1 through Phase 9).
- **Git Tags Released**: `ui-0`, `ui-1`, `ui-2`, `ui-3`, `ui-4`, `ui-5`, `v1.2-ui`.
