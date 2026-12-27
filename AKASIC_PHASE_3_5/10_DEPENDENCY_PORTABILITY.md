# 10 — Dependency Portability Report (Phase 3.5)

## 1. Numba `@njit` Fallback Fix

Audit of all `numba`/`njit`/`prange` usages across `akasic/` identified identical broken `@njit` fallback decorators in three modules:
- `akasic/execution/wco_join/leapfrog.py`
- `akasic/storage/relational/kernels.py`
- `akasic/storage/vector/distance.py`

Each fallback previously returned `dec` unconditionally, failing with `TypeError: njit.<locals>.dec() takes 1 positional argument but 2 were given` when used as bare `@njit` (without parentheses). All three were updated to inspect `len(args) == 1 and callable(args[0]) and not kwargs` and return `args[0]` directly for bare `@njit` while returning `dec` for `@njit(...)`.

## 2. Isolated Subprocess Verification

`test_numba_fallback_isolated_subprocess` executes in a clean `subprocess.run` with `sys.modules["numba"] = None`, verifying `_intersect_two_sorted_njit`, `leapfrog_intersect`, `kernels.eval_between`, and `distance.compute_distance` all execute without Numba installed.
