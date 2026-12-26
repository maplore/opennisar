<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="web/brand/zenith-symbol.svg">
  <source media="(prefers-color-scheme: light)" srcset="web/brand/zenith-symbol-dark.svg">
  <img src="web/brand/zenith-symbol-dark.svg" alt="OpenNISAR Dynamic O" width="84" />
</picture>

# OpenNISAR

**Zero-FFI Pure-Rust Streaming Radar Engine, Formal Verification Proofs, Keyless MCP Server, and Live NASA–ISRO NISAR Orbital Observatory.**

*Stream, decode, and verify 24 cm L-band and 10 cm S-band synthetic aperture radar granules directly over HTTPS Byte-Range—zero `libhdf5`, zero `GDAL`, zero multi-gigabyte downloads.*

<p>
  <a href="https://github.com/maplore/opennisar/releases/tag/v0.2.0"><img src="https://img.shields.io/badge/Release-v0.2.0-0ea5e9?style=flat-square" alt="Release v0.2.0" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-111827?style=flat-square" alt="Apache-2.0 License" /></a>
  <a href="crates/opennisar-core/README.md"><img src="https://img.shields.io/badge/Core-Pure_Rust_%C2%B7_0_FFI-f05232?style=flat-square" alt="Pure Rust 0 FFI" /></a>
  <a href="crates/opennisar-edge/README.md"><img src="https://img.shields.io/badge/Edge-no__std_%C2%B7_25.35_GB%2Fs-111827?style=flat-square" alt="no_std Edge 25.35 GB/s" /></a>
  <a href="crates/opennisar-wasm/README.md"><img src="https://img.shields.io/badge/WASM-47.1_KB-111827?style=flat-square" alt="47.1 KB WASM" /></a>
  <a href="crates/opennisar-core/src/kani_proofs.rs"><img src="https://img.shields.io/badge/Formal_Proofs-6_Kani_Harnesses-10b981?style=flat-square" alt="6 Kani Formal Proofs" /></a>
  <a href="docs/VALIDATION_REPORT.md"><img src="https://img.shields.io/badge/Tests-37%2F37_Passing-10b981?style=flat-square" alt="37/37 Cargo Tests Passing" /></a>
  <a href="web/agent/SKILL.md"><img src="https://img.shields.io/badge/MCP-Streamable_HTTP-111827?style=flat-square" alt="Keyless MCP" /></a>
</p>

<p>
  <a href="#system-architecture"><strong>Architecture</strong></a> &nbsp;·&nbsp;
  <a href="#workspace-crates"><strong>Crates</strong></a> &nbsp;·&nbsp;
  <a href="#benchmarks"><strong>Benchmarks</strong></a> &nbsp;·&nbsp;
  <a href="#testing-and-formal-verification"><strong>Tests &amp; Kani</strong></a> &nbsp;·&nbsp;
  <a href="#quickstart"><strong>Quickstart</strong></a> &nbsp;·&nbsp;
  <a href="#mcp-and-agent-plugins"><strong>MCP &amp; Plugins</strong></a> &nbsp;·&nbsp;
  <a href="METHODOLOGY.md"><strong>Verification Spec</strong></a> &nbsp;·&nbsp;
  <a href="docs/README.md"><strong>Docs</strong></a>
</p>

<br />

<img src="web/og-image.png" alt="OpenNISAR — Live NASA-ISRO NISAR Orbital Observatory" width="100%" />

</div>

---

## Why OpenNISAR Exists

Optical satellites go blind during the Himalayan monsoon, heavy cloud cover, and dense forest canopy—precisely when glacial moraine dams, mountain highways, hydropower corridors, and coastal basins face their highest ground-motion risk.

The joint **NASA–ISRO NISAR** satellite solves this with a 24 cm L-band and 10 cm S-band synthetic aperture radar (`~80 TB/day`) that penetrates clouds and vegetation every 12 days. Historically, working with NISAR HDF5 granules meant downloading 1–6 GB files and linking brittle C/C++ libraries (`libhdf5`, `libgdal`, `libproj`).

**OpenNISAR** replaces that entire stack with a `#![forbid(unsafe_code)]`, zero-FFI Pure-Rust engine that streams exact 2D UTM hyperslabs over HTTPS `Range` requests in seconds, compiles down to a **`4.2 MB` CLI binary** and a **`47.1 KB` WebAssembly module**, and powers the live orbital observatory at `opennisar.org` (maintained by [Maplore](https://maplore.in)).

---

## System Architecture

```mermaid
flowchart LR
    ASF["NASA ASF DAAC<br/>(L-Band 24 cm · CRID P05036)"] --> CORE
    ISRO["ISRO Bhoonidhi<br/>(S-Band 10 cm · V1.2.1)"] --> CORE
    USGS["USGS PAGER<br/>(Rapid Event Alerts)"] --> CORE

    subgraph RUST["OpenNISAR Pure-Rust Workspace (Apache-2.0 · 0 C FFI)"]
        CORE["opennisar-core<br/>#!forbid(unsafe_code)<br/>HDF5 HTTPS Byte-Range"] --> EDGE["opennisar-edge<br/>#!no_std · 0 heap<br/>Unshuffle + dB + Tile Kernels"]
        EDGE --> WASM["opennisar-wasm<br/>47.1 KB Browser Decode"]
        CORE --> CLI["opennisar-cli<br/>stream-scan · gcov-plates · run"]
    end

    CLI --> STAC["STAC 1.0.0 + EPSG:4326 COGs<br/>(CC BY 4.0)"]
    CLI --> PG["PostgreSQL 17 + PostGIS 3.5<br/>(corridor_timeseries + receipt_ledger)"]
    PG --> MCP["opennisar-mcp<br/>Keyless Streamable HTTP MCP"]
    STAC --> WEB["3D Observatory<br/>(Home Globe · Himalayan Watch · Pulse · Cases)"]
```

See the full technical breakdown in **[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)** and the NASA–ISRO payload guide in **[`docs/MISSION_REFERENCE.md`](docs/MISSION_REFERENCE.md)**.

---

## Workspace Crates

All 9 Rust workspace crates build cleanly with `cargo check --workspace --no-default-features` (**0 warnings**):

| Crate | Path & Docs | Key Properties & Role |
| :--- | :--- | :--- |
| **`opennisar-edge`** | [`crates/opennisar-edge/`](crates/opennisar-edge/README.md) | `#![no_std]`, `#![forbid(unsafe_code)]`, `0` heap allocations, `< 2 KB` stack. Cache-blocked HDF5 byte-unshuffle, branchless IEEE-754 `fast_linear_to_db`, and fused `GUNW`/`GCOV` tile kernels. |
| **`opennisar-core`** | [`crates/opennisar-core/`](crates/opennisar-core/README.md) | `#![forbid(unsafe_code)]`, zero C FFI (`zlib-rs` pure-Rust decompression). HDF5 superblock/B-tree/chunk reader over HTTPS Byte-Range, ISRO V1.2.1 S-band (`CLNA`/`CRNA` + 8 products), all 5 physics layers, USGS PAGER UR→PR supersession, and 6 `cargo-kani` proofs. |
| **`opennisar-wasm`** | [`crates/opennisar-wasm/`](crates/opennisar-wasm/README.md) | `47.1 KB` gzipped WebAssembly target (`wasm32-unknown-unknown`) exposing `render_gunw_rgba`, `render_gcov_rgba`, `render_offsets_rgba`, and `unshuffle_f32_le` directly to browser Canvas2D / MapLibre GL JS. |
| **`opennisar-cli`** | [`crates/opennisar-cli/`](crates/opennisar-cli) | `4.2 MB` static binary (`18 MB` peak RSS): `check-auth`, `stream-scan`, `gcov-plates`, `dualpol-plates`, `velocity-stack`, `gcov-diff`, `wrapped-20m`, `run`, `aoi`, `catalog`, `event`. |
| **`opennisar-mcp`** | [`crates/opennisar-mcp/`](crates/opennisar-mcp) | Axum + PostGIS keyless Streamable HTTP MCP server (`JSON-RPC 2.0`) serving 6 live read-only geospatial tools for AI agents. |
| **`opennisar-web`** | [`crates/opennisar-web/`](crates/opennisar-web) | Static observatory + API server powering Home Globe, Himalayan Watch, Pulse, Cases, and verification endpoints. |
| **`opennisar-coordinator`** | [`crates/opennisar-coordinator/`](crates/opennisar-coordinator) | H3 work-unit distribution, 2-of-3 quorum consensus, earliest-finder attribution, and BIRDIE accuracy trust-weight scoring. |
| **`opennisar-node`** | [`crates/opennisar-node/`](crates/opennisar-node) | Worker node running fused edge evaluation with Ed25519 signed work-unit packets. |
| **`opennisar-scout`** | [`crates/opennisar-scout/`](crates/opennisar-scout) | Rapid-event anomaly filter and Tier-1 candidate verification pipeline. |

---

## Benchmarks

Measured against real Dec 2026 NASA–ISRO NISAR Level-2 HDF5 granules (`CRID P05036`) and the C `libhdf5` / Python `h5py` + `GDAL` reference stack:

| Workload / Metric | OpenNISAR (Pure Rust) | C `libhdf5` / GDAL Stack | Advantage |
| :--- | :--- | :--- | :--- |
| **4-byte HDF5 chunk unshuffle** ([`bench_edge.rs`](crates/opennisar-edge/examples/bench_edge.rs)) | **25.35 GB/s** (Apple NEON) · `1.60 GB/s` (1-core VM) | ~2.57 GB/s scalar | **up to 9.86×** |
| **Branchless linear-to-dB** (`fast_linear_to_db`, `< 0.0005 dB` err) | **1,349.2 Mpx/s** peak (`522.4 Mpx/s` EPYC) | ~97–120 Mpx/s (`std::log10`) | **5.4× – 11.2×** |
| **Fused zero-alloc tile kernels** (`GCOV` / `GUNW`) | **273.8 / 155.7 Mpx/s** peak (`120.6 / 108.5` EPYC VM) · `0 B` malloc | Multi-pass heap buffers | **Zero-copy** |
| **Lock-free HDF5 tile throughput** (`zlib-rs`) | **385 tiles/s** (lock-free parallel) | ~45 tiles/s (global mutex) | **8.5×** |
| **Single-site cloud stream** (Bhote Koshi `GOFF`) | **6.8 s** · `0 GB` disk | 1.1 GB full file download | **100% disk saved** |
| **101-site concurrent NASA ASF refresh** (`--concurrency 8`) | **~91 s** delta stream | Hours + `>300 GB` disk | **>50×** |
| **Static CLI binary / Peak RSS** | **4.2 MB** / `18 MB` RAM | `>400 MB` / `>500 MB` RAM | **28× leaner** |
| **Browser WebAssembly bundle** (`opennisar-wasm`) | **47.1 KB** gzipped | Not possible (C FFI) | **Edge-native** |
| **Bit-exact C `libhdf5` oracle parity** | **13.2 GB** real NISAR `.h5` (`0` diffs) | Reference oracle | **`0 unsafe`** |

Reproduce the `opennisar-edge` SIMD/zero-alloc benchmark on your own machine in one command:

```bash
cargo run --release -p opennisar-edge --example bench_edge
```

---

## Testing and Formal Verification

### 1. Workspace Unit Test Suite (`37 / 37 Passing`)

Run the full pure-Rust workspace test suite with zero database or C library prerequisites:

```bash
cargo test --workspace --no-default-features
```

| Crate | Tests | Coverage Highlights |
| :--- | ---: | :--- |
| [`opennisar-core`](crates/opennisar-core) | **24** | Adversarial malformed/truncated HDF5 panic-freedom, byte-unshuffle roundtrips, ISRO V1.2.1 S-band compact-pol (`CLNA`/`CRNA`), all 5 scientific layers (`displacement`, `coherence`, `offsets`, `backscatter`, `soil_moisture`), cross-band L vs. S ionosphere residual test, Asc/Desc V/E-W decomposition, USGS PAGER UR→PR supersession, exclusion mask, CRID provenance, token redaction. |
| [`opennisar-coordinator`](crates/opennisar-coordinator) | **6** | 2-of-3 quorum consensus, anti-self-quorum guard, earliest-finder credit, BIRDIE trust weights, scout false-positive rejection. |
| [`opennisar-edge`](crates/opennisar-edge) | **3** | `< 0.01 dB` IEEE-754 log accuracy, bit-exact 2-byte/4-byte unshuffle, fused zero-alloc `GUNW`/`GCOV` kernels. |
| [`opennisar-wasm`](crates/opennisar-wasm) | **2** | End-to-end RGBA8 `GUNW`, `GCOV`, and `GOFF` browser tile rendering. |
| [`opennisar-node`](crates/opennisar-node) | **1** | Fused edge evaluation and Ed25519 signature roundtrip. |
| [`opennisar-scout`](crates/opennisar-scout) | **1** | Tier-1 candidate filtering and dossier promotion. |

### 2. Machine-Checked Formal Proofs (`6 cargo-kani Harnesses`)

Because `opennisar-core` parses untrusted binary HDF5 headers streamed directly off the network, critical parsers and hyperslab index math are formally proven panic-free and overflow-safe with [`cargo-kani`](https://model-checking.github.io/kani/):

| Proof Harness | Source File | Property Proven |
| :--- | :--- | :--- |
| `prove_parse_superblock_bytes_no_panic` | [`hdf5_pure/mod.rs`](crates/opennisar-core/src/hdf5_pure/mod.rs) | Arbitrary 0–64 byte HDF5 superblocks never panic or read out of bounds. |
| `prove_parse_ohdr_messages_no_panic` | [`hdf5_pure/mod.rs`](crates/opennisar-core/src/hdf5_pure/mod.rs) | Arbitrary v1/v2 HDF5 object header message streams never panic. |
| `prove_compute_hyperslab_plan_safe` | [`hdf5_pure/mod.rs`](crates/opennisar-core/src/hdf5_pure/mod.rs) | All arbitrary `u64` hyperslab dimensions/strides satisfy `max_r < dim_r`, `max_c < dim_c`, `total_elems <= MAX_HYPERSLAB_ELEMS`, and `step >= 1`. |
| `prove_unshuffle_bytes_no_panic_and_len` | [`hdf5_pure/mod.rs`](crates/opennisar-core/src/hdf5_pure/mod.rs) | Byte-unshuffle preserves exact slice length across all element sizes `0..=8` with zero panics. |
| `prove_unshuffle_bytes_no_panic_and_preserves_len` | [`kani_proofs.rs`](crates/opennisar-core/src/kani_proofs.rs) | Canonical workspace wrapper proof over 1/2/4/8-byte element modes. |
| `prove_exclusion_mask_never_panics_on_any_float` | [`kani_proofs.rs`](crates/opennisar-core/src/kani_proofs.rs) | Geofence exclusion checks never panic on any IEEE-754 `f64` (including `NaN`, `±Inf`, subnormals). |

```bash
cargo kani -p opennisar-core \
  --harness prove_exclusion_mask_never_panics_on_any_float \
  --harness prove_unshuffle_bytes_no_panic_and_preserves_len
```

### 3. Real-World Satellite Validation & Datasets

- **[6-AOI Live L-Band Pilot Validation Report](docs/VALIDATION_REPORT.md)** — Streamed native-grid subsets across Mexico City (`GUNW`), Delhi NCR (`GUNW`), Joshimath–Badrinath (`GOFF`), Aravalli Ridge (`GUNW` coherence), Northern Venezuela coseismic rupture (`GUNW`), and Assam monsoon (`GCOV`, noting `SME2` water-mask saturation).
- **[Bhote Koshi / Nepal Corridor Hindcast](docs/HINDCAST_01_BHOTE_KOSHI.md)** — Retrospective Himalayan slope-instability case study.
- **[Himalayan Watch Technical Bulletin (Cycle 2026-C01)](docs/HIMALAYAN_WATCH_BULLETIN_2026_C01.md)** — 50-corridor Himalayan arc summary.
- **[Punjab & Haryana Burnt-Field Pilot (`367` H3-7 cells)](BURNT_FIELD_PILOT_METHODS.md)** — NISAR L-band dark passes (`05:43–05:51` & `19:09–19:17 IST`) + Sentinel-1 C-band vs Sentinel-2 & VIIRS/MODIS (`R² = 0.939` H3-7 agreement, explicit tillage confuser audit).
- **[BIRDIE Benchmark v1.0.0 (`550` entries)](docs/BIRDIE_BENCHMARK_V1.json)** — 50 labeled geophysical events & artifact traps (20 Himalayan) + 500 stable control corridors for false-alarm and trust-weight testing.

<table>
  <tr>
    <td><a href="docs/maps/map_mexico_subsidence.png"><img src="docs/maps/map_mexico_subsidence.png" alt="Mexico City GUNW Subsidence" width="100%" /></a><sub><b>Mexico City Basin</b> · L-band GUNW subsidence</sub></td>
    <td><a href="docs/maps/map_joshimath_offsets.png"><img src="docs/maps/map_joshimath_offsets.png" alt="Joshimath GOFF Offsets" width="100%" /></a><sub><b>Joshimath–Badrinath</b> · Steep-terrain GOFF offsets</sub></td>
    <td><a href="docs/maps/map_venezuela_rupture.png"><img src="docs/maps/map_venezuela_rupture.png" alt="Northern Venezuela Rupture" width="100%" /></a><sub><b>Northern Venezuela</b> · Coseismic GUNW rupture</sub></td>
  </tr>
</table>

---

## Quickstart

### 1. Build, Check & Run Tests (No C Libraries Required)

```bash
git clone https://github.com/maplore/opennisar.git
cd opennisar

# Verify zero-warning build across all 9 crates
cargo check --workspace --no-default-features

# Run all 37 unit tests across core, edge, wasm, coordinator, node & scout
cargo test --workspace --no-default-features

# Run the SIMD / zero-alloc edge benchmark
cargo run --release -p opennisar-edge --example bench_edge
```

### 2. Use the Pure-Rust Library Crates

```rust
use opennisar_edge::{fast_linear_to_db, fast_unshuffle_4_in_place};

// Branchless IEEE-754 linear power -> dB (< 0.0005 dB max error, 0 heap allocs)
let sigma0_db = fast_linear_to_db(0.125); // -9.0309 dB
```

```toml
[dependencies]
opennisar-edge = { path = "crates/opennisar-edge" }
opennisar-core = { path = "crates/opennisar-core", default-features = false }
```

### 3. Stream Live NISAR Granules with `opennisar-cli`

Requires a free NASA Earthdata Bearer token (`export EARTHDATA_TOKEN=...`):

```bash
# Validate token expiry and live NASA CMR auth
cargo run --release -p opennisar-cli -- check-auth

# Stream Himalayan corridors directly over HTTPS Byte-Range (zero multi-GB downloads)
cargo run --release -p opennisar-cli -- stream-scan --start 2026-10-01 --end 2026-12-20 --concurrency 8 --update-if-newer

# Generate native 20 m GCOV radar plates or multi-pass GUNW velocity stack
cargo run --release -p opennisar-cli -- velocity-stack --site-id delhi_ncr --name "Delhi NCR" --lat 28.613 --lon 77.209
```

---

## Any-Place API v2, OGC Processes & Open MCP

Ask OpenNISAR about **any place on Earth** (`<= 2,500 km²`) through one canonical engine exposed identically over REST, OGC API - Processes, and the open Model Context Protocol — returning a Trust-Stamped PNG map (`REVIEWED` / `AUTOMATIC` / `INCONCLUSIVE`), uncertainty with 3-alternative reference checks, Asc/Desc 2D decomposition, Sentinel-1 historical cross-check metadata, Cloud-Optimized GeoTIFF, H3-7 GeoJSON, STAC 1.0.0 item, and a citable permalink:

- **REST API v2 & OpenAPI 3.1:** `https://api.opennisar.org/api/v2/docs` · [`openapi.json`](https://api.opennisar.org/api/v2/openapi.json) · Guide: **[`docs/ANY_PLACE_API.md`](docs/ANY_PLACE_API.md)**
- **Citable Permalinks & Newsroom Embeds:** `https://api.opennisar.org/a/{job_id}` (HTML + BibTeX + `Accept: application/json`) · `https://api.opennisar.org/embed/{job_id}` (cross-origin `<iframe>` card)
- **OGC API - Processes 1.0:** `https://api.opennisar.org/ogc` (QGIS, ArcGIS, `owslib`)
- **Open Client-Neutral MCP (`https://api.opennisar.org/mcp` · `/.well-known/mcp.json`):** Works with any MCP-compatible assistant, IDE, or script (returns short plain text + `structuredContent`):

```json
{
  "mcpServers": {
    "opennisar": {
      "url": "https://api.opennisar.org/mcp"
    }
  }
}
```

- **5 Any-Place Tools (v2.0):** `list_layers` · `check_place` · `request_analysis` · `get_analysis` · `discover_nearby`
- **6 Curated Corridor Tools (v1.0 preserved unchanged):** `list_aois` · `get_catalog_summary` · `get_zonal_stats` · `get_granule_provenance` · `get_rapid_events` · `get_evidence_card`
- **In-Repo Agent & Plugin Manifests:**
  - [`web/agent/SKILL.md`](web/agent/SKILL.md) · [`web/agent/server-card.json`](web/agent/server-card.json) · [`web/llms.txt`](web/llms.txt)
  - [`plugins/claude-plugin/`](plugins/claude-plugin) · [`plugins/cursor/mcp.json`](plugins/cursor/mcp.json) · [`plugins/opennisar/`](plugins/opennisar) · [`plugins/maplore-studio-radar/`](plugins/maplore-studio-radar)

---

## Observatory Surfaces & Public Verification Receipts

The web observatory (`web/`, hosted at `opennisar.org`) pairs the Pure-Rust engine with four live surfaces (**Home Globe & Himalayan Watch**, **Pulse Risk Index**, **Cases Atlas**, and **About**), backed by aligned public verification standards and pre-pass cryptographic receipts:

- **Aligned Frameworks:** **ISO/TS 19159-3** (NASA–ISRO Level-2 `CRID P05036` provenance), **IPCC AR6** (`Hazard × Exposure × Vulnerability`), and **World Bank GFDRR** stepped output tiers (`T0–T3`).
- **Retrospective India Back-Test (2013–2025):** `7/8` historical events detected (**87.5% recall**), `0/2` false alarms (**0.0% FAR**), **Brier score `0.240`**, with an explicit basis-risk disclosure on the Feb 2021 Chamoli / Rishiganga event.
- **Full Public Specification & SHA-256 Receipt Verification:** Read **[`METHODOLOGY.md`](METHODOLOGY.md)**.

---

## Documentation Index

| Document | Contents |
| :--- | :--- |
| **[`docs/ANY_PLACE_API.md`](docs/ANY_PLACE_API.md)** | Any-Place REST v2, Open MCP v2.0, OGC API - Processes, `/a/{id}` permalinks, and webhooks (`curl`/Python/JS) |
| **[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)** | 5 scientific SAR layers, workspace layout, delta refresh pipeline, and 6 pilot corridors |
| **[`CHANGELOG.md`](CHANGELOG.md)** | Versioned release history (`v0.1.0` → `v0.2.0`) |
| **[`METHODOLOGY.md`](METHODOLOGY.md)** | Public standards alignment, output tiers, India Back-Test summary, and SHA-256 receipts |
| **[`docs/VALIDATION_REPORT.md`](docs/VALIDATION_REPORT.md)** | 6-AOI live L-band validation table and native-grid radar figures |
| **[`docs/MISSION_REFERENCE.md`](docs/MISSION_REFERENCE.md)** | NASA–ISRO NISAR L-band & S-band orbital, payload, and product reference |
| **[`docs/HINDCAST_01_BHOTE_KOSHI.md`](docs/HINDCAST_01_BHOTE_KOSHI.md)** | Bhote Koshi / Nepal retrospective corridor hindcast |
| **[`docs/HIMALAYAN_WATCH_BULLETIN_2026_C01.md`](docs/HIMALAYAN_WATCH_BULLETIN_2026_C01.md)** | Cycle `2026-C01` Himalayan Watch technical bulletin |
| **[`BURNT_FIELD_PILOT_METHODS.md`](BURNT_FIELD_PILOT_METHODS.md)** | Punjab–Haryana burnt-field pilot validation, confuser audit, and limits |
| **[`CONTRIBUTING.md`](CONTRIBUTING.md)** · **[`SECURITY.md`](SECURITY.md)** | Contribution workflow, coding standards, and vulnerability disclosure (`hello@maplore.in`) |

---

## License

| Layer | What Is Included | License |
| :--- | :--- | :--- |
| **OpenNISAR Core** | Rust workspace (`crates/`), WebAssembly (`47.1 KB`), CLI, MCP server, plugins, and observatory frontend (`web/`) | **[Apache-2.0](LICENSE)** |
| **Published Open Data & Receipts** | EPSG:4326 GeoTIFF COGs, STAC 1.0.0 catalog, 20 m radar plates, validation datasets, and locked SHA-256 cycle receipts | **[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)** |

Maintained by **[Maplore](https://maplore.in)** · Contact: **[hello@maplore.in](mailto:hello@maplore.in)**
