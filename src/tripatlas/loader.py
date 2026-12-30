"""Trip package loader, CRS normalization, JSON Schema check, and semantic validation."""
from __future__ import annotations

import base64
import io
import json
import pathlib
from dataclasses import dataclass
from typing import Any

import jsonschema
import yaml
from PIL import Image

from .geo import compute_bounds, convert_coord
from .notes import compile_notes, verify_poi_note_links
from .providers import get_provider

SCHEMA_PATH = pathlib.Path(__file__).resolve().parents[2] / "schemas" / "trip.schema.json"
VALID_CATS = {"hotel", "spot", "food", "shop", "transit", "avoid"}


@dataclass
class TripData:
    trip_dir: pathlib.Path
    config: dict[str, Any]
    provider: dict[str, Any]
    pois: list[dict[str, Any]]
    routes: list[dict[str, Any]]
    days: list[dict[str, Any]]
    media: dict[str, dict[str, str]]
    notes_html: str
    section_texts: dict[str, str]
    raw_trip_meta: dict[str, Any]


def _read_structured(base_dir: pathlib.Path, stem: str) -> tuple[pathlib.Path, Any]:
    for ext in (".yaml", ".yml", ".json"):
        fp = base_dir / f"{stem}{ext}"
        if fp.exists():
            text = fp.read_text(encoding="utf-8")
            if ext == ".json":
                return fp, json.loads(text)
            return fp, yaml.safe_load(text)
    raise FileNotFoundError(f"Missing {stem}.yaml / .yml / .json in {base_dir}")


def _load_media(trip_dir: pathlib.Path, media_cfg: dict[str, Any] | None) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    if not media_cfg:
        return out
    for key, spec in media_cfg.items():
        if isinstance(spec, str):
            rel, cap, max_w, qual = spec, key, 760, 75
        else:
            rel = str(spec["file"])
            cap = str(spec.get("caption", key))
            max_w = int(spec.get("max_w", 760))
            qual = int(spec.get("quality", 75))
        fp = (trip_dir / rel).resolve()
        if not fp.exists():
            raise FileNotFoundError(f"Media file missing for '{key}': {fp}")
        im = Image.open(fp).convert("RGB")
        if im.width > max_w:
            im = im.resize((max_w, int(round(im.height * max_w / im.width))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=qual, optimize=True)
        out[key] = {
            "src": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii"),
            "cap": cap,
        }
    return out


def _validate_schema(meta: dict[str, Any]) -> None:
    if not SCHEMA_PATH.exists():
        return
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.validate(instance=meta, schema=schema)


def load_trip(trip_dir: pathlib.Path | str) -> TripData:
    """Load, normalize coordinates, compile notes, and validate a trip package."""
    tdir = pathlib.Path(trip_dir).resolve()
    if not tdir.is_dir():
        raise FileNotFoundError(f"Trip directory not found: {tdir}")

    _, meta = _read_structured(tdir, "trip")
    if not isinstance(meta, dict):
        raise ValueError("trip.yaml must be a mapping object")
    _validate_schema(meta)

    provider = get_provider(str(meta["provider"]))
    target_crs = str(provider["crs"])
    default_input_crs = str(meta.get("input_crs", target_crs))

    _, pois_raw = _read_structured(tdir, "pois")
    if not isinstance(pois_raw, list) or not pois_raw:
        raise ValueError("pois.yaml must be a non-empty list of POI objects")

    seen_ids: set[str] = set()
    pois: list[dict[str, Any]] = []
    for idx, orig in enumerate(pois_raw):
        if not isinstance(orig, dict):
            raise ValueError(f"POI at index {idx} must be an object")
        pid = str(orig.get("id", "")).strip()
        if not pid:
            raise ValueError(f"POI at index {idx} is missing 'id'")
        if pid in seen_ids:
            raise ValueError(f"Duplicate POI id: '{pid}'")
        seen_ids.add(pid)

        cat = str(orig.get("cat", "spot")).strip()
        if cat not in VALID_CATS:
            raise ValueError(f"POI '{pid}' has invalid cat '{cat}'. Allowed: {sorted(VALID_CATS)}")

        if orig.get("lon") is None or orig.get("lat") is None:
            raise ValueError(f"POI '{pid}' is missing lon/lat (run `trip-atlas geocode` first)")
        lon = float(orig["lon"])
        lat = float(orig["lat"])
        src_crs = str(orig.get("crs", default_input_crs))
        lon, lat = convert_coord(lon, lat, src_crs, target_crs)

        p = dict(orig)
        p["id"] = pid
        p["cat"] = cat
        p["lon"] = round(lon, 6)
        p["lat"] = round(lat, 6)
        p["name"] = str(orig.get("name", pid))
        p["short"] = str(orig.get("short", p["name"][:8]))
        p["city"] = str(orig.get("city", ""))
        p["badge"] = str(orig.get("badge", cat))
        p["fromHotel"] = str(orig.get("from_hotel", orig.get("fromHotel", "")))
        p["desc"] = str(orig.get("desc", ""))
        p["tips"] = str(orig.get("tips", ""))
        p["pri"] = int(orig.get("pri", 65 if cat != "hotel" else 100))
        p["approx"] = bool(orig.get("approx", False))
        p["sub_type"] = str(orig.get("sub_type", ""))
        p["top_pick"] = bool(orig.get("top_pick", False))
        p["note_section"] = str(orig.get("note_section", ""))
        p["note_query"] = str(orig.get("note_query", ""))
        pois.append(p)

    # Validate views
    views = []
    view_ids: set[str] = set()
    for v in meta["views"]:
        vid = str(v["id"])
        if vid in view_ids:
            raise ValueError(f"Duplicate view id: '{vid}'")
        view_ids.add(vid)
        vlon, vlat = float(v["lon"]), float(v["lat"])
        vcrs = str(v.get("crs", default_input_crs))
        vlon, vlat = convert_coord(vlon, vlat, vcrs, target_crs)
        views.append(
            {
                "id": vid,
                "label": str(v["label"]),
                "lon": round(vlon, 6),
                "lat": round(vlat, 6),
                "z": float(v["z"]),
            }
        )

    default_view = str(meta.get("default_view", views[0]["id"]))
    if default_view not in view_ids:
        raise ValueError(f"default_view '{default_view}' not found in views: {sorted(view_ids)}")

    # Validate cities
    cities = []
    for c in meta.get("cities", []):
        home = str(c.get("home_poi", ""))
        if home and home not in seen_ids:
            raise ValueError(f"City '{c['id']}' home_poi '{home}' not found in pois")
        cities.append({"id": str(c["id"]), "name": str(c["name"]), "home_poi": home})

    # Validate routes
    routes = []
    for r in meta.get("routes", []):
        pts = [str(x) for x in r["pts"]]
        missing = [x for x in pts if x not in seen_ids]
        if missing:
            raise ValueError(f"Route '{r['id']}' references missing POI(s): {missing}")
        routes.append(
            {
                "id": str(r["id"]),
                "pts": pts,
                "mode": str(r["mode"]),
                "label": str(r["label"]),
                "dist": str(r.get("dist", "")),
                "tip": str(r.get("tip", "")),
                "city": str(r.get("city", "")),
                "days": [int(d) for d in r.get("days", [])],
                "bend": float(r.get("bend", 0.0)),
                "dash": bool(r.get("dash", False)),
            }
        )

    # Validate days
    days = []
    for d in meta.get("days", []):
        items = []
        for it in d["items"]:
            pid = str(it["poi"])
            if pid not in seen_ids:
                raise ValueError(f"Day {d['id']} references missing POI '{pid}'")
            items.append(
                {
                    "time": str(it["time"]),
                    "title": str(it["title"]),
                    "sub": str(it.get("sub", "")),
                    "poi": pid,
                }
            )
        dv = str(d.get("view", ""))
        if dv and dv not in view_ids:
            raise ValueError(f"Day {d['id']} references missing view '{dv}'")
        days.append(
            {
                "id": int(d["id"]),
                "label": str(d["label"]),
                "view": dv,
                "title": str(d["title"]),
                "sub": str(d.get("sub", "")),
                "items": items,
            }
        )

    bounds = (
        [float(v) for v in meta["bounds"]]
        if meta.get("bounds")
        else compute_bounds(pois)
    )
    if bounds[0] >= bounds[2] or bounds[1] >= bounds[3]:
        raise ValueError(f"Invalid bounds [minLon, minLat, maxLon, maxLat]: {bounds}")

    notes_cfg = meta.get("notes", [])
    notes_html, section_texts = compile_notes(tdir, notes_cfg) if notes_cfg else ("", {})
    verify_poi_note_links(pois, section_texts)

    media = _load_media(tdir, meta.get("media"))
    lang = str(meta.get("lang", "zh")).lower()
    if lang not in ("zh", "en"):
        lang = "zh"
    default_notes_label = "Guide & Notes" if lang == "en" else "风物·攻略"
    default_search_ph = "Search places, food, crafts..." if lang == "en" else "搜地点、美食、特产..."
    default_notes_ph = "Search guide notes..." if lang == "en" else "搜攻略原文关键词..."

    config = {
        "id": str(meta["id"]),
        "title": str(meta["title"]),
        "subtitle": str(meta.get("subtitle", "")),
        "lang": lang,
        "provider": provider,
        "views": views,
        "default_view": default_view,
        "bounds": bounds,
        "min_z": float(meta.get("min_z", provider["min_z"])),
        "max_z": float(meta.get("max_z", provider["max_z"])),
        "cities": cities,
        "notes_tab_label": str(meta.get("notes_tab_label", default_notes_label)),
        "search_placeholder": str(meta.get("search_placeholder", default_search_ph)),
        "notes_search_placeholder": str(meta.get("notes_search_placeholder", default_notes_ph)),
        "credits": [str(x) for x in meta.get("credits", [])],
        "has_notes_tab": bool(notes_html or meta.get("trivia") or meta.get("compare_tables")),
    }
    return TripData(
        trip_dir=tdir,
        config=config,
        provider=provider,
        pois=pois,
        routes=routes,
        days=days,
        media=media,
        notes_html=notes_html,
        section_texts=section_texts,
        raw_trip_meta=meta,
    )
