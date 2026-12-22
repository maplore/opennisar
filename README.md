# OpenNISAR

**Live NASA–ISRO NISAR Orbital Observatory, Himalayan Watch, Pulse Parametric Risk Ledger, and Zero-FFI Pure-Rust Streaming Engine.**

Powered by [Maplore](https://maplore.in) · Live Observatory: [opennisar.org](https://opennisar.org/) · Keyless MCP: `https://api.opennisar.org/mcp`

---

## Overview

OpenNISAR ingests validated NASA–ISRO NISAR L-band (24 cm) and ISRO S-band (10 cm) synthetic aperture radar granules directly from NASA ASF and ISRO Bhoonidhi over HTTP Byte-Range requests—without downloading multi-gigabyte HDF5 archives or linking C `libhdf5` / GDAL.

Every 6 hours, an autonomous refresh loop streams any newer 12-day passes across **101 monitored corridors** (50 Himalayan Watch hazard corridors + 51 India & global Earth Pulse sites; 56 Indian critical-infrastructure assets), appends observations to an immutable PostGIS time-series ledger, locks SHA-256 pre-pass forecast receipts, and publishes EPSG:4326 Cloud-Optimized GeoTIFFs (COGs) and STAC 1.0.0 metadata.

### Four Product Surfaces
1. **Home Globe & Himalayan Watch (`/` & `/#watch`):** Real-time NISAR orbital tracking (747 km sun-synchronous, 240 km L-band swath), 3D terrain observatory with desaturated cartographic basemap, a full-bleed **2,400 km Himalayan Arc** elevation & risk timeline (`74°E–96°E`, 9 named 7k–8k m anchor peaks, 50 clickable corridors), precision `ORS-AR6` vernier risk instrument, IPCC AR6 (`H × E × V`) radar decomposition, and `1600×900` editorial PNG snapshot export.
2. **Pulse (`/assets/pulse/index.html`):** OpenNISAR's 12-day parametric risk index (`ORS-AR6`) across all 101 corridors (`47.9 / 100` India composite, 8 critical watch sites in Cycle `2026-C01`), full-bleed Global Risk Meridian (`125°W–145°E` with dynamic India zoom), slide-over audit drawers, and verifiable CSV/JSON SHA-256 receipt downloads.
3. **Cases (`/assets/bulletin/cycle-2026-c01.html`):** 12 featured investigative briefs with pixel-aligned optical-vs-NISAR 12-day shift split sliders and pre-rendered oblique 3D terrain relief slabs, plus a 58-corridor editorial radar atlas.
4. **About (`/assets/about/index.html`):** Live system architecture, OpenNISAR Core benchmarks, live 47.1 KB WebAssembly verification, parametric methodology, 10-event India Retrospective Back-Test Ledger, SHA-256 receipts, and keyless MCP integration.

---

## Open-Core Architecture & Licensing

OpenNISAR follows a strict open-core boundary:

| Layer | Components | License |
| --- | --- | --- |
| **OpenNISAR Core** (Streaming & Rendering) | `crates/opennisar-edge`, `crates/opennisar-core`, `crates/opennisar-wasm`, CLI & STAC/COG exporters | **Apache-2.0** (`LICENSE-APACHE`) |
| **Published Datasets & Receipts** | EPSG:4326 GeoTIFF COGs, STAC 1.0.0 items, 20 m radar plates, Cycle `2026-C01` CSV/JSON SHA-256 receipts | **CC BY 4.0** |
| **Parametric Risk & Structuring Engine** | `ORS-AR6` calibration, 5 km asset-buffer weights, 10k-trial Monte Carlo simulator, catastrophe-bond structuring | **Proprietary — Maplore** ([maplore.in](https://maplore.in)) |

### Open-Source Crates (`Apache-2.0`)
- **`crates/opennisar-edge`**: `#![no_std]`, zero-heap-allocation DSP & SAR kernels (SIMD-friendly byte unshuffle at `25.35 GB/s`, radiometric dB conversion at `1.35 Gpx/s`, Lee speckle filter, coherence & displacement colormaps).
- **`crates/opennisar-core`**: `#![forbid(unsafe_code)]`, pure-Rust HDF5 superblock/B-tree/chunk reader over HTTPS Byte-Range streaming (zero C `libhdf5` or GDAL FFI), native ISRO V1.2.1 S-band support, formal verification with `cargo-kani`.
- **`crates/opennisar-wasm`**: `47.1 KB` WebAssembly build for in-browser SAR chunk decoding and verification.

### Measured Benchmarks (`OpenNISAR Core`)
| Operation | OpenNISAR Core (Rust) | Typical Python (`h5py` + `GDAL`) |
| --- | --- | --- |
| HDF5 chunk byte-unshuffle | **25.35 GB/s** | ~0.8–1.4 GB/s |
| Radiometric backscatter (`σ⁰` / `γ⁰` dB) | **1.35 Gpx/s** | ~0.04 Gpx/s |
| Single AOI HTTP Byte-Range stream (vs full 4.2 GB granule) | **~1.8 s / < 18 MB transferred** | 45–180 s / 4.2 GB full download |
| Browser WebAssembly bundle | **47.1 KB** (gzipped) | N/A |
| C / C++ FFI dependencies | **0** (`#![forbid(unsafe_code)]` core) | `libhdf5`, `libgdal`, `libproj` |

---

## Parametric Risk Methodology & Verification

Full methodology and retrospective validation details live in [`METHODOLOGY.md`](./METHODOLOGY.md).

- **Frameworks:** Aligned with **IPCC AR6** (`Risk = Hazard × Exposure × Vulnerability`), **ISO/TS 19159-3** (SAR/InSAR calibration & validation provenance), and **World Bank GFDRR** 4-step parametric payout tiers (`T0: 0%`, `T1: 30%`, `T2: 65%`, `T3: 100%`).
- **India Retrospective Back-Test (2013–2025, 10 documented events & controls):** `7/8` disasters caught (**87.5% recall**), `0/2` false alarms (**0.0% FAR**), **Brier score `0.240`**, with explicit basis-risk disclosure on the February 2021 Tapovan–Vishnugad / Rishiganga rock-ice avalanche (sudden high-wall detachment below 12-day pre-event repeat detectability).
- **Cycle `2026-C01` Locked SHA-256 Receipts (`CC BY 4.0`):**
  - Forecast JSON (`forecast-cycle-2026-c01.json`): `1b47595783bae8254aff9cd73d0c59e5d7e5a95b1d3df4231533832eb9461358`
  - Forecast CSV (`forecast-cycle-2026-c01.csv`): `c34ded13c46425a61c5bf6fa724b1a9ab9496ff288a269bb47947010457d6d0f`
  - Back-Test Ledger (`india-backtest-ledger.json`): `85ae9084f889c16647874ef69e87a86f2df01e4b6bf52e44bdaf073627de7612`

Verify any published receipt locally:
```bash
curl -sSL https://opennisar.org/assets/receipts/forecast-cycle-2026-c01.json | shasum -a 256
```

---

## Keyless MCP Server & Agent Integration

OpenNISAR exposes a **keyless Streamable HTTP MCP server** (JSON-RPC 2.0) backed directly by PostGIS:

```json
{
  "mcpServers": {
    "opennisar": {
      "url": "https://api.opennisar.org/mcp"
    }
  }
}
```

Available tools: `list_aois`, `get_catalog_summary`, `get_zonal_stats`, `get_granule_provenance`, `get_rapid_events`, `get_evidence_card`.
Machine-readable discovery files: [`/llms.txt`](https://opennisar.org/llms.txt) · [`/assets/agent/SKILL.md`](https://opennisar.org/assets/agent/SKILL.md) · [`/assets/stac/catalog.json`](https://opennisar.org/assets/stac/catalog.json).

---

## Autonomous 6-Hourly Refresh & PostGIS Time-Series Loop

On `studio-01`, `opennisar-refresh.timer` triggers `/srv/studio-nisar/repo/scripts/auto_refresh.sh` every 6 hours (`00:05, 06:05, 12:05, 18:05 UTC`):
1. Queries NASA ASF CMR across a rolling 60-day window and delta-streams only newer granules (`--update-if-newer --concurrency 8`).
2. Regenerates WebGL overlays, EPSG:4326 COGs, 20 m GCOV plates, pass history, and STAC 1.0.0 items.
3. Executes Maplore's standalone private Rust parametric engine to recompute `ORS-AR6` scores and lock fresh SHA-256 receipts.
4. Appends every corridor pass and locked receipt into immutable PostGIS tables (`corridor_timeseries` + `receipt_ledger`, keyed by `UNIQUE (site_id, cycle_id, granule_id)`).
5. Atomically rebuilds **Pulse**, **Cases**, and **About** with zero server downtime.

---

## Building OpenNISAR Core Locally

```bash
# Check no_std edge kernels and pure-Rust core
cargo check --workspace --no-default-features
cargo test -p opennisar-edge
```

## Attribution & Data Sources
- **SAR Data:** NASA–ISRO NISAR mission (NASA ASF DAAC / ISRO Bhoonidhi, Level-2 validated CRID `P05036`).
- **Elevation & Basemaps:** AWS Terrarium DEM, NASA VIIRS Black Marble, Esri World Imagery.
- **Built & Maintained by:** [Maplore](https://maplore.in) (`opennisar.org`).
