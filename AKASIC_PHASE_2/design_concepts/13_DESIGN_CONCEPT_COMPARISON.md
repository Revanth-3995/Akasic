# 13 — Design Concept Comparison

Three standalone interactive HTML/CSS/JS prototypes were created in `AKASIC_PHASE_2/design_concepts/`:

| Dimension | Concept A (`concept_a_refined.html`) | Concept B (`concept_b_studio.html`) | Concept C (`concept_c_intelligence.html`) |
|---|---|---|---|
| **Theme & Identity** | Refined Editorial Paper (`#ecebe2`, `#2f6f4f`) | Dark Developer IDE (`#111418`, `#3fb984`) | Interactive Intelligence Canvas (`#f4f1e8`, `#236647`) |
| **Information Architecture** | Top-tabbed workspace (Ask / Internals / Compare) | 3-pane IDE (Schema Sidebar + Tabbed Editor/Grid + Operator Profiler) | 3-column Analytical Canvas (Regime Sliders + Timeline + Entity Provenance) |
| **Primary Workflow** | Preset/custom hybrid query + live ALQP plan card | Multi-tab SQL/Cypher authoring + schema click-to-query | Interactive $\sigma_g$/$\hat{\sigma}_l$ exploration & 64-bit EID trace |
| **Strengths** | Zero learning curve; preserves Akasic brand | Best for engineers & DBMS examiners inspecting schema/plans | Best for explaining ALQP, GLS, and 3-model unification |
| **Weaknesses** | Less dense for multi-query IDE workflows | Higher visual complexity; departs from paper brand | Less suited for general ad-hoc SQL editing |
| **Backend Compatibility** | 100% compatible today | 95% compatible (uses `/schema`, `/query`, `/explain`) | 90% compatible (uses `telemetry` + `/api/planner/simulate`) |
| **Recommended Synthesis** | **Combine Concept A's editorial paper aesthetic with Concept B's schema sidebar + Concept C's interactive ALQP/provenance panel** for Phase 3. |
