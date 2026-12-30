"""Tests for CSV import, GeoJSON/GPX export, static site gallery, and doctor CLI."""
from __future__ import annotations

import json
import pathlib
import xml.etree.ElementTree as ET

import yaml

from tripatlas.cli import main as cli_main
from tripatlas.geo import gcj02_to_wgs84, wgs84_to_gcj02
from tripatlas.interop import export_geojson, export_gpx, import_csv
from tripatlas.loader import load_trip
from tripatlas.site import build_site

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_import_csv_converts_wgs84_to_gcj02_and_dedups(tmp_path: pathlib.Path):
    trip = {
        "id": "csv-test",
        "title": "CSV Test",
        "provider": "gaode",
        "views": [{"id": "c", "label": "C", "lon": 100.16, "lat": 25.69, "z": 14}],
    }
    pois = [
        {"id": "cafe", "name": "Existing Cafe", "short": "Exist", "cat": "food", "lon": 100.16, "lat": 25.69}
    ]
    (tmp_path / "trip.yaml").write_text(yaml.safe_dump(trip), encoding="utf-8", newline="\n")
    (tmp_path / "pois.yaml").write_text(yaml.safe_dump(pois), encoding="utf-8", newline="\n")

    csv_fp = tmp_path / "new.csv"
    csv_fp.write_text(
        "\ufeffid,name,cat,lon,lat,crs,sub_type\n"
        "cafe,New Cafe,food,100.1600,25.6940,WGS-84,cafe\n"
        ",Missing Coords,spot,,,WGS-84,\n",
        encoding="utf-8",
        newline="\n",
    )

    dry = import_csv(tmp_path, csv_fp, dry_run=True)
    assert dry["imported"] == ["cafe_2"] and dry["skipped"] == ["row_2"]
    assert len(yaml.safe_load((tmp_path / "pois.yaml").read_text(encoding="utf-8"))) == 1

    res = import_csv(tmp_path, csv_fp, dry_run=False)
    assert res["imported"] == ["cafe_2"]
    raw_after = (tmp_path / "pois.yaml").read_text(encoding="utf-8")
    assert "\r" not in raw_after
    after = yaml.safe_load(raw_after)
    assert len(after) == 2
    glon, glat = wgs84_to_gcj02(100.1600, 25.6940)
    assert abs(after[1]["lon"] - glon) < 1e-5
    assert abs(after[1]["lat"] - glat) < 1e-5
    assert after[1]["sub_type"] == "cafe"


def test_export_geojson_and_gpx_wgs84(tmp_path: pathlib.Path):
    trip = load_trip(REPO_ROOT / "examples" / "dali-lijiang-demo")
    gj_fp = tmp_path / "dali.geojson"
    info_gj = export_geojson(trip, gj_fp)
    assert info_gj["pois"] == len(trip.pois) and info_gj["routes"] == len(trip.routes)
    raw_gj = gj_fp.read_text(encoding="utf-8")
    assert "\r" not in raw_gj
    fc = json.loads(raw_gj)
    assert fc["type"] == "FeatureCollection"
    pts = [f for f in fc["features"] if f["geometry"]["type"] == "Point"]
    lines = [f for f in fc["features"] if f["geometry"]["type"] == "LineString"]
    assert len(pts) == len(trip.pois) and len(lines) == len(trip.routes)
    exp_lon, exp_lat = gcj02_to_wgs84(trip.pois[0]["lon"], trip.pois[0]["lat"])
    got_lon, got_lat = pts[0]["geometry"]["coordinates"]
    assert abs(got_lon - exp_lon) < 1e-5 and abs(got_lat - exp_lat) < 1e-5

    gpx_fp = tmp_path / "dali.gpx"
    info_gpx = export_gpx(trip, gpx_fp)
    assert info_gpx["pois"] == len(trip.pois) and info_gpx["routes"] == len(trip.routes)
    raw_gpx = gpx_fp.read_text(encoding="utf-8")
    assert "\r" not in raw_gpx
    root = ET.fromstring(raw_gpx)
    ns = {"g": "http://www.topografix.com/GPX/1/1"}
    assert len(root.findall("g:wpt", ns)) == len(trip.pois)
    assert len(root.findall("g:rte", ns)) == len(trip.routes)


def test_build_site_and_doctor(tmp_path: pathlib.Path):
    out_dir = tmp_path / "site"
    res = build_site(REPO_ROOT / "examples", out_dir, no_plates=True)
    idx = out_dir / "index.html"
    assert idx.exists()
    assert "dali-lijiang-demo" in res["demos"] and "kyoto-demo" in res["demos"] and "paris-demo" in res["demos"]
    assert (out_dir / "demos" / "dali-lijiang-demo.html").exists()
    assert (out_dir / "demos" / "kyoto-demo.html").exists()
    assert (out_dir / "demos" / "paris-demo.html").exists()
    idx_txt = idx.read_text(encoding="utf-8")
    assert "\r" not in idx_txt and "?edit=1" in idx_txt
    assert cli_main(["doctor"]) == 0
