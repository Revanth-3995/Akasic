# Akasic-Hybrid UI Audit & Fake-Data Purge (Step 0.3 & R7)

Audit of existing frontend files (`web/index.html`, `web/app.js`, `web/charts.js`) prior to the Step 3 console rebuild (`web_legacy/` archival and clean rebuild in `web/`).

---

## 1. Hard-Coded / Simulated Measurements Found

Every hard-coded number below violates Rule R4 (all displayed numbers must carry a `LIVE`, `CACHED`, `DESIGN`, or `PROJECTION` provenance badge with zero hard-coded JS measurements):

| Location | Hard-Coded Content | Correct Replacement Source | Action |
|---|---|---|---|
| `web/index.html:247`, `L565`, `L1011`, `L1261` | `"0.74 ms"` pipeline / safety latency | Live stopwatch & stage timings from `POST /api/demo/run` | Purge; render live measured ms (`LIVE`) |
| `web/index.html:335`, `web/app.js:763` | `"25.50 ms"`, `"39.2 QPS"`, `"26.81 ms"`, `"7,631 Bytes"` | Live run via `POST /api/demo/run` or cached `results/rq4_unified_vs_decoupled.json` fallback | Purge JS static maps; fetch live/cached with `LIVE`/`CACHED` badge |
| `web/index.html:799,970`, `web/app.js:18-19` | `"95.6%"` / `buffer_hits: 9140`, `buffer_misses: 420` | `GET /api/demo/state` and `GET /api/stats/buffer` | Purge fake initial counters; load live HUD state |
| `web/index.html:800,951`, `web/app.js:17,376` | `"LSN 1482"` | `GET /api/demo/state` (`wal_lsn`) | Purge; poll live LSN (`-` until connected) |
| `web/index.html:1028` | `"Hardware: 8-Core Host • NVMe SSD"` | `results/system_hardware.json` (actual: `10 physical / 12 logical cores`, `15.73 GB RAM`, `Windows 11`) | Purge false `8-Core` label; show real `system_hardware.json` metadata (`CACHED`) |
| `web/index.html:403,439,861,903`, `web/app.js:20,1361` | Static `"Strategy B"` initial pills & `simulateClientExecution()` fake EXPLAIN/table fallback | Real `/api/planner/simulate` + `POST /api/demo/run` + `POST /query`; show explicit error banner if offline | Delete `simulateClientExecution()` completely; never fabricate query output |
| `web/charts.js:385-470` | Inline JS arrays mirroring `gap_alqp_ablation.json`, `rq2`, `rq3`, `rq4`, `rq5`, `ablation_wco` | `fetch("/results/<file>.json")` directly on Benchmarks load | Replace static arrays with live fetch from `/results/*` + recomputed captions (`CACHED`) |
| `web/app.js:118` | `"while meeting user SLA"` | Verified target recall check against `results/rq5_declarative_recall.json` | Purge `"SLA"` and `"CI"` wording across UI |

---

## 2. Benchmark Claim Corrections (Recomputed from Raw `results/`)

During audit against raw files in `results/`:
- **RQ2 (`results/rq2_ecqo_microprobe.csv`)**: Median $q$-error across all 60 runs is **2.30** (mean $237.71$ due to zero-hit tails on small probe budget $m=8$, $m=16$; best $m=32$ mean is $3.02$). Any claim of `"q-error < 1.3"` is unsupported and MUST be removed.
- **RQ1 (`results/rq1_alqp_comparison.csv` & `results/gap_alqp_ablation.json`)**: Across all 48 queries: static 5% rule median regret is `1.79x` (mean `3.78x`, p95 `3.60x`, max `94.97x`), full ALQP median regret is `1.34x` (mean `3.68x`, p95 `2.54x`, max `95.16x`), while cost-model-only ablation achieves median `1.10x` (mean `3.06x`, p95 `1.33x`). Do not claim ALQP "eliminates" all regret or universally outperforms its ablations; state honestly where probe overhead hurts vs where ALQP beats static cutoffs.

---

## 3. LaTeX Leaks & Visual Policy Violations

- `web/index.html` and `web/app.js`: checked `\\(` and `\\text` -> 0 remaining after earlier cleanup; ensure zero LaTeX leaks in rebuilt `web/`.
- White PNG audit: ensure NO `<img src="...png">` diagrams remain on dark surfaces (Overview and Schema must use native dark-themed interactive SVG/DOM views).

---

## 4. Personal & Course Identifier Audit (R7 Scrub Target)

Grep hits found in `web/`:
- `web/index.html:93`: `<strong>Dept. of CSE</strong> • CORE-DBMS`
- `web/index.html:94`: `Team: Akasic-Hybrid Contributors`
- `web/app.js:4`: Header comment listing institution, course code, and team names.
- *Action*: Rebuilt `web/` omits all personal, course, institution, roll number, and academic labels cleanly (footer displays only `Akasic-Hybrid` + version). Full-repo identity scrub runs cleanly in the final pass (`v1.5-clean`).
