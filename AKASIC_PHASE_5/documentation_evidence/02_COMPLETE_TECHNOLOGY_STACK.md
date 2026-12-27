# 02 — Complete Technology Stack

Verified from `AKASIC_PHASE_5/baseline/environment.json` and `pyproject.toml`:

| Layer | Technology | Observed Version | Role in Akasic |
|---|---|---|---|
| **Language** | Python | `3.12.6` (MSC v.1940 64-bit) | Core engine, parser, binder, coordinator, planners |
| **Vectorized Arrays** | NumPy | `2.0.2` | Column chunks, selection bitmasks, zero-copy `BufferManager` views, exact vector scoring |
| **JIT Acceleration** | Numba | `0.68.1` (optional with pure-Python/NumPy fallback) | `@njit` kernels in `leapfrog.py`, `kernels.py`, `distance.py` |
| **ML & Routing** | scikit-learn | `1.9.1` | `DecisionTreeClassifier`, `Ridge` residual models (`router.py`, `router_v2.py`, `empirical.py`) |
| **Web API** | FastAPI + Uvicorn | Installed in `.venv` | REST API & web studio backend (`akasic/api/server/app.py`) |
| **Visualization (Bench)** | Matplotlib | Installed in `.venv` | Scientific benchmark PNG/SVG chart generation |
| **Target Hardware** | Intel x86-64 (12 logical cores, 15.73 GB RAM) | Windows 11 | Single-node CPU-only execution (no GPU or paid APIs required) |
