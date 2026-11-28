# Pixel-Specific Redesign Progress & Provenance Register

**Milestone**: v2.2-specific Pixel-Specific Redesign  
**Current Tag**: `v2.2-specific`  
**Theme**: Warm editorial paper aesthetic (LiveEver Reference A) + Conversational tension structure (Namma Mentors Reference B)  

---

## 1. Step Tracking Checklist

- [x] **Step 0: Token Extraction and Audit** (`sp-0`)
  - [x] Headless Chrome CDP extraction of Reference A (`https://google-account-migration.onrender.com/`).
  - [x] Headless Chrome CDP extraction of Reference B (`https://nammamentors.com/`).
  - [x] Save `liveever_tokens.json`, `nammamentors_tokens.json`, `liveever_full.png`, `nammamentors_full.png` to `docs/design/`.
  - [x] Write `docs/DESIGN_SPEC.md` and `docs/SP_AUDIT.md`.
  - [x] Copy pre-redesign screenshots to `docs/figures/screens/sp_before/`.
  - [x] Commit and tag `sp-0`.
- [x] **Step 1: Design System** (`sp-1`)
  - [x] Vendor OFL fonts (Newsreader, Inter, JetBrains Mono) into `web/fonts/` with `@font-face` declarations.
  - [x] Log font installation to `docs/evidence/font_install.log`.
  - [x] Rebuild `web/ds.css` with exact extracted paper tokens (`--paper: #ecebe2`, `--paper-2: #f5f3ea`, `--ink: #17191d`, `--green: #2f6f4f`, `--line: #c7c3b4`).
  - [x] Rebuild `web/ds.js` with thin line SVG icons, paper SVG charts, count-up animations, stepper controller, and toast manager.
  - [x] Commit and tag `sp-1`.
- [x] **Step 2: Brand, Imagery and Illustration** (`sp-2`)
  - [x] Craft Borromean interlocked 3-ring brand mark in inline SVG (glossy ink stroke `#17191d` with inner highlight and faint drop shadow).
  - [x] Build rotating 260px hero mark with orbit chips (TABLES, GRAPHS, VECTORS).
  - [x] Build original flat line illustrations: "Three islands", "One engine", loop step glyphs, empty states, and crash scene.
  - [x] Commit and tag `sp-2`.
- [x] **Step 3: Landing Page (`#/`) Rebuild** (`sp-3`)
  - [x] Sticky 72px paper nav with brand lockup, links, and chips.
  - [x] Two-column hero with editorial serif H1 (*"Your data is connected. Your databases aren't."*) and LiveEver-style "Akasic Control Center" live mini console.
  - [x] Questions band with 5 speech bubbles in an arc around the brand mark.
  - [x] Stakes section with "Three islands" illustration and red-cross problem list.
  - [x] One Engine section with segmented toggle and 3 tagged feature cards.
  - [x] The Loop 4-step auto-advancing stepper ("Step 01 of 04").
  - [x] Proof section with honest grouped bars and 4 verification count-up tiles.
  - [x] Choose Your Path (3 cards: WATCH, TRY, CONNECT) and marquee strip.
  - [x] FAQ accordion and deep ink closing band with paper footer.
  - [x] Commit and tag `sp-3`.
- [x] **Step 4: Product App (`#/app`) in LiveEver Shell** (`sp-4`)
  - [x] Top nav in single row with line icons and live status chips.
  - [x] Home view with hero block and 3-step control center card.
  - [x] Connect deck with PostgreSQL, Neo4j, Qdrant cards and "Use sample data" shortcut.
  - [x] Import wizard with schema tree and progress bar.
  - [x] Ask query console with presets, results grid, and "How it ran" ALQP operator tree.
  - [x] Data browser and Compare view with stage waterfalls and RTT sensitivity slider.
  - [x] Commit and tag `sp-4`.
- [x] **Step 5: Presenter Demo Studio Restyle** (`sp-5`)
  - [x] Restyle full-screen Demo Studio into paper theme.
  - [x] 17-command catalog, 2-min & 8-min tours, 3-card latency comparison, crash panel, and reset in <10s.
  - [x] Hotkeys (`D`, `P`, `E`, `R`, `Esc`, `N`) and presentation mode.
  - [x] Commit and tag `sp-5`.
- [x] **Step 6: Visual QA, Verification and Release** (`sp-6` / `v2.2-specific`)
  - [x] Side-by-side visual check against Reference A screenshots.
  - [x] Copy pass against Rule R3 (no fake metrics, all numbers provenance-tagged).
  - [x] Static UI checker and API smoke tests GREEN.
  - [x] CDP walkthrough generating `docs/figures/screens/sp_after/` (0 console errors, 0 uncaught exceptions).
  - [x] 10x tour soak test to `docs/evidence/sp_soak.log` (10/10 iterations pass, 0 orphans).
  - [x] Clean clone verification check cleanly passed.
  - [x] Update README, DEMO.md, DEMO_QA.md, DEMO_RUNBOOK.md.
  - [x] Commit and tag `sp-6` and `v2.2-specific`.

---

## 2. Metric Provenance Register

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
