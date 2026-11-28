# Layout Repair & Landing Upgrade Progress (FX)

**Milestone**: v2.3-fixed Layout Repair & Landing Upgrade  
**Current Tag**: `fx-0`  
**Theme**: Warm editorial paper aesthetic (`#ecebe2`, elevated `#f5f3ea`, ink `#17191d`, green `#2f6f4f`)

---

## 1. Step Tracking Checklist

- [x] **Step 0: Reproduce and Measure** (`fx-0`)
  - [x] Automated headless Chrome CDP audit script `scripts/layout_audit.py` across 8 routes, 7 widths (1024..2560), and 3 device scale factors (1.0, 1.25, 1.5).
  - [x] Baseline measurements saved to `docs/evidence/layout_audit_before.json`.
  - [x] Baseline screenshots saved to `docs/figures/screens/fx_before/`.
  - [x] Visual inspection of baseline screenshots (`landing_1920px_s10.png`, `app_home_1920px_s10.png`, `app_home_1280px_s10.png`):
    - Nav bar: "Akasic-Hybrid" wordmark wraps and overlaps "Home" link.
    - App Nav contains extraneous "Try this product" button causing right-edge overflow and horizontal scroll at 1280px.
    - Missing 3-column CSS grid in nav (`[lockup] [links] [actions]`).
    - App home hero pushed to top-left with massive empty region (>280px) at the bottom of the first 100vh viewport.
    - Missing Sources chips row (PostgreSQL, Neo4j, Qdrant, CSV, SQLite, NumPy) on left copy.
    - Missing below-the-fold content on `#/app` (Try Something cards, Workspace stats, Last Measured tiles, footer).
  - [x] Route structure confirmed: `#/` is 9-beat technical landing page; `#/app` is product control center.
  - [x] Commit and tag `fx-0`.

- [x] **Step 1: Navigation Rebuild** (`fx-1`)
  - [x] Distinct Landing Nav (`#/`) and App Nav (`#/app...`).
  - [x] 72px sticky CSS grid: `grid-template-columns: auto 1fr auto; column-gap: 32px; align-items: center; padding: 0 32px; max-width: 1320px;`.
  - [x] Lockup in ONE row: 40px Borromean mark + 22px serif wordmark (no-wrap); tagline visible only at >= 1536px.
  - [x] Nav links: 15px, active state = ink + 2px green underline offset 6px (no tinted block).
  - [x] Responsive collapse: >= 1440 icon+label, 1100-1439 5 primary items + "More" dropdown, < 1100 drawer.
  - [x] App Nav: remove "Try this product" button.
  - [x] Background `#E8E6DD` with 1px bottom hairline and soft scroll shadow.
  - [x] Commit and tag `fx-1`.

- [x] **Step 2: Hero Composition for `#/app` Home and `#/` Landing** (`fx-2`)
  - [x] Min-height `calc(100vh - 72px)`, 12-column grid (7 cols copy, 5 cols card), gap 64px, container max-width 1200px.
  - [x] Balanced headlines with `text-wrap: balance`:
    - Landing H1: *"Your data is connected. Your databases aren't."*
    - App Home H1: *"Connect once.<br>Ask anything."*
  - [x] Updated copy (no "unified memory domain").
  - [x] Primary button `[Use sample EV data ->]`, secondary `[Connect databases]`.
  - [x] Mono trust row: `RESEARCH PROTOTYPE - RUNS ON YOUR MACHINE - NOTHING LEAVES IT`.
  - [x] 6 Sources chips (PostgreSQL, Neo4j, Qdrant, CSV, SQLite, NumPy) with live status dots.
  - [x] 280px Borromean brand mark rotating slowly (60s) partly behind control-center card.
  - [x] Control-center card: top progress bar (0/3, 1/3, 2/3, 3/3), hoverable clickable step rows, animated checks.
  - [x] Landing hero: live ask widget with [Run it] button and measured execution result.
  - [x] Landing scroll cue: animated "Scroll" mono label with thin arrow.
  - [x] Commit and tag `fx-2`.

- [ ] **Step 3: Below-The-Fold Content** (`fx-3`)
  - [ ] `#/app` Home below hero:
    - "TRY SOMETHING" 3 cards (Run hybrid query, See unhappy middle, Crash write & recover).
    - "WHAT THIS WORKSPACE HOLDS" live entity count tiles from `/api/demo/state`.
    - "LAST MEASURED" 3 tiles from `results/` with CACHED chips.
    - Serene paper footer matching landing.
  - [ ] `#/` Landing: verify all 9 beats in exact order with 120px padding and alternating tints (`#EBE9E1` / `#E6E3D9`).
  - [ ] Commit and tag `fx-3`.

- [ ] **Step 4: Verify and Polish** (`fx-4` / `v2.3-fixed`)
  - [ ] Re-run `scripts/layout_audit.py --after` and assert zero defects across all viewports.
  - [ ] Motion check: hero reveal, nav underline, card hover, scroll reveal.
  - [ ] Run static UI checker, API smoke tests, CDP walkthrough.
  - [ ] Grep audits: zero student/college names, zero external URLs, zero purple/indigo.
  - [ ] Run `python run.py test` and `python run.py verify` (green).
  - [ ] Commit and tag `fx-4` and `v2.3-fixed`.
