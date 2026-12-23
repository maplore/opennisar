# `opennisar-edge`

Zero-dependency, `#![no_std]`, `#![forbid(unsafe_code)]` SIMD & embedded radar math kernels for NASA–ISRO NISAR SAR data.

- **`0` heap allocations**, `< 2 KB` stack — runs on ESP32-S3, ARM Cortex-M, WebAssembly (`wasm32-unknown-unknown`), and Linux/macOS servers.
- **25.35 GB/s** 4-byte HDF5 byte-unshuffle (`9.86×` vs scalar on NEON/AVX2).
- **1,349.2 Mpx/s** peak (`522.4 Mpx/s` AMD EPYC) branchless IEEE-754 linear-to-dB (`< 0.0005 dB` max error, `5.4×–11.2×` vs `std::log10`).
- **273.8 Mpx/s** fused `GCOV` and **155.7 Mpx/s** fused `GUNW` zero-alloc tile kernels.

```rust
use opennisar_edge::{fast_linear_to_db, fast_unshuffle_4_in_place};

let db = fast_linear_to_db(0.125); // -9.0309 dB
```

Run tests and reproduce the release benchmark ([`examples/bench_edge.rs`](examples/bench_edge.rs)):

```bash
cargo test -p opennisar-edge
cargo run --release -p opennisar-edge --example bench_edge
```

Licensed under **[Apache-2.0](../../LICENSE)** · Contact: [hello@maplore.in](mailto:hello@maplore.in)
