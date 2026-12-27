# 15 — Telemetry Specification (Phase 3)

## 1. Genuine Measured Telemetry (`bridge.py`, `store.py`)

Phase 3 replaced stubbed/missing counters with measurements recorded directly from live engine components:

| Telemetry Field | Source Component | Meaning |
|---|---|---|
| `rows_scanned` | `RelationalTableStore` (`stats["rows_scanned"]`) | Actual rows inspected during table/index scan |
| `used_secondary_index` | `RelationalTableStore` (`stats["used_index"]`) | Boolean indicating whether `SecondaryHashIndex` served the lookup |
| `graph_nodes_visited` | Graph traversal / `bridge.py` | Actual graph vertices visited during traversal |
| `graph_edges_traversed` | Graph traversal / `bridge.py` | Actual CSR + delta edges traversed |
| `hnsw_nodes_visited` | `HNSWIndex` / `HNSWLSMTree` | Actual HNSW nodes visited during vector search |
| `buffer_hits` | `BufferManager` | Actual `pin_page()` cache hits on 8 KB frames |
| `buffer_misses` | `BufferManager` | Actual `pin_page()` cache misses on 8 KB frames |

---

## 2. Verification

- `tests/test_phase3_engine_completion.py` verified that `SecondaryHashIndex` queries report `used_secondary_index=True` with reduced `rows_scanned`, and that `BufferManager` eviction queries report genuine non-zero `buffer_hits` and `buffer_misses`.
