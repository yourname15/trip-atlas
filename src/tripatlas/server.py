"""Localhost-only live-rebuild dev server with one-click ?edit=1 YAML save."""
from __future__ import annotations

import json
import pathlib
import tempfile
import threading
import webbrowser
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .builder import build_trip
from .patch import apply_patch


def _latest_mtime(trip_dir: pathlib.Path) -> float:
    mt = 0.0
    for pattern in ("trip.*", "pois.*", "notes/*.md"):
        for fp in trip_dir.glob(pattern):
            try:
                mt = max(mt, fp.stat().st_mtime)
            except OSError:
                pass
    return mt


class _DevState:
    def __init__(self, trip_dir: pathlib.Path, with_plates: bool = False, cache_dir: str | None = None):
        self.trip_dir = trip_dir.resolve()
        self.with_plates = with_plates
        self.cache_dir = cache_dir
        self.lock = threading.Lock()
        self.last_mtime = -1.0
        self.cached_html = b""
        self.tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="tripatlas-serve-"))
        self.out_html = self.tmp_dir / "index.html"

    def get_html(self) -> bytes:
        with self.lock:
            cur_mt = _latest_mtime(self.trip_dir)
            if not self.cached_html or cur_mt > self.last_mtime:
                build_trip(
                    trip_dir=self.trip_dir,
                    out_html=self.out_html,
                    no_plates=not self.with_plates,
                    cache_dir=self.cache_dir,
                    check_js=False,
                )
                self.cached_html = self.out_html.read_bytes()
                self.last_mtime = _latest_mtime(self.trip_dir)
            return self.cached_html

    def invalidate(self) -> None:
        with self.lock:
            self.last_mtime = -1.0


class _Handler(BaseHTTPRequestHandler):
    def __init__(self, *args: Any, dev_state: _DevState, **kwargs: Any):
        self.dev_state = dev_state
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            try:
                body = self.dev_state.get_html()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as exc:
                msg = f"TripAtlas build error: {exc}".encode("utf-8")
                self.send_response(500)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(msg)))
                self.end_headers()
                self.wfile.write(msg)
            return
        if path == "/__tripatlas/health":
            self._send_json(200, {"ok": True, "trip_dir": str(self.dev_state.trip_dir)})
            return
        self.send_response(404)
        self.end_headers()

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path != "/__tripatlas/apply-patch":
            self.send_response(404)
            self.end_headers()
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(min(length, 2_000_000))
            payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict) or ("updated" not in payload and "added" not in payload):
                self._send_json(400, {"ok": False, "error": "Expected JSON object with 'updated' or 'added'"})
                return
            patch_fp = self.dev_state.tmp_dir / "pending_patch.json"
            patch_fp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
            res = apply_patch(self.dev_state.trip_dir, patch_fp, dry_run=False)
            self.dev_state.invalidate()
            self._send_json(200, {"ok": True, **res})
        except Exception as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})


def create_dev_server(
    trip_dir: pathlib.Path | str,
    port: int = 8080,
    with_plates: bool = False,
    cache_dir: str | None = None,
) -> ThreadingHTTPServer:
    """Create a localhost-only (127.0.0.1) TripAtlas dev server instance."""
    state = _DevState(pathlib.Path(trip_dir), with_plates=with_plates, cache_dir=cache_dir)
    handler = partial(_Handler, dev_state=state)
    return ThreadingHTTPServer(("127.0.0.1", int(port)), handler)


def serve_trip(
    trip_dir: pathlib.Path | str,
    port: int = 8080,
    with_plates: bool = False,
    cache_dir: str | None = None,
    open_browser: bool = True,
) -> int:
    """Run the localhost live-rebuild dev server until interrupted."""
    server = create_dev_server(trip_dir, port=port, with_plates=with_plates, cache_dir=cache_dir)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}/"
    print(f"SERVE_OK | preview={url} | edit={url}?edit=1", flush=True)
    if open_browser:
        try:
            webbrowser.open(url + "?edit=1")
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSERVE_STOPPED", flush=True)
    finally:
        server.server_close()
    return 0
