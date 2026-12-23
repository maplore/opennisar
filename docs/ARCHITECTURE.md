# OpenNISAR — Technical System Architecture

## 1. Design Principle

One deterministic, zero-FFI Pure-Rust physics engine (`opennisar-core` + `opennisar-edge`) powers cloud byte-range streaming, WebAssembly browser decoding, PostGIS zonal indexing, STAC 1.0.0 COG publishing, and the keyless Streamable HTTP MCP server.

---

## 2. Five Scientific NISAR Layers

OpenNISAR processes L-band (`24 cm`, NASA JPL) and S-band (`10 cm`, ISRO SAC) NASA–ISRO NISAR Level-2 validated products (`CRID P05036`) into five analysis-ready layers:

| Layer | Input Product | Method & Quality Controls |
| :--- | :--- | :--- |
| **L1 · Ground Displacement** | `GUNW` (unwrapped phase) | Ionosphere/troposphere/solid-Earth tide corrections, reference-point anchoring, sequential chain summation with explicit cycle-jump & gap flags, ascending/descending vertical and east–west decomposition. |
| **L2 · Coherence Change** | `GUNW` (`20 m` coherence) | Temporal coherence baseline with seasonal modeling and multi-pass persistence checks to distinguish structural disturbance from rain or crops. |
| **L3 · Pixel Offsets** | `GOFF` + `GUNW` | Blended sub-pixel azimuth/range offsets with SNR filtering and median despiking for steep alpine glaciers and rapid coseismic ruptures where phase unwrapping saturates. |
| **L4 · Backscatter Change** | `GCOV` (radiometric `γ⁰`) | Like-for-like dB log-ratio (matched band, track, frame, polarization), open-water darkening and flooded-vegetation brightening, plus `HV/HH` cross-pol canopy index. |
| **L5 · Soil Moisture** | `SME2` (`EASE-Grid 2.0`) | Strict quality-flag filtering and corridor-scale polygon aggregation marked explicitly as provisional. |

---

## 3. Workspace Layout (`Apache-2.0`)

```text
opennisar/
├── Cargo.toml                       # Rust workspace manifest (Apache-2.0)
├── crates/
│   ├── opennisar-edge/              # #![no_std] zero-heap DSP & SAR kernels (25.35 GB/s unshuffle, 1.35 Gpx/s dB)
│   ├── opennisar-core/              # #![forbid(unsafe_code)] pure-Rust HDF5 HTTPS Byte-Range reader & ISRO S-band V1.2.1
│   ├── opennisar-wasm/              # 47.1 KB WebAssembly build for in-browser SAR chunk decoding
│   ├── opennisar-cli/               # Streaming CLI (`stream-scan`, `gcov-plates`, catalog & subset tools)
│   ├── opennisar-mcp/               # Keyless Streamable HTTP MCP server (Axum + PostGIS JSON-RPC 2.0)
│   ├── opennisar-web/               # Observatory HTTP/API server
│   ├── opennisar-coordinator/       # Distributed H3 work-unit coordination & quorum verification
│   ├── opennisar-node/              # Desktop/CLI worker node
│   └── opennisar-scout/             # Rapid event anomaly scout
├── aois/                            # Declarative TOML AOI manifests (6 pilot corridors + 101 monitored sites)
├── migrations/                      # PostgreSQL 17 + PostGIS 3.5 schema (`corridor_timeseries`, `receipt_ledger`, etc.)
├── plugins/                         # Claude Code, Cursor, Codex, and MCP integration manifests
├── web/                             # Observatory surfaces (Home Globe, Himalayan Watch, Pulse, Cases, About)
└── docs/                            # Mission reference, hindcasts, and validation reports
```

---

## 4. End-to-End Refresh Pipeline

1. **Delta Discovery (`NASA ASF CMR`):** Queries rolling 60-day NISAR granules across all monitored corridors and skips sites with no newer 12-day pass.
2. **Zero-Disk Cloud Streaming (`opennisar-core`):** Reads exact HDF5 superblocks, B-trees, and tile chunks via HTTPS `Range` requests with zero local full-granule downloads and zero C `libhdf5`/`GDAL` dependencies.
3. **Cartographic & Open Data Publishing (`CC BY 4.0`):** Writes EPSG:4326 float32 Cloud-Optimized GeoTIFFs (COGs), STAC 1.0.0 catalog items, WebGL layers, and oblique 3D terrain plates atomically.
4. **Immutable PostGIS Time-Series & Receipts:** Appends verified corridor metrics into `corridor_timeseries` (`UNIQUE (site_id, cycle_id, granule_id)`) and locks pre-pass cycle digests (`SHA-256`) into `receipt_ledger`.
5. **Keyless AI & Web Delivery:** Serves the 3D observatory (`opennisar.org`), `llms.txt`, and the 6-tool Streamable HTTP MCP endpoint (`https://api.opennisar.org/mcp`).

---

## 5. Pilot Validation Corridors

Six reference AOIs (`aois/*.toml`) validate every layer across diverse physical regimes:

1. **Mexico City** — Urban basin subsidence (`GUNW`, `GCOV`, `SME2`).
2. **Delhi NCR** — Urban deformation and dual-band L/S cross-checks.
3. **Joshimath–Badrinath** — Steep Himalayan terrain stress test (`GUNW`, `GOFF`).
4. **Aravalli Belt (HR–RJ)** — Surface quarrying coherence and backscatter persistence.
5. **Northern Venezuela (Jun 2026 quakes)** — Pre-event + coseismic ascending/descending rupture pairs.
6. **Assam / Brahmaputra Monsoon** — Open-water darkening and L-band flooded-vegetation brightening.

For questions or security reports, contact **hello@maplore.in**.
