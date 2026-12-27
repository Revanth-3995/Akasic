# 02 — Independent Defect Reproduction (Before & After)

Reproduction script: [reproduce_5_defects.py](file:///c:/Users/REVANTH%20VISHNU%20REDDY/Desktop/Akasic/AKASIC_PHASE_3_5/diagnostics/reproduce_5_defects.py)  
Before snapshot: [reproduce_5_defects_before.json](file:///c:/Users/REVANTH%20VISHNU%20REDDY/Desktop/Akasic/AKASIC_PHASE_3_5/baseline/reproduce_5_defects_before.json)  
After snapshot: [reproduce_5_defects_after.json](file:///c:/Users/REVANTH%20VISHNU%20REDDY/Desktop/Akasic/AKASIC_PHASE_3_5/evidence/reproduce_5_defects_after.json)

| Defect | Before (Phase 3) | After (Phase 3.5) |
|---|---|---|
| **1. Snapshot Isolation** | `first=[{'bal': 100}]`, `second=[{'bal': 999}]` (`reproduced: true`) | `first=[{'bal': 100}]`, `second=[{'bal': 100}]` (`reproduced: false`) |
| **2. Graph Dirty Read** | `before=[]`, `during=[{'y.id': 1, 'id': 1}]`, `after=[]` (`reproduced: true`) | `before=[]`, `during=[]`, `after=[]` (`reproduced: false`) |
| **3. Graph Ref Integrity** | `rows=[{'edge_id': 1, 'src': 3, 'dst': 99}]` (`reproduced: true`) | `ValueError("Graph referential integrity violation on 'LINK': dst entity acct.id=99 does not exist or is not visible.")` (`reproduced: false`) |
| **4. SQL NULL & 3VL** | `ids=[2, 3, 5]` vs expected `[2, 3]` (`reproduced: true`) | `ids=[2, 3]` (`reproduced: false`) |
| **5. Numba Fallback** | `TypeError('njit.<locals>.dec() takes 1 positional argument but 2 were given')` (`reproduced: true`) | `loaded=True`, `result=[2, 3]` (`reproduced: false`) |
