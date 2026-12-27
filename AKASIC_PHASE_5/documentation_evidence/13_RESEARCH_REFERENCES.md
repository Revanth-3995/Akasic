# 13 — Verified Research References

1. **Malkov, Y. A., & Yashunin, D. A. (2018/2020).** *Efficient and Robust Approximate Nearest Neighbor Search Using Hierarchical Navigable Small World Graphs.* IEEE TPAMI, 42(4), 824–836. https://arxiv.org/abs/1603.09320 — Foundation for `HNSWIndex`.
2. **Gollapudi, S., Karia, N., et al. (2023).** *Filtered-DiskANN: Graph Algorithms for Approximate Nearest Neighbor Search with Filters.* WWW 2023 — Motivates predicate-aware graph connectivity under selective filters.
3. **Patel, H., et al. (2024).** *ACORN: Performant and Predicate-Agnostic Search Over Vector Embeddings and Structured Data.* ACM SIGMOD / arXiv:2403.04871 — Motivates `blind_two_hop` and `one_hop_s` (Strategy C).
4. **Zhang, Q., et al. (2023).** *VBASE: Unifying Online Vector Similarity Search and Relational Queries via Relaxed Monotonicity.* USENIX OSDI 2023 — Motivates joint relational-vector execution without rigid upfront `K`.
5. **pgvector (0.8.0).** *Iterative Index Scans for Filtered HNSW.* PostgreSQL Extension Documentation — Motivates selectivity-aware `ef_search` expansion (`ef_eff`).
6. **Qdrant.** *Filterable HNSW & Payload Indexes.* Qdrant Documentation — Motivates cost-based switching between payload-filtered exact scan (Strategy A) and filtered HNSW (Strategies B/C).
7. **Marcus, R., et al. (2019).** *Neo: A Learned Query Optimizer.* PVLDB 12(11) — Early end-to-end RL query optimization.
8. **Marcus, R., et al. (2021).** *Bao: Making Learned Query Optimization Practical.* ACM SIGMOD 2021 — Motivates steering/fallback over a classical optimizer.
9. **Zhu, R., et al. (2023).** *Lero: A Learning-to-Rank Query Optimizer.* PVLDB 16(6) — Motivates cost-sensitive/relative ranking over raw latency regression.
10. **Avnur, R., & Hellerstein, J. M. (2000).** *Eddies: Continuously Adaptive Query Processing.* ACM SIGMOD 2000 — Motivates bounded runtime execution feedback.
