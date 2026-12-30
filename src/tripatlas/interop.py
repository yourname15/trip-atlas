"""Data interoperability: CSV import and WGS-84 GeoJSON / GPX 1.1 export."""
from __future__ import annotations

import csv
import json
import pathlib
import re
import xml.etree.ElementTree as ET
from typing import Any

import yaml

from .geo import convert_coord
from .loader import VALID_CATS, TripData
from .patch import _locate_pois_file, _locate_trip_crs


def _slugify_id(raw: str, fallback: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", raw.strip()).strip("_-").lower()
    return cleaned or fallback


def import_csv(
    trip_dir: pathlib.Path | str,
    csv_path: pathlib.Path | str,
    default_crs: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Import POIs from a UTF-8/UTF-8-SIG CSV file into pois.yaml (auto-converting CRS)."""
    tdir = pathlib.Path(trip_dir).resolve()
    cpath = pathlib.Path(csv_path).resolve()
    pois_file = _locate_pois_file(tdir)
    trip_crs = _locate_trip_crs(tdir)
    if not trip_crs:
        raise ValueError(f"Could not determine target CRS from trip config in {tdir}")

    raw_text = pois_file.read_text(encoding="utf-8")
    pois: list[dict[str, Any]] = (
        json.loads(raw_text) if pois_file.suffix == ".json" else yaml.safe_load(raw_text)
    )
    if not isinstance(pois, list):
        raise ValueError(f"{pois_file} must contain a list of POIs")
    existing_ids = {str(p["id"]) for p in pois if isinstance(p, dict) and "id" in p}

    imported: list[str] = []
    skipped: list[str] = []
    with cpath.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError(f"CSV file has no header row: {cpath}")
        cols = {c.strip() for c in reader.fieldnames if c}
        missing = {"name", "lon", "lat"} - cols
        if missing:
            raise ValueError(f"CSV missing required column(s): {sorted(missing)}")

        for row_idx, row in enumerate(reader, start=1):
            name = (row.get("name") or "").strip()
            lon_s = (row.get("lon") or "").strip()
            lat_s = (row.get("lat") or "").strip()
            if not name or not lon_s or not lat_s:
                skipped.append(f"row_{row_idx}")
                continue
            lon, lat = float(lon_s), float(lat_s)
            row_crs = (row.get("crs") or default_crs or trip_crs).strip()
            lon, lat = convert_coord(lon, lat, row_crs, trip_crs)

            base_id = _slugify_id(row.get("id") or name, f"csv_{row_idx}")
            pid = base_id
            suffix = 2
            while pid in existing_ids:
                pid = f"{base_id}_{suffix}"
                suffix += 1
            existing_ids.add(pid)

            cat = (row.get("cat") or "spot").strip().lower()
            if cat not in VALID_CATS:
                cat = "spot"
            approx_val = (row.get("approx") or "").strip().lower() in ("1", "true", "yes", "y")
            pri_raw = (row.get("pri") or "").strip()
            pri = int(pri_raw) if pri_raw.isdigit() else (100 if cat == "hotel" else 65)

            entry: dict[str, Any] = {
                "id": pid,
                "name": name,
                "short": (row.get("short") or name[:8]).strip(),
                "city": (row.get("city") or "").strip(),
                "cat": cat,
                "lon": round(lon, 6),
                "lat": round(lat, 6),
                "badge": (row.get("badge") or cat).strip(),
                "from_hotel": (row.get("from_hotel") or "").strip(),
                "desc": (row.get("desc") or "").strip(),
                "tips": (row.get("tips") or "").strip(),
                "pri": pri,
                "approx": approx_val,
            }
            sub_type = (row.get("sub_type") or "").strip()
            if sub_type:
                entry["sub_type"] = sub_type
            pois.append(entry)
            imported.append(pid)

    if not dry_run and imported:
        if pois_file.suffix == ".json":
            pois_file.write_text(
                json.dumps(pois, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
        else:
            pois_file.write_text(
                yaml.safe_dump(pois, allow_unicode=True, sort_keys=False, width=110),
                encoding="utf-8",
                newline="\n",
            )

    return {
        "pois_file": str(pois_file),
        "target_crs": trip_crs,
        "imported": imported,
        "skipped": skipped,
        "dry_run": dry_run,
    }


def export_geojson(trip: TripData, out_path: pathlib.Path | str) -> dict[str, Any]:
    """Export POIs and routes to RFC 7946 GeoJSON strictly in WGS-84."""
    src_crs = str(trip.provider["crs"])
    poi_by_id = {p["id"]: p for p in trip.pois}
    features: list[dict[str, Any]] = []

    for p in trip.pois:
        wlon, wlat = convert_coord(float(p["lon"]), float(p["lat"]), src_crs, "WGS-84")
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [round(wlon, 6), round(wlat, 6)]},
                "properties": {
                    "id": p["id"],
                    "name": p["name"],
                    "short": p["short"],
                    "cat": p["cat"],
                    "city": p.get("city", ""),
                    "badge": p.get("badge", ""),
                    "desc": p.get("desc", ""),
                    "tips": p.get("tips", ""),
                },
            }
        )

    route_count = 0
    for r in trip.routes:
        coords: list[list[float]] = []
        for pid in r["pts"]:
            pt = poi_by_id.get(pid)
            if not pt:
                continue
            wlon, wlat = convert_coord(float(pt["lon"]), float(pt["lat"]), src_crs, "WGS-84")
            coords.append([round(wlon, 6), round(wlat, 6)])
        if len(coords) < 2:
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": coords},
                "properties": {
                    "id": r["id"],
                    "mode": r["mode"],
                    "label": r["label"],
                    "dist": r.get("dist", ""),
                    "tip": r.get("tip", ""),
                },
            }
        )
        route_count += 1

    fc = {
        "type": "FeatureCollection",
        "name": trip.config["id"],
        "features": features,
    }
    dest = pathlib.Path(out_path).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(fc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return {"output": str(dest), "pois": len(trip.pois), "routes": route_count, "crs": "WGS-84"}


def export_gpx(trip: TripData, out_path: pathlib.Path | str) -> dict[str, Any]:
    """Export POIs as waypoints and routes as <rte> elements to GPX 1.1 (WGS-84)."""
    src_crs = str(trip.provider["crs"])
    poi_by_id = {p["id"]: p for p in trip.pois}

    gpx = ET.Element(
        "gpx",
        {
            "version": "1.1",
            "creator": "TripAtlas",
            "xmlns": "http://www.topografix.com/GPX/1/1",
        },
    )
    meta = ET.SubElement(gpx, "metadata")
    ET.SubElement(meta, "name").text = trip.config["title"]
    if trip.config.get("subtitle"):
        ET.SubElement(meta, "desc").text = trip.config["subtitle"]

    for p in trip.pois:
        wlon, wlat = convert_coord(float(p["lon"]), float(p["lat"]), src_crs, "WGS-84")
        wpt = ET.SubElement(gpx, "wpt", {"lat": f"{wlat:.6f}", "lon": f"{wlon:.6f}"})
        ET.SubElement(wpt, "name").text = p["name"]
        desc_parts = [x for x in (p.get("desc", ""), p.get("tips", "")) if x]
        if desc_parts:
            ET.SubElement(wpt, "desc").text = " | ".join(desc_parts)
        ET.SubElement(wpt, "type").text = p["cat"]

    route_count = 0
    for r in trip.routes:
        pts = [poi_by_id[pid] for pid in r["pts"] if pid in poi_by_id]
        if len(pts) < 2:
            continue
        rte = ET.SubElement(gpx, "rte")
        ET.SubElement(rte, "name").text = f"{r['id']} ({r['label']})"
        if r.get("tip"):
            ET.SubElement(rte, "desc").text = r["tip"]
        for pt in pts:
            wlon, wlat = convert_coord(float(pt["lon"]), float(pt["lat"]), src_crs, "WGS-84")
            rtept = ET.SubElement(rte, "rtept", {"lat": f"{wlat:.6f}", "lon": f"{wlon:.6f}"})
            ET.SubElement(rtept, "name").text = pt["short"]
        route_count += 1

    ET.indent(gpx, space="  ")
    xml_text = '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(gpx, encoding="unicode") + "\n"
    dest = pathlib.Path(out_path).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(xml_text, encoding="utf-8", newline="\n")
    return {"output": str(dest), "pois": len(trip.pois), "routes": route_count, "crs": "WGS-84"}
