# 04 — Graph Transaction Integrity Report (Phase 3.5)

## 1. Edge MVCC Ownership & Visibility (`akasic/storage/graph/delta.py`, `traversal.py`)

- `DeltaEdge` now carries `owner_txn_id` and `tombstone_txn_id`.
- `EdgeDeltaBuffer` tracks `csr_tombstones: dict[int, tuple[int, int]]` so `DELETE EDGE` works on both dynamic delta edges and edges already compacted into `CSRGraph`.
- `is_edge_visible()`, `out_neighbors()`, `bfs_k_hop()`, `dijkstra_shortest_path()`, `is_connected()`, and `snapshot_csr()` all enforce `(snapshot_ts, reader_txn_id)` visibility.
- `COMMIT` calls `delta.publish_txn(txn.txn_id, commit_ts)`; `ROLLBACK` calls `delta.abort_txn(txn.txn_id)`.
- `MATCH_TRIANGLES` uses non-destructive `delta.snapshot_csr(...)` instead of mutating/baking uncommitted delta edges into `CSRGraph`.

## 2. Graph Referential Integrity (`grammar.py`, `validator.py`, `bridge.py`)

- `CREATE REL TABLE <name> (FROM <src_table> TO <dst_table>, ...)` records `src_table` and `dst_table` in the catalog.
- `INSERT_EDGE` rejects `NULL` endpoints and checks `has_active_key(..., snapshot_ts=snap_ts, reader_txn_id=owner_tid)` on bound node tables—rejecting nonexistent, deleted, or other-session uncommitted nodes while allowing same-transaction node+edge creation.
- `DELETE` and PK `UPDATE` check `has_outgoing_edges` / `has_incoming_edges` and raise a `RESTRICT` `ValueError` if visible incident edges remain.
- Verified by `test_graph_mvcc_and_referential_integrity` (non-contiguous PKs `101, 102, 201, 301`, triangle counts, uncommitted insert/delete, `RESTRICT`).
