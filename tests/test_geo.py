"""Unit tests for canonical WGS-84 <-> GCJ-02 math and Web Mercator helpers."""
from __future__ import annotations

from tripatlas.geo import (
    compute_bounds,
    convert_coord,
    gcj02_to_wgs84,
    haversine_km,
    out_of_china,
    wgs84_to_gcj02,
    wx,
    wy,
    lon_of,
    lat_of,
)


def test_out_of_china():
    assert not out_of_china(100.16, 25.69)   # Dali
    assert not out_of_china(100.23, 26.87)   # Lijiang
    assert out_of_china(139.7671, 35.6812)   # Tokyo
    assert out_of_china(2.3522, 48.8566)     # Paris
    assert out_of_china(-73.9857, 40.7484)   # New York


def test_outside_china_passthrough():
    # Clearly outside the classic GCJ-02 eviltransform rectangle
    for lon, lat in [(139.7671, 35.6812), (2.3522, 48.8566), (-73.9857, 40.7484)]:
        assert out_of_china(lon, lat)
        assert wgs84_to_gcj02(lon, lat) == (lon, lat)
        assert gcj02_to_wgs84(lon, lat) == (lon, lat)


def test_dali_wgs84_to_gcj02_direction():
    # Canonical eviltransform offset in Dali: +lon (~+0.0012), -lat (~-0.0030)
    wlon, wlat = 100.1600, 25.6940
    glon, glat = wgs84_to_gcj02(wlon, wlat)
    dlon = glon - wlon
    dlat = glat - wlat
    assert 0.0005 < dlon < 0.0025, f"Unexpected Dali dlon: {dlon}"
    assert -0.0045 < dlat < -0.0015, f"Unexpected Dali dlat: {dlat}"

    rlon, rlat = gcj02_to_wgs84(glon, glat)
    assert abs(rlon - wlon) < 1e-5
    assert abs(rlat - wlat) < 1e-5


def test_convert_coord_and_mercator_roundtrip():
    assert convert_coord(100.0, 25.0, "GCJ-02", "GCJ-02") == (100.0, 25.0)
    glon, glat = convert_coord(100.23, 26.87, "WGS-84", "GCJ-02")
    assert glon != 100.23 and glat != 26.87

    assert abs(lon_of(wx(100.1618)) - 100.1618) < 1e-9
    assert abs(lat_of(wy(25.6946)) - 25.6946) < 1e-9
    assert 120 < haversine_km(100.16, 25.69, 100.23, 26.87) < 140


def test_compute_bounds():
    b = compute_bounds([{"lon": 135.70, "lat": 35.00}, {"lon": 135.80, "lat": 35.04}])
    assert b[0] < 135.70 and b[2] > 135.80
    assert b[1] < 35.00 and b[3] > 35.04
