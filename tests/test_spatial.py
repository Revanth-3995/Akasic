"""
Unit tests for Spatial Positional Encodings, Distance Kernels, and Morton Curves.
"""

import numpy as np
import pytest

from akasic.spatial.encoding import (
    BoundingBox,
    haversine_distance,
    lat_lon_to_cartesian_3d,
    morton_decode_3d,
    morton_encode_3d,
    morton_encode_3d_array,
)


def test_haversine_distance_scalar_and_vector():
    # Bengaluru coordinates
    lat1, lon1 = 12.9716, 77.5946
    # Mysuru coordinates
    lat2, lon2 = 12.2958, 76.6394

    # Approx 128 - 140 km distance
    dist = haversine_distance(lat1, lon1, lat2, lon2)
    assert 120.0 < dist < 150.0

    # Vectorized computation
    lats1 = np.array([12.9716, 12.9716])
    lons1 = np.array([77.5946, 77.5946])
    lats2 = np.array([12.2958, 12.9716])
    lons2 = np.array([76.6394, 77.5946])

    dists = haversine_distance(lats1, lons1, lats2, lons2)
    assert len(dists) == 2
    assert 120.0 < dists[0] < 150.0
    assert dists[1] == pytest.approx(0.0, abs=1e-3)


def test_lat_lon_to_cartesian_3d():
    lat = 12.9716
    lon = 77.5946
    xyz = lat_lon_to_cartesian_3d(lat, lon, alt_km=0.920)

    assert xyz.shape == (3,)
    # Norm must be 1.0 (normalized unit vector)
    norm = np.linalg.norm(xyz)
    assert norm == pytest.approx(1.0, abs=1e-5)

    # Batch test
    lats = np.array([0.0, 45.0, 90.0])
    lons = np.array([0.0, 90.0, 180.0])
    xyz_batch = lat_lon_to_cartesian_3d(lats, lons)
    assert xyz_batch.shape == (3, 3)
    norms = np.linalg.norm(xyz_batch, axis=-1)
    np.testing.assert_allclose(norms, np.ones(3), atol=1e-5)


def test_bounding_box_operations():
    bb = BoundingBox(min_lat=12.0, max_lat=14.0, min_lon=77.0, max_lon=79.0)
    assert bb.contains(12.5, 77.5)
    assert not bb.contains(11.5, 77.5)
    assert not bb.contains(12.5, 80.0)

    other1 = BoundingBox(min_lat=13.0, max_lat=15.0, min_lon=78.0, max_lon=80.0)
    assert bb.intersects(other1)

    other2 = BoundingBox(min_lat=15.0, max_lat=16.0, min_lon=80.0, max_lon=81.0)
    assert not bb.intersects(other2)

    center_bb = BoundingBox.from_center_radius(center_lat=12.97, center_lon=77.59, radius_km=5.0)
    assert center_bb.contains(12.97, 77.59)


def test_morton_3d_encoding_and_decoding():
    lat = 12.9716
    lon = 77.5946
    alt = 920.0

    code = morton_encode_3d(lat, lon, alt, bits_per_dim=16)
    assert isinstance(code, int)
    assert code > 0

    dec_lat, dec_lon, dec_alt = morton_decode_3d(code, bits_per_dim=16)
    # Quantization error tolerance (< 0.01 degree)
    assert dec_lat == pytest.approx(lat, abs=0.01)
    assert dec_lon == pytest.approx(lon, abs=0.01)
    assert dec_alt == pytest.approx(alt, abs=5.0)


def test_morton_encode_3d_array():
    lats = np.array([12.0, 13.0, 14.0])
    lons = np.array([77.0, 78.0, 79.0])
    alts = np.array([100.0, 200.0, 300.0])

    codes = morton_encode_3d_array(lats, lons, alts, bits_per_dim=16)
    assert len(codes) == 3
    assert codes[0] != codes[1] != codes[2]
