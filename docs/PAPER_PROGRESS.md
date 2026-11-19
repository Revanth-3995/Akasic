# Akasic-Hybrid Paper Source Generation Progress

**Status**: In Progress  
**Started**: 2026-11-19 22:33 IST  

---

## Task Checklist

- [x] **Step 1: Harvest**
  - [x] Codebase LOC analysis per module
  - [x] Test counts and coverage verification
  - [x] Hyperparameters and configuration constants inventory
  - [x] Figures catalog with file paths and descriptions
  - [x] Raw benchmark numbers audit
  - [x] Proposal vs implementation deviations analysis
  - [x] Compile `docs/paper_notes/harvest.md`
- [x] **Step 2: Evidence Gaps**
  - [x] Evaluate reviewer demand and select feasible gap experiments
  - [x] Write and run gap benchmark scripts in `benchmarks/`
  - [x] Save raw outputs to `results/`
  - [x] Log Evidence Ledger
- [x] **Step 3: Write `docs/PAPER_SOURCE.md`**
  - [x] Section 0: Paper Metadata
  - [x] Section 1: Introduction (Motivation, running example, figure 1 plan)
  - [x] Section 2: Background and Preliminaries
  - [x] Section 3: Problem Formulation & Hypotheses (RQ1-RQ5)
  - [x] Section 4: Related Work & Comparison Table
  - [x] Section 5: System Design (Tripartite substrate, WCO, HNSW-LSM, WAL, Buffer Manager, Algorithms)
  - [x] Section 6: Adaptive Learned Query Planner (Cost model, ECQO, GBDT, Declarative recall, Pseudocode)
  - [x] Section 7: Unified Query Language and API
  - [x] Section 8: Application and Schema (EV Fleet / Smart Grid, 3NF/BCNF, Spatial-Temporal)
  - [x] Section 9: Implementation Details & LOC Breakdown
  - [x] Section 10: Experimental Setup (Hardware, datasets, metrics)
  - [x] Section 11: Results (RQ1-RQ5, ablations, negative regimes)
  - [x] Section 12: Discussion & Practical Guidance
  - [x] Section 13: Threats to Validity
  - [x] Section 14: Limitations & Future Work
  - [x] Section 15: Conclusion
  - [x] Section 16: References
  - [x] Appendices A through N
- [x] **Step 4: Self-Check, Verification & Release**
  - [x] Source tag validation (`[src: ...]`) (80 verified citations)
  - [x] Word count verification (19,600 words, within 12,000 - 20,000 target range)
  - [x] Git commit and tag `paper-source`
