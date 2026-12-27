# 14 — Document Discrepancy Register (For Phase 6 Academic Correction)

| Document | Previous Claim | Actual Verified Final Implementation | Recommended Phase 6 Correction |
|---|---|---|---|
| `Akasic_Hybrid_Report (2).docx` | 23 relations & universal BCNF | Arbitrary user schemas; EV workload uses core active tables (`vehicles`, `hubs`, `charging_stations`, `road_nodes`, `road_edges`, `CAN_REACH`) + controlled redundant CSR/hash indexes | Replace 23-relation claim with verified runtime schema & BCNF/controlled-denormalization analysis |
| `DBMS_paper_Revised_final (2).pdf` | `ECQOMicroProber` caches per `(predicate, spatial_cluster)` | ALQP 1.0 cached only by predicate string; ALQP 2.0 (`AdaptiveProberV2`) implements `(db_id, table, index, pred_fp, quantized_query_sig, snapshot_ts, generation)` | Distinguish ALQP 1.0 vs ALQP 2.0 accurately |
| `DBMS_paper_Revised_final (2).pdf` | `GBDTStrategyRouter` uses Gradient Boosted Trees | ALQP 1.0 used depth-5 `DecisionTreeClassifier` on synthetic `N=20000` CostModel v1 labels; Phase 5 added `EmpiricalDecisionRouter` & `ResidualCorrectedCostRouter` | Update model description and report empirical vs synthetic results |
| `Akasic_Hybrid_Report (2).docx` | Blanket ACID / serializability claims | Snapshot Isolation (SI) with `ref_set`, `_commit_lock`, WAL CRC32 recovery; SSI write-skew predicate locking is not implemented | State exact SI + WAL guarantees honestly |
