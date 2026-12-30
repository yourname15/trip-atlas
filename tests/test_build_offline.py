"""End-to-end offline build & CLI tests (zero network required)."""
from __future__ import annotations

import pathlib
import re

from tripatlas.builder import build_trip
from tripatlas.cli import main as cli_main

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXT_DEP_RE = re.compile(r'<(?:script|link)\b[^>]+(?:src|href)="https?://', re.I)


def test_offline_build_all_examples(tmp_path: pathlib.Path):
    for slug in ("dali-lijiang-demo", "kyoto-demo", "paris-demo"):
        out_fp = tmp_path / f"{slug}.html"
        info = build_trip(REPO_ROOT / "examples" / slug, out_fp, no_plates=True, check_js=True)
        assert out_fp.exists()
        assert info["bytes"] > 25_000
        assert info["plates"] == 0
        txt = out_fp.read_text(encoding="utf-8")
        assert "\r" not in txt
        assert not EXT_DEP_RE.search(txt), f"External script/link dep found in {slug}"
        assert "editPatch" in txt and "tripatlas-patch-" in txt


def test_cli_init_validate_build_roundtrip(tmp_path: pathlib.Path):
    trip_dir = tmp_path / "sample-trip"
    out_html = tmp_path / "sample.html"
    assert cli_main(["init", str(trip_dir), "--provider", "osm", "--city", "Paris"]) == 0
    assert cli_main(["validate", str(trip_dir)]) == 0
    assert cli_main(["build", str(trip_dir), "--no-plates", "-o", str(out_html)]) == 0
    assert out_html.exists()
