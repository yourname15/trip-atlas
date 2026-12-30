"""Coordinate transforms (canonical WGS-84 <-> GCJ-02) and Web Mercator math."""
from __future__ import annotations

import math
from typing import Iterable, Mapping

_A = 6378245.0
_EE = 0.00669342162296594323


def out_of_china(lon: float, lat: float) -> bool:
    """Rough bounding box check matching standard eviltransform convention."""
    return not (72.004 <= lon <= 137.8347 and 0.8293 <= lat <= 55.8271)


def _transform_lat(x: float, y: float) -> float:
    ret = (
        -100.0
        + 2.0 * x
        + 3.0 * y
        + 0.2 * y * y
        + 0.1 * x * y
        + 0.2 * math.sqrt(abs(x))
    )
    ret += (
        (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi))
        * 2.0
        / 3.0
    )
    ret += (
        (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi))
        * 2.0
        / 3.0
    )
    ret += (
        (160.0 * math.sin(y / 12.0 * math.pi) + 320.0 * math.sin(y * math.pi / 30.0))
        * 2.0
        / 3.0
    )
    return ret


def _transform_lon(x: float, y: float) -> float:
    ret = (
        300.0
        + x
        + 2.0 * y
        + 0.1 * x * x
        + 0.1 * x * y
        + 0.1 * math.sqrt(abs(x))
    )
    ret += (
        (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi))
        * 2.0
        / 3.0
    )
    ret += (
        (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi))
        * 2.0
        / 3.0
    )
    ret += (
        (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi))
        * 2.0
        / 3.0
    )
    return ret


def wgs84_to_gcj02(lon: float, lat: float) -> tuple[float, float]:
    """Convert WGS-84 (lon, lat) to GCJ-02 (lon, lat). Passes through outside China."""
    if out_of_china(lon, lat):
        return (lon, lat)
    dlat = _transform_lat(lon - 105.0, lat - 35.0)
    dlon = _transform_lon(lon - 105.0, lat - 35.0)
    rad_lat = math.radians(lat)
    magic = math.sin(rad_lat)
    magic = 1.0 - _EE * magic * magic
    sqrt_magic = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((_A * (1.0 - _EE)) / (magic * sqrt_magic) * math.pi)
    dlon = (dlon * 180.0) / (_A / sqrt_magic * math.cos(rad_lat) * math.pi)
    return (lon + dlon, lat + dlat)


def gcj02_to_wgs84(lon: float, lat: float) -> tuple[float, float]:
    """Convert GCJ-02 (lon, lat) to WGS-84 via 3-step fixed-point refinement (<1e-6 deg)."""
    if out_of_china(lon, lat):
        return (lon, lat)
    wlon, wlat = lon, lat
    for _ in range(3):
        glon, glat = wgs84_to_gcj02(wlon, wlat)
        wlon += lon - glon
        wlat += lat - glat
    return (wlon, wlat)


def convert_coord(lon: float, lat: float, src_crs: str, dst_crs: str) -> tuple[float, float]:
    """Convert coordinates between WGS-84 and GCJ-02."""
    src = src_crs.upper().replace("_", "-")
    dst = dst_crs.upper().replace("_", "-")
    if src == dst:
        return (lon, lat)
    if src == "WGS-84" and dst == "GCJ-02":
        return wgs84_to_gcj02(lon, lat)
    if src == "GCJ-02" and dst == "WGS-84":
        return gcj02_to_wgs84(lon, lat)
    raise ValueError(f"Unsupported CRS conversion: {src_crs} -> {dst_crs}")


def wx(lon: float) -> float:
    return (lon + 180.0) / 360.0


def wy(lat: float) -> float:
    lat_c = max(-85.05112878, min(85.05112878, lat))
    return (1.0 - math.asinh(math.tan(math.radians(lat_c))) / math.pi) / 2.0


def lon_of(world_x: float) -> float:
    return world_x * 360.0 - 180.0


def lat_of(world_y: float) -> float:
    return math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * world_y))))


def ll2t(lon: float, lat: float, z: int) -> tuple[float, float]:
    n = 2.0 ** z
    return wx(lon) * n, wy(lat) * n


def haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2.0) ** 2
    )
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def compute_bounds(
    pois: Iterable[Mapping[str, float]],
    pad_ratio: float = 0.18,
    min_span: float = 0.04,
) -> list[float]:
    """Compute [minLon, minLat, maxLon, maxLat] enclosing all POIs with padding."""
    lons = [float(p["lon"]) for p in pois]
    lats = [float(p["lat"]) for p in pois]
    if not lons or not lats:
        return [-10.0, -10.0, 10.0, 10.0]
    min_lon, max_lon = min(lons), max(lons)
    min_lat, max_lat = min(lats), max(lats)
    span_lon = max(max_lon - min_lon, min_span)
    span_lat = max(max_lat - min_lat, min_span)
    cx = (min_lon + max_lon) / 2.0
    cy = (min_lat + max_lat) / 2.0
    half_lon = span_lon * (0.5 + pad_ratio)
    half_lat = span_lat * (0.5 + pad_ratio)
    return [
        round(max(-179.9, cx - half_lon), 6),
        round(max(-84.0, cy - half_lat), 6),
        round(min(179.9, cx + half_lon), 6),
        round(min(84.0, cy + half_lat), 6),
    ]
