"""Command-line interface for TripAtlas."""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import shutil
import sys
from typing import Sequence

import yaml

from . import __version__
from .builder import build_trip
from .geocode import geocode_trip
from .interop import export_geojson, export_gpx, import_csv
from .loader import load_trip
from .patch import apply_patch
from .server import serve_trip
from .site import build_site
from .tiles import render_cal_grid


def _cmd_init(args: argparse.Namespace) -> int:
    target = pathlib.Path(args.path).resolve()
    if target.exists() and any(target.iterdir()):
        print(f"ERROR: Target directory is not empty: {target}", file=sys.stderr)
        return 1
    target.mkdir(parents=True, exist_ok=True)
    (target / "notes").mkdir(exist_ok=True)
    slug = target.name.lower().replace(" ", "-")
    provider = args.provider
    is_cn = provider == "gaode"
    lon, lat = (100.1602, 25.6892) if is_cn else (135.7681, 35.0116)
    trip_meta = {
        "id": slug,
        "title": args.title or f"{target.name} Travel Map",
        "subtitle": "Offline-first interactive travel map",
        "provider": provider,
        "default_view": "center",
        "cities": [{"id": "main", "name": args.city or "Main City", "home_poi": "stay_anchor"}],
        "views": [
            {"id": "center", "label": "市区", "lon": lon, "lat": lat, "z": 13.8},
            {"id": "all", "label": "全览", "lon": lon, "lat": lat, "z": 12.2},
        ],
        "routes": [],
        "days": [],
        "notes": [{"id": "guide", "title": "行程备忘", "meta": "示例章节", "file": "notes/01-guide.md"}],
        "checklist": ["确认出发交通与离线底图可用"],
        "sources": [],
    }
    pois = [
        {
            "id": "stay_anchor",
            "name": "参考住宿片区",
            "short": "参考住宿",
            "city": "main",
            "cat": "hotel",
            "lon": lon,
            "lat": lat,
            "badge": "住宿锚点",
            "from_hotel": "起点",
            "desc": "把此处替换为你的住宿片区或车站锚点，使用 ?edit=1 可在地图上直接拖拽微调。",
            "tips": "公开仓库勿填写私人具体门牌。",
            "pri": 100,
        },
        {
            "id": "spot_demo",
            "name": "示例景点地标",
            "short": "示例地标",
            "city": "main",
            "cat": "spot",
            "lon": round(lon + 0.008, 6),
            "lat": round(lat + 0.006, 6),
            "badge": "必去示例",
            "from_hotel": "步行/打车可达",
            "desc": "这是一个可自由替换或删除的示例景点。",
            "tips": "在 notes/01-guide.md 中写上相同关键词即可启用深链跳转。",
            "pri": 85,
            "note_section": "guide",
            "note_query": "示例地标",
        },
    ]
    (target / "trip.yaml").write_text(
        yaml.safe_dump(trip_meta, allow_unicode=True, sort_keys=False), encoding="utf-8", newline="\n"
    )
    (target / "pois.yaml").write_text(
        yaml.safe_dump(pois, allow_unicode=True, sort_keys=False), encoding="utf-8", newline="\n"
    )
    (target / "notes" / "01-guide.md").write_text(
        "### 示例地标备忘\n\n这里是示例笔记章节，可写 Markdown 表格、列表和注意事项。\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"INIT_OK | {target} | provider={provider}")
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    trip = load_trip(args.trip_dir)
    print(
        f"VALIDATE_OK | id={trip.config['id']} | provider={trip.provider['id']} ({trip.provider['crs']}) "
        f"| pois={len(trip.pois)} | routes={len(trip.routes)} | days={len(trip.days)} "
        f"| notes={len(trip.section_texts)}"
    )
    return 0


def _cmd_build(args: argparse.Namespace) -> int:
    trip_dir = pathlib.Path(args.trip_dir).resolve()
    out_path = pathlib.Path(args.output) if args.output else (pathlib.Path("dist") / f"{trip_dir.name}.html")
    info = build_trip(
        trip_dir=trip_dir,
        out_html=out_path,
        no_plates=bool(args.no_plates),
        cache_dir=args.cache_dir,
        check_js=not bool(args.skip_js_check),
    )
    kb = info["bytes"] / 1024
    print(
        f"BUILD_OK | {info['output']} | {kb:.1f} KB | provider={info['provider']} ({info['crs']}) "
        f"| plates={info['plates']} | pois={info['pois']} | routes={info['routes']} | js_checked={info['js_checked']}"
    )
    return 0


def _cmd_apply_patch(args: argparse.Namespace) -> int:
    res = apply_patch(args.trip_dir, args.patch_file, dry_run=bool(args.dry_run))
    print(
        f"PATCH_OK | file={res['pois_file']} | updated={len(res['updated'])} "
        f"| added={len(res['added'])} | skipped={len(res['skipped'])} | dry_run={res['dry_run']}"
    )
    return 0


def _cmd_geocode(args: argparse.Namespace) -> int:
    res = geocode_trip(args.trip_dir, only_missing=not bool(args.all), delay=float(args.delay))
    print(
        f"GEOCODE_OK | crs={res['target_crs']} | resolved={len(res['resolved'])} | failed={res['failed']}"
    )
    return 0


def _cmd_cal_grid(args: argparse.Namespace) -> int:
    trip = load_trip(args.trip_dir)
    bbox = tuple(float(x) for x in args.bbox.split(","))
    if len(bbox) != 4:
        raise ValueError("--bbox must be minLon,minLat,maxLon,maxLat")
    cache_dir = pathlib.Path(args.cache_dir).resolve() if args.cache_dir else (trip.trip_dir.parents[1] / ".cache" / "tiles")
    shown = render_cal_grid(
        trip.provider, trip.pois, bbox, int(args.zoom), pathlib.Path(args.output).resolve(), cache_dir
    )
    print(f"CAL_GRID_OK | {args.output} | pois_drawn={shown} | z={args.zoom}")
    return 0


def _cmd_import_csv(args: argparse.Namespace) -> int:
    res = import_csv(args.trip_dir, args.csv_file, default_crs=args.crs or None, dry_run=bool(args.dry_run))
    print(
        f"IMPORT_CSV_OK | file={res['pois_file']} | crs={res['target_crs']} "
        f"| imported={len(res['imported'])} | skipped={len(res['skipped'])} | dry_run={res['dry_run']}"
    )
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    trip = load_trip(args.trip_dir)
    if args.format == "geojson":
        res = export_geojson(trip, args.output)
    else:
        res = export_gpx(trip, args.output)
    print(
        f"EXPORT_OK | format={args.format} | {res['output']} "
        f"| crs={res['crs']} | pois={res['pois']} | routes={res['routes']}"
    )
    return 0


def _cmd_site(args: argparse.Namespace) -> int:
    res = build_site(
        examples_dir=args.examples_dir,
        out_dir=args.output,
        no_plates=not bool(args.with_plates),
        cache_dir=args.cache_dir or None,
    )
    print(
        f"SITE_OK | {res['output']} | demos={res['demos']} | no_plates={res['no_plates']}"
    )
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    return serve_trip(
        trip_dir=args.trip_dir,
        port=int(args.port),
        with_plates=bool(args.with_plates),
        cache_dir=args.cache_dir or None,
        open_browser=not bool(args.no_open),
    )


def _cmd_doctor(_args: argparse.Namespace) -> int:
    checks = {
        "python": sys.version.split()[0],
        "trip_atlas": __version__,
        "Pillow": importlib.util.find_spec("PIL") is not None,
        "PyYAML": importlib.util.find_spec("yaml") is not None,
        "jsonschema": importlib.util.find_spec("jsonschema") is not None,
        "node_js": shutil.which("node") is not None,
    }
    for k, v in checks.items():
        print(f"DOCTOR | {k}={v}")
    ok = checks["Pillow"] and checks["PyYAML"] and checks["jsonschema"]
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="trip-atlas", description="Offline-first interactive travel map builder.")
    p.add_argument("--version", action="version", version=f"trip-atlas {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Scaffold a new trip package directory.")
    p_init.add_argument("path")
    p_init.add_argument("--provider", choices=["gaode", "esri", "osm"], default="gaode")
    p_init.add_argument("--title", default="")
    p_init.add_argument("--city", default="")
    p_init.set_defaults(func=_cmd_init)

    p_val = sub.add_parser("validate", help="Validate trip schema, POIs, routes, and note links.")
    p_val.add_argument("trip_dir")
    p_val.set_defaults(func=_cmd_validate)

    p_bld = sub.add_parser("build", help="Compile a trip package into a single-file offline HTML map.")
    p_bld.add_argument("trip_dir")
    p_bld.add_argument("-o", "--output", default="")
    p_bld.add_argument("--no-plates", action="store_true", help="Skip downloading offline map plates (CI/fast mode).")
    p_bld.add_argument("--cache-dir", default="")
    p_bld.add_argument("--skip-js-check", action="store_true")
    p_bld.set_defaults(func=_cmd_build)

    p_pat = sub.add_parser("apply-patch", help="Apply a ?edit=1 calibrator JSON patch to pois.yaml.")
    p_pat.add_argument("trip_dir")
    p_pat.add_argument("patch_file")
    p_pat.add_argument("--dry-run", action="store_true")
    p_pat.set_defaults(func=_cmd_apply_patch)

    p_geo = sub.add_parser("geocode", help="Geocode missing POI coordinates via Nominatim.")
    p_geo.add_argument("trip_dir")
    p_geo.add_argument("--all", action="store_true", help="Re-geocode all POIs (not just missing).")
    p_geo.add_argument("--delay", type=float, default=1.1)
    p_geo.set_defaults(func=_cmd_geocode)

    p_cal = sub.add_parser("cal-grid", help="Render a coordinate grid PNG for visual verification.")
    p_cal.add_argument("trip_dir")
    p_cal.add_argument("--bbox", required=True, help="minLon,minLat,maxLon,maxLat")
    p_cal.add_argument("-z", "--zoom", type=int, default=16)
    p_cal.add_argument("-o", "--output", required=True)
    p_cal.add_argument("--cache-dir", default="")
    p_cal.set_defaults(func=_cmd_cal_grid)

    p_csv = sub.add_parser("import-csv", help="Import POIs from a UTF-8 CSV file into pois.yaml.")
    p_csv.add_argument("trip_dir")
    p_csv.add_argument("csv_file")
    p_csv.add_argument("--crs", choices=["WGS-84", "GCJ-02"], default="")
    p_csv.add_argument("--dry-run", action="store_true")
    p_csv.set_defaults(func=_cmd_import_csv)

    p_exp = sub.add_parser("export", help="Export trip POIs and routes to WGS-84 GeoJSON or GPX 1.1.")
    p_exp.add_argument("trip_dir")
    p_exp.add_argument("--format", choices=["geojson", "gpx"], required=True)
    p_exp.add_argument("-o", "--output", required=True)
    p_exp.set_defaults(func=_cmd_export)

    p_site = sub.add_parser("site", help="Build a static landing gallery site (GitHub Pages ready).")
    p_site.add_argument("examples_dir")
    p_site.add_argument("-o", "--output", default="_site")
    p_site.add_argument("--with-plates", action="store_true", help="Bake offline tile plates into gallery demos.")
    p_site.add_argument("--cache-dir", default="")
    p_site.set_defaults(func=_cmd_site)

    p_srv = sub.add_parser("serve", help="Run a localhost live-rebuild dev server with YAML save.")
    p_srv.add_argument("trip_dir")
    p_srv.add_argument("--port", type=int, default=8080)
    p_srv.add_argument("--with-plates", action="store_true")
    p_srv.add_argument("--cache-dir", default="")
    p_srv.add_argument("--no-open", action="store_true")
    p_srv.set_defaults(func=_cmd_serve)

    p_doc = sub.add_parser("doctor", help="Check local runtime environment and dependencies.")
    p_doc.set_defaults(func=_cmd_doctor)

    return p


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
