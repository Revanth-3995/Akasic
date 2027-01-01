"""
Vectorized Relational Predicate Kernels for Akasic-Hybrid.

Implements SIMD-style batch operations generating boolean selection masks:
- Comparisons: =, !=, <, <=, >, >=
- Ranges: BETWEEN
- Set inclusion: IN
- String prefix: LIKE_PREFIX
- Null checks: IS NULL, IS NOT NULL
- Bitwise logic: AND, OR, NOT, bitcount, indices conversion
Includes Numba JIT acceleration with automatic NumPy fallback.
"""

from collections.abc import Iterable
from typing import Any

import numpy as np

try:
    from numba import njit, prange
    NUMBA_AVAILABLE = True
except ImportError:
    NUMBA_AVAILABLE = False
    # Mock njit decorator if numba is absent
    def njit(*args, **kwargs):
        if len(args) == 1 and callable(args[0]) and not kwargs:
            return args[0]
        def dec(f):
            return f
        return dec
    prange = range


# --- JIT / Vectorized Kernels ---

@njit(fastmath=True)
def _between_numeric_numba(arr: np.ndarray, low: float, high: float) -> np.ndarray:
    n = len(arr)
    out = np.empty(n, dtype=np.bool_)
    for i in prange(n):
        v = arr[i]
        out[i] = (v >= low) and (v <= high)
    return out


@njit(fastmath=True)
def _bit_and_numba(m1: np.ndarray, m2: np.ndarray) -> np.ndarray:
    n = len(m1)
    out = np.empty(n, dtype=np.bool_)
    for i in prange(n):
        out[i] = m1[i] and m2[i]
    return out


@njit(fastmath=True)
def _bit_or_numba(m1: np.ndarray, m2: np.ndarray) -> np.ndarray:
    n = len(m1)
    out = np.empty(n, dtype=np.bool_)
    for i in prange(n):
        out[i] = m1[i] or m2[i]
    return out


@njit(fastmath=True)
def _bit_not_numba(m: np.ndarray) -> np.ndarray:
    n = len(m)
    out = np.empty(n, dtype=np.bool_)
    for i in prange(n):
        out[i] = not m[i]
    return out


# --- High-Level Kernel APIs ---

def eval_equal(column: np.ndarray, val: Any) -> np.ndarray:
    """Evaluate col == val."""
    return column == val


def eval_not_equal(column: np.ndarray, val: Any) -> np.ndarray:
    """Evaluate col != val."""
    return column != val


def eval_lt(column: np.ndarray, val: Any) -> np.ndarray:
    """Evaluate col < val."""
    return column < val


def eval_lte(column: np.ndarray, val: Any) -> np.ndarray:
    """Evaluate col <= val."""
    return column <= val


def eval_gt(column: np.ndarray, val: Any) -> np.ndarray:
    """Evaluate col > val."""
    return column > val


def eval_gte(column: np.ndarray, val: Any) -> np.ndarray:
    """Evaluate col >= val."""
    return column >= val


def eval_between(column: np.ndarray, low: Any, high: Any) -> np.ndarray:
    """Evaluate low <= col <= high."""
    if NUMBA_AVAILABLE and np.issubdtype(column.dtype, np.number):
        try:
            return _between_numeric_numba(column, float(low), float(high))
        except Exception:
            pass
    return (column >= low) & (column <= high)


def eval_in(column: np.ndarray, val_set: Iterable[Any]) -> np.ndarray:
    """Evaluate col in val_set."""
    val_list = list(val_set)
    if len(val_list) == 0:
        return np.zeros(len(column), dtype=np.bool_)
    if np.issubdtype(column.dtype, np.number):
        return np.isin(column, np.array(val_list))
    return np.isin(column, val_list)


def eval_like_prefix(column: np.ndarray, prefix: str) -> np.ndarray:
    """Evaluate string prefix match col.startswith(prefix)."""
    # Vectorized string prefix check
    return np.char.startswith(column.astype(str), prefix)


def eval_is_null(null_bitmap: np.ndarray | None, size: int) -> np.ndarray:
    """Returns boolean mask where True indicates NULL."""
    if null_bitmap is None:
        return np.zeros(size, dtype=np.bool_)
    return null_bitmap.astype(np.bool_)


def eval_is_not_null(null_bitmap: np.ndarray | None, size: int) -> np.ndarray:
    """Returns boolean mask where True indicates NOT NULL."""
    if null_bitmap is None:
        return np.ones(size, dtype=np.bool_)
    return ~null_bitmap.astype(np.bool_)


def eval_predicate(column: np.ndarray, op: str, val: Any, high_val: Any = None) -> np.ndarray:
    """Evaluate a relational predicate operation over a numpy array column."""
    op_upper = op.upper()
    if op_upper in ("=", "=="):
        return eval_equal(column, val)
    elif op_upper in ("!=", "<>"):
        return eval_not_equal(column, val)
    elif op_upper == "<":
        return eval_lt(column, val)
    elif op_upper == "<=":
        return eval_lte(column, val)
    elif op_upper == ">":
        return eval_gt(column, val)
    elif op_upper == ">=":
        return eval_gte(column, val)
    elif op_upper == "BETWEEN":
        return eval_between(column, val, high_val)
    elif op_upper == "IN":
        return eval_in(column, val)
    elif op_upper in ("LIKE", "LIKE_PREFIX"):
        return eval_like_prefix(column, str(val))
    elif op_upper == "IS NULL":
        return column == None
    elif op_upper == "IS NOT NULL":
        return column != None
    else:
        raise ValueError(f"Unsupported predicate operator: {op}")


def bit_and(mask_a: np.ndarray, mask_b: np.ndarray) -> np.ndarray:
    """Logical element-wise AND."""
    if NUMBA_AVAILABLE:
        try:
            return _bit_and_numba(mask_a, mask_b)
        except Exception:
            pass
    return mask_a & mask_b


def bit_or(mask_a: np.ndarray, mask_b: np.ndarray) -> np.ndarray:
    """Logical element-wise OR."""
    if NUMBA_AVAILABLE:
        try:
            return _bit_or_numba(mask_a, mask_b)
        except Exception:
            pass
    return mask_a | mask_b


def bit_not(mask: np.ndarray) -> np.ndarray:
    """Logical element-wise NOT."""
    if NUMBA_AVAILABLE:
        try:
            return _bit_not_numba(mask)
        except Exception:
            pass
    return ~mask


def count_set_bits(mask: np.ndarray) -> int:
    """Count number of True values in mask."""
    return int(np.count_nonzero(mask))


def bitmask_to_indices(mask: np.ndarray) -> np.ndarray:
    """Convert boolean selection mask to int64 array of offsets."""
    return np.flatnonzero(mask)


def indices_to_bitmask(indices: np.ndarray, total_size: int) -> np.ndarray:
    """Convert int array of offsets to boolean selection mask of given size."""
    mask = np.zeros(total_size, dtype=np.bool_)
    if len(indices) > 0:
        mask[indices] = True
    return mask
