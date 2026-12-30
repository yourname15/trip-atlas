# TripAtlas

> **单文件离线可交互旅游地图构建器** — 用声明式 YAML 管行程、用 Git 做版本控制、一键编译成手机/电脑都能离线秒开的 HTML 地图，并支持国内外双坐标系（高德 `GCJ-02` & Esri Topo/OSM `WGS-84`）及内置可视化拖拽校准器（`?edit=1`）。

**TripAtlas** compiles declarative trip packages (`trip.yaml`, `pois.yaml`, `notes/*.md`) into a standalone, zero-dependency, offline-first interactive HTML travel map — with GPU-lockstep pan/zoom, collision-free labels, mobile 3-detent bottom sheet, Markdown guide deep-links, multi-CRS support (`GCJ-02` / `WGS-84`), and a built-in `?edit=1` drag-to-calibrate patch workflow.

---

## 核心特性 / Highlights

- **引擎与行程彻底解耦**：改行程只需编辑 `trip.yaml` / `pois.yaml` / `notes/*.md`，无需改前端代码，Git diff 清爽可读。
- **国内外多坐标系通用**：
  - `gaode`（高德矢量 + 卫星，**GCJ-02**，自动生成高德地图导航/搜门牌深链）
  - `esri`（Esri World Topo Map + World Imagery 卫星，**WGS-84**，免 API Key，自动生成 Google Maps & Apple Maps 深链）
  - `osm`（OpenStreetMap 标准底图 + Esri 卫星，**WGS-84**）
  - 内置标准 `wgs84_to_gcj02` / `gcj02_to_wgs84` 转换，支持在 `pois.yaml` 里混用源坐标系自动归一化。
- **单文件离线优先**：把指定区域的矢量瓦片拼接烘焙为 Base64 JPEG 底板内嵌进单个 `.html` 文件，没信号也能查地图、看路线、翻笔记；有网时自动叠加高清实时瓦片（最高 z18）。
- **零依赖可视化校准 (`?edit=1`)**：编出的 HTML 默认完全清爽；只需在 URL 末尾加上 `?edit=1`，即可直接在高清瓦片上拖拽任意点位微调门牌或新建点位，一键导出精简 JSON 补丁并用 `trip-atlas apply-patch` 写回仓库。
- **移动端体验打磨**：390px 窄屏双行零溢出顶栏、3 档可拖拽抽屉（peek/half/full）、分类徽章与金边精选标识、2-pass 6 方向防重合文字标注、自适应比例尺（10m–50km）、按距离排序抽屉列表与 Markdown 攻略高亮深链跳转。
- **隐私与版权隔离设计**：个人真实行程（酒店门牌、私密日程、个人收藏文档）放在 `trips/local/`，默认被 `.gitignore` 严格忽略，可安全地把工具仓库公开托管。

---

## 快速上手 / Quickstart

### 1. 安装（Python 3.10+）

```bash
git clone https://github.com/yourname15/trip-atlas.git
cd trip-atlas
python -m pip install -e ".[dev]"
```

### 2. 直接编译自带公开样例

```bash
# 国内样例（高德 GCJ-02，大理 + 丽江原创脱敏版）
trip-atlas validate examples/dali-lijiang-demo
trip-atlas build examples/dali-lijiang-demo -o dist/dali-lijiang-demo.html

# 海外样例（Esri Topo WGS-84，京都原创版）
trip-atlas validate examples/kyoto-demo
trip-atlas build examples/kyoto-demo -o dist/kyoto-demo.html
```

CI 或无网环境下可加 `--no-plates` 跳过离线底板抓取，仅编译引擎与交互逻辑：

```bash
trip-atlas build examples/kyoto-demo --no-plates -o dist/kyoto-demo.html
```

### 3. 新建你自己的私人行程（自动忽略不入库）

```bash
trip-atlas init trips/local/my-trip --provider gaode --title "我的周末地图" --city "大理"
# 也可以用 --provider esri 或 --provider osm 创建海外行程
trip-atlas validate trips/local/my-trip
trip-atlas build trips/local/my-trip -o dist/my-trip.html
```

---

## 可视化拖拽校准流程 (`?edit=1`)

1. 在浏览器打开编好的 `dist/my-trip.html?edit=1`（或末尾加 `#edit`）。
2. 底部会出现校准栏：**直接拖动任意点位**即可微调精确门牌坐标；点击 **`+ 新建点`** 可在地图空白处落新点。
3. 点击 **`导出补丁 (N)`** 下载 `tripatlas-patch-<trip_id>.json`（同时弹出可一键复制的 JSON 窗口）。
4. 回到终端执行：

```bash
trip-atlas apply-patch trips/local/my-trip path/to/tripatlas-patch-my-trip.json --dry-run
trip-atlas apply-patch trips/local/my-trip path/to/tripatlas-patch-my-trip.json
trip-atlas build trips/local/my-trip -o dist/my-trip.html
```

---

## CLI 命令一览

| 命令 | 作用 |
| --- | --- |
| `trip-atlas init <dir> --provider gaode\|esri\|osm` | 生成新行程包骨架 |
| `trip-atlas validate <trip_dir>` | 校验 `schemas/trip.schema.json`、POI/路线引用、Markdown 深链匹配 |
| `trip-atlas geocode <trip_dir> [--all] [--delay 1.1]` | 串行调用 Nominatim 补全缺失坐标（自动按 `GCJ-02/WGS-84` 转换） |
| `trip-atlas build <trip_dir> [-o out.html] [--no-plates]` | 烘焙离线底板并编译为单文件离线 HTML（含 `node --check` 校验） |
| `trip-atlas apply-patch <trip_dir> <patch.json> [--dry-run]` | 把 `?edit=1` 导出的校准补丁合并回 `pois.yaml` |
| `trip-atlas cal-grid <trip_dir> --bbox lon0,lat0,lon1,lat1 -z 16 -o grid.png` | 输出带经纬网格与点位十字标的校对图 |

---

## 目录结构

```text
trip-atlas/
├── schemas/trip.schema.json      # trip.yaml 正式 JSON Schema
├── src/tripatlas/
│   ├── geo.py                    # 标准 WGS-84 ↔ GCJ-02、墨卡托与距离计算
│   ├── providers.py              # 高德 / Esri Topo / OSM 底图注册表
│   ├── tiles.py                  # 瓦片缓存、底板拼接、校对网格图
│   ├── notes.py                  # Markdown → HTML（表格/折叠索引）与深链校验
│   ├── loader.py                 # 行程读取、坐标归一化与 Schema 校验
│   ├── patch.py                  # ?edit=1 JSON 补丁合并
│   ├── geocode.py                # 限速安全 Nominatim 地理编码
│   ├── builder.py                # 单文件 HTML 编译器与安全检查
│   ├── cli.py                    # CLI 入口
│   └── templates/map.html        # 通用前端地图引擎 + 内置校准器
├── examples/
│   ├── dali-lijiang-demo/        # 国内双城脱敏原创样例（GCJ-02）
│   └── kyoto-demo/               # 海外单城原创样例（WGS-84）
├── trips/README.md               # 私人行程隔离说明（trips/local/ 在 .gitignore）
├── tests/                        # pytest 单元测试与无网构建验证
└── .github/workflows/ci.yml      # GitHub Actions CI
```

## License

MIT License. Demo trips contain only original, sanitized sample data. Tile providers and third-party map data belong to their respective owners (GaoDe, Esri, OpenStreetMap contributors).
