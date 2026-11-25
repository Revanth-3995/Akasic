# Akasic-Hybrid Build Progress & Status Tracker

Maintained continuously across Part 1 (Demo Console) and Part 2 (Real Connectors & Real Conventional Stack).

## Part 1: Demo-Ready Console
- [x] **Step 0 (`demo-0`)**: Recon (`docs/DEMO_RECON.md`), UI Audit (`docs/UI_AUDIT.md`), Engine Bug Fixes & Brute-Force Verification, Pristine Demo Snapshot (`data/demo_pristine/`).
- [x] **Step 1 (`demo-1`)**: Conventional Stack Simulator (`akasic/demo/conventional.py`) + Orchestration API (`/api/demo/*`, `/api/planner/simulate`).
- [x] **Step 2 (`demo-2`)**: ~16 Verified Demo Catalog Commands across all categories.
- [x] **Step 3 (`demo-3`)**: New Console Design System & App Shell (`web/`, old UI archived to `web_legacy/`).
- [x] **Step 4 (`demo-4`)**: Demo Mode "Command Studio" + Lean Secondary Views (Native Dark SVGs, Road Map, Benchmarks, Verification, Schema).
- [x] **Step 5 (`demo-5`, `v1.3-demo`)**: Pre-flight Warmup, Reset <10s, Offline Audit, Soak Test (10x guided tour), Fresh Clone Test.

## Part 2: Real Connectors & Real Conventional Stack
- [x] **Step 6 (`conn-0`)**: Environment Recon (`docs/CONNECTORS_RECON.md`) & Local Stack Scripts (`scripts/real_stack.py`).
- [ ] **Step 7 (`conn-1`)**: Connector Framework (`akasic/connectors/` + `/api/connectors/*`).
- [ ] **Step 8 (`conn-2`)**: Import Wizard into Unified Engine (`/api/import/*`).
- [ ] **Step 9 (`conn-3`)**: Seed Real Stack (PostgreSQL + Neo4j + Vector DB).
- [ ] **Step 10 (`conn-4`)**: Real Recipes, Live Three-Way Head-to-Head, Real Crash Test.
- [ ] **Step 11 (`conn-5`)**: Workspace UI (Connections, Introspection, Import Wizard) + Demo Mode Real Toggle.
- [ ] **Step 12 (`conn-6`, `v1.4-connectors`)**: Real Stack Soak, Real Stack Benchmark (`results/rq4_real_stack.*`), Final Docs (`DEMO.md`, `DEMO_QA.md`, `DEMO_RUNBOOK.md`, `CONNECTORS_SETUP.md`, `README.md`).

## Final Identity Scrub
- [ ] **Identity Scrub Pass (`v1.5-clean`)**: Full repo grep & scrub (`docs/evidence/identity_scrub.log`), `web_legacy/` cleanup, test + verify green.
