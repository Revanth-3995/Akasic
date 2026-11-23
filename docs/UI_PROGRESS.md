# Akasic-Hybrid UI Progress & Release Tracker

**Project:** Akasic-Hybrid DBMS Console & Live Demo Studio  
**Course:** CD252IA (Database Management Systems), RV College of Engineering  
**Authors:** Revanth Vishnu Reddy C B (1RV24CS227), Punith A M (1RV24CS226), Revanasiddha Bagali (1RV24CS226)  
**Last Updated:** 2026-11-23  

---

## 1. Release Milestone Tracker

| Phase / Step | Git Tag | Description | Status | Verification Evidence |
|---|---|---|---|---|
| **Step 0** | `ui-0` | UI Audit, Static DOM/API Checker, Baseline Assessment | **DONE** | `docs/evidence/ui_static_check.log` (GREEN) |
| **Step 1** | `ui-1` | Design System (`web/design-system.css`), Tokens, SVG Charts (`web/charts.js`) | **DONE** | Validated via `scripts/ui_static_checker.py` |
| **Step 2** | `ui-2` | Information Architecture, Left Nav Rail, Top Status Bar, Deep-Link Hash Routing | *IN PROGRESS* | Route smoke tests & hash navigation |
| **Step 3** | `ui-3` | Demo Studio (Scenes 1–9, Presentation Mode, Auto-Play Tour, Notes Drawer) | *QUEUED* | Interactive scene smoke tests |
| **Step 4** | `ui-4` | Redesigned Explore, Evidence & Reference Pages | *QUEUED* | DOM/API static verification |
| **Step 5** | `ui-5` / `v1.2-ui` | Final Verification, Quality Bar, Documentation, Demo Script | *QUEUED* | `scripts/verify_all.py`, `scripts/smoke_api.py` |

---

## 2. Step 1 Deliverables Summary

- **Design System (`web/design-system.css`)**:
  - Dark engineering console palette (`#0B0F14` base, `#11161D` surface, `#171E27` raised borders).
  - Light theme tokens (`[data-theme="light"]`).
  - Semantic Strategy colors (Strategy A: Teal `#14b8a6`, Strategy B: Indigo `#6366f1`, Strategy C: Amber `#f59e0b`).
  - Full typography system with system fonts (`Inter`, `Segoe UI Variable`, `ui-monospace`, `Cascadia Code`).
  - UI components: Left nav rail, Top status bar, Stat tiles, Data tables, Code editor, Frame grids, Sliders, Badges, Modals, Drawers, Skeleton loaders, and Empty/Error state containers.
- **Dependency-Free SVG Chart Module (`web/charts.js`)**:
  - Multi-series line chart with grid, ticks, series styling, and cursor markers.
  - Comparative bar chart with horizontal/vertical layouts and percentage bars.
  - Regret heatmap grid with color-coded regret thresholds for $\sigma_g \times \text{GLS}$.
  - Execution waterfall / timeline Gantt breakdown for query stages.
  - Inline sparkline generator for live metric tiles.
- **Verification**: `scripts/ui_static_checker.py` executed cleanly with 0 errors.
