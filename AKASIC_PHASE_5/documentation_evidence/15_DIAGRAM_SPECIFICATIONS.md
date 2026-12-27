# 15 — Diagram Specifications (Verified Implementation)

## 1. Transaction State Machine (`akasic/storage/txn/mvcc.py`)
```mermaid
stateDiagram-v2
    [*] --> ACTIVE: begin()
    ACTIVE --> VALIDATING: validate_commit() / commit()
    ACTIVE --> ABORTING: abort() / ROLLBACK
    VALIDATING --> COMMITTING: write_set & ref_set ok
    VALIDATING --> ABORTING: WriteConflictError
    COMMITTING --> COMMITTED: WAL + publish_txn()
    ABORTING --> ABORTED: undo + abort_txn()
```

## 2. ALQP 2.0 Decision Flow (`akasic/planner/alqp_v2/`)
```mermaid
flowchart TD
    Q[Hybrid Query + Candidate Set] --> Cache{Cache Hit?}
    Cache -- Yes --> CM[ScaleAwareCostModel]
    Cache -- No --> Gate{EVOI / Margin Gate?}
    Gate -- Skip --> CM
    Gate -- Probe --> Prog[Multi-Segment Progressive Probe 8..64]
    Prog --> CM
    CM --> Router[CostSensitiveRouter / EmpiricalRouter]
    Router --> Guard{Confidence & OOD Check}
    Guard -- Pass --> Exec[Execute A, B, or C]
    Guard -- Fallback --> Exec
```
