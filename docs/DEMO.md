# Akasic-Hybrid: Live Console Walkthrough & Presentation Script

**Console URL**: `http://127.0.0.1:8000` (`python run.py demo`)  
**Design Theme**: Editorial Paper Edition (LiveEver warm beige `#ecebe2` + Namma Mentors tension structure)  
**Surfaces**:
- **Landing Page (`#/`)**: Product overview, LiveEver hero with live mini console, Namma Mentors questions band, stakes problem breakdown, morphing engine toggle, 4-step loop stepper, and honest proof chart.
- **Product Workspace (`#/app`)**: LiveEver single-row navigation (Home, Connect, Import, Data, Ask, Compare, History, Help, About) with PostgreSQL / Neo4j / Qdrant + sample data shortcut, Data Browser, and Ask query console.
- **Presenter Demo Studio (`#/demo` or Hotkey `D`)**: 17 catalog commands, 2-min & 8-min tours, 3-stopwatch head-to-head, live crash recovery, and <10s pristine reset.

---

## Preparation
1. (Optional for Real 3-Way Stack) Start local PostgreSQL 17.4, Neo4j 5.26, and Qdrant 1.20:
   ```powershell
   .\.venv\Scripts\python.exe run.py real-stack start
   .\.venv\Scripts\python.exe run.py real-stack status
   ```
2. Start the Akasic-Hybrid Console:
   ```powershell
   .\.venv\Scripts\python.exe run.py demo
   ```
3. Open `http://127.0.0.1:8000`. Press `D` to open the **Presenter Demo Studio**, `P` for **Presentation Mode** (`>=18px` font scale), `N` for **Presenter Notes**, or `Esc` to close.

---

## Recommended Demo Flow (5–8 Minutes)

### 1. Connected Systems & Flagship 3-Model Join (`Command Studio`)
- Verify the **Connected Systems** card shows Akasic-Hybrid (`READY`), SQLite (`FILE`), Graph Worker (`PID`), Vector Worker (`PID`), and `PG+Neo4j+Qdrant (Real)` (`LIVE`).
- Switch **Baseline** selector to **`3-Way Head-to-Head`** and click **Execute Head-to-Head** on *Flagship 3-Model Predictive Safety Join*.
- Highlight the 3 live stopwatches:
  - **Akasic-Hybrid (1 Engine)**: single-digit milliseconds, `0` wire bytes, `0` IPC hops, exact `5/5 TOP-K IDS MATCH`.
  - **Simulated Conventional Stack**: SQLite + separate TCP graph & vector worker processes (`3,950` bytes, `2` hops).
  - **Real PG + Neo4j + Qdrant**: hundreds of milliseconds over separate database TCP/Bolt/HTTP sockets (`2,281` bytes, `4` hops).
- Drag the **Network RTT Projection** slider right (`PROJECTION` badge) to model cross-AZ multi-hop latency accumulation while Akasic stays flat (`0` hops).

### 2. Unhappy Middle & ALQP Adaptive Routing
- Click **`Regime A (~1%)`**, **`Regime B (~60%)`**, and **`Regime C (GLS Trap)`** directly in Command Studio.
- Switch to the **How It Ran (ALQP & EXPLAIN)** tab to show measured `sigma_g`, estimated `sigma_l_hat` from the ECQO online micro-prober, `GLS`, `ef_search`, and selected strategy (`A`, `B`, or `C`).
- Open **ALQP Planner Lab** (`left rail`) to show the 48-regime `rq1_alqp_comparison.csv` matrix (`CACHED`) alongside live `/api/planner/simulate` GBDT inference (`LIVE`).

### 3. Honest Baselines (`RELATIONAL` vs `HYBRID`)
- Select **Columnar Filter Scan** (`rel_low_battery`): point out transparently that SQLite's compiled C scan runs faster than Python/Numba on tiny `N=300` single-table filters — Akasic wins specifically when crossing relational + graph + vector boundaries and guaranteeing unified ACID recovery.

### 4. Real OS Process Crash (`os._exit(1)`) & Single-WAL Atomicity
- In Command Studio's **Live OS Crash Durability Test**, select **`Crash Simulated Stack`** or **`Crash Real PG+Neo4j+Qdrant`**, then click **Kill Both Mid-Write (`os._exit(1)`)**.
- Check the **Crash History** tab:
  - **Akasic-Hybrid**: CRC32 WAL discards uncommitted multi-store writes -> `0` orphan rows/edges.
  - **Decoupled Stack (Simulated or Real PG+Neo4j+Qdrant)**: PostgreSQL/SQLite commits 1 vehicle row before crashing prior to Graph/Vector writes -> `1` orphan cross-store inconsistency (no distributed 2PC/XA coordinator).

### 5. Workspace Mode (Real DB Introspection & WAL-Logged Import)
- Click **Workspace** at the top-left of the rail (`Demo` stays completely isolated).
- Click **Test** and **Introspect** on `Local PostgreSQL 17.4`, `Local Neo4j 5.26`, or `Local Qdrant Vector DB`.
- Select tables/labels/collections -> click **`1. Dry-Run Plan`** -> click **`2. Execute Import`** -> verify exact `MATCH` row/edge/vector counts -> click **`Query Workspace DB`** to query imported tables immediately in Akasic.

### 6. Storage Internals, Road Map & Clean Reset
- Visit **Storage & Crash** (live 8KB buffer frames grid, HNSW-LSM segments & tombstones, `SHOW WAL TAIL 12`, live `COMPACT` / `CHECKPOINT`).
- Press `R` (or click **Reset (R)**) to restore the pristine `data/demo_db/` snapshot in under 10 seconds (`~3.8s` measured).
