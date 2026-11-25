# Akasic-Hybrid: Operator Demo Runbook

## 1. Pre-Session Checklist (5 Minutes Before)
1. Confirm Python `.venv` and local packages:
   ```powershell
   .\.venv\Scripts\python.exe --version
   ```
2. Start local real conventional stack (PostgreSQL 17.4, Neo4j 5.26, Qdrant 1.20) cleanly in a dedicated terminal or supervisor:
   ```powershell
   .\.venv\Scripts\python.exe run.py real-stack start
   .\.venv\Scripts\python.exe run.py real-stack status
   ```
   Confirm `"all_ready": true`, `postgres.tables == 9`, `neo4j.nodes == 395`, `neo4j.relationships == 1566`, `qdrant` points (`300`, `180`, `180`). If empty, run:
   ```powershell
   .\.venv\Scripts\python.exe run.py real-stack seed
   ```
3. Launch the Akasic-Hybrid Console:
   ```powershell
   .\.venv\Scripts\python.exe run.py demo
   ```
   Open `http://127.0.0.1:8000` in Chrome/Edge.

## 2. Recovery During Live Presentation
- **Demo DB mutated after maintenance/inserts?** Press `R` or click **Reset (R)** in top bar -> restores pristine snapshot in `~3.8s`.
- **Workspace DB full of test tables?** Switch to `Workspace` -> click **Reset Workspace DB**.
- **PostgreSQL / Neo4j / Qdrant stopped or unreachable?**
  - Command Studio automatically stays functional in `Simulated (SQLite+TCP)` mode (`real` / `three_way` disable gracefully).
  - Re-run `.\.venv\Scripts\python.exe run.py real-stack start` and inspect `.\.venv\Scripts\python.exe run.py real-stack logs`.
- **End-of-session shutdown:**
  - Press `Ctrl+C` in the `run.py demo` terminal.
  - Stop real servers cleanly:
    ```powershell
    .\.venv\Scripts\python.exe run.py real-stack stop
    ```
