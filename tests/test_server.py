"""Tests for the localhost-only live-rebuild dev server and YAML save endpoint."""
from __future__ import annotations

import json
import pathlib
import threading
import urllib.request

import yaml

from tripatlas.server import create_dev_server


def test_dev_server_get_and_apply_patch_roundtrip(tmp_path: pathlib.Path):
    trip = {
        "id": "srv-test",
        "title": "Server Test",
        "provider": "osm",
        "lang": "en",
        "views": [{"id": "c", "label": "Center", "lon": 2.34, "lat": 48.86, "z": 13}],
    }
    pois = [
        {"id": "p1", "name": "Old Spot", "short": "Old", "cat": "spot", "lon": 2.34, "lat": 48.86}
    ]
    (tmp_path / "trip.yaml").write_text(yaml.safe_dump(trip), encoding="utf-8", newline="\n")
    (tmp_path / "pois.yaml").write_text(yaml.safe_dump(pois), encoding="utf-8", newline="\n")

    srv = create_dev_server(tmp_path, port=0, with_plates=False)
    port = srv.server_address[1]
    assert srv.server_address[0] == "127.0.0.1"
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r1:
            html1 = r1.read().decode("utf-8")
            assert r1.status == 200 and "Old Spot" in html1

        payload = {
            "trip_id": "srv-test",
            "crs": "WGS-84",
            "updated": {
                "p1": {"lon": 2.35, "lat": 48.87, "name": "Renamed Spot", "short": "New"}
            },
            "added": [],
        }
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/__tripatlas/apply-patch",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as r2:
            res = json.loads(r2.read().decode("utf-8"))
            assert r2.status == 200 and res["ok"] is True and res["updated"] == ["p1"]

        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r3:
            html2 = r3.read().decode("utf-8")
            assert "Renamed Spot" in html2
    finally:
        srv.shutdown()
        srv.server_close()
        thread.join(timeout=3)
