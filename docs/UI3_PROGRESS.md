# UI3 Progress & Provenance Register

**Milestone**: v2.0-saas Frontend Redesign  
**Current Tag**: `ui3-0`  
**Theme**: Bright, calm, light SaaS product aesthetic (Stripe/Linear/Vercel standard)  

---

## 1. Step Tracking Checklist

- [x] **Step 0: Audit and Plan** (`ui3-0`)
  - [x] Inventory `web/` components, routes, and API calls.
  - [x] Write `docs/UI3_AUDIT.md` mapping screens to `landing`, `app`, and `demo`.
  - [x] Copy current UI to `web_old/` for reference.
  - [x] Log Decision D-016.
  - [x] Commit and tag `ui3-0`.
- [ ] **Step 1: Design System** (`ui3-1`)
  - [ ] Create `web/ds.css` (clean white `#FFFFFF`, `#F7F8FA`, `#0B1220`, `#2563EB`, zero purple/indigo).
  - [ ] Create `web/ds.js` (light SVG chart generator: bar, grouped bar, line, waterfall, heatmap; toast, modal, stepper).
  - [ ] Commit and tag `ui3-1`.
- [ ] **Step 2: Landing Page** (`ui3-2`)
  - [ ] Nav with logo mark, links, [Watch demo], [Try this product].
  - [ ] Hero with animated SVG (3 separate stores morphing into unified engine block).
  - [ ] Problem strip ("The usual way") with DESIGN badges.
  - [ ] How it works (3-step animated line).
  - [ ] Feature blocks (One query language, Adaptive planner, Declarative recall, One transaction, Connects to what you run).
  - [ ] Measured comparison section (Akasic vs Local Simulation vs Real Stack) with honest captions.
  - [ ] Try it CTA band and FAQ accordion (8–10 questions).
  - [ ] Clean footer with "Research prototype".
  - [ ] Commit and tag `ui3-2`.
- [ ] **Step 3: Product App (`#/app`)** (`ui3-3`)
  - [ ] Onboarding Stepper (Connect cards with PostgreSQL, Neo4j, Qdrant + sample data shortcut).
  - [ ] Map & Import with tree and progress indicator.
  - [ ] Query Workspace with syntax highlighting, results table, and visual "How it ran" operator tree.
  - [ ] Data Browser with schema cards and relationship diagram.
  - [ ] Compare Page with head-to-head lanes and waterfall.
  - [ ] Commit and tag `ui3-3`.
- [ ] **Step 4: Demo Button & Presenter Mode** (`ui3-4`)
  - [ ] Compact `[Demo]` pill button in Nav & Top Bar with quick menu (2-min Quick, 8-min Full, Command Studio).
  - [ ] Pre-connected, pre-populated data presenter overlay with 17 catalog commands.
  - [ ] Live OS crash test panel and < 10s Reset button.
  - [ ] Hotkeys (`Space`, `Right`, `Left`, `E`, `R`, `Esc`, `N`, `P`).
  - [ ] Commit and tag `ui3-4`.
- [ ] **Step 5: Polish, Quality & Consistency** (`ui3-5`)
  - [ ] Route transitions (`#/` <-> `#/app` <-> `#/demo`).
  - [ ] Responsive design (1280–1920 down to 900 px), WCAG AA contrast.
  - [ ] Delete `web_old/`, grep for purple/indigo, identity strings.
  - [ ] Commit and tag `ui3-5`.
- [ ] **Step 6: Verify and Document** (`ui3-6` / `v2.0-saas`)
  - [ ] Update static UI checker, run API smoke tests.
  - [ ] Headless Chrome (CDP) screenshot capture to `docs/figures/screens/saas/`.
  - [ ] 10x tour soak test to `docs/evidence/ui3_soak.log`.
  - [ ] Clean clone verification check.
  - [ ] Update README, DEMO.md, DEMO_QA.md, DEMO_RUNBOOK.md.
  - [ ] Commit and tag `ui3-6` and `v2.0-saas`.

---

## 2. Metric Provenance Dictionary

Every numeric measurement on the user interface carries a designated provenance badge:

| Metric Displayed | Value / Range | Provenance Tag | Source File / Mechanism |
| :--- | :--- | :--- | :--- |
| Flagship Query Latency (Akasic) | 9.92 ms median | `LIVE` | Evaluated live on engine via `POST /api/demo/run` or `POST /api/workspace/query` |
| Flagship Query Latency (Real Stack) | 881.63 ms median | `LIVE` / `CACHED` | `results/rq4_real_stack.csv` line 5 (`real_pg_neo4j_qdrant_median_ms`) |
| Flagship Query Latency (Simulation) | 1.57 ms median | `LIVE` / `CACHED` | `results/rq4_real_stack.csv` line 5 (`simulated_median_ms`) |
| Unhappy Middle Speedup ($\sigma_g = 0.05$) | 2.26x mean (1.22x–2.73x) | `CACHED` | `results/rq1_alqp_comparison.csv` (12 configurations at $\sigma_g = 0.05$) |
| Declarative Recall Computations Saved | 35.2% – 61.6% | `CACHED` | `results/rq5_declarative_recall.csv` (`dist_comps_saved_pct`) |
| Wire Serialization Bytes (Akasic) | 0 Bytes | `DESIGN` | Unified single process memory domain; zero-copy 64-bit entity pointers |
| Wire Serialization Bytes (Real Stack) | 2,281 – 11,439 Bytes | `LIVE` / `CACHED` | `results/rq4_real_stack.csv` (`real_wire_bytes`) |
| Loopback Network Hops (Real Stack) | 1 – 4 Hops | `DESIGN` / `LIVE` | `results/rq4_real_stack.csv` (`real_ipc_hops`) |
| Buffer Manager Page Size | 8,192 Bytes (8 KB) | `DESIGN` | `akasic/storage/buffer/buffer_pool.py` (`PAGE_SIZE = 8192`) |
| Buffer Manager Frame Count | 256 / 512 Frames | `DESIGN` / `LIVE` | `akasic/storage/buffer/buffer_pool.py` |
| WAL LSN Number | Integer counter (e.g. 2395) | `LIVE` | Live atomic sequence from WAL file header (`akasic.wal`) |
| Network RTT Delay Slider | 0 – 50 ms | `PROJECTION` | Interactive UI slider projecting hypothetical cross-host WAN latency |

