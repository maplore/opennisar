# OpenNISAR — Master Architecture, Product & Execution Blueprint

## 1. Setup & Phase 0 Recon Status (All on BB — Zero Files on Mac)

- **Private GitHub Repo:** `https://github.com/maplore/opennisar` (`isPrivate: true`), cloned to `/mnt/block/opennisar/repo` on BB (`bb-seraph`). All runtime storage lives under `/mnt/block/opennisar/{data,scratch,target}` — zero project or `.h5` files on Mac.
- **Host Budget (`bb-seraph`, Netcup VPS, CPU-only):** `8` vCPU (`x86_64`), `15 GiB` RAM (`~6.8 GiB` available), `123 GiB` free on `/mnt/block`, `87 GiB` free on `/`.
- **Database:** Existing `postgresql@17-main` (`PostgreSQL 17.9`) with **PostGIS `3.6.4`** available -> dedicated `opennisar` database with `postgis` and **H3 hexagonal indexing** so native-grid layers meet cleanly at both polygon and H3-hex levels.
- **Credentials:** `EARTHDATA_TOKEN` stored at `/mnt/block/opennisar/.env` (`chmod 600`, outside the repo). Verified JWT claims: `uid=spxlabs`, `valid=True` (**59.0 days remaining**). Startup checks fail loudly on missing/expired tokens and never log or commit secrets.
- **Live Auth & Egress Recon (18 Dec 2026):**
  - NASA CMR authenticated search: `HTTP 200` (working).
  - ASF CloudFront `HEAD` with Bearer token: `HTTP 303 -> d1mv8zhcvry6x4.cloudfront.net -> HTTP 200` (confirmed granule sizes: `SME2` = `148.9 MB`, `GOFF` = `1,113.6 MB`, `GUNW` = `2,340.4 MB`).
  - ASF `GET` egress (`nisar.asf.earthdatacloud.nasa.gov`): returned transient upstream `HTTP 502 {"message": "Internal server error"}` on `GET /NISAR/...` and `GET /s3credentials` during recon -> Phase 1 ingest builds exponential-backoff retry on `502/503/504`, loud `401/403` token-expiry failure, and automatic `GOFF`/`SME2` layout verification on first successful `GET`.
  - **Redirect handling catch:** ASF `303` redirects to signed `cloudfront.net` URLs. Naive clients that forward `Authorization: Bearer` across the CDN hop fail with `403/502`. The Rust `reqwest` + GDAL `/vsicurl/` adapter resolves the signed CloudFront URL cleanly, strips `Authorization` on the CDN hop, and falls back automatically to download → HDF5 subset → delete if remote chunk reads are slower than direct CloudFront throughput.
- **Locked Pilot AOIs (6 total):**
  1. **Mexico City** (`GUNW`: 109, `GCOV`: 116, `SME2`: 115) — subsidence > 2 cm/month check.
  2. **Delhi NCR** (`GUNW`: 123, `GOFF`: 33, `GCOV`: 145, `SME2`: 183) — urban subsidence + L/S cross-band test.
  3. **Joshimath–Badrinath** (`GUNW`: 100, `GOFF`: 104, `GCOV`: 113, `SME2`: 143) — steep-terrain stress test.
  4. **Aravalli Belt (HR–RJ)** (`GUNW`: 124, `GCOV`: 145, `SME2`: 173) — quarrying coherence + backscatter confirmation.
  5. **Northern Venezuela (24 Jun 2026 quakes)** (`GUNW`: 203 incl. confirmed pre-event + coseismic Asc & Desc pairs; `GOFF`: 0 -> uses `GUNW` blended pixel offsets).
  6. **Assam / Brahmaputra Monsoon Floods (Jun–Aug 2026)** (`GCOV`: 74, `GUNW`: 66, `GOFF`: 54, `SME2`: 135) — validates both open-water darkening and L-band flooded-vegetation brightening + S-band overlap.

---

## 2. Product, Distributed Network, Planetary Pulse Index, MCP & Business Architecture

### Core Principle: Scientific Spine + Distributed Compute + Public/Private Gradient
> **One deterministic Rust physics engine (`opennisar-core`) powers the server pipeline, the distributed idle-compute desktop screensaver, the open Planetary Pulse Index, and the public MCP. Open-source the engine and publish verified neighbourhood/H3-scale facts; monetize custom AOIs, 6-hour Urgent Response disaster feeds, polygon dossiers, and sovereign agency deployments.**

### Five Unified Product Surfaces (Zero Physics Drift)

| Surface | Distribution | Target Users | What It Solves |
|---|---|---|---|
| **1. `opennisar` Engine & CLI** *(Apache-2.0 Rust)* | Single binary (`opennisar`), Cargo crate (`opennisar-core`), Docker image | Developers, GIS engineers, researchers | Reproducible 5-layer L-band + S-band pipeline (`displacement`, `coherence`, `offsets`, `backscatter`, `soil_moisture`), native-grid COG/Zarr subsets, PostGIS + H3 stats, full CRID/maturity/uncertainty provenance at <100 MB RSS. |
| **2. `opennisar-node` Screensaver & Verification Loop** *(Tauri + Rust / WebGPU)* | Cross-platform desktop screensaver + mobile/web companion | Citizens, university/space clubs, climate contributors | Turns idle machines into a distributed radar network processing ~5 km H3 Work Units (instead of 2–6 GB full granules). Renders NISAR's live orbital swath zooming into the active H3 tile, validates anomalies via **3-node quorum consensus (2/3 agreement)**, and pushes 5-second visual verification cards to filter seasonal false positives. |
| **3. Planetary Pulse Index** *(Open Public Index)* | Live H3 global/regional index + public API | Citizens, conservation NGOs, educators, journalists | Aggregates quorum-verified H3 Work Units into four measurable sub-indices mapped 1:1 to the 5 scientific layers, with **Biome Guilds** (Adopt a Biome: Western Ghats, Himalayan Glaciers, Sundarbans, home district) and permanent **Co-Discovery Citations** when datasets are exported. |
| **4. OpenNISAR Public MCP** *(Streamable HTTP + `/.well-known/mcp.json`)* | Free, rate-limited (`https://opennisar.maplore.in/mcp`) | Citizens, students, researchers, AI agents (Claude/ChatGPT/Cursor) | Read-only tools over published pilot & Planetary Pulse H3/polygon aggregates (`get_ground_motion`, `get_flood_extent`, `get_surface_change`, `get_soil_moisture` [PROVISIONAL], `get_granule_provenance`). Neighbourhood-scale only — never building-level claims. |
| **5. OpenNISAR Pro, B2B & Sovereign Gov** *(Paid SaaS + Authenticated MCP + On-Prem)* | Monthly/annual plans + Enterprise SLA | Journalists, newsrooms, insurers, infra/agri B2B, NDMA/SDMA & disaster agencies | Custom AOIs & monitored corridors, **6-hour Urgent Response (UR)** earthquake/flood feeds (archived & auto-superseded by PR), publication-ready evidence dossiers (GeoJSON/Parquet/COG + audit trail), dual-band L+S cross-checks, webhooks, and air-gapped on-prem single-binary Rust + PostGIS deployments. |

### How the 5 Scientific Layers Map 1:1 to the 4 Planetary Pulse Sub-Indices

| Planetary Pulse Sub-Index | Underlying OpenNISAR Layers | Distributed Node Compute Task | Human Verification Filter |
|---|---|---|---|
| **Geohazard & Crust** | **L1 Displacement** (`GUNW` phase + iono/tropo/tide + chain sum + V/EW) + **L3 Pixel Offsets** (`GOFF` + `GUNW`) + **Event Mode (UR)** | Millimeter slope creep, fault motion, coseismic shifts (6-hour UR -> PR supersede) | Atmospheric streaks vs. real landslide/fault scarps |
| **Cryosphere & Water** | **L4 Backscatter Change** (`GCOV` darkening + flooded-veg brightening) + **L5 Soil Moisture** (`SME2`, `PROVISIONAL`) + **L3 Offsets** | Flood extent, glacial lake expansion, glacier velocity, regional soil moisture | Seasonal monsoon baseline vs. anomalous inundation / GLOF precursors |
| **Biosphere & Canopy** | **L4 Backscatter Change** (`GCOV` HV/HH cross-pol ratio) + **L2 Coherence Change** (`20 m` persistence) | Mangrove loss, forest canopy disturbance, biomass recovery | Crop harvesting vs. illegal logging / permanent clearing |
| **Humanity & Infrastructure** | **L1 Displacement** (urban subsidence) + **L2 Coherence Change** (`20 m` baseline + GCOV confirm) | Sinking urban basins, dam/corridor deformation, illegal quarrying (Aravalli) | Normal construction/rain vs. persistent quarrying or basin subsidence |

### Pricing Tiers & Go-to-Market Wedge
- **Open / Community (`$0`):** Open-source Rust CLI + `opennisar-core`, desktop screensaver (`opennisar-node`), Planetary Pulse Index, Free Public MCP (pilot AOIs, neighbourhood/H3 aggregates, 100 req/day).
- **Researcher & Journalist (`$49–$99/mo` or academic grant):** Hosted Pro MCP + API, up to 10 custom AOIs, Parquet/GeoJSON/COG time-series exports, citation packs, 6-hour UR disaster briefings.
- **B2B — Insurance, Infrastructure & Agri (`$499–$1,500/mo`):** Up to 100 monitored corridors/polygons, automated webhook/email alerts (subsidence thresholds, persistence-verified surface disturbance, flood extent), dual-band L+S verification, commercial redistribution rights.
- **Government & Disaster Agencies (Custom Annual SLA):** Unlimited national/state AOIs, dedicated Event Mode (USGS PAGER orange/red -> 6-hour UR archive -> PR supersession), Bhoonidhi S-band integration, sovereign on-prem Rust + PostGIS deployment.
- **GTM Wedge (First 1,000 Nodes):** University & space-tech campus Biome Guild leaderboards (India + global engineering/earth-science labs running idle overnight compute) + open-source/MCP developer community plugging verified Planetary Pulse alerts into civic-tech and newsroom tools.

---

## 3. Technical Architecture & Strict Build Sequence (`/mnt/block/opennisar/` on BB)

```text
/mnt/block/opennisar/
├── .env                          # chmod 600, outside repo (EARTHDATA_TOKEN, PG_DSN)
├── data/                         # Native-grid AOI subsets (COG/Zarr) + H3 Work Units
├── scratch/                      # Ephemeral download -> subset -> immediate delete
├── target/                       # Cargo build artifacts (never on Mac)
└── repo/                         # Git clone of private maplore/opennisar
    ├── Cargo.toml                # Workspace: opennisar-core, opennisar-cli, opennisar-coordinator, opennisar-mcp
    ├── migrations/               # PostgreSQL 17 + PostGIS 3.6.4 + H3 schema (database: opennisar)
    ├── aois/                     # Pure config (TOML + GeoJSON): Mexico City, Delhi NCR,
    │                             #   Joshimath-Badrinath, Aravalli, Venezuela 2026-06-24, Assam Flood 2026
    ├── crates/
    │   ├── opennisar-core/       # SourceAdapter (ASF + Bhoonidhi/drop-folder), catalog, subsetter,
    │   │                         #   5 scientific layer modules, USGS event mode, PostGIS + H3 zonal stats
    │   ├── opennisar-cli/        # `opennisar catalog|run|event|stats` (1 command rebuilds any AOI/layer/band)
    │   ├── opennisar-coordinator/# Stage C: H3 5 km Work-Unit slicer, 3-node quorum consensus, verification queue
    │   └── opennisar-mcp/        # Stage B: Streamable-HTTP MCP server (Counterfoil pattern, Axum + PostGIS)
    ├── apps/
    │   └── opennisar-node/       # Stage C: Tauri + Rust/WebGPU idle screensaver + verification companion
    └── scripts/                  # Validation report figures (reads COGs + PostGIS)
```

### Disciplined 3-Stage Build Sequence (Science Gates Before Network/UI)
1. **Stage A — Scientific Pipeline Core & 5 Layers (Phases 1–8, NO frontend):**
   - **Phase 1 (Core):** PG17 + PostGIS + H3 schema (`opennisar` DB on `postgresql@17-main`), `SourceAdapter` trait + ASF/CMR implementation, filename/maturity/CRID parser, token expiry check, windowed HTTPS / download-subset-delete engine, native-grid COG/Zarr storage, 6 pilot AOI TOML+GeoJSON configs, PostGIS zonal stats, full provenance.
   - **Phase 2 (Displacement):** `GUNW` iono/tropo/tide corrections (toggleable), masks, fixed reference region, sequential chain sum with whole-cycle jump & gap flags (never silent interpolation), Asc/Desc V/E-W decomposition, velocity + uncertainty with min-pair gate.
   - **Phase 3 (Coherence Change):** 20 m coherence history, baseline + seasonal term, 2-pair persistence or backscatter confirmation, confidence score.
   - **Phase 4 (Pixel Offsets):** `GOFF` + `GUNW` blended offsets, SNR/outlier/median filter, metadata spacing conversion, phase cross-check.
   - **Phase 5 (Backscatter Change):** `GCOV` like-for-like dB log-ratio (same band/track/frame/dir/bw/pol), `numberOfLooks` + `mask`, darkening + brightening + HV/HH ratio.
   - **Phase 6 (Soil Moisture):** `SME2` EASE-Grid 2.0 ingest, every quality flag honoured, polygon aggregation, `PROVISIONAL` label.
   - **Phase 7 (Event Mode):** USGS PAGER orange/red poller -> 6-hour UR ingest/archive (LOS, wrapped fringes, offsets, coherence) -> automatic PR supersession.
   - **Phase 8 (S-Band):** Bhoonidhi API status check + recon -> manual drop-folder + Bhoonidhi adapter -> S-band readers -> cross-band L vs. S ionosphere test.
   - **Stage A Gate:** All unit tests + validation report with figures passing all 6 pilot AOI acceptance criteria.
2. **Stage B — MCP & Public/Pro API (`opennisar-mcp`):**
   - Streamable-HTTP MCP (`/.well-known/mcp.json`) over verified PostGIS/H3 tables with free public tier + authenticated Pro/Newsroom/B2B keys.
3. **Stage C — Distributed Network, Planetary Pulse Index & Tauri Screensaver (`opennisar-coordinator` + `opennisar-node`):**
   - Package the validated `opennisar-core` into the Tauri desktop screensaver, H3 Work-Unit slicer, 3-node quorum consensus, visual verification cards, Biome Guilds, and Co-Discovery Citations.
