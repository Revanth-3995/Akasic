# 08 — Disconnected Component Integration Plan

| Component | Classification | Integration Proposal (Phase 3) |
|---|---|---|
| `BufferManager` (`pool.py`) | **C. Standalone Research** | **Phase 3A:** Back `ColumnChunk` `float32` vector/column arrays with `BufferManager.pin_page()`/`get_float32_view()` during scans; keeps `hit_rate` genuine (`0.0` until wired). Medium risk; requires page-aligned chunking. |
| `LeapfrogTriejoin` (`wco_join/leapfrog.py`) | **C. Standalone Research** | **Phase 3B:** Optimize Python overhead with Numba-compiled sorted array intersection (currently ~20x slower than Naive), then route cyclic `MATCH` triangle queries from `bridge.py` to `find_triangles_wco`. |
| `DeclarativeRecallPredictor` early-stopping (`predictor.py:50-83`) | **F. Incomplete Integration** | **Phase 3A (Low Risk):** Pass `recall_predictor` + `target_recall` into `HNSWIndex._search_layer()` to check `should_terminate()` at `compute_next_check_interval()` steps. |
| `operators/engine.py`, `sip.py`, `factorized/tree.py` | **D. Experimental / Reference** | **Phase 3C:** Either adopt `SIPContext` bitset passing in `_execute_joins` -> `strategy_runners` or keep clearly scoped as reference volcano-style operators. |
| `extensions/quantization/` | **F. Incomplete (0 bytes)** | Post-exam: implement scalar/int8 quantization for HNSW memory reduction. |
