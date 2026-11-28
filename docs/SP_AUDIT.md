# Akasic-Hybrid Pixel-Specific Screen Audit & Migration Map

**Milestone**: v2.2-specific Pixel-Specific Redesign  
**Date**: November 2026  
**Input Reference A**: LiveEver (`https://google-account-migration.onrender.com/`)  
**Input Reference B**: Namma Mentors (`https://nammamentors.com/`)  

---

## 1. Web Inventory & Screen Mapping

| Current Surface (`web/`) | Current Route / Anchor | Current Structure | New Restyled Surface & Pattern |
| :--- | :--- | :--- | :--- |
| **Landing Hero** | `#/` (`#route-landing`) | Centered hero title, CTA buttons, dark/blue accents | **LiveEver Hero Layout**: Left huge serif H1 ("Your data is connected. Your *databases* aren't."), tight leading, calm tension subhead; Right LiveEver-style "Akasic Control Center" card with live query execution widget and rotating Borromean brand mark. |
| **Problem Statement** | `#/` (`#usual-way`) | Problem strip with 3 cards | **Namma Mentors Stakes Section**: Left "Three islands" line illustration; Right red-cross problem list with `DESIGN` provenance chips and tension subhead. |
| **Visitor Concerns** | *(New section)* | None | **Namma Mentors Questions Band**: 5 speech bubbles popping in around central Borromean mark asking core architectural questions. |
| **Feature Deep Dive** | `#/` (`#features`) | 5 static cards | **"One Engine" Morphing Section**: Interactive segmented toggle `[The usual way \| With Akasic]` morphing 3 silos into 1 engine, with 3 tagged cards (ONE QUERY, SMART PLANNER, ONE LOG). |
| **Workflow Explanation**| `#/` (`#how-it-works`)| 3-step timeline | **The Loop Stepper**: Eyebrow `★ HOW IT WORKS`, headline *"One loop. Four steps. Your answer."* with `"Step 01 of 04"` auto-advancing stepper and live mini-visuals. |
| **Benchmarks & Proof** | `#/` (`#benchmarks`) | Light blue grouped bar chart | **Proof Section (Honest Measurements)**: Paper-styled SVG grouped bars for 5 queries with "Show simulation" toggle, transparent "Where it is not faster" disclosure, and 4 count-up verification tiles. |
| **Navigation & CTA** | `#/` (`#cta`) | Generic SaaS band | **Choose Your Path**: 3 plan-style cards (WATCH [2 MIN], TRY [RECOMMENDED], CONNECT [LOCAL SERVERS]) and marquee text strip. |
| **FAQ & Footer** | `#/` (`#faq`, `footer`) | Basic accordion and footer | **Editorial FAQ & Ink Closing Band**: Serif H2 on `#17191d` ink band, serene paper footer with research prototype disclaimer and link columns. |
| **Product App Shell** | `#/app` (`#route-app`) | Two-column sidebar + main content | **LiveEver Single-Row Nav Shell**: Sticky top navigation with line icons (Home, Connect, Data, Ask, Compare, History, Help, About) and live status chips (`ENGINE LIVE`, `REAL STACK OFF/ON`). |
| **App Home Dashboard** | `#/app` | Basic connect overview | **LiveEver Control Center Home**: Left hero block (*"Connect once. Ask anything."*); Right 3-step control center card with rounded-square line icons, hairline dividers, link-chain/arrow icons, and animated DONE checks. |
| **App Connect Sources** | `#/app` (`#app-pane-connect`) | 3 cards (PG, Neo4j, Qdrant) | **Paper Connector Deck**: Refined paper cards with status chips (NOT CONNECTED, CONNECTED, UNREACHABLE), masked credentials, generic line icons, and "Use sample data" button. |
| **App Map & Import** | `#/app` (`#app-pane-connect`) | Import tree & progress bar | **Introspected Schema Tree**: Clean paper-themed tree with entity mappings, dry run plan, and WAL-logged batch import progress bar. |
| **App Query Console** | `#/app` (`#app-pane-query`) | SQL textarea & table | **Ask Studio**: Editor + plain-English presets, results table with mono numerics, and "How it ran" ALQP operator execution tree with A/B/C strategy chips. |
| **App Data Browser** | `#/app` (`#app-pane-data`) | Schema cards | **Data Explorer**: Schema cards for columnar tables, CSR graph adjacency, and HNSW-LSM vectors. |
| **App Performance Compare** | `#/app` (`#app-pane-compare`)| 3 latency cards | **Compare Lanes**: Head-to-head lanes, stage waterfalls, RTT projection slider, and honest speedup analysis. |
| **Presenter Demo Studio** | `#/demo` or Hotkey `D` | Overlay modal | **Paper Demo Studio**: Restyled into warm paper language with 17-command catalog, 2-min & 8-min tours, 3-card latency stopwatches, live OS crash test (`os._exit(1)`), <10s reset, and presenter notes drawer (`N`). |

---

## 2. Before Screenshots Inventory

Stored in `docs/figures/screens/sp_before/`:
1. `01_landing_hero.png` (99,859 bytes)
2. `02_landing_benchmarks.png` (99,757 bytes)
3. `03_app_onboarding_stepper.png` (74,989 bytes)
4. `04_app_query_workspace.png` (50,459 bytes)
5. `05_app_data_browser.png` (93,021 bytes)
6. `06_demo_presenter_studio.png` (202,033 bytes)
