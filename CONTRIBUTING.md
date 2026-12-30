# Contributing to TripAtlas

Thank you for contributing! TripAtlas stays intentionally lightweight (zero npm build chain, clean Python CLI, declarative YAML trip packages).

## Local Development

```bash
python -m pip install -e ".[dev]"
trip-atlas doctor
pytest -v
```

For fast interactive editing with instant rebuild and direct YAML saving:

```bash
trip-atlas serve examples/kyoto-demo --port 8080
# Open http://127.0.0.1:8080/?edit=1
```

## Rules for Public Contributions
- Keep all source files **UTF-8 LF** (enforced via `.gitattributes`).
- **Never commit** private hotel addresses, personal itineraries, API keys, raw tile caches (`.cache/`), compiled HTML (`dist/`), or copyrighted guidebook text/images.
- Run `pytest -v` and validate any modified example with `trip-atlas validate <dir>`.
- For any new tile provider in `src/tripatlas/providers.py`, ensure it does **not** require a proprietary API key and accurately declares its CRS (`GCJ-02` or `WGS-84`).
