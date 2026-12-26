# Changelog

All notable changes to **OpenNISAR** are documented in this file.
This project follows [Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-26

### Added
- **Any-Place Radar Engine (`services/anyplace/core.py`, `server.py`)**: Query NASA–ISRO NISAR L-band measurements (`displacement`, `coherence`, `backscatter`, `offsets`, `burnt_field`) for **any place on Earth** (`<= 2,500 km²`) over a single canonical core.
- **Versioned REST API v2 + OpenAPI 3.1** (`/api/v2/health`, `/api/v2/openapi.json`, `/api/v2/docs`, `/api/v2/layers`, `/api/v2/places/check`, `/api/v2/places/nearby`, `/api/v2/analyses`, `/api/v2/analyses/{id}/{map.png,layer.tif,h3_7.geojson,stac}`, `/api/v2/alerts/subscribe`).
- **Open Client-Neutral MCP Server v2.0 (`/mcp`)**: Adds 5 client-neutral tools (`list_layers`, `check_place`, `request_analysis`, `get_analysis`, `discover_nearby`) returning both concise plain text and `structuredContent`, while preserving all 6 curated PostGIS corridor tools unchanged.
- **OGC API - Processes 1.0 (`/ogc/*`)**: Standards-compliant geospatial execution (`/ogc`, `/ogc/conformance`, `/ogc/processes`, `/ogc/processes/opennisar-anyplace-analysis`, `/ogc/processes/opennisar-anyplace-analysis/execution`, `/ogc/jobs`, `/ogc/jobs/{id}`, `/ogc/jobs/{id}/results`) over the same core.
- **Spatial-Quantized Job Coalescing, Citable Permalinks (`/a/{id}`) & Newsroom Embeds (`/embed/{id}`)**: Quantized PostGIS job caching (`anyplace_jobs`) coalesces duplicate concurrent requests onto one worker (`~40 ms` cached response), generates BibTeX citations + JSON content negotiation at `/a/{id}`, and serves cross-origin iframe cards at `/embed/{id}`.
- **Automatic Asc/Desc Dual-Track 2D Decomposition & Flat-Plain Discordance Guard**: Keeps ascending and descending tracks separate, computes approximate 2D vertical and east-west velocity decompositions (area typical + peak), preserves horizontal volcanic/slope sliding (e.g. Mount Etna), and flags opposing humid-coast atmospheric ramps on flat plains (`< 400 m` relief) as `INCONCLUSIVE`.
- **Outer-Halo Huber/IRLS Planar Deramp & 3-Alternative Reference Ensemble**: Fits regional ramps strictly on outer-halo pixels when `>= 3` compass quadrants contain coherent land (never extrapolating off coastlines like Campi Flegrei or Jakarta), selects an automatic stable reference area tested against 3 spatially distinct alternatives, and folds reference spread into published uncertainty.
- **Sentinel-1 Long-History Cross-Check Hook**: Live keyless Planetary Computer STAC (`sentinel-1-rtc`) history check integrated into `check_place` and automatically attached whenever NISAR span `< 90 d` or uncertainty `> 25 mm/yr`.
- **New-Pass Change Alerts (`scripts/anyplace_pass_watch.py`)**: Opt-in webhook alerts (`watch_new_passes`, `/api/v2/alerts/subscribe`) wired into the 6-hour `opennisar-refresh.timer` and tied to PostGIS `anyplace_jobs` + `corridor_timeseries`.
- **Public API Guide & E2E Regression Suite**: Added [`docs/ANY_PLACE_API.md`](docs/ANY_PLACE_API.md) (copy-paste `curl`, Python, JavaScript, OGC, and generic MCP examples) and [`tests/test_anyplace_e2e.py`](tests/test_anyplace_e2e.py).

### Scientific Validation Summary (`v0.2.0`)
- Published benchmark checks (zero saved settings, locked thresholds): Mexico City `-257.9 ± 12.7` vs `-257.3 ± 24.4 mm/yr` (PASS); Campi Flegrei `+112.4 ± 27.2` vs `+124.8 ± 16.8 mm/yr` (PASS); San Joaquin Descending `T114D` `-102.4 ± 18.2` vs `-103.0 ± 19.1 mm/yr` (PASS) & Ascending `T34A` `-124.9 ± 13.8 mm/yr` (overlapping uncertainty).
- Quiet craton controls: `5 / 5` return `no_confident_movement` (Hyderabad, Canberra, Madrid, Bengaluru, Llano Uplift Texas).
- Clear refusals (`INCONCLUSIVE`): `5 / 5` pass (Open Ocean, Dense Amazon Rainforest, Too-Few-Passes window, Non-Punjab burnt-field restriction, Non-Cryosphere GOFF restriction).
- Load & security: 50 concurrent requests verified strict concurrency cap (`4`), full duplicate coalescing, and zero secret leaks.

## [0.1.1] - 2026-12-26

### Added
- Punjab & Haryana burnt-field pilot (`BURNT_FIELD_PILOT_METHODS.md`, 4 AOIs, STAC items, H3-7 aggregates, multi-sensor Sentinel-1/Sentinel-2/VIIRS validation).
- Pre-launch scientific review fixes across Bhote Koshi hindcast, South Lhonak, San Joaquin, Campi Flegrei, Delhi NCR, Aravalli, and Joshimath.

## [0.1.0] - 2026-12-22

### Added
- Initial open-source release of the zero-FFI Pure-Rust `opennisar` workspace (9 crates, 37 unit tests, 6 `cargo-kani` formal verification harnesses, `47.1 KB` WebAssembly decoder, keyless MCP server, and live orbital observatory).
