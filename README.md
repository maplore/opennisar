# OpenNISAR

**Zero-FFI Pure-Rust planetary radar engine, cloud byte-range HDF5 streaming runtime, 3D WebGL observatory, STAC 1.0.0 catalog, and remote MCP server for NASA–ISRO NISAR (L-band & S-band).**

> **Repository Status:** Private pre-launch development (`studio-01` loopback preview). Nothing is deployed publicly yet.

---

## Why OpenNISAR Core?

NASA–ISRO's NISAR mission produces **~85–90 TB/day** of 2–6 GB HDF5 (`.h5`) granules. Traditional workflows require a 400+ MB GDAL / C `libhdf5` / Python stack and downloading multi-gigabyte files before inspecting a single valley.

OpenNISAR replaces the entire C FFI stack with **100% safe Rust (`#![forbid(unsafe_code)]`)**:
- **Zero C dependencies:** No `libhdf5`, no `GDAL`, no `conda`, no `hdf5.dll` on macOS, Linux, Windows, WebAssembly, or `#![no_std]` microcontrollers.
- **Direct NASA ASF Cloud Byte-Range Streaming:** `PureHdf5Handle::open_http` reads only the intersecting `512×512` HDF5 chunks over HTTPS Range — streaming a full valley in **~6.8 seconds** without downloading a 1–5 GB granule.
- **Dual-Band NASA L-band + ISRO V1.2.1 S-band:** Supports NASA `GCOV`, `GUNW`, `GOFF`, `GSLC`, `SME2` and ISRO `ISRO-SAC-PR-NISAR-2024-051` S-band (`CLNA`/`CRNA`, `losDeformation`, `mask`, `VSSM`).
- **Formally Verified & Bit-Exact:** Bit-exact differential parity against C `libhdf5` across **13.2 GB** (4 real Dec 2026 granules, 15 datasets) plus machine-checked `cargo-kani` proof harnesses.

---

## Measured Benchmarks (OpenNISAR Pure-Rust vs. C `libhdf5` / GDAL)

| Workload / Metric | OpenNISAR (Pure Rust) | C `libhdf5` / GDAL Stack | Advantage |
| :--- | :--- | :--- | :--- |
| **4-byte HDF5 unshuffle (`opennisar-edge`)** | **25.35 GB/s** (`0 B` heap) | ~2.57 GB/s scalar | **9.86× faster** |
| **Branchless backscatter dB (`fast_linear_to_db`)** | **1.35 Gpx/s** (`< 0.0005 dB` err) | ~120 Mpx/s (`std::log10`) | **11.2× faster** |
| **Fused zero-alloc tile kernels (`GCOV` / `GUNW`)** | **273.8 / 155.7 Mpx/s** | Alloc + multi-pass | **Zero malloc** |
| **Zero-FFI HDF5 tile throughput (`zlib-rs`)** | **171–179 tiles/sec** | ~45 tiles/sec (mutex-locked) | **3.8× faster** |
| **Single-site cloud stream (Bhote Koshi `GOFF`)** | **6.82 s** (HTTPS Range) | Full 1.1 GB download + parse | **No download** |
| **75-site concurrent NASA ASF batch scan** | **91 s** (`--concurrency 8`) | Hours + >300 GB disk | **Direct stream** |
| **Static CLI binary / Startup RSS / Peak RSS** | **3.3 MB / 4.4 MB / < 50 MB** | >400 MB runtime + >500 MB RAM | **10×–100× lighter** |
| **Browser WebAssembly module (`opennisar-wasm`)** | **47.1 KB** (`2.9 ms` compile) | Not possible with C `libhdf5` | **Runs in browser** |
| **Embedded `#![no_std]` (ESP32-S3 / Cortex-M)** | **0 B heap, < 2 KB stack** | Not supported | **Edge-native** |

---

## Modular Crate Architecture

```text
opennisar-edge   (#![no_std], #![forbid(unsafe_code)], 0 dependencies, 0 B heap)
   ├── opennisar-wasm        (47.1 KB WebAssembly + Maplore Studio radar layer)
   └── opennisar-core        (Zero-FFI Pure-Rust HDF5 + HttpRangeReader + SAR Physics + ISRO V1.2.1)
         ├── opennisar-cli           (stream-scan, gcov-plates, catalog, event poll, check-auth)
         ├── opennisar-coordinator   (PostGIS H3-7 work units, 2-of-3 quorum, blind Birdies, 5-stage Ladder)
         ├── opennisar-node          (Idle-compute Ed25519-signed worker)
         ├── opennisar-scout         (Tiered Mixture-of-Scouts falsification agent)
         └── opennisar-web           (3D Observatory + STAC 1.0.0 + Remote Streamable HTTP MCP)
```

- **Decoupled OSS Core (`MIT OR Apache-2.0`):** `opennisar-edge`, `opennisar-core`, and `opennisar-wasm` compile cleanly with `--no-default-features` (zero SQL, zero server dependencies). See [`docs/OPEN_SOURCE_PACKAGE.md`](docs/OPEN_SOURCE_PACKAGE.md).

---

## Live Platform & Automated 12-Day Refresh

- **Himalayan Watch (49 Corridors):** Continuous 12-day radar monitoring across glacial lakes, hydropower gorges, active landslide slopes, and intermontane basins (including Bhote Koshi / Rasuwa hindcast: `21,640/25,600` valid px, Median `1.09 m`, P99 `24.30 m`, `477` px `>= 5 m` streamed in `6.82 s`).
- **Earth Pulse & Cases (81 Live Places):** 24 priority India + global sites + 8 iconic 20 m `GCOV` geometric compositions, 73 `EPSG:4326` float32 tiled GeoTIFF COGs, and a spec-compliant **STAC 1.0.0** catalog.
- **Autonomous Daily Refresh:** `opennisar-refresh.timer` runs daily at `03:00 UTC` with `--update-if-newer`, fast-skipping unchanged granules and streaming only newly published NASA passes.
- **Remote AI Connector (MCP):** Streamable HTTP MCP server (`POST /mcp`, 6 live PostGIS tools, `isError` compliant) + distributable plugin bundles under `plugins/` for Claude Code, Cursor, ChatGPT/Codex, VS Code, and generic agent `SKILL.md`.

---

## Verification

```bash
# Embedded no_std & pure-library checks
cargo check -p opennisar-edge --no-default-features
cargo check -p opennisar-core --no-default-features

# Workspace lint & 32 Rust unit/integration tests
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace

# 37-check live E2E suite (MCP, REST/PostGIS, STAC 1.0.0, GDAL COGs, plugin manifests)
python3 scripts/test_e2e_platform.py
```

An independent open planetary radar initiative · Credits: [Maplore](https://maplore.in)
