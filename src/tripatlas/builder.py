"""Single-file offline HTML builder with syntax & hygiene verification."""
from __future__ import annotations

import html
import json
import pathlib
import re
import shutil
import subprocess
import tempfile
from typing import Any

from .loader import load_trip
from .tiles import auto_plates, build_plates

TEMPLATE_PATH = pathlib.Path(__file__).resolve().parent / "templates" / "map.html"


def _safe_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def _render_compare_tables(tables: list[dict[str, Any]]) -> str:
    out: list[str] = []
    for tbl in tables:
        title = str(tbl.get("title", "")).strip()
        headers = [str(h) for h in tbl.get("headers", [])]
        rows = tbl.get("rows", [])
        th = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
        trs = "".join(
            "<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r[: len(headers)]) + "</tr>"
            for r in rows
        )
        t_html = f'<div class="sec-mini"><span>{html.escape(title)}</span></div>' if title else ""
        out.append(f'{t_html}<table class="mini-tbl"><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>')
    return "\n".join(out)


def build_trip(
    trip_dir: pathlib.Path | str,
    out_html: pathlib.Path | str,
    no_plates: bool = False,
    cache_dir: pathlib.Path | str | None = None,
    check_js: bool = True,
) -> dict[str, Any]:
    """Compile a trip package into a standalone single-file offline interactive HTML map."""
    trip = load_trip(trip_dir)
    cdir = pathlib.Path(cache_dir).resolve() if cache_dir else (trip.trip_dir.parents[1] / ".cache" / "tiles")

    plates: list[dict[str, Any]] = []
    if not no_plates:
        specs = trip.raw_trip_meta.get("plates") or auto_plates(trip.config["bounds"], trip.config["views"])
        plates = build_plates(trip.provider, specs, cdir)

    meta = trip.raw_trip_meta
    trivia = [[str(t["title"]), str(t["body"])] for t in meta.get("trivia", [])]
    compare_html = _render_compare_tables(meta.get("compare_tables", []))
    callouts = [
        {"title": str(c["title"]), "body": str(c["body"]), "tone": str(c.get("tone", "info"))}
        for c in meta.get("callouts", [])
    ]
    sources = [[str(s["tag"]), str(s["title"]), str(s["url"])] for s in meta.get("sources", [])]
    checklist = [str(x) for x in meta.get("checklist", [])]

    tpl = TEMPLATE_PATH.read_text(encoding="utf-8")
    out = tpl
    repls = {
        "__TITLE__": html.escape(trip.config["title"]),
        "__SUBTITLE__": html.escape(trip.config["subtitle"]),
        "__CONFIG_JSON__": _safe_json(trip.config),
        "__PLATES_JSON__": _safe_json(plates),
        "__MEDIA_JSON__": _safe_json(trip.media),
        "__POIS_JSON__": _safe_json(trip.pois),
        "__ROUTES_JSON__": _safe_json(trip.routes),
        "__DAYS_JSON__": _safe_json(trip.days),
        "__TRIVIA_JSON__": _safe_json(trivia),
        "__CALLOUTS_JSON__": _safe_json(callouts),
        "__SOURCES_JSON__": _safe_json(sources),
        "__CHECKLIST_JSON__": _safe_json(checklist),
        "__COMPARE_HTML__": compare_html,
        "__NOTES_HTML__": trip.notes_html,
    }
    for k, v in repls.items():
        out = out.replace(k, v)

    out_path = pathlib.Path(out_html).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(out, encoding="utf-8", newline="\n")

    if "\r" in out:
        raise AssertionError("Generated HTML contains CRLF line endings")
    ext_deps = re.findall(r'<(?:script|link)\b[^>]+(?:src|href)="https?://', out, re.I)
    if ext_deps:
        raise AssertionError(f"External script/link dependencies found: {ext_deps}")

    js_checked = False
    if check_js and shutil.which("node"):
        scripts = re.findall(r"<script[^>]*>(.*?)</script>", out, re.S)
        if len(scripts) != 1:
            raise AssertionError(f"Expected exactly 1 inline <script> block, got {len(scripts)}")
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
            tf.write(scripts[0])
            jsp = pathlib.Path(tf.name)
        try:
            res = subprocess.run(["node", "--check", str(jsp)], capture_output=True, text=True)
            if res.returncode != 0:
                raise AssertionError(f"node --check failed:\n{res.stderr}")
            js_checked = True
        finally:
            jsp.unlink(missing_ok=True)

    return {
        "output": str(out_path),
        "bytes": out_path.stat().st_size,
        "plates": len(plates),
        "pois": len(trip.pois),
        "routes": len(trip.routes),
        "days": len(trip.days),
        "provider": trip.provider["id"],
        "crs": trip.provider["crs"],
        "js_checked": js_checked,
    }
