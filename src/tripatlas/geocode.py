"""Polite sequential Nominatim geocoder (rate-limit safe, auto WGS-84 -> GCJ-02)."""
from __future__ import annotations

import json
import pathlib
import time
import urllib.parse
import urllib.request
from typing import Any

import yaml

from .geo import convert_coord
from .providers import get_provider
from .tiles import USER_AGENT


def _nominatim_lookup(query: str, timeout: float = 12.0) -> tuple[float, float] | None:
    url = (
        "https://nominatim.openstreetmap.org/search?"
        + urllib.parse.urlencode({"q": query, "format": "json", "limit": 1})
    )
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            items = json.loads(resp.read().decode("utf-8"))
        if items:
            return float(items[0]["lon"]), float(items[0]["lat"])
    except Exception:
        return None
    return None


def geocode_trip(
    trip_dir: pathlib.Path | str,
    only_missing: bool = True,
    delay: float = 1.1,
) -> dict[str, Any]:
    """Sequentially geocode POIs via Nominatim and convert WGS-84 -> trip CRS if needed."""
    tdir = pathlib.Path(trip_dir).resolve()
    trip_fp = next((tdir / f"trip{ext}" for ext in (".yaml", ".yml", ".json") if (tdir / f"trip{ext}").exists()), None)
    pois_fp = next((tdir / f"pois{ext}" for ext in (".yaml", ".yml", ".json") if (tdir / f"pois{ext}").exists()), None)
    if not trip_fp or not pois_fp:
        raise FileNotFoundError(f"Missing trip.* or pois.* in {tdir}")

    meta = json.loads(trip_fp.read_text(encoding="utf-8")) if trip_fp.suffix == ".json" else yaml.safe_load(trip_fp.read_text(encoding="utf-8"))
    pois = json.loads(pois_fp.read_text(encoding="utf-8")) if pois_fp.suffix == ".json" else yaml.safe_load(pois_fp.read_text(encoding="utf-8"))
    provider = get_provider(str(meta["provider"]))
    target_crs = str(provider["crs"])
    delay = max(1.0, float(delay))

    resolved: list[str] = []
    failed: list[str] = []
    for p in pois:
        if only_missing and p.get("lon") is not None and p.get("lat") is not None:
            continue
        query = str(p.get("geocode_query") or f"{p.get('city', '')} {p.get('name', p['id'])}").strip()
        hit = _nominatim_lookup(query)
        if hit:
            lon, lat = convert_coord(hit[0], hit[1], "WGS-84", target_crs)
            p["lon"] = round(lon, 6)
            p["lat"] = round(lat, 6)
            p["approx"] = True
            resolved.append(str(p["id"]))
        else:
            failed.append(str(p["id"]))
        time.sleep(delay)

    if resolved:
        if pois_fp.suffix == ".json":
            pois_fp.write_text(json.dumps(pois, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        else:
            pois_fp.write_text(yaml.safe_dump(pois, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8", newline="\n")

    return {"resolved": resolved, "failed": failed, "target_crs": target_crs}
