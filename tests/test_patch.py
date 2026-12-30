"""Tests for applying ?edit=1 coordinate calibration JSON patches."""
from __future__ import annotations

import json
import pathlib

import yaml

from tripatlas.patch import apply_patch


def test_apply_patch_update_and_add(tmp_path: pathlib.Path):
    trip = {
        "id": "p-test",
        "title": "Patch Test",
        "provider": "gaode",
        "views": [{"id": "c", "label": "C", "lon": 100.16, "lat": 25.69, "z": 14}],
    }
    pois = [
        {"id": "p1", "name": "Point 1", "short": "P1", "cat": "food", "lon": 100.16, "lat": 25.69, "approx": True}
    ]
    (tmp_path / "trip.yaml").write_text(yaml.safe_dump(trip), encoding="utf-8", newline="\n")
    (tmp_path / "pois.yaml").write_text(yaml.safe_dump(pois), encoding="utf-8", newline="\n")

    patch_fp = tmp_path / "patch.json"
    patch_fp.write_text(
        json.dumps(
            {
                "trip_id": "p-test",
                "crs": "GCJ-02",
                "updated": {"p1": {"lon": 100.161234, "lat": 25.691234, "approx": False}},
                "added": [
                    {"id": "p2", "name": "Cafe", "short": "Cafe", "cat": "food", "lon": 100.162, "lat": 25.692}
                ],
            }
        ),
        encoding="utf-8",
        newline="\n",
    )

    dry = apply_patch(tmp_path, patch_fp, dry_run=True)
    assert dry["updated"] == ["p1"] and dry["added"] == ["p2"]
    assert len(yaml.safe_load((tmp_path / "pois.yaml").read_text(encoding="utf-8"))) == 1

    res = apply_patch(tmp_path, patch_fp, dry_run=False)
    assert res["updated"] == ["p1"] and res["added"] == ["p2"]
    raw_after = (tmp_path / "pois.yaml").read_text(encoding="utf-8")
    assert "\r" not in raw_after
    after = yaml.safe_load(raw_after)
    assert len(after) == 2
    assert after[0]["lon"] == 100.161234 and after[0]["approx"] is False
    assert after[1]["id"] == "p2"
