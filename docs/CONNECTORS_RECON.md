# Part 2 Connectors & Real Conventional Stack — Environment Recon

## Host Environment
- **OS**: Windows 11 (x64)
- **System Java**: Java 8 (`1.8.0_471`) globally — insufficient for Neo4j 5.x, therefore managed portable Eclipse Temurin JDK 21 is downloaded locally into `data/real_stack/tools/jdk21/`.
- **System Services**: None pre-installed (`PostgreSQL`, `Neo4j`, `Qdrant`, `Docker` absent on host).
- **Available Disk Space**: ~45.2 GB free on `C:`.
- **Available Python Drivers (installed into `.venv`, logged in `docs/evidence/connector_installs.log`)**:
  - `psycopg` + `psycopg-binary` `3.3.9` (PostgreSQL wire protocol driver)
  - `neo4j` `6.4.1` (Neo4j Bolt driver)
  - `qdrant-client` `1.20.0` (Qdrant HTTP/gRPC client)

## Selected Local Server Stack (Self-Contained, Non-Conflicting Localhost Ports)
1. **Relational**: **PostgreSQL 17.4** (EDB Windows x64 portable binaries -> `data/real_stack/tools/pgsql/`), cluster `data/real_stack/pgdata/`, listening strictly on `127.0.0.1:15432` (database `akasic_demo`, user `postgres`, localhost trust auth).
2. **Graph**: **Neo4j Community 5.26.0** (portable zip -> `data/real_stack/tools/neo4j/`) running under portable **Eclipse Temurin JDK 21**, listening strictly on `127.0.0.1:17687` (Bolt) and `127.0.0.1:17474` (HTTP).
3. **Vector**: **Qdrant** (official Windows x86_64 release binary -> `data/real_stack/tools/qdrant/`), storage in `data/real_stack/qdrant_data/`, listening strictly on `127.0.0.1:16333` (HTTP) and `127.0.0.1:16334` (gRPC).

## Security & Privacy Rules
- All managed local servers bind exclusively to `127.0.0.1`.
- Any external connection strings/passwords created in Workspace Mode live strictly inside git-ignored `config/connections.local.json`.
