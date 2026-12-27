# 12 — Product Reference Research (22 Database & Data Studio Tools)

| # | Product | Direct URL | Key Pattern Observed | Relevance & Adaptation for Akasic |
|---|---|---|---|---|
| 1 | **Neo4j Browser** | https://neo4j.com/docs/browser-manual/current/ | Visual `EXPLAIN`/`PROFILE` operator tree with db hits & rows | Render live ALQP + operator stage tree in Ask Console |
| 2 | **Neo4j Bloom** | https://neo4j.com/product/bloom/ | Proactive search suggestions & hierarchical graph layouts | Parametric multi-model search templates |
| 3 | **Memgraph Lab** | https://memgraph.com/lab | Cypher IntelliSense + Graph Style Script + live stream view | Schema-aware Cypher/SQL autocomplete |
| 4 | **Surrealist (SurrealDB)** | https://surrealdb.com/docs/surrealist | Multi-model schema sidebar + Table/JSON/Graph result toggle | Unified Schema Explorer + result view switcher |
| 5 | **ArangoDB Web UI** | https://docs.arangodb.com/stable/components/web-interface/ | Multi-model AQL editor + collection/graph inspector | Unified Rel/Graph/Vector object inspector |
| 6 | **MongoDB Compass** | https://www.mongodb.com/docs/compass/current/ | Visual schema analyzer + explain plan summary cards | Column distribution & ZoneMap min/max summary |
| 7 | **Supabase Studio** | https://supabase.com/docs/guides/database/overview | Clean Table Editor, instant CSV/JSON export, honest error banners | Honest error reporting & active-result CSV export |
| 8 | **Neon Console** | https://neon.com/docs/get-started-with-neon/query-with-neon-sql-editor | Dedicated `Explain` / `Explain Analyze` buttons beside `Run` | One-click `Explain` button in Ask Console |
| 9 | **PlanetScale Insights** | https://planetscale.com/docs/concepts/query-insights | Production query telemetry ranked by latency & rows read | Historical query telemetry table in History |
| 10 | **ClickHouse Playground** | https://sql.clickhouse.com/ | Monaco editor + 220+ categorized examples + instant charts | Categorized query drawer & inline latency charts |
| 11 | **DuckDB UI** | https://duckdb.org/docs/extensions/ui | Local notebook-cell SQL + instant column profiling | Notebook-style multi-query scratchpad |
| 12 | **MotherDuck** | https://motherduck.com/docs/getting-started/motherduck-quick-tour/ | Column explorer distributions + inline FixIt error hints | Actionable semantic-binder error highlights |
| 13 | **DBeaver** | https://dbeaver.io/docs/wiki/ | ER diagram generator + multi-tab result grids | Live ER diagram view from `/schema` |
| 14 | **DataGrip** | https://www.jetbrains.com/datagrip/features/ | Smart schema-aware completion + graphical explain trees | Column/alias validation hints before execution |
| 15 | **pgAdmin** | https://www.pgadmin.org/docs/pgadmin4/latest/query_tool.html | Graphical Explain with cost/time/buffer badges | Buffer pool & ZoneMap pruning badges |
| 16 | **PEV2 (Postgres Explain)** | https://explain.dalibo.com/ | Color-coded node tree highlighting slowest operator | Highlight bottleneck stage in `plan_stages` |
| 17 | **pganalyze** | https://pganalyze.com/docs/explain | Automated EXPLAIN insights (seq scan, mis-estimates) | Surface GLS trap / strategy reason callouts |
| 18 | **Grafana** | https://grafana.com/docs/grafana/latest/ | Time-series telemetry panels with clear legends & units | Live WAL LSN, QPS, and compaction metrics |
| 19 | **Qdrant Dashboard** | https://qdrant.tech/documentation/web-ui/ | Collection browser with dim, metric, segment & point counts | Live HNSW-LSM segment & tombstone inspector |
| 20 | **Pinecone Console** | https://docs.pinecone.io/guides/get-started/overview | Clean index lifecycle & read/write unit analytics | Vector index parameter (`M`, `ef_c`) display |
| 21 | **Milvus Attu** | https://milvus.io/docs/attu.md | Vector search playground with scalar metadata filters | Interactive vector + filter parameter playground |
| 22 | **Weaviate Explorer** | https://weaviate.io/developers/wcs/tools/explorer | Hybrid semantic + keyword search result inspector | Result provenance showing Rel + Graph + Vec scores |
| 23 | **CockroachDB / TiDB UI** | https://www.cockroachlabs.com/docs/stable/ui-overview | Statement diagnostics & transaction contention view | MVCC active txn & conflict counter |
