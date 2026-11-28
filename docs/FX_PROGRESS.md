# Layout Repair & Landing Upgrade Progress (v2.3)

**Milestone**: v2.3-fixed Targeted Fix Pass  
**Current Tag**: `fx-0`  
**Theme**: Paper & Ink Editorial Aesthetic (LiveEver Reference A + Namma Mentors Reference B)

---

## 1. Step Tracking Checklist

- [x] **Step 0: Reproduce and Measure** (`fx-0`)
  - [x] Write `scripts/layout_audit.py` with CDP headless Chrome tooling across 8 routes and 11 viewport configs (88 matrix runs).
  - [x] Run baseline audit and save `docs/evidence/layout_audit_before.json` and 88 screenshots in `docs/figures/screens/fx_before/`.
  - [x] Measured 53 failing runs out of 88 combinations (overflow in `.nav-actions` and `#btn-nav-app`, heading orphans in H2, and empty space > 280px at 1920/2560).
  - [x] Verified route structure: `#/` is the 9-beat story landing page; `#/app` is the product control center / workspace.
  - [x] Commit and tag `fx-0`.
- [ ] **Step 1: Navigation Rebuild** (`fx-1`)
  - [ ] Rebuild landing nav (`#/`) as 72px sticky CSS grid (`auto 1fr auto`, max 1320px): lockup, 4 links (Product, How it works, Proof, FAQ), and actions (RESEARCH PROTOTYPE chip, Watch demo, Try this product ->).
  - [ ] Rebuild app nav (`#/app`): icon+label links for Home, Connect, Import, Data, Ask, Compare, History, Help, About. Actions: ENGINE LIVE, REAL STACK, Demo pill. Remove "Try this product" inside app.
  - [ ] Lockup single row: 40px mark + 22px serif wordmark nowrap; tagline shown only at >= 1536px.
  - [ ] Nav links active state: ink color + 2px green underline offset 6px (no tinted block); hover underline.
  - [ ] Responsive collapse: >= 1440 icon+label, 1100-1439 5 primary + More popover, < 1100 drawer. Chips shrink to dot-only below 1280.
  - [ ] Nav background #E8E6DD with 1px hairline and soft scroll shadow.
  - [ ] Commit and tag `fx-1`.
- [ ] **Step 2: Hero Composition for #/app Home and #/ Landing** (`fx-2`)
  - [ ] Min-height `calc(100vh - 72px)` vertically centered in 12-column grid (7 cols copy, 5 cols card, max 1200px, 64px gap).
  - [ ] Headings with `text-wrap: balance` and measured max-width (no orphan single-word line breaks).
  - [ ] Updated copy for landing subhead and app home subhead.
  - [ ] Buttons: primary [Use sample EV data ->], secondary [Connect databases]; mono row under them.
  - [ ] Sources row with 6 chips (PostgreSQL, Neo4j, Qdrant, CSV, SQLite, NumPy) with live status dots.
  - [ ] Rotating 280px Borromean mark sitting partly behind top-right corner of card.
  - [ ] Control-center card with thin progress bar (0/3 to 3/3), clickable step rows, animated checks.
  - [ ] Landing hero card: live ask widget fitting in first screen.
  - [ ] Scroll cue: animated "Scroll" mono label fading out on scroll.
  - [ ] Commit and tag `fx-2`.
- [ ] **Step 3: Below-the-Fold Content** (`fx-3`)
  - [ ] `#/app` Home below-the-fold: "TRY SOMETHING" 3 cards, "WHAT THIS WORKSPACE HOLDS" live store counts, "LAST MEASURED" 3 benchmark tiles with provenance chips, identical footer.
  - [ ] `#/` Landing: verify all 9 beats in exact order with alternating tints #EBE9E1 / #E6E3D9 and hairline dividers.
  - [ ] Commit and tag `fx-3`.
- [ ] **Step 4: Verify and Polish** (`fx-4` / `v2.3-fixed`)
  - [ ] Re-run `scripts/layout_audit.py after`; all 88 combinations pass.
  - [ ] Save `docs/evidence/layout_audit_after.json` and screenshots in `docs/figures/screens/fx_after/`.
  - [ ] Visual check of screenshots at 1280, 1536, 1920, and 150% scale.
  - [ ] Smooth motion, zero console errors, zero uncaught exceptions.
  - [ ] Grep audits: 0 student names/USNs, 0 external URLs, 0 purple/indigo hues.
  - [ ] Run `python run.py test` and `python run.py verify` (green).
  - [ ] Commit and tag `fx-4` and `v2.3-fixed`.

---

## 2. Baseline Audit Defect Inventory (Step 0)

From `docs/evidence/layout_audit_before.json`:
- **53 failing combinations out of 88**:
  - Horizontal overflow: `.nav-actions` and `#btn-nav-app` push document `scrollWidth` past `window.innerWidth` (e.g. 1413px vs 1280px, 1493px vs 1440px) at viewports <= 1440px and laptop scales (1.25x and 1.5x).
  - Heading orphans: `<h2>One loop. Four steps. Your answer.</h2>` wraps `answer.` as a single word on the final line across multiple viewports.
  - First-screen empty bottom region: At 1920x1080 and 2560x1440, hero content ends 297px to 477px above the viewport fold, creating an empty gap (> 280px threshold).
  - Tagline & wordmark responsiveness: Tagline wraps or pushes actions off-screen at widths below 1536px.
