"""
Spatial Positional Encoding and Geo-Pruning for Akasic-Hybrid.

Implements:
- Haversine great-circle distance (km)
- 3D Cartesian unit positional encoding from (lat, lon, alt)
- Spatial bounding-box and zone-map pruning filters
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

EARTH_RADIUS_KM = 6371.0088


def haversine_distance(
    lat1: float | np.ndarray,
    lon1: float | np.ndarray,
    lat2: float | np.ndarray,
    lon2: float | np.ndarray,
) -> float | np.ndarray:
    """
    Calculate the great-circle distance between two points on the Earth (in km).
    Supports scalar floats or vectorized numpy arrays.
    """
    phi1 = np.radians(lat1)
    phi2 = np.radians(lat2)
    delta_phi = np.radians(lat2 - lat1)
    delta_lambda = np.radians(lon2 - lon1)

    a = (
        np.sin(delta_phi / 2.0) ** 2
        + np.cos(phi1) * np.cos(phi2) * np.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * np.arctan2(np.sqrt(a), np.sqrt(1.0 - a))
    return EARTH_RADIUS_KM * c


def lat_lon_to_cartesian_3d(
    lat: float | np.ndarray,
    lon: float | np.ndarray,
    alt_km: float | np.ndarray = 0.0,
) -> np.ndarray:
    """
    Convert (lat, lon, alt) coordinates into normalized 3D Cartesian coordinates (X, Y, Z).
    Vectorized over 1D arrays or single scalars.
    Returns ndarray of shape (..., 3).
    """
    lat_r = np.radians(lat)
    lon_r = np.radians(lon)
    r = EARTH_RADIUS_KM + alt_km

    x = r * np.cos(lat_r) * np.cos(lon_r)
    y = r * np.cos(lat_r) * np.sin(lon_r)
    z = r * np.sin(lat_r)

    # Normalize to unit sphere for cosine vector distance compatibility
    coords = np.stack([x, y, z], axis=-1)
    norm = np.linalg.norm(coords, axis=-1, keepdims=True)
    return np.where(norm > 0, coords / norm, coords).astype(np.float32)


@dataclass
class BoundingBox:
    min_lat: float
    max_lat: float
    min_lon: float
    max_lon: float

    def contains(self, lat: float, lon: float) -> bool:
        return (
            self.min_lat <= lat <= self.max_lat
            and self.min_lon <= lon <= self.max_lon
        )

    def intersects(self, other: BoundingBox) -> bool:
        return not (
            self.max_lat < other.min_lat
            or self.min_lat > other.max_lat
            or self.max_lon < other.min_lon
            or self.min_lon > other.max_lon
        )

    @classmethod
    def from_center_radius(cls, center_lat: float, center_lon: float, radius_km: float) -> BoundingBox:
        """Create conservative bounding box around (center_lat, center_lon) with radius_km."""
        # 1 deg lat ~ 111 km
        delta_lat = radius_km / 111.0
        # 1 deg lon ~ 111 km * cos(lat)
        cos_lat = max(math.cos(math.radians(center_lat)), 0.01)
        delta_lon = radius_km / (111.0 * cos_lat)
        return cls(
            min_lat=center_lat - delta_lat,
            max_lat=center_lat + delta_lat,
            min_lon=center_lon - delta_lon,
            max_lon=center_lon + delta_lon,
        )


def morton_encode_3d(
    lat: float,
    lon: float,
    alt_m: float = 0.0,
    bits_per_dim: int = 16,
) -> int:
    """
    Compute 3D Morton (Z-order) curve code interleaving quantized (lat, lon, alt).
    Yields a (3 * bits_per_dim)-bit integer.
    """
    max_val = (1 << bits_per_dim) - 1
    # Normalize lat [-90, 90] -> [0, max_val]
    q_lat = int(np.clip((lat + 90.0) / 180.0 * max_val, 0, max_val))
    # Normalize lon [-180, 180] -> [0, max_val]
    q_lon = int(np.clip((lon + 180.0) / 360.0 * max_val, 0, max_val))
    # Normalize alt [-500, 10000] -> [0, max_val]
    q_alt = int(np.clip((alt_m + 500.0) / 10500.0 * max_val, 0, max_val))

    code = 0
    for i in range(bits_per_dim):
        b_x = (q_lat >> i) & 1
        b_y = (q_lon >> i) & 1
        b_z = (q_alt >> i) & 1
        code |= (b_x << (3 * i)) | (b_y << (3 * i + 1)) | (b_z << (3 * i + 2))
    return code


def morton_decode_3d(
    code: int,
    bits_per_dim: int = 16,
) -> tuple[float, float, float]:
    """
    Decode 3D Morton code back to approximate (lat, lon, alt_m).
    """
    max_val = (1 << bits_per_dim) - 1
    q_lat = 0
    q_lon = 0
    q_alt = 0
    for i in range(bits_per_dim):
        b_x = (code >> (3 * i)) & 1
        b_y = (code >> (3 * i + 1)) & 1
        b_z = (code >> (3 * i + 2)) & 1
        q_lat |= b_x << i
        q_lon |= b_y << i
        q_alt |= b_z << i

    lat = (q_lat / max_val) * 180.0 - 90.0
    lon = (q_lon / max_val) * 360.0 - 180.0
    alt_m = (q_alt / max_val) * 10500.0 - 500.0
    return lat, lon, alt_m


def morton_encode_3d_array(
    lats: np.ndarray,
    lons: np.ndarray,
    alts: np.ndarray | None = None,
    bits_per_dim: int = 16,
) -> np.ndarray:
    """Vectorized Morton encoding for numpy arrays of coordinates."""
    n = len(lats)
    alts_arr = alts if alts is not None else np.zeros(n, dtype=np.float64)
    codes = np.empty(n, dtype=np.int64)
    for i in range(n):
        codes[i] = morton_encode_3d(float(lats[i]), float(lons[i]), float(alts_arr[i]), bits_per_dim=bits_per_dim)
    return codes


