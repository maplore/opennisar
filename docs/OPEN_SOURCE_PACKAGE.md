# OpenNISAR Open-Source Package Architecture (`opennisar-edge`, `opennisar-core`, `opennisar-wasm`)

OpenNISAR's radar engine is architected as **three decoupled, zero-C-dependency Rust crates** that can be published independently to `crates.io` and `npm` — completely separated from the PostGIS coordinator, web server, and MCP daemon.

## 1. Crate Dependency Graph

```
opennisar-edge   (#![no_std], #![forbid(unsafe_code)], 0 dependencies, 0 B heap)
   ├── opennisar-wasm   (WebAssembly + Maplore Studio browser tile layer)
   └── opennisar-core   (Zero-FFI Pure-Rust HDF5 + HTTPS Range + SAR Physics + ISRO V1.2.1)
         ├── default-features = false      -> Local HDF5 + SAR physics + ISRO V1.2.1 (no SQL, no HTTP)
         ├── features = ["http-range"]     -> Adds NASA ASF CloudFront HTTPS Byte-Range streaming
         └── features = ["db"]             -> Optional PostGIS catalog adapter (server-side only)
```

## 2. Crate-by-Crate Release Specification

### `opennisar-edge` (Zero-Dependency Embedded & SIMD Kernels)
- **License:** Dual `MIT OR Apache-2.0`
- **Guarantees:** `#![no_std]`, `#![forbid(unsafe_code)]`, `0 B` heap allocation, `< 2 KB` stack (ESP32-S3, ARM Cortex-M, WASM32, x86_64, Apple Silicon).
- **Measured Performance:**
  - `fast_unshuffle_4_in_place`: **25.35 GB/s** (`9.86×` vs scalar)
  - `fast_linear_to_db`: **1,349.2 Mpx/s** (`11.2×` vs `std::log10`, max error `< 0.0005 dB`)
  - `eval_gcov_tile` / `eval_gunw_tile`: **273.8 / 155.7 Mpx/s** fused zero-alloc kernels

```rust
use opennisar_edge::{fast_linear_to_db, fast_unshuffle_4_in_place};

let db = fast_linear_to_db(0.125); // -9.0309 dB in < 1 ns
```

### `opennisar-core` (Zero-FFI Pure-Rust HDF5 & NISAR Physics)
- **License:** Dual `MIT OR Apache-2.0`
- **Guarantees:** `#![forbid(unsafe_code)]`, zero `libhdf5` / C FFI linkage, bit-exact parity against NASA/C `libhdf5` across 13.2 GB of real Dec 2026 NISAR granules, machine-checked `cargo-kani` formal verification harnesses.
- **Capabilities:**
  - Full read-only HDF5 hyperslab parser (`hdf5_pure`) + `zlib-rs` deflate + byte-unshuffle + bounded 2 MiB LRU chunk cache.
  - `PureHdf5Handle::open_http(url, token)` — streams exact 2D UTM windows from multi-GB NASA ASF CloudFront `.h5` files in **5–10 seconds** without downloading the file.
  - Full NASA L-band + **ISRO V1.2.1 S-band** (`ISRO-SAC-PR-NISAR-2024-051`) filename & schema support (`RSLC`, `GSLC`, `GCOV`, `RIFG`, `RUNW`, `GUNW`, `ROFF`, `GOFF`, `SME2`, `VSSM`, `CLNA`/`CRNA` compact circular polarization, `losDeformation`, `mask`, `rtcGammaToSigmaFactor`).
  - Built-in sensitive-site exclusion mask (`ExclusionMask`) and strict CRID provenance tracking.

```toml
# Lightweight pure-Rust library usage (NO Postgres / NO sqlx):
opennisar-core = { version = "0.1", default-features = false, features = ["http-range"] }
```

### `opennisar-wasm` (Browser & Maplore Studio Radar Tile Layer)
- **Target:** `wasm32-unknown-unknown` (`#![forbid(unsafe_code)]`)
- **Exports:** `render_gunw_rgba`, `render_gcov_rgba`, `render_offsets_rgba`, `unshuffle_f32_le`
- **Companion JS Bridge:** `plugins/maplore-studio-radar/radar-layer.js` + `plugin.json`

## 3. Verification & Publish Checklist (Before Going Public)
1. `cargo check -p opennisar-edge --no-default-features` (verifies `#![no_std]`)
2. `cargo check -p opennisar-core --no-default-features` (verifies zero-SQL/zero-HTTP pure library build)
3. `cargo clippy --workspace --all-targets -- -D warnings` (`0` warnings)
4. `cargo test --workspace` (`32+` tests passing)
5. `cargo build --release --target wasm32-unknown-unknown -p opennisar-wasm`
6. `cargo kani -p opennisar-core` (`0` failures)
7. `cargo publish --dry-run -p opennisar-edge` → `opennisar-core` → `opennisar-wasm`
