# 03 — System Architecture

## Module Responsibilities
- **API & Frontend Boundary (`akasic/api/client.py`, `server/app.py`, `cli/repl.py`):** `Connection`, `Session`, `Cursor`, FastAPI server, and CLI all route through `EngineCoordinator`.
- **Parser & Semantic Binder (`akasic/api/parser/grammar.py`, `akasic/api/binder/validator.py`):** Strips SQL comments, performs string-literal-safe clause extraction (`_search_unquoted`), builds recursive-descent Boolean AST (`BoolAnd`, `BoolOr`, `BoolNot`, `BoolPred`), and validates schema/aliases/types/hop bounds.
- **Query Planner (`akasic/planner/`):** Supports `alqp_v1` (`AnalyticalCostModel`, `ECQOMicroProber`, `GBDTStrategyRouter`) and `alqp_v2` (`ScaleAwareCostModel`, `AdaptiveProberV2`, `CostSensitiveRouterV2`, `EmpiricalDecisionRouter`, `ResidualCorrectedCostRouter`, `DeclarativeRecallPredictor`).
- **Execution Operators (`akasic/execution/`):** `run_strategy_a_simd_prefilter`, `run_strategy_b_factorized_join`, `run_strategy_c_adaptive_navigation`, `SIPContext`, and Numba-accelerated `leapfrog_intersect` (`MATCH_TRIANGLES`).
- **Storage & Transactions (`akasic/storage/`):**
  - Relational: `RelationalTableStore` (`ColumnChunk` RAW/RLE, `ZoneMap`, `SecondaryHashIndex`, 8 KB `BufferManager` frames).
  - Graph: `CSRGraph` + `EdgeDeltaBuffer` (`csr_tombstones`, MVCC edge visibility).
  - Vector: `HNSWIndex` + `HNSWLSMTree` + `VectorCompactor` (per-node MVCC metadata).
  - ACID/Recovery: `TransactionManager` (`TxnState`, `ref_set`), `WALManager` (`WALCorruptionError`), `RecoveryManager`.

```mermaid
flowchart TD
    UI[Python API / CLI / FastAPI] --> Parser[HybridParser]
    Parser --> Binder[SemanticBinder]
    Binder --> Bridge[EngineCoordinator]
    Bridge --> Txn[TransactionManager + _commit_lock]
    Bridge --> WAL[WALManager + RecoveryManager]
    Bridge --> Planner[ALQP v1 / ALQP v2 / Empirical]
    Planner --> Exec[Strategies A, B, C + SIP + WCO Leapfrog]
    Exec --> Rel[RelationalTableStore + BufferManager]
    Exec --> Graph[CSRGraph + EdgeDeltaBuffer]
    Exec --> Vec[HNSWLSMTree + HNSWIndex]
```
