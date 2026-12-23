# Contributing to OpenNISAR

Thank you for your interest in contributing to **OpenNISAR Core** (`Apache-2.0`).

## What Lives in Open Source
We welcome pull requests, bug reports, and benchmarks across:
- **`crates/opennisar-edge`** — `#![no_std]` DSP, speckle filtering, and zero-allocation SAR kernels
- **`crates/opennisar-core`** — `#![forbid(unsafe_code)]` HDF5 Byte-Range streaming, NASA L-band & ISRO S-band parsers, and `cargo-kani` formal proofs
- **`crates/opennisar-wasm`** — In-browser WebAssembly decoding and verification
- **`plugins/`** — Integrations for QGIS, MapLibre, Claude Code, Cursor, Codex, and MCP ecosystems
- **Corridor Proposals** — Proposing new hazard or critical-infrastructure corridors for Himalayan Watch or Earth Pulse (include coordinates, hazard class, and public reference links)

## Code Standards
1. **Zero C/C++ FFI** in `opennisar-edge` and `opennisar-core`.
2. **`#![forbid(unsafe_code)]`** in `opennisar-core` and `#![no_std]` compatibility in `opennisar-edge`.
3. Run before opening a PR:
   ```bash
   cargo check --workspace --no-default-features
   cargo test -p opennisar-edge
   ```

## License
By contributing to `OpenNISAR Core`, you agree that your contributions will be licensed under the **Apache License 2.0** (`LICENSE`).
