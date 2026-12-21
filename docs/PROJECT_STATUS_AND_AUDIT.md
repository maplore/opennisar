# OpenNISAR — Master Architecture, Audit & Validation Status

**Repository:** `https://github.com/maplore/opennisar` (**PRIVATE** — do not make public until explicitly approved)  
**Host Infrastructure:** `studio-01` (`/srv/studio-nisar/`, isolated `studio-nisar` + `studio-nisar-db` containers, zero host port conflicts, zero project/build/`.h5` files on Mac)  
**Last Verified:** 18 Dec 2026

---

## 1. Completed & Verified Engineering Milestones

| Phase / Surface | Status | Verification Evidence |
| :--- | :--- | :--- |
| **Isolated Container Stack (`studio-nisar`)** | **Done & Verified** | `studio-nisar` (Rust 1.100.1, GDAL 3.10.3, HDF5 310, Python rasterio/h5py/matplotlib, capped 8 vCPU / 20 GiB) + `studio-nisar-db` (PostGIS 17-3.5, 7 tables, capped 4 vCPU / 8 GiB, private `studio-nisar-net`). |
| **Phase 0 Recon & Auth Gate (`ONR-CORE`)** | **Done & Verified** | Earthdata JWT checked at startup (`uid=spxlabs`, loud expiry failure, zero credential logging); ASF `303 -> CloudFront` redirect handler strips `Authorization` on CDN hop. Closed `U1` (`GOFF`), `U2` (`SME2`), `U3` (`/vsicurl/` vs `22.5 MB/s` CDN). |
| **Phase 1 Core & Catalog (`opennisar-core`, `opennisar-cli`)** | **Done & Verified** | 6 pilot AOIs synced to PostGIS; **1,692 unique NASA NISAR L-band granules** indexed (`GUNW: 436`, `GCOV: 483`, `GOFF: 165`, `SME2: 608`) with full parsed filename provenance (`band`, `product`, `track`, `direction`, `crid`, `maturity`, `proc_type`). |
| **Phases 2–6 Scientific Layers (`ONR-CORE`)** | **Done & Unit-Tested** | All 5 layers + L-vs-S cross-band ionosphere validator implemented in Rust (`displacement`, `coherence`, `offsets`, `backscatter`, `soil_moisture`, `cross_band`). **`cargo clippy --workspace --all-targets -- -D warnings` = 0 warnings; `cargo test --workspace` = 17/17 passing.** |
| **Phase 7 Event Mode (`ONR-RAPID`)** | **Done & Unit-Tested** | USGS PAGER orange/red poller + 6-hour Urgent Response (`UR`) archive + automatic Standard (`PR`) supersession (`opennisar event poll`). |
| **Stage B — `ONR-MCP` (`opennisar-mcp` & `opennisar-web`)** | **Done & Live-Verified** | Streamable-HTTP JSON-RPC 2.0 endpoint (`POST /mcp`, `GET /.well-known/mcp.json`) exposing 5 PostGIS-backed neighbourhood-scale tools (`list_aois`, `get_catalog_summary`, `get_zonal_stats`, `get_granule_provenance`, `get_rapid_events`). |
| **Stage C — `ONR-COORDINATOR` & `ONR-PULSE`** | **Done & Unit-Tested** | H3-7 (~5 km) Work-Unit dispatcher, 2-of-3 physical quorum consensus (`quorum.rs`), 5-second visual verification queue (`/api/v1/verify/{next,vote}`), and 4-subindex Planetary Pulse Index (`/api/v1/pulse`). |
| **Web Observatory (`opennisar.org` via `opennisar-web`)** | **Done & Live-Verified** | Full-bleed 8-route editorial site (`/`, `/core`, `/pulse`, `/mission`, `/node`, `/mcp`, `/rapid`, `/pro`) on loopback `127.0.0.1:8960`, featuring dedicated **`ONR-CORE`** engine & benchmark showcase, plain-language copy, custom aerospace SVG icons, live PostGIS APIs, live MCP runner, interactive hardware explorer, PMREM-lit 3D WebGL lab (`nisar_v7_web.glb`), and 4 flagship cinema plates. |
| **Live L-Band Pilot Validation (All 6 Pilot AOIs)** | **Done & Live-Verified** | Zero-download windowed `rasterio` + `HDF5:"/vsicurl/..."` streaming into native-grid COGs & PostGIS `runs` + `zonal_stats`. |

---

## 2. Live L-Band Validation Summary (Measured on Real NASA NISAR Granules)

### 2.1 Single-Pass 6-AOI Validation (`docs/validation_pilot_6aoi.png`)
- **Mexico City (`GUNW` 80 m, `T19-A`, `P05036`, `VALIDATED`):** `97.9%` valid share, `P10 = -15.4 mm` in 12 days (`> 3.8 cm/month` subsidence hot spot matching NASA's published >2 cm/mo signal). `/vsicurl/` read: `4.16 s` (`1.14 MB` COG).
- **Delhi NCR (`GUNW` 80 m, `T55-A`, `P05036`, `VALIDATED`):** `17.0%` valid share (partial swath edge), `P10 = -5.5 mm`, `P90 = +6.5 mm`. `/vsicurl/` read: `4.10 s`.
- **Joshimath–Badrinath (`GOFF` 80 m, `T55-A`, `P05036`, `VALIDATED`):** Steep Himalayan corridor `SNR >= 3.0` valid share = **`27.5%`** (reported honestly as measured). `/vsicurl/` read: `1.46 s`.
- **Aravalli Belt (`GUNW` 20 m wrapped coherence, `T34-D`, `P05036`, `VALIDATED`):** `62.6%` valid share (`P10 = 0.24`, `Median = 0.47`, `P90 = 0.76`); Aravalli ridge structure sharply resolved. `/vsicurl/` read: `20.83 s`.
- **Northern Venezuela 2026-06-24 Earthquakes (`GUNW` 80 m, `T97-D`, `P05023`, `PROVISIONAL`):** Coseismic pair `2026-06-20 -> 2026-07-02` captured **`-112.6 mm` to `+150.2 mm`** peak-to-peak LOS rupture dipole (`> 26 cm` across fault). `/vsicurl/` read: `8.07 s`.
- **Assam Flood 2026 (`SME2` 200 m `EPSG:6933`, `T141-A`, `P05023`, `PROVISIONAL`):** Honouring `retrievalQualityFlag == 0` masked dense monsoon canopy/water (`26` clear pixels, `Median = 0.324 m³/m³`, `P90 = 0.438 m³/m³`, stamped `PROVISIONAL`). `/vsicurl/` read: `1.24 s`.

### 2.2 Deep Multi-Pair Ionosphere ON/OFF & Assam GCOV Flood Backscatter
- **Mexico City Multi-Pair Time-Series (`docs/validation_mexico_city_iono.png`, `T113-D`, 3 sequential `GUNW` pairs, `82.6%–92.0%` valid):**
  - Pair 1: `Iono OFF P10 = -21.2 mm` → `Iono ON P10 = -21.8 mm` (`Iono std = 17.2 mm`)
  - Pair 2: `Iono OFF P10 = -26.1 mm` → `Iono ON P10 = -18.4 mm` (`Iono std = 17.2 mm`)
  - Pair 3: `Iono OFF P10 = -47.7 mm` → `Iono ON P10 = -23.3 mm` (`Iono std = 15.3 mm`)
  - *Takeaway:* Removing the split-spectrum L-band ionosphere screen strips away the `~15–17 mm` diagonal atmospheric ramp and isolates the true central subsidence basin.
- **Delhi NCR Multi-Pair Time-Series (`docs/validation_delhi_ncr_iono.png`, `T106-D`, 3 sequential `GUNW` pairs, `85.2%–96.5%` valid):**
  - Pair 1: `Iono OFF P10 = -80.1 mm` → `Iono ON P10 = -17.1 mm` (`Iono std = 39.8 mm` — massive L-band ionospheric ramp removed!)
  - Pair 2: `Iono OFF P10 = -69.1 mm` → `Iono ON P10 = -25.6 mm` (`Iono std = 25.1 mm`)
  - Pair 3: `Iono OFF P10 = -13.6 mm` → `Iono ON P10 = -9.7 mm` (`Iono std = 14.7 mm`)
  - *Takeaway:* Proves why L-band ionosphere correction must be explicitly toggleable and audited — without it, a `39.8 mm` ionospheric ramp mimics false subsidence across NCR.
- **Assam Monsoon Flood Backscatter Change (`docs/validation_assam_gcov_flood.png`, like-for-like same-frame `GCOV` `T40-F15-A`, `DHDH`, `2026-06-16` vs `2026-09-08`, `frequencyB`, `46,795` valid pixels):**
  - **Open-Water Darkening (`<= -2.5 dB`):** **`6.91%`** of valid floodplain pixels (smooth water specular reflection).
  - **Flooded-Vegetation Brightening (`>= +2.5 dB`):** **`9.02%`** of valid floodplain pixels (L-band double-bounce scattering off flooded canopy/stems along the braided Brahmaputra channels).
  - *Takeaway:* Emitting both darkening and brightening is essential for L-band flood mapping; open-water-only thresholds miss over half the inundated wetland/agricultural zone.

---

## 3. Open Items & Phase 8 S-Band Readiness

| Item | Status | Next Action |
| :--- | :--- | :--- |
| **U4 (`GUNW` `radarGrid` 3D tropo/tide LUT sign convention)** | Open (Phase 2 polish) | Cross-check 3D `radarGrid` LUT heights against Copernicus DEM / `NISAR_L2_STATIC`. |
| **U5 (`GUNW` `uint32` & `GCOV` `uint8/uint16` exact bitmask tables)** | Open (Phase 2/5 polish) | Inspect HDF5 bitmask attributes against NASA NISAR L2 Product Spec v1.6.0. |
| **Phase 8 — ISRO Bhoonidhi S-Band (`U7`)** | **Awaiting NRSC API Whitelisting** | Whitelisting email drafted for `bhoonidhi@nrsc.gov.in` (`UserId: PARTH`, static IPv4 `62.83.156.90`, all 9 `NISAR_SSAR_*` collections including `NISAR_SSAR_VSSM`). `ManualDropSource` is already live in `ONR-CORE` for any manual `NISAR_S2_*` `.h5` drop. |
| **Public DNS & TLS (`opennisar.org`)** | Ready when approved | Currently bound strictly to `studio-01` loopback `127.0.0.1:8960` (zero public host ports). Ready for Caddy/Cloudflare reverse proxy once user approves launch. |

---

## 4. Verified Closure of U4 & U5 + End-to-End Smoke Test (18 Dec 2026)

- **U4 CLOSED (Live Validated `GUNW` `radarGrid` 3D LUTs):** Confirmed exact HDF5 paths and dtypes via `gdalinfo -json` over `/vsicurl/`:
  - `//science/LSAR/GUNW/metadata/radarGrid/hydrostaticTroposphericPhaseScreen` (`Float64`, `699×686`)
  - `//science/LSAR/GUNW/metadata/radarGrid/wetTroposphericPhaseScreen` (`Float64`, `699×686`)
  - `//science/LSAR/GUNW/metadata/radarGrid/slantRangeSolidEarthTidesPhase` (`Float64`, `699×686`)
  - Plus LOS & geometry cubes (`losUnitVectorX/Y`, `incidenceAngle`, `elevationAngle`, `parallelBaseline`, `perpendicularBaseline`).
- **U5 CLOSED (Live Validated `GUNW` & `GCOV` Masks):**
  - `GUNW`: `unwrappedInterferogram/mask` (`UInt32`, `4293×4212`), `wrappedInterferogram/mask` (`UInt32`, `17172×16848`), `pixelOffsets/mask` (`UInt32`), per-pol `validDataMask`, and `connectedComponents`.
  - `GCOV`: `grids/frequencyA/mask` (`Byte`, `34920×34344`), `grids/frequencyB/mask` (`Byte`, `4365×4293`), plus `inputDataExceptionMask`.
- **Full Rust, CLI, PostGIS & MCP Smoke Test Suite:**
  - `cargo clippy --workspace --all-targets -- -D warnings`: **0 warnings**
  - `cargo test --workspace`: **17 / 17 passing** (15 `opennisar-core` + 2 `opennisar-coordinator`)
  - `opennisar check-auth`: **OK** (`uid=spxlabs`, `58.5 days remaining`)
  - `opennisar event poll`: **OK** (live USGS `significant_month` PAGER feed queried cleanly)
  - `ONR-MCP` (`/.well-known/mcp.json`, `POST /mcp` `tools/list`, `list_aois`, `get_zonal_stats`, `get_granule_provenance`): **All 200 OK**, neighbourhood-scale policy enforced.

---

## 5. ONR-NODE Worker Crate, Live 3-Node Quorum & Acceptance Polish (18 Dec 2026)

- **New Workspace Crate (`crates/opennisar-node`):** Added standalone compiled Rust worker binary (`opennisar-node`) wired to `opennisar-core` physics and `opennisar-coordinator` HTTP endpoints (`--once` & continuous idle loop). `cargo clippy --workspace --all-targets -- -D warnings` = **0 warnings**; `cargo test --workspace` = **18 / 18 passing**.
- **Live End-to-End 3-Node Quorum -> Human Verify -> ONR-PULSE Commit:**
  - Enqueued `wu-mexico-h3-001` (`874995b80ffffff`, `displacement`, `L`-band).
  - `node-bengaluru` & `node-berlin` independently leased & computed `16.13 mm` -> `Agreed` (2-of-3 quorum, `first_finder_node = node-bengaluru`).
  - Confirmed via `POST /api/v1/verify/vote` -> committed to PostGIS -> `GET /api/v1/pulse` reports `committed_work_units: 1`, `geohazard_crust: 1`.
- **Venezuela Coseismic Phase vs. Blended Offsets (`docs/validation_venezuela_phase_vs_offsets.png`):** Measured `P99 |LOS phase| = 25.4 cm` on `2026-06-20 -> 2026-07-02`; noted honestly that `PROVISIONAL P05023` `GUNW` blended `pixelOffsets` were NaN (requires `GOFF` or `VALIDATED P05036` reprocessing).
- **Aravalli 3-Pair 20 m Coherence Persistence (`docs/validation_aravalli_quarry_persistence.png`):** Streamed `872,234` valid 20 m pixels across 3 sequential `T106-F74-D` pairs.
- **S-Band Drop Folder Ready (`/srv/studio-nisar/data/sband_drop/`):** Confirmed via live NASA CMR (50 NISAR collections) that NASA distributes L-band only and ISRO Bhoonidhi is the sole distributor of `NISAR_S2_*.h5` / `NISAR_SSAR`. `ManualDropSource` is ready to auto-ingest any manual Bhoonidhi S-band `.h5` file placed in `/srv/studio-nisar/data/sband_drop/`.

---

## 6. Maplore.in Live Production Baseline & OpenNISAR Sync (21 Dec 2026)

### A. `maplore.in` Production Baseline (Commit `bbaf477`, Verified Live)
Cross-synced from `PROJECT_ARCHITECTURE.md` Section 11 (903 Astro pages built cleanly in `/srv/maplore`, Cloudflare edge purged):

- **Homepage (`src/pages/index.astro`):** Added editorial utility strip in the hero linking directly to `/ground-check/` (`Ground Check (5 megacities) →`), `/places/` (`785 Districts →`), and `/kit/` (`Embed an India map →`). Verified live: `has_ground_check = True`, `has_kit = True`.
- **Sitemap (`src/pages/sitemap.xml.js`):** Added `https://maplore.in/ground-check/` (`weekly`, priority `0.9`) — live in `sitemap.xml`.
- **AI Discovery (`public/llms.txt` & `/llms-full.txt`):** Added structured sections for **India Ground Check** (`/ground-check/`, 551,586 InSAR points) and **Maplore Kit** (`/kit/`, 785 LGD districts embed builder).
- **Canonical Redirect (`/etc/caddy/Caddyfile`, backup `Caddyfile.bak-20261221-risk301`):** Added `301 /risk` & `/risk/` → `/places/risk/`. Verified live: `HTTP/2 301` → `/places/risk/`.

#### Remaining Open `maplore.in` Items (Next Sprint)
1. **Fix 4 failing Atlas checks & 3 warnings:**
   - **Failures (4):** `Machhar` nightly refresh + reported cases ingest, `Goenche` weekly mine outlines, `Site` 4-of-603 layout tests.
   - **Warnings (3):** `Goenche` `amche.in` layers & dam levels, `Dhaan` CPCB AQI stuck on 13 Nov.
2. **Conversion & Lead Capture:** Add inline above-the-fold place search + 1-click alert opt-in (Place Follows / Email Alerts) on `/` and `/ground-check/` to move captured leads from `0 → 500+`.

### B. OpenNISAR Platform Baseline (Commit `8b486e7`, Private `maplore/opennisar`)
- **Zero-FFI Pure-Rust Engine & WASM:** `cargo test --workspace` **32 / 32 passing**; `opennisar_wasm.wasm` (`48,214 bytes`) live at `/assets/wasm/opennisar_wasm.wasm`.
- **Live Data & Auto-Refresh:** `81` live scenes in `catalog.json` (`49` Himalayan Watch + `24` Pulse + `8` iconic 20 m geometric compositions), `73` validated `EPSG:4326` float32 tiled GeoTIFF COGs, STAC `1.0.0` catalog, and daily `03:00 UTC` `systemd` refresh (`opennisar-refresh.timer`) wired to `render_umbra_plates.py`.
- **E2E Suite (`scripts/test_e2e_platform.py`):** **37 / 37 PASS (`0` failures)** across MCP JSON-RPC 2.0 (including `isError: true`), discovery endpoints, REST/PostGIS APIs, STAC/COG validation, and zero-`localhost` distributable plugin manifests (`https://api.opennisar.org/mcp`).
