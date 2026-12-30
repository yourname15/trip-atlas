"""Static demo gallery site generator (GitHub Pages ready, zero external deps)."""
from __future__ import annotations

import html
import pathlib
from typing import Any

from . import __version__
from .builder import build_trip
from .loader import load_trip


def _render_index_html(cards: list[dict[str, Any]]) -> str:
    card_html = []
    for c in cards:
        badge_cls = "badge-cn" if c["crs"] == "GCJ-02" else "badge-global"
        lang_pill = "EN" if c.get("lang") == "en" else "中文"
        card_html.append(
            f"""
      <article class="card">
        <div class="card-top">
          <span class="badge {badge_cls}">{html.escape(c['provider_name'])}</span>
          <span class="crs-tag">{html.escape(c['crs'])} · {lang_pill}</span>
        </div>
        <h2>{html.escape(c['title'])}</h2>
        <p class="sub">{html.escape(c['subtitle'])}</p>
        <div class="stats">
          <span><strong>{c['pois']}</strong> 点位</span>
          <span><strong>{c['routes']}</strong> 路线</span>
          <span><strong>{c['days']}</strong> 天行程</span>
        </div>
        <div class="actions">
          <a class="btn primary" href="demos/{html.escape(c['slug'])}.html">打开交互地图</a>
          <a class="btn ghost" href="demos/{html.escape(c['slug'])}.html?edit=1">进入 ?edit=1 校准</a>
        </div>
      </article>"""
        )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>TripAtlas — 单文件离线可交互旅游地图构建器</title>
<style>
  :root {{
    --paper: #F7F3EA;
    --surface: #FFFDF8;
    --surface-alt: #EFE9DC;
    --ink: #1A2322;
    --ink-soft: #4A5653;
    --line: rgba(29, 67, 99, 0.16);
    --indigo: #1D4363;
    --indigo-deep: #10263A;
    --teal: #166C68;
    --vermilion: #B83B2A;
    --gold: #A87624;
    --serif: "Songti SC", "STSong", "Noto Serif SC", "SimSun", Georgia, serif;
    --sans: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", system-ui, sans-serif;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  code {{ white-space: nowrap; font-family: ui-monospace, Consolas, monospace; font-size: 0.92em; }}
  body {{
    font-family: var(--sans);
    background: var(--paper);
    color: var(--ink);
    line-height: 1.65;
    padding: 0 18px 48px;
  }}
  .wrap {{ max-width: 960px; margin: 0 auto; }}
  header {{
    padding: 46px 0 28px;
    border-bottom: 1.5px solid var(--line);
    margin-bottom: 28px;
  }}
  .eyebrow {{
    display: inline-block;
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 0.8px;
    color: var(--vermilion);
    background: #FCECE9;
    padding: 3px 11px;
    border-radius: 999px;
    margin-bottom: 12px;
  }}
  h1 {{
    font-family: var(--serif);
    font-size: clamp(28px, 4.4vw, 42px);
    color: var(--indigo-deep);
    line-height: 1.2;
    margin-bottom: 12px;
  }}
  .lead {{ font-size: 15.5px; color: var(--ink-soft); max-width: 720px; }}
  .hero-links {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 18px; }}
  .grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    gap: 18px;
    margin-bottom: 30px;
  }}
  .card {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 16px;
    padding: 20px;
    box-shadow: 0 10px 26px rgba(16, 38, 58, 0.08);
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}
  .card-top {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
  .badge {{
    font-size: 11.4px;
    font-weight: 800;
    padding: 3px 10px;
    border-radius: 999px;
  }}
  .badge-cn {{ background: #FCECE9; color: var(--vermilion); }}
  .badge-global {{ background: #E6F3F1; color: var(--teal); }}
  .crs-tag {{
    font-family: ui-monospace, Consolas, monospace;
    font-size: 11px;
    font-weight: 700;
    color: var(--indigo);
  }}
  .card h2 {{ font-family: var(--serif); font-size: 20px; color: var(--indigo-deep); }}
  .sub {{ font-size: 13.4px; color: var(--ink-soft); flex: 1; }}
  .stats {{
    display: flex;
    gap: 16px;
    padding: 10px 12px;
    background: var(--surface-alt);
    border-radius: 10px;
    font-size: 13px;
    color: var(--ink-soft);
  }}
  .stats strong {{ color: var(--indigo-deep); font-size: 15px; }}
  .actions {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 4px; }}
  .btn {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    text-decoration: none;
    font-size: 13px;
    font-weight: 800;
    padding: 8px 14px;
    border-radius: 10px;
    border: 1px solid var(--line);
    transition: transform .12s ease;
  }}
  .btn:hover {{ transform: translateY(-1px); }}
  .btn.primary {{ background: var(--indigo-deep); color: #F9E3A6; border-color: var(--indigo-deep); }}
  .btn.ghost {{ background: var(--surface-alt); color: var(--indigo); }}
  .box {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 18px 20px;
    margin-bottom: 20px;
  }}
  .box h3 {{ font-family: var(--serif); font-size: 18px; color: var(--indigo); margin-bottom: 10px; }}
  pre {{
    background: var(--indigo-deep);
    color: #F4EFE3;
    padding: 14px 16px;
    border-radius: 10px;
    overflow-x: auto;
    font-size: 12.6px;
    line-height: 1.55;
    font-family: ui-monospace, Consolas, monospace;
  }}
  .feats {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 12px;
    margin-top: 10px;
    font-size: 13.2px;
    color: var(--ink-soft);
  }}
  .feats div {{ background: var(--surface-alt); padding: 10px 12px; border-radius: 10px; }}
  .feats strong {{ display: block; color: var(--indigo-deep); margin-bottom: 2px; }}
  footer {{ text-align: center; font-size: 12.4px; color: var(--ink-soft); margin-top: 28px; }}
  footer a {{ color: var(--indigo); font-weight: 700; text-decoration: none; }}
</style>
</head>
<body>
  <div class="wrap">
    <header>
      <span class="eyebrow">TRIPATLAS v{html.escape(__version__)} · MIT OPEN SOURCE</span>
      <h1>单文件离线可交互旅游地图构建器</h1>
      <p class="lead">用声明式 YAML 管行程、用 Git 做版本控制，一键编译成手机与电脑都能秒开的离线 HTML 地图；同时支持高德 <strong>GCJ-02</strong> 与 Esri Topo / OSM <strong>WGS-84</strong> 双坐标系、实时 GPS 定位、打卡进度追踪与内置 <code>?edit=1</code> 拖拽校准。</p>
      <div class="hero-links">
        <a class="btn primary" href="https://github.com/yourname15/trip-atlas" target="_blank" rel="noopener">GitHub 仓库</a>
        <a class="btn ghost" href="#quickstart">快速开始</a>
      </div>
    </header>

    <section class="grid">
      {"".join(card_html)}
    </section>

    <section class="box">
      <h3>核心能力一览</h3>
      <div class="feats">
        <div><strong>双坐标系无缝切换</strong>高德 GCJ-02 / Esri Topo &amp; OSM WGS-84，自动切换高德或 Google/Apple Maps 导航深链。</div>
        <div><strong>实时 GPS 自动纠偏</strong>内置标准 WGS-84 → GCJ-02 算法，手机点击 <code>◎</code> 定位并计算距每个景点直线距离。</div>
        <div><strong>可视化拖拽校准</strong>任意地图 URL 末尾加 <code>?edit=1</code> 拖动微调门牌或新建点位，导出补丁回写 Git。</div>
        <div><strong>CSV / GeoJSON / GPX</strong>支持批量表格导入，以及导出标准 WGS-84 GeoJSON 和 GPX 1.1 轨迹点。</div>
      </div>
    </section>

    <section class="box" id="quickstart">
      <h3>3 条命令创建你的专属地图</h3>
      <pre>git clone https://github.com/yourname15/trip-atlas.git
cd trip-atlas &amp;&amp; python -m pip install -e ".[dev]"
trip-atlas init trips/local/my-trip --provider gaode
trip-atlas build trips/local/my-trip -o dist/my-trip.html</pre>
    </section>

    <footer>
      Built with <a href="https://github.com/yourname15/trip-atlas">TripAtlas</a> · MIT License · 公开样例不含任何私人门牌或第三方书籍版权正文
    </footer>
  </div>
</body>
</html>
"""


def build_site(
    examples_dir: pathlib.Path | str,
    out_dir: pathlib.Path | str,
    no_plates: bool = True,
    cache_dir: pathlib.Path | str | None = None,
) -> dict[str, Any]:
    """Build all trip packages under examples_dir into a static landing gallery site."""
    edir = pathlib.Path(examples_dir).resolve()
    odir = pathlib.Path(out_dir).resolve()
    demos_dir = odir / "demos"
    demos_dir.mkdir(parents=True, exist_ok=True)

    trip_dirs = sorted(
        d
        for d in edir.iterdir()
        if d.is_dir() and any((d / f"trip{ext}").exists() for ext in (".yaml", ".yml", ".json"))
    )
    if not trip_dirs:
        raise FileNotFoundError(f"No trip packages found under {edir}")

    cards: list[dict[str, Any]] = []
    for tdir in trip_dirs:
        trip = load_trip(tdir)
        slug = tdir.name
        build_trip(
            trip_dir=tdir,
            out_html=demos_dir / f"{slug}.html",
            no_plates=no_plates,
            cache_dir=cache_dir,
            check_js=True,
        )
        cards.append(
            {
                "slug": slug,
                "title": trip.config["title"],
                "subtitle": trip.config.get("subtitle", ""),
                "provider_name": trip.provider["name"],
                "crs": trip.provider["crs"],
                "lang": trip.config.get("lang", "zh"),
                "pois": len(trip.pois),
                "routes": len(trip.routes),
                "days": len(trip.days),
            }
        )

    index_path = odir / "index.html"
    index_path.write_text(_render_index_html(cards), encoding="utf-8", newline="\n")
    return {"output": str(index_path), "demos": [c["slug"] for c in cards], "no_plates": no_plates}
