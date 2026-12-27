# 08 — Multi-Segment and Cache Design

- **Multi-Segment Proportional Sampling:** `AdaptiveProberV2.probe()` collects active `(HNSWIndex, size)` pairs from both `vector_tree.memtable` and all `vector_tree.segments`, allocates sample budgets proportionally, and interleaves candidate offsets so progressive batches reflect all segments.
- **Query-, Snapshot-, and Generation-Aware Cache:** Bounded `OrderedDict` LRU (`max_entries=512`) keyed by `(db_id, table_name, index_name, predicate_fp, quantized_query_sig, snapshot_ts, generation)`.
- **Invalidation & Isolation:** `bridge.py` increments `_data_generation` and calls `alqp_v2.prober.invalidate()` on `COMMIT`; explicit uncommitted transactions (`reader_txn_id != 0`) bypass the shared cache so transaction-local writes never leak.
