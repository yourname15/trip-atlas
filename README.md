# TripAtlas

> **单文件离线可交互旅游地图构建器** — 用声明式 YAML 管行程、用 Git 做版本控制、一键编译成手机/电脑都能离线秒开的 HTML 地图；支持高德 `GCJ-02` 与 Esri Topo / OSM `WGS-84` 双坐标系、实时 GPS 定位（含自动纠偏）、打卡进度追踪、CSV/GeoJSON/GPX 互通，以及内置 `?edit=1` 拖拽校准器。

[![CI](https://github.com/yourname15/trip-atlas/actions/workflows/ci.yml/badge.svg)](https://github.com/yourname15/trip-atlas/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

- **在线演示画廊（GitHub Pages）**：https://yourname15.github.io/trip-atlas/
- **版本**：`v0.3.0`（详见 [CHANGELOG.md](CHANGELOG.md)）

---

## 实测效果预览

| 大理 · 丽江（高德 GCJ-02 · 校准五华楼 + 深链） | 京都（Esri World Topo · WGS-84） |
| :---: | :---: |
| ![Dali Desktop](docs/assets/dali-desktop.jpg) | ![Kyoto Desktop](docs/assets/kyoto-desktop.jpg) |

| 巴黎（OpenStreetMap · 原生英文 UI `lang: en`） | `?edit=1` 可视化拖拽校准模式 |
| :---: | :---: |
| ![Paris Desktop](docs/assets/paris-desktop.jpg) | ![Edit Mode](docs/assets/edit-mode.jpg) |

---

## 核心特性 / Highlights

- **引擎与行程彻底解耦**：改行程只需编辑 `trip.yaml` / `pois.yaml` / `notes/*.md`，无需改前端代码，Git diff 清爽可读。
- **国内外多坐标系通用（免 API Key）**：
  - `gaode`（高德矢量 + 卫星，**GCJ-02**，自动生成高德地图导航/搜门牌深链）
  - `esri`（Esri World Topo Map + World Imagery 卫星，**WGS-84**，免 API Key，自动生成 Google Maps & Apple Maps 深链）
  - `osm`（OpenStreetMap 标准底图 + Esri 卫星，**WGS-84**）
  - 内置标准 `wgs84_to_gcj02` / `gcj02_to_wgs84` 互转（Python 与前端 JS 误差 `0.0`），支持混用源坐标系自动归一化。
- **单文件离线优先 + 实时高清叠层**：离线底板内嵌单个 `.html` 文件，没信号也能查地图、看路线、翻笔记；有网时在手机端和桌面端自动叠加高清实时瓦片（最高 z18）。
- **实时 GPS 定位与打卡追踪**：点击右侧 **`◎`** 自动调用浏览器定位（国内底图自动做 `WGS-84 → GCJ-02` 纠偏），渲染蓝色脉冲定位点并在详情卡显示距目标直线距离；点击 **`标记已打卡`** 即在图钉右上角挂上绿勾并在本机持久化进度。
- **全栈中英双语 (`lang: zh|en`) & 分享深链 (`#poi=`)**：在 `trip.yaml` 设 `lang: en` 即可无缝切换全部按钮、标签、弹窗与提示为纯英文；详情卡内置 **`分享链接`** 生成 `#poi=<id>` 直达链接。
- **零依赖可视化编辑与本地直存 (`serve` + `?edit=1`)**：URL 末尾加 `?edit=1` 不仅可拖拽校准坐标和新建点位，还能通过 **`编辑信息`** 弹窗直接修改名称/分类/简介/贴士；通过 `trip-atlas serve` 启动本地开发服务时更支持一键 **`保存到本地 YAML`**。
- **数据互通与静态画廊**：支持 UTF-8 CSV 批量导入（自动坐标系转换与 ID 去重），导出标准 WGS-84 **GeoJSON** 与 **GPX 1.1** 轨迹点，以及一键构建 GitHub Pages 演示站点（`trip-atlas site`）。
- **隐私与版权隔离设计**：个人真实行程放在 `trips/local/`，默认被 `.gitignore` 严格忽略，可安全地把工具仓库公开托管。

---

## 快速上手 / Quickstart

### 1. 安装（Python 3.10+）

```bash
git clone https://github.com/yourname15/trip-atlas.git
cd trip-atlas
python -m pip install -e ".[dev]"
trip-atlas doctor
```

### 2. 直接编译自带公开样例

```bash
# 国内样例（高德 GCJ-02，大理 + 丽江原创脱敏版）
trip-atlas validate examples/dali-lijiang-demo
trip-atlas build examples/dali-lijiang-demo -o dist/dali-lijiang-demo.html

# 海外样例（Esri Topo WGS-84，京都原创版）
trip-atlas validate examples/kyoto-demo
trip-atlas build examples/kyoto-demo -o dist/kyoto-demo.html

# 海外样例 2（OpenStreetMap WGS-84，巴黎原生英文 UI）
trip-atlas validate examples/paris-demo
trip-atlas build examples/paris-demo -o dist/paris-demo.html

# 本地热更新编辑 + 一键保存 YAML
trip-atlas serve examples/dali-lijiang-demo --port 8080

# 生成多样例静态演示画廊站点
trip-atlas site examples -o dist/site
```

CI 或无网环境下可加 `--no-plates` 跳过离线底板抓取，仅编译引擎与交互逻辑。

### 3. 新建你自己的私人行程（自动忽略不入库）

```bash
trip-atlas init trips/local/my-trip --provider gaode --title "我的周末地图" --city "大理"
# 也可以用 --provider esri 或 --provider osm 创建海外行程
trip-atlas import-csv trips/local/my-trip spots.csv --crs WGS-84 --dry-run
trip-atlas build trips/local/my-trip -o dist/my-trip.html
trip-atlas export trips/local/my-trip --format gpx -o dist/my-trip.gpx
```

---

## 可视化拖拽校准流程 (`?edit=1`)

1. 在浏览器打开编好的 `dist/my-trip.html?edit=1`（或末尾加 `#edit`）。
2. 底部出现校准栏：**直接拖动任意点位**即可微调精确门牌坐标；点击 **`+ 新建点`** 可在地图空白处落新点。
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
| `trip-atlas serve <trip_dir> [--port 8080]` | 启动仅绑定 `127.0.0.1` 的实时预览服务，配合 `?edit=1` 一键保存到本地 YAML |
| `trip-atlas doctor` | 检查 Python、依赖包与 Node.js 环境状态 |
| `trip-atlas init <dir> --provider gaode\|esri\|osm` | 生成新行程包骨架 |
| `trip-atlas validate <trip_dir>` | 校验 `schemas/trip.schema.json`、POI/路线引用、Markdown 深链匹配 |
| `trip-atlas import-csv <trip_dir> <csv> [--crs ...]` | 从 UTF-8 CSV 批量导入点位（自动纠偏与 ID 去重） |
| `trip-atlas geocode <trip_dir> [--all] [--delay 1.1]` | 串行调用 Nominatim 补全缺失坐标 |
| `trip-atlas build <trip_dir> [-o out.html] [--no-plates]` | 烘焙离线底板并编译为单文件离线 HTML（含 `node --check` 校验） |
| `trip-atlas apply-patch <trip_dir> <patch.json> [--dry-run]` | 把 `?edit=1` 导出的校准补丁合并回 `pois.yaml` |
| `trip-atlas export <trip_dir> --format geojson\|gpx -o out` | 导出标准 WGS-84 GeoJSON 或 GPX 1.1 |
| `trip-atlas site <examples_dir> -o _site [--with-plates]` | 构建 GitHub Pages 静态演示画廊站点 |
| `trip-atlas cal-grid <trip_dir> --bbox lon0,lat0,lon1,lat1 -z 16 -o grid.png` | 输出带经纬网格与点位十字标的校对图 |

---

## 目录结构

```text
trip-atlas/
├── docs/assets/                  # 公开 README 实测预览图
├── schemas/trip.schema.json      # trip.yaml 正式 JSON Schema
├── src/tripatlas/
│   ├── geo.py                    # 标准 WGS-84 ↔ GCJ-02、墨卡托与距离计算
│   ├── providers.py              # 高德 / Esri Topo / OSM 底图注册表
│   ├── tiles.py                  # 瓦片缓存、底板拼接、校对网格图
│   ├── notes.py                  # Markdown → HTML（表格/折叠索引）与深链校验
│   ├── loader.py                 # 行程读取、坐标归一化与 Schema 校验
│   ├── patch.py                  # ?edit=1 JSON 补丁合并（坐标 + 元数据）
│   ├── server.py                 # 仅监听 127.0.0.1 的热更新与一键保存开发服务
│   ├── interop.py                # CSV 导入与 WGS-84 GeoJSON / GPX 1.1 导出
│   ├── site.py                   # GitHub Pages 静态演示画廊生成器
│   ├── geocode.py                # 限速安全 Nominatim 地理编码
│   ├── builder.py                # 单文件 HTML 编译器与安全检查
│   ├── cli.py                    # CLI 入口
│   └── templates/map.html        # 通用前端地图引擎（i18n / GPS / 打卡 / 深链 / ?edit=1）
├── examples/
│   ├── dali-lijiang-demo/        # 国内双城脱敏原创样例（GCJ-02 · 中文）
│   ├── kyoto-demo/               # 海外单城原创样例（Esri Topo · WGS-84）
│   └── paris-demo/               # 海外单城原创样例（OSM · WGS-84 · 英文 UI）
├── trips/README.md               # 私人行程隔离说明（trips/local/ 在 .gitignore）
├── tests/                        # pytest 单元测试与无网构建/互通验证
└── .github/workflows/            # CI + GitHub Pages 自动部署
```

## License

MIT License. Demo trips contain only original, sanitized sample data. Tile providers and third-party map data belong to their respective owners (GaoDe, Esri, OpenStreetMap contributors).
