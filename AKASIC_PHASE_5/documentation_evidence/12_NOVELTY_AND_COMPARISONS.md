# 12 — Research Novelty and System Comparisons

## Strongest Defensible Contributions
1. **Unified Multi-Model MVCC + Referential Dependency Protocol (`ref_set` + `_commit_lock`):** Prevents concurrent FK and graph validation-to-publication races across relational, graph, and vector stores in a single-node Python/NumPy engine.
2. **Cost-Margin / EVOI Probe Gating for Filtered ANN:** Avoids `63.33%–95.83%` of micro-probes when exact pre-filtering or HNSW is clearly dominant, cutting ALQP 1.0 mean regret from `2.8848` to `1.0765` (`B8_cost_v2_gated`) / `1.2846` (`B7_alqp_v2_synth`).
3. **Selectivity-Aware `ef_search` & Progressive Multi-Segment Probing:** Addresses post-filter starvation across HNSW-LSM MemTable + immutable segments.
4. **Honest Empirical vs Analytical Comparison:** Demonstrates empirically on held-out workloads (`N=500..25,000`) when a gated scale-aware analytical model (`10.6778 ms`) outperforms learned tree routing (`12.5741–14.4887 ms`) vs when an empirical tree maximizes recall attainment (`100%`).

## Literature Comparison (Non-Measured External Systems)
Compared conceptually against Qdrant (payload index + filterable HNSW switching), pgvector 0.8.0 (iterative HNSW scan), VBASE (OSDI 2023), ACORN (SIGMOD 2024), and Bao/Lero (learned steering with classical fallback). Live external pgvector/Qdrant servers were not benchmarked in this environment.
