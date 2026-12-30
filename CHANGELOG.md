# Changelog

All notable changes to **TripAtlas** are documented in this file.

## v0.3.0 (2026-12-30)
- Added full `zh` / `en` UI internationalization (`lang: "en"` in `trip.yaml` translates every button, tab, popover, modal, route label, and toast).
- Added localhost-only live-rebuild dev server (`trip-atlas serve`) with one-click YAML saving (`POST /__tripatlas/apply-patch`).
- Expanded `?edit=1` calibrator with full POI metadata editing (`Edit Info` modal for `name`, `short`, `cat`, `badge`, `desc`, `tips`) and merged patch output.
- Added shareable URL hash deep links (`#poi=<id>&cat=<cat>&view=<id>`) and `Share Link` button in detail cards.
- Added `examples/paris-demo/` (`provider: osm`, `WGS-84`, `lang: en`) completing live demos for all 3 built-in providers (`gaode`, `esri`, `osm`).
- Aligned `dl_wuhualou` in `examples/dali-lijiang-demo` to verified GCJ-02 coordinates (`100.162322, 25.690933`).
- Added `CONTRIBUTING.md`, `CHANGELOG.md`, and automated dev-server tests.

## v0.2.0 (2026-12-30)
- Added live GPS locate button (`◎`) with canonical browser-side `WGS-84 → GCJ-02` correction (zero drift vs Python) and distance readout in POI cards.
- Added persistent per-trip visited check-in tracker (`✓ 已打卡`) with pin micro-badges and subtitle progress counter.
- Raised desktop live-tile cap (`64 → 120`) for seamless full-bleed online rendering on `1280×900` screens.
- Added `import-csv`, `export --format geojson|gpx`, `site`, and `doctor` CLI commands.
- Added GitHub Pages automated deployment workflow and live gallery (`docs/assets/` screenshots).

## v0.1.0 (2026-12-30)
- Initial generalized offline-first single-file travel map engine, JSON Schema, CLI (`init`, `validate`, `build`, `apply-patch`, `geocode`, `cal-grid`), built-in `?edit=1` coordinate calibrator, `gaode` / `esri` / `osm` providers, and sanitized Dali-Lijiang + Kyoto demo packages.
