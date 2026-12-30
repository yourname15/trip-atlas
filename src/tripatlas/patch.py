"""Apply JSON patches exported from the built-in `?edit=1` visual coordinate calibrator."""
from __future__ import annotations

import json
import pathlib
from typing import Any

import yaml

from .geo import convert_coord
from .loader import VALID_CATS
from .providers import get_provider

EDITABLE_META_FIELDS = ("name", "short", "cat", "badge", "from_hotel", "desc", "tips")


def _locate_pois_file(trip_dir: pathlib.Path) -> pathlib.Path:
    for name in ("pois.yaml", "pois.yml", "pois.json"):
        fp = trip_dir / name
        if fp.exists():
            return fp
    raise FileNotFoundError(f"No pois.yaml / .yml / .json found in {trip_dir}")


def _locate_trip_crs(trip_dir: pathlib.Path) -> str:
    for name in ("trip.yaml", "trip.yml", "trip.json"):
        fp = trip_dir / name
        if fp.exists():
            text = fp.read_text(encoding="utf-8")
            meta = json.loads(text) if fp.suffix == ".json" else yaml.safe_load(text)
            if isinstance(meta, dict) and meta.get("provider"):
                return str(get_provider(str(meta["provider"]))["crs"])
    return ""


def apply_patch(
    trip_dir: pathlib.Path | str,
    patch_path: pathlib.Path | str,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Merge updated coords and newly added POIs from a calibrator patch back into pois.yaml."""
    tdir = pathlib.Path(trip_dir).resolve()
    ppath = pathlib.Path(patch_path).resolve()
    patch = json.loads(ppath.read_text(encoding="utf-8"))

    pois_file = _locate_pois_file(tdir)
    raw_text = pois_file.read_text(encoding="utf-8")
    pois: list[dict[str, Any]] = (
        json.loads(raw_text) if pois_file.suffix == ".json" else yaml.safe_load(raw_text)
    )
    if not isinstance(pois, list):
        raise ValueError(f"{pois_file} must contain a list of POIs")

    patch_crs = str(patch.get("crs", "")).strip()
    trip_crs = _locate_trip_crs(tdir)
    by_id = {str(p["id"]): p for p in pois if isinstance(p, dict) and "id" in p}

    updated_ids: list[str] = []
    skipped_ids: list[str] = []
    for pid, vals in (patch.get("updated") or {}).items():
        if pid not in by_id:
            skipped_ids.append(pid)
            continue
        if not isinstance(vals, dict):
            skipped_ids.append(pid)
            continue
        if "lon" in vals and "lat" in vals:
            lon, lat = float(vals["lon"]), float(vals["lat"])
            poi_crs = str(by_id[pid].get("crs", trip_crs))
            if patch_crs and poi_crs and patch_crs != poi_crs:
                lon, lat = convert_coord(lon, lat, patch_crs, poi_crs)
            by_id[pid]["lon"] = round(lon, 6)
            by_id[pid]["lat"] = round(lat, 6)
        if "approx" in vals:
            by_id[pid]["approx"] = bool(vals["approx"])
        for field in EDITABLE_META_FIELDS:
            if field in vals and vals[field] is not None:
                val = str(vals[field])
                if field == "cat" and val not in VALID_CATS:
                    raise ValueError(f"Invalid category '{val}' in patch for POI '{pid}'")
                by_id[pid][field] = val
        updated_ids.append(pid)

    added_ids: list[str] = []
    for item in patch.get("added") or []:
        pid = str(item["id"]).strip()
        if not pid or pid in by_id:
            skipped_ids.append(pid or "<empty>")
            continue
        lon, lat = float(item["lon"]), float(item["lat"])
        entry: dict[str, Any] = {
            "id": pid,
            "name": str(item.get("name", pid)),
            "short": str(item.get("short", item.get("name", pid)[:8])),
            "cat": str(item.get("cat", "spot")),
            "city": str(item.get("city", "")),
            "lon": round(lon, 6),
            "lat": round(lat, 6),
            "badge": str(item.get("badge", item.get("cat", "spot"))),
            "from_hotel": str(item.get("from_hotel", "")),
            "desc": str(item.get("desc", "")),
            "tips": str(item.get("tips", "")),
            "pri": int(item.get("pri", 65)),
            "approx": False,
        }
        if patch_crs and trip_crs and patch_crs != trip_crs:
            entry["crs"] = patch_crs
        pois.append(entry)
        by_id[pid] = entry
        added_ids.append(pid)

    if not dry_run and (updated_ids or added_ids):
        if pois_file.suffix == ".json":
            pois_file.write_text(
                json.dumps(pois, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
        else:
            dumped = yaml.safe_dump(
                pois, allow_unicode=True, sort_keys=False, width=110
            )
            pois_file.write_text(dumped, encoding="utf-8", newline="\n")

    return {
        "pois_file": str(pois_file),
        "updated": updated_ids,
        "added": added_ids,
        "skipped": skipped_ids,
        "dry_run": dry_run,
    }
