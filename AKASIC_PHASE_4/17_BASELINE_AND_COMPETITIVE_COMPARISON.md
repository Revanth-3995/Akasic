# 17 — Baseline and Competitive Comparison

- **Internal Baselines:** Evaluated against exact brute-force (`B2_always_A`), HNSW (`B3_always_B`), 2-hop adaptive (`B4_always_C`), static 5% rule (`B1_static_5pct`), `CostModel v1` (`B5`), and `ALQP v1` (`B7`).
- **Literature Positioning:** Shares Qdrant's dynamic switch between payload-filtered exact scan (Strategy A) and filterable HNSW (Strategies B/C), pgvector-style adaptive stopping (`DeclarativeRecallPredictor`), and Bao/Lero-inspired cost-sensitive fallback to a classical analytical cost model.
- **External System Note:** Live PostgreSQL/pgvector and Qdrant servers were not installed in this Windows laptop environment; no fabricated external latency numbers are reported.
