"""Disk-cached raster tile fetcher, offline plate stitcher, and calibration grid renderer."""
from __future__ import annotations

import base64
import concurrent.futures
import io
import math
import pathlib
import urllib.request
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from .geo import ll2t, wx, wy

USER_AGENT = "TripAtlas/0.1 (+https://github.com/yourname15/trip-atlas)"


def _format_tile_url(template: str, subdomains: list[str], z: int, x: int, y: int) -> str:
    sub = subdomains[(x + y) % len(subdomains)] if subdomains else ""
    return template.format(s=sub, z=z, x=x, y=y)


def fetch_tile(
    provider: dict[str, Any],
    z: int,
    x: int,
    y: int,
    cache_dir: pathlib.Path,
    timeout: float = 12.0,
) -> tuple[Image.Image, bool]:
    """Fetch one tile (with disk cache). Returns (image, ok)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    tp = int(provider.get("tile_px", 512))
    cf = cache_dir / f"{provider['id']}_{z}_{x}_{y}.png"
    if cf.exists() and cf.stat().st_size > 200:
        try:
            return Image.open(cf).convert("RGBA").convert("RGB"), True
        except Exception:
            cf.unlink(missing_ok=True)

    url = _format_tile_url(provider["vec_url"], provider.get("subdomains", [""]), z, x, y)
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
            im = Image.open(io.BytesIO(data)).convert("RGBA").convert("RGB")
            cf.write_bytes(data)
            return im, True
        except Exception:
            pass
    return Image.new("RGB", (tp, tp), (239, 235, 226)), False


def stitch_plate(
    provider: dict[str, Any],
    spec: dict[str, Any],
    cache_dir: pathlib.Path,
) -> dict[str, Any]:
    """Download/cache tiles for spec bbox and return an embedded JPEG data-URI plate dict."""
    pid = str(spec["id"])
    lon0, lat0, lon1, lat1 = [float(v) for v in spec["bbox"]]
    z = int(spec["z"])
    min_z = float(spec.get("min_z", 0.0))
    max_dim = int(spec.get("max_dim", 1600))
    quality = int(spec.get("quality", 82))
    tp = int(provider.get("tile_px", 512))

    x0, y1 = ll2t(lon0, lat0, z)
    x1, y0 = ll2t(lon1, lat1, z)
    tx0, tx1 = int(math.floor(x0)), int(math.floor(x1))
    ty0, ty1 = int(math.floor(y0)), int(math.floor(y1))
    coords = [(tx, ty) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)]
    if len(coords) > 196:
        raise ValueError(
            f"Plate '{pid}' at z={z} needs {len(coords)} tiles (>196). Reduce bbox or zoom."
        )

    workers = max(1, int(provider.get("max_workers", 4)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(lambda c: fetch_tile(provider, z, c[0], c[1], cache_dir), coords))
    tiles = {c: res[0] for c, res in zip(coords, results)}
    ok_count = sum(1 for _, ok in results if ok)

    canvas = Image.new("RGB", ((tx1 - tx0 + 1) * tp, (ty1 - ty0 + 1) * tp), (239, 235, 226))
    for (tx, ty), im in tiles.items():
        if im.size != (tp, tp):
            im = im.resize((tp, tp), Image.Resampling.LANCZOS)
        canvas.paste(im, ((tx - tx0) * tp, (ty - ty0) * tp))

    cx0 = max(0, int(round((x0 - tx0) * tp)))
    cy0 = max(0, int(round((y0 - ty0) * tp)))
    cx1 = min(canvas.width, max(cx0 + 1, int(round((x1 - tx0) * tp))))
    cy1 = min(canvas.height, max(cy0 + 1, int(round((y1 - ty0) * tp))))
    crop = canvas.crop((cx0, cy0, cx1, cy1))

    w, h = crop.size
    scale = min(1.0, max_dim / max(w, h))
    if scale < 1.0:
        crop = crop.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))), Image.Resampling.LANCZOS)

    crop = ImageEnhance.Color(crop).enhance(0.90)
    crop = ImageEnhance.Brightness(crop).enhance(1.01)
    crop = ImageEnhance.Contrast(crop).enhance(1.04)
    crop = ImageEnhance.Sharpness(crop).enhance(1.15)

    buf = io.BytesIO()
    crop.save(buf, format="JPEG", quality=quality, optimize=True)
    uri = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    kb = len(buf.getvalue()) // 1024
    print(
        f"PLATE_OK | {pid} | {provider['id']} z={z} | tiles={ok_count}/{len(coords)} | out={crop.size} | {kb}KB",
        flush=True,
    )
    return {
        "id": pid,
        "z": z,
        "minZ": min_z,
        "wx0": round(wx(lon0), 8),
        "wy0": round(wy(lat1), 8),
        "wx1": round(wx(lon1), 8),
        "wy1": round(wy(lat0), 8),
        "src": uri,
    }


def auto_plates(bounds: list[float], views: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Generate sensible fallback plate specs when trip.yaml omits `plates`."""
    lon0, lat0, lon1, lat1 = bounds
    span = max(lon1 - lon0, lat1 - lat0)
    if span > 1.2:
        ov_z = 9
    elif span > 0.4:
        ov_z = 11
    else:
        ov_z = 12
    specs: list[dict[str, Any]] = [
        {"id": "overview", "bbox": [lon0, lat0, lon1, lat1], "z": ov_z, "min_z": 0.0, "max_dim": 1200, "quality": 80}
    ]
    for v in views:
        if v["z"] >= 13.0:
            half = 0.018 if v["z"] >= 14.0 else 0.032
            specs.append(
                {
                    "id": f"view_{v['id']}",
                    "bbox": [v["lon"] - half, v["lat"] - half * 0.85, v["lon"] + half, v["lat"] + half * 0.85],
                    "z": min(15, max(13, int(round(v["z"])))),
                    "min_z": max(10.5, float(v["z"]) - 1.4),
                    "max_dim": 1500,
                    "quality": 82,
                }
            )
    return specs


def build_plates(
    provider: dict[str, Any],
    plate_specs: list[dict[str, Any]],
    cache_dir: pathlib.Path,
) -> list[dict[str, Any]]:
    return [stitch_plate(provider, sp, cache_dir) for sp in plate_specs]


def _get_font(sz: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for fp in candidates:
        if pathlib.Path(fp).exists():
            try:
                return ImageFont.truetype(fp, sz)
            except Exception:
                pass
    return ImageFont.load_default()


def render_cal_grid(
    provider: dict[str, Any],
    pois: list[dict[str, Any]],
    bbox: tuple[float, float, float, float],
    z: int,
    out_path: pathlib.Path,
    cache_dir: pathlib.Path,
) -> int:
    """Render a high-res coordinate grid PNG with POI crosshairs for offline inspection."""
    lon0, lat0, lon1, lat1 = bbox
    tp = int(provider.get("tile_px", 512))
    x0, y1 = ll2t(lon0, lat0, z)
    x1, y0 = ll2t(lon1, lat1, z)
    tx0, tx1 = int(math.floor(x0)), int(math.floor(x1))
    ty0, ty1 = int(math.floor(y0)), int(math.floor(y1))
    coords = [(tx, ty) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)]
    workers = max(1, int(provider.get("max_workers", 4)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        tiles = {
            c: res[0]
            for c, res in zip(coords, ex.map(lambda c: fetch_tile(provider, z, c[0], c[1], cache_dir), coords))
        }
    canvas = Image.new("RGB", ((tx1 - tx0 + 1) * tp, (ty1 - ty0 + 1) * tp))
    for (tx, ty), im in tiles.items():
        if im.size != (tp, tp):
            im = im.resize((tp, tp), Image.Resampling.LANCZOS)
        canvas.paste(im, ((tx - tx0) * tp, (ty - ty0) * tp))
    cx0, cy0 = int(round((x0 - tx0) * tp)), int(round((y0 - ty0) * tp))
    cx1, cy1 = int(round((x1 - tx0) * tp)), int(round((y1 - ty0) * tp))
    crop = canvas.crop((cx0, cy0, cx1, cy1)).convert("RGBA")
    sc = min(1.0, 2400 / max(crop.size))
    if sc < 1.0:
        crop = crop.resize((int(crop.width * sc), int(crop.height * sc)), Image.Resampling.LANCZOS)
    w, h = crop.size

    def ll2px(lon: float, lat: float) -> tuple[float, float]:
        tx, ty = ll2t(lon, lat, z)
        return ((tx - tx0) * tp - cx0) * sc, ((ty - ty0) * tp - cy0) * sc

    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    f_grid = _get_font(14)
    f_poi = _get_font(15)

    step = 0.0005 if (lon1 - lon0) <= 0.03 else 0.002
    v = math.ceil(lon0 / step) * step
    while v <= lon1 + 1e-9:
        px, _ = ll2px(v, (lat0 + lat1) / 2.0)
        is_maj = abs(round(v / (step * 2)) - v / (step * 2)) < 0.01
        col = (20, 70, 180, 125) if is_maj else (20, 70, 180, 58)
        dr.line([(px, 0), (px, h)], fill=col, width=2 if is_maj else 1)
        lbl = f"{v:.4f}"
        dr.rectangle([px + 2, 2, px + 70, 22], fill=(255, 255, 255, 210))
        dr.text((px + 4, 3), lbl, fill=(10, 40, 120, 255), font=f_grid)
        v += step

    v = math.ceil(lat0 / step) * step
    while v <= lat1 + 1e-9:
        _, py = ll2px((lon0 + lon1) / 2.0, v)
        is_maj = abs(round(v / (step * 2)) - v / (step * 2)) < 0.01
        col = (180, 40, 20, 125) if is_maj else (180, 40, 20, 58)
        dr.line([(0, py), (w, py)], fill=col, width=2 if is_maj else 1)
        lbl = f"{v:.4f}"
        dr.rectangle([2, py + 2, 70, py + 22], fill=(255, 255, 255, 210))
        dr.text((4, py + 3), lbl, fill=(130, 20, 10, 255), font=f_grid)
        v += step

    shown = 0
    for p in pois:
        lon, lat = float(p["lon"]), float(p["lat"])
        if not (lon0 <= lon <= lon1 and lat0 <= lat <= lat1):
            continue
        px, py = ll2px(lon, lat)
        approx = bool(p.get("approx", False))
        c = (220, 0, 180, 255) if approx else (0, 150, 70, 255)
        dr.ellipse([px - 9, py - 9, px + 9, py + 9], outline=c, width=3)
        dr.line([(px - 14, py), (px + 14, py)], fill=c, width=2)
        dr.line([(px, py - 14), (px, py + 14)], fill=c, width=2)
        tag = f"{p.get('short', p['id'])} ({'≈' if approx else '✓'})"
        tw = max(48, len(tag) * 13)
        dr.rectangle([px + 11, py - 11, px + 15 + tw, py + 11], fill=(255, 255, 255, 230), outline=c, width=1)
        dr.text((px + 13, py - 10), tag, fill=(20, 20, 20, 255), font=f_poi)
        shown += 1

    out_im = Image.alpha_composite(crop, ov).convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_im.save(out_path, format="PNG")
    return shown
