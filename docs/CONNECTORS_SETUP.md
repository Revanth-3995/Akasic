# External Connectors & Local Real-Stack Setup (`PostgreSQL + Neo4j + Qdrant`)

Akasic-Hybrid supports connecting to external **PostgreSQL**, **Neo4j**, and **Qdrant** instances (and optionally provisioning a self-contained portable local stack with zero Windows Administrator privileges).

## 1. Non-Conflicting Localhost Ports
| Service | Version | Binary Location (`git-ignored`) | Local Endpoint |
|---|---|---|---|
| **PostgreSQL** | 17.4 | `data/real_stack/tools/pgsql/` | `127.0.0.1:15432` (`db=akasic_demo`, `user=postgres`) |
| **Neo4j Community** | 5.26.0 (Temurin JDK 21) | `data/real_stack/tools/neo4j/` | `bolt://127.0.0.1:17687` (`auth=None` local loopback) |
| **Qdrant** | 1.20.2 | `data/real_stack/tools/qdrant/` | `127.0.0.1:16333` (HTTP), `16334` (gRPC) |

## 2. CLI Commands (`run.py real-stack`)
```powershell
# Download & initialize portable PostgreSQL, JDK 21, Neo4j, and Qdrant into data/real_stack/
.\.venv\Scripts\python.exe run.py real-stack install

# Start servers (or 'serve' for foreground supervisor)
.\.venv\Scripts\python.exe run.py real-stack start

# Check driver connectivity & object counts across all 3 servers
.\.venv\Scripts\python.exe run.py real-stack status

# Seed / reset identical deterministic demo dataset (seed=42) across all 3 servers
.\.venv\Scripts\python.exe run.py real-stack seed

# Inspect server logs or stop all 3 servers cleanly
.\.venv\Scripts\python.exe run.py real-stack logs --lines 30
.\.venv\Scripts\python.exe run.py real-stack stop
```

## 3. Credential Safety & Isolation
- Custom connection profiles created in **Workspace Mode** are stored exclusively in **`config/connections.local.json`** (listed in `.gitignore`, never committed to git).
- Secrets (`password`, `api_key`) are masked as `********` on every API response (`GET /api/connectors`, `POST /api/connectors`) and password inputs in the UI.
- Workspace imports write into **`data/workspace_db/`**, isolated from `data/demo_db/` and `data/demo_pristine/`.
