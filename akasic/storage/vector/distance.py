"""
Vector Distance Metrics for Akasic-Hybrid.

Implements:
- Euclidean Distance (L2) and Squared L2
- Inner Product (Negative IP for min-heap distance ranking)
- Cosine Distance: 1.0 - (u . v) / (||u|| * ||v||)
With Numba JIT acceleration and automatic NumPy fallback.
"""

import numpy as np

try:
    from numba import njit
    NUMBA_AVAILABLE = True
except ImportError:
    NUMBA_AVAILABLE = False
    def njit(*args, **kwargs):
        if len(args) == 1 and callable(args[0]) and not kwargs:
            return args[0]
        def dec(f):
            return f
        return dec


@njit(fastmath=True)
def l2_distance_squared_numba(u: np.ndarray, v: np.ndarray) -> float:
    diff_sum = 0.0
    for i in range(len(u)):
        d = u[i] - v[i]
        diff_sum += d * d
    return diff_sum


@njit(fastmath=True)
def inner_product_numba(u: np.ndarray, v: np.ndarray) -> float:
    ip = 0.0
    for i in range(len(u)):
        ip += u[i] * v[i]
    return -ip  # Return negative so smaller is closer (min-distance metric)


@njit(fastmath=True)
def cosine_distance_numba(u: np.ndarray, v: np.ndarray) -> float:
    dot = 0.0
    norm_u = 0.0
    norm_v = 0.0
    for i in range(len(u)):
        dot += u[i] * v[i]
        norm_u += u[i] * u[i]
        norm_v += v[i] * v[i]
    if norm_u <= 1e-12 or norm_v <= 1e-12:
        return 1.0
    cos_sim = dot / (np.sqrt(norm_u) * np.sqrt(norm_v))
    # Clamp to [-1.0, 1.0] to prevent precision drift
    if cos_sim > 1.0:
        cos_sim = 1.0
    elif cos_sim < -1.0:
        cos_sim = -1.0
    return 1.0 - cos_sim


def compute_distance(u: np.ndarray, v: np.ndarray, metric: str = "cosine") -> float:
    """Compute distance between vector u and vector v under specified metric."""
    m = metric.lower()
    if NUMBA_AVAILABLE:
        try:
            if m == "l2":
                return float(np.sqrt(l2_distance_squared_numba(u, v)))
            elif m in ("sq_l2", "l2_sq"):
                return float(l2_distance_squared_numba(u, v))
            elif m == "ip":
                return float(inner_product_numba(u, v))
            elif m == "cosine":
                return float(cosine_distance_numba(u, v))
        except Exception:
            pass

    # NumPy Fallback
    if m == "l2":
        return float(np.linalg.norm(u - v))
    elif m in ("sq_l2", "l2_sq"):
        diff = u - v
        return float(np.dot(diff, diff))
    elif m == "ip":
        return -float(np.dot(u, v))
    elif m == "cosine":
        norm_u = np.linalg.norm(u)
        norm_v = np.linalg.norm(v)
        if norm_u <= 1e-12 or norm_v <= 1e-12:
            return 1.0
        cos_sim = np.dot(u, v) / (norm_u * norm_v)
        return float(1.0 - np.clip(cos_sim, -1.0, 1.0))
    else:
        raise ValueError(f"Unknown metric: {metric}")


def batch_compute_distance(query: np.ndarray, matrix: np.ndarray, metric: str = "cosine") -> np.ndarray:
    """Compute distance between query vector and matrix of vectors (N x D)."""
    m = metric.lower()
    if m == "l2":
        diff = matrix - query
        return np.linalg.norm(diff, axis=1)
    elif m in ("sq_l2", "l2_sq"):
        diff = matrix - query
        return np.sum(diff * diff, axis=1)
    elif m == "ip":
        return -np.dot(matrix, query)
    elif m == "cosine":
        q_norm = np.linalg.norm(query)
        m_norms = np.linalg.norm(matrix, axis=1)
        denom = m_norms * q_norm
        denom[denom <= 1e-12] = 1.0
        sim = np.dot(matrix, query) / denom
        return 1.0 - np.clip(sim, -1.0, 1.0)
    else:
        raise ValueError(f"Unknown metric: {metric}")

