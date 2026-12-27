# 03 — External Research and Literature Review

External research (via `search_web`) informed ALQP 2.0's design across Filtered ANN Search (FANNS), Learned Query Optimization, and Adaptive Query Processing:

1. **Filtered-DiskANN (Gollapudi et al., WWW 2023):** Label-aware graph construction preventing disconnected islands under metadata filters; highlights why pure HNSW degrades under selective filters.
2. **ACORN (Patel et al., SIGMOD / arXiv 2024):** Predicate-agnostic neighbor expansion (`ACORN-1` / `ACORN-γ`) for arbitrary filters; directly motivates Strategy C's 2-hop expansion and when it should/should not be penalized.
3. **VBASE (Zhang et al., OSDI 2023):** Relaxed monotonicity unifying relational predicates and vector search without fixed `K` guesses; informs joint candidate-set + vector cost modeling.
4. **pgvector Iterative Scan (pgvector 0.8.0):** Adaptive graph-traversal loops continuing past initial `ef_search` to prevent post-filter starvation; informs recall-aware search budgeting.
5. **Qdrant Filterable HNSW & Payload Indexes:** Dynamic query planner switching between payload-index brute force (low selectivity) and filterable HNSW (high selectivity); validates Strategy A vs Strategy B/C switching.
6. **HNSW (Malkov & Yashunin, IEEE TPAMI 2018/2020):** Logarithmic hierarchical navigable small-world graph (`O(log N)` upper-layer descent + Layer 0 beam search); underpins `ScaleAwareCostModel`.
7. **Neo (Marcus et al., VLDB 2019), Bao (Marcus et al., SIGMOD 2021), Lero (Zhu et al., VLDB 2023):** Progression from end-to-end RL query planning (brittle) to hint steering (`Bao`) and pairwise/cost-sensitive ranking (`Lero`) with safe fallback to a classical optimizer.
8. **Eddies (Avnur & Hellerstein, SIGMOD 2000) & Progressive Sampling:** Runtime adaptive routing with bounded feedback and progressive sample sizing until confidence stabilizes.
