"""Schema and semantic validation tests for bundled example trips."""
from __future__ import annotations

import pathlib

import pytest
import yaml

from tripatlas.loader import load_trip

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_bundled_examples_validate():
    dali = load_trip(REPO_ROOT / "examples" / "dali-lijiang-demo")
    assert dali.provider["id"] == "gaode"
    assert dali.provider["crs"] == "GCJ-02"
    assert len(dali.pois) >= 20
    assert dali.config["has_notes_tab"] is True

    kyoto = load_trip(REPO_ROOT / "examples" / "kyoto-demo")
    assert kyoto.provider["id"] == "esri"
    assert kyoto.provider["crs"] == "WGS-84"
    assert len(kyoto.pois) >= 14
    assert kyoto.config["has_notes_tab"] is True


def test_rejects_bad_route_reference(tmp_path: pathlib.Path):
    trip = {
        "id": "bad-trip",
        "title": "Bad Trip",
        "provider": "esri",
        "views": [{"id": "c", "label": "C", "lon": 135.7, "lat": 35.0, "z": 12}],
        "routes": [{"id": "r1", "pts": ["a", "ghost"], "mode": "walk", "label": "walk"}],
    }
    pois = [{"id": "a", "name": "A", "cat": "spot", "lon": 135.7, "lat": 35.0}]
    (tmp_path / "trip.yaml").write_text(yaml.safe_dump(trip), encoding="utf-8", newline="\n")
    (tmp_path / "pois.yaml").write_text(yaml.safe_dump(pois), encoding="utf-8", newline="\n")
    with pytest.raises(ValueError, match="ghost"):
        load_trip(tmp_path)


def test_rejects_duplicate_poi_id(tmp_path: pathlib.Path):
    trip = {
        "id": "dup-trip",
        "title": "Dup Trip",
        "provider": "osm",
        "views": [{"id": "c", "label": "C", "lon": 2.3, "lat": 48.8, "z": 12}],
    }
    pois = [
        {"id": "x", "name": "X1", "cat": "spot", "lon": 2.3, "lat": 48.8},
        {"id": "x", "name": "X2", "cat": "spot", "lon": 2.31, "lat": 48.81},
    ]
    (tmp_path / "trip.yaml").write_text(yaml.safe_dump(trip), encoding="utf-8", newline="\n")
    (tmp_path / "pois.yaml").write_text(yaml.safe_dump(pois), encoding="utf-8", newline="\n")
    with pytest.raises(ValueError, match="Duplicate POI id"):
        load_trip(tmp_path)
