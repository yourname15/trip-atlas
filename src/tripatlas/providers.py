"""Built-in tile provider registry covering China (GCJ-02) and Global (WGS-84)."""
from __future__ import annotations

from typing import Any

PROVIDERS: dict[str, dict[str, Any]] = {
    "gaode": {
        "id": "gaode",
        "crs": "GCJ-02",
        "name": "高德 GCJ-02",
        "nav": "amap",
        "min_z": 8.5,
        "max_z": 18.0,
        "tile_px": 512,
        "max_workers": 6,
        "vec_url": (
            "https://webrd0{s}.is.autonavi.com/appmaptile"
            "?lang=zh_cn&size=1&scale=2&style=8&x={x}&y={y}&z={z}"
        ),
        "subdomains": ["1", "2", "3", "4"],
        "sat_url": (
            "https://webst0{s}.is.autonavi.com/appmaptile"
            "?style=6&x={x}&y={y}&z={z}"
        ),
        "sat_label_url": (
            "https://webst0{s}.is.autonavi.com/appmaptile"
            "?style=8&x={x}&y={y}&z={z}"
        ),
        "attribution": "底图：高德矢量地图 (GCJ-02)",
    },
    "esri": {
        "id": "esri",
        "crs": "WGS-84",
        "name": "Esri Topo (WGS-84)",
        "nav": "global",
        "min_z": 4.0,
        "max_z": 18.0,
        "tile_px": 256,
        "max_workers": 4,
        "vec_url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
        "subdomains": [""],
        "sat_url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        "sat_label_url": "",
        "attribution": "Map tiles © Esri World Topo Map (WGS-84)",
    },
    "osm": {
        "id": "osm",
        "crs": "WGS-84",
        "name": "OpenStreetMap (WGS-84)",
        "nav": "global",
        "min_z": 4.0,
        "max_z": 18.0,
        "tile_px": 256,
        "max_workers": 2,
        "vec_url": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        "subdomains": [""],
        "sat_url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        "sat_label_url": "",
        "attribution": "Map tiles © OpenStreetMap contributors (ODbL, WGS-84)",
    },
}


def get_provider(provider_id: str) -> dict[str, Any]:
    """Return a copy of the named provider config."""
    key = provider_id.strip().lower()
    if key not in PROVIDERS:
        choices = ", ".join(sorted(PROVIDERS))
        raise ValueError(f"Unknown provider '{provider_id}'. Supported: {choices}")
    return dict(PROVIDERS[key])
