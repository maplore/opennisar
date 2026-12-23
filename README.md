<div align="center">

<img src="web/maplore-mark.svg" alt="OpenNISAR powered by Maplore" width="46" />

# OpenNISAR

**Live NASA–ISRO NISAR Orbital Observatory, Himalayan Watch, and Zero-FFI Pure-Rust Radar Engine.**

*Earth's surface, measured through monsoon clouds and forest canopy every 12 days.*

<p>
  <a href="https://opennisar.org/"><img src="https://img.shields.io/badge/Live_Observatory-opennisar.org-f05232?style=flat-square" alt="Live Observatory" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/Core_License-Apache--2.0-111827?style=flat-square" alt="Apache-2.0 License" /></a>
  <a href="https://opennisar.org/assets/stac/catalog.json"><img src="https://img.shields.io/badge/Open_Data-CC_BY_4.0-111827?style=flat-square" alt="CC BY 4.0 Data" /></a>
  <a href="https://opennisar.org/assets/about/index.html#core"><img src="https://img.shields.io/badge/Engine-Pure_Rust_%C2%B7_0_FFI-111827?style=flat-square" alt="Pure Rust 0 FFI" /></a>
  <a href="https://opennisar.org/assets/about/index.html#core"><img src="https://img.shields.io/badge/WASM-47.1_KB-111827?style=flat-square" alt="47.1 KB WASM" /></a>
  <a href="https://opennisar.org/assets/agent/SKILL.md"><img src="https://img.shields.io/badge/MCP-Keyless_HTTP-10b981?style=flat-square" alt="Keyless MCP" /></a>
</p>

<p>
  <a href="https://opennisar.org/"><strong>🌍 Live Observatory</strong></a> &nbsp;·&nbsp;
  <a href="https://opennisar.org/#watch"><strong>🏔️ Himalayan Watch</strong></a> &nbsp;·&nbsp;
  <a href="https://opennisar.org/assets/pulse/index.html"><strong>📊 Pulse Risk Index</strong></a> &nbsp;·&nbsp;
  <a href="https://opennisar.org/assets/bulletin/cycle-2026-c01.html"><strong>🛰️ Cases Atlas</strong></a> &nbsp;·&nbsp;
  <a href="METHODOLOGY.md"><strong>📐 Methodology</strong></a>
</p>

<br />

<a href="https://opennisar.org/">
  <img src="web/og-image.png" alt="OpenNISAR — Live NASA-ISRO NISAR Orbital Observatory" width="100%" />
</a>

</div>

---

## Why OpenNISAR Exists

Optical satellites go blind during the Himalayan monsoon, heavy cloud cover, and dense forest canopy—precisely when glacial moraine dams, mountain highways, hydropower corridors, and coastal infrastructure face their highest risk.

The joint **NASA–ISRO NISAR** satellite solves this with a 24 cm L-band and 10 cm S-band synthetic aperture radar that sees through clouds and vegetation every 12 days. Historically, working with NISAR HDF5 archives required downloading multi-gigabyte files and wrestling with brittle C libraries (`libhdf5`, `GDAL`).

**OpenNISAR** turns that 80 TB/day raw orbital feed into an instant, open, verifiable planetary observatory—powered by a zero-FFI Pure-Rust streaming engine and maintained by **[Maplore](https://maplore.in)**.

---

## Explore the Four Live Surfaces

| Surface | What You Can Do | Live Link |
| :--- | :--- | :--- |
| **🌍 Home Globe & Live Track** | Track NISAR's real-time 747 km sun-synchronous orbit and 240 km L-band swath over Earth, and jump to any of 101 monitored corridors. | [opennisar.org](https://opennisar.org/) |
| **🏔️ Himalayan Watch** | Inspect **50 Himalayan hazard corridors** in 3D terrain with a full-bleed **2,400 km Himalayan Arc** elevation & risk timeline (`74°E–96°E`), precision `ORS-AR6` vernier meter, and `1600×900` editorial PNG export. | [opennisar.org/#watch](https://opennisar.org/#watch) |
| **📊 Pulse Risk Index** | Explore **101 critical-infrastructure corridors** (56 Indian assets) scored before every 12-day pass with IPCC AR6 (`H × E × V`) decomposition, World Bank stepped triggers, Global Risk Meridian, and verifiable SHA-256 receipts. | [opennisar.org/assets/pulse](https://opennisar.org/assets/pulse/index.html) |
| **🛰️ Cases Atlas** | Compare optical imagery against measured 12-day NISAR ground shift via interactive split sliders, **12 oblique 3D terrain relief slabs**, and a **58-corridor** desaturated cartographic radar atlas. | [opennisar.org/assets/bulletin](https://opennisar.org/assets/bulletin/cycle-2026-c01.html) |

---

## Open-Core Architecture & Licensing

OpenNISAR is built on a clear, transparent open-core model:

| Layer | What's Included | License |
| :--- | :--- | :--- |
| **⚙️ OpenNISAR Core** | Pure-Rust HDF5 Byte-Range streaming, zero-FFI SAR decoding, ISRO S-band V1.2.1 reader, WebAssembly (`47.1 KB`), CLI, and STAC/COG exporters (`crates/`). | **[Apache-2.0](LICENSE)** |
| **📦 Published Open Data & Receipts** | EPSG:4326 GeoTIFF COGs, STAC 1.0.0 catalog, 20 m radar plates, retrospective India back-test ledger, and locked Cycle `2026-C01` CSV/JSON SHA-256 receipts. | **[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)** |
| **🏛️ Parametric Risk & Structuring** | Maplore's proprietary `ORS-AR6` calibration engine, 5 km critical-infrastructure asset-buffer curves, Monte Carlo covariance model, and catastrophe-bond / GIFT City SPI structuring. | **Proprietary — [Maplore](https://maplore.in)** |

---

## Connect AI Agents (Keyless MCP)

Connect **Claude Code**, **Cursor**, **ChatGPT / Codex**, or any MCP-compatible agent directly to OpenNISAR's live PostGIS-backed Streamable HTTP MCP server—**no API key required**:

```json
{
  "mcpServers": {
    "opennisar": {
      "url": "https://api.opennisar.org/mcp"
    }
  }
}
```

- **6 Live Read-Only Tools:** `list_aois` · `get_catalog_summary` · `get_zonal_stats` · `get_granule_provenance` · `get_rapid_events` · `get_evidence_card`
- **Machine-Readable Discovery:** [`/llms.txt`](https://opennisar.org/llms.txt) · [`SKILL.md`](https://opennisar.org/assets/agent/SKILL.md) · [`server-card.json`](https://opennisar.org/assets/mcp/server-card.json) · [`STAC 1.0.0 Catalog`](https://opennisar.org/assets/stac/catalog.json)

---

## Parametric Verification & Open Receipts

To keep our pre-pass risk index independently auditable without exposing proprietary underwriting weights, OpenNISAR publishes aligned framework documentation, retrospective validation statistics, and locked SHA-256 receipts:

- **Aligned Frameworks:** **IPCC AR6** (`Risk = Hazard × Exposure × Vulnerability`), **ISO/TS 19159-3** (SAR/InSAR calibration provenance), and **World Bank GFDRR** 4-step parametric payout tiers (`T0: 0%` · `T1: 30%` · `T2: 65%` · `T3: 100%`).
- **India Retrospective Back-Test (2013–2025):** `7/8` historical disasters caught (**87.5% recall**), `0/2` false alarms (**0.0% FAR**), **Brier score `0.240`**, including an explicit basis-risk disclosure on the Feb 2021 Tapovan–Vishnugad / Rishiganga event.
- **Verify Any Published Receipt:**
  ```bash
  curl -sSL https://opennisar.org/assets/receipts/forecast-cycle-2026-c01.json | shasum -a 256
  ```

Read the full public specification in **[`METHODOLOGY.md`](METHODOLOGY.md)**.

---

<details>
<summary><strong>⚡ For Developers: Pure-Rust Crates, Benchmarks & Local Build</strong></summary>

<br />

### Workspace Crates (`Apache-2.0`)
- **`crates/opennisar-edge`** — `#![no_std]`, zero-heap DSP & SAR kernels (`25.35 GB/s` HDF5 chunk unshuffle, `1.35 Gpx/s` radiometric dB conversion, Lee speckle filter).
- **`crates/opennisar-core`** — `#![forbid(unsafe_code)]`, pure-Rust HDF5 superblock/B-tree/chunk reader over HTTPS Byte-Range streaming, native ISRO S-band V1.2.1 support, `cargo-kani` verification proofs.
- **`crates/opennisar-wasm`** — `47.1 KB` gzipped WebAssembly build for in-browser SAR chunk decoding.
- **`crates/opennisar-cli` · `opennisar-mcp` · `opennisar-web`** — Streaming CLI, Streamable HTTP MCP server, and asset/API server.

### Measured Performance
| Operation | OpenNISAR Core (Rust) | Typical Python (`h5py` + `GDAL`) |
| :--- | :--- | :--- |
| HDF5 chunk byte-unshuffle | **25.35 GB/s** | ~0.8–1.4 GB/s |
| Radiometric backscatter (`σ⁰` / `γ⁰` dB) | **1.35 Gpx/s** | ~0.04 Gpx/s |
| Single AOI Byte-Range stream (4.2 GB granule) | **~1.8 s / < 18 MB** | 45–180 s / 4.2 GB download |
| Browser WebAssembly bundle | **47.1 KB** | N/A |
| C / C++ FFI dependencies | **0** | `libhdf5`, `libgdal`, `libproj` |

### Build & Test Locally
```bash
cargo check --workspace --no-default-features
cargo test -p opennisar-edge
```

</details>

---

## Documentation & Governance

- 📐 **[`METHODOLOGY.md`](METHODOLOGY.md)** — Public IPCC AR6, ISO/TS 19159-3, World Bank GFDRR, back-test, and SHA-256 receipt specification
- 🗺️ **[`docs/README.md`](docs/README.md)** — Architecture, NASA–ISRO mission reference, Bhote Koshi hindcast, and validation reports
- 🤝 **[`CONTRIBUTING.md`](CONTRIBUTING.md)** — How to contribute to `OpenNISAR Core`, report corridor anomalies, or build plugins
- 🔒 **[`SECURITY.md`](SECURITY.md)** — Vulnerability disclosure and data provenance policy
- 📄 **[`LICENSE`](LICENSE)** — Apache License 2.0 (`OpenNISAR Core`)

---

<div align="center">
  <sub>Powered by <a href="https://maplore.in"><strong>Maplore</strong></a> · SAR Data: NASA ASF DAAC &amp; ISRO Bhoonidhi (Level-2 Validated, CRID P05036) · DEM: AWS Terrarium · Night Lights: NASA VIIRS Black Marble</sub>
</div>
