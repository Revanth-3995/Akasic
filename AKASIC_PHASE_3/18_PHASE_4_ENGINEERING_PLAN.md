# 18 — Phase 4 Engineering Plan

## Recommended Next Workstreams

1. **Frontend Database Studio & Telemetry Visualization:**
   - Surface the Phase 3 genuine telemetry (`rows_scanned`, `used_secondary_index`, `graph_nodes_visited`, `graph_edges_traversed`, `hnsw_nodes_visited`, `buffer_hits`, `buffer_misses`), `TxnState` transitions, and `EXPLAIN ANALYZE` stage timelines in an interactive studio UI.
2. **ALQP Adaptive Probe Gating & Cold-Start Warmup:**
   - Implement selective ECQO probe gating to reduce planner regret and pre-warm Numba JIT kernels (`_intersect_two_sorted_njit`) at startup so small-graph WCO joins avoid cold-JIT spikes (`507.285 ms`).
3. **Extended Paged Storage & Checkpointing:**
   - Extend 8 KB `BufferManager` page backing to string heaps and periodic fuzzy checkpoints to bound WAL replay length.
4. **Additional SQL Completeness:**
   - Add `IN` / `EXISTS` subqueries and multi-column composite indexes if required by workloads.
