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
from typing import List, Optional, Tuple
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

