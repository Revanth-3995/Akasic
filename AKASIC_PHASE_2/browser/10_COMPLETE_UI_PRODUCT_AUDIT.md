# 10 — Complete UI & Product Audit (Phase 2B)

> **Live Target:** `http://127.0.0.1:8000` (Host-verified origin: `http://127.0.0.1:8000`)  
> **Screenshots:** `AKASIC_PHASE_2/browser/phase2_verify_step55.png`, `phase2_verify_step86.png`

---

## 1. Console & Network Verification
- **Console Errors:** **`0`** console errors across `#/`, `#/app`, and `#/demo` (all 4 `<svg> height="auto"` errors eliminated).
- **Network Requests:**
  - `#/app/connect` `Test`: `POST /api/connectors/local-postgres/test` -> HTTP 200 `{connected: false, error: "connection timeout expired"}` -> UI accurately shows `✕ PostgreSQL check failed: connection timeout expired` (no fake success toast).
  - `#/app/import` `Execute`: `POST /api/import/execute` -> HTTP 400 -> UI accurately shows `FAILED` and error toast.
  - `#/app/ask` invalid SQL (`SELECT bad_col FROM vehicles;`): `POST /query` -> HTTP 400 -> UI displays `"Column 'bad_col' does not exist in table(s): vehicles."`.
  - `#/demo` `2-Min Tour`: All 4 steps (`Flagship 3-Model Join`, `Regime A`, `Multi-Hop Graph Reachability`, `Declarative Recall 0.99`) completed with **HTTP 200** and **0 errors**.

## 2. Functional & Viewport Verification
- **Ask Console (`#/app/ask`):** `HOW IT RAN` now updates dynamically from `data.telemetry` (`STRATEGY A (HYBRID_3_MODEL)` for hybrid, `STRATEGY A (RELATIONAL)` for pure SQL), and `Export CSV` exports the active query result (`3` rows on custom SQL).
- **Compare (`#/app/compare`):** `T_total = T_compute + (4 × RTT)` renders cleanly without raw LaTeX; RTT slider (`5.0 ms -> 20.5 ms`) updates `901.63 ms -> 963.63 ms`.
- **Desktop Viewports (`1280x720`, `1366x768`, `1536x864`, `1920x1080`):** All pass cleanly with `More` dropdown preventing `ENGINE LIVE` / `About` overlap.
- **Remaining Minor UI Defects (Deferred to Phase 3):**
  1. Mobile `390x844`: Header buttons/status dots overlap brand logo and hero text overflows horizontally.
  2. `#/app/data`: Fixed `#app-view-data #data-browser-grid` selector in `web/app.js` right at end of Phase 2 (after browser run; verify on next server start).
  3. `#/` `One Engine` toggle: Dark pill highlight stays behind `With Akasic` when `The usual way` is active.

## 3. Product Design Assessment (3 Perspectives)
1. **First-time user:** Clear editorial aesthetic, but `#/app/data` and `#/app/connect` would benefit from guided sample-data onboarding rather than exposing offline PG/Neo4j/Qdrant errors first.
2. **Database engineer:** Live `HOW IT RAN` telemetry is a major upgrade; still lacks a schema tree sidebar and multi-tab editor (addressed in Concept B).
3. **DBMS examiner:** `#/demo` (`2-Min Tour`, `Presentation (P)`, `Trigger Crash Test`) is strong; honest error/telemetry reporting now protects against credibility traps.
