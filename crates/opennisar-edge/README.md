# `opennisar-edge`

Zero-dependency, `#![no_std]`, `#![forbid(unsafe_code)]` SIMD & embedded radar math kernels for NASA–ISRO NISAR SAR data.

- **0 heap allocations**, `< 2 KB` stack — runs on ESP32-S3, ARM Cortex-M, WebAssembly (`wasm32-unknown-unknown`), and servers.
- **25.35 GB/s** 4-byte HDF5 byte-unshuffle (`9.86×` vs scalar).
- **1,349.2 Mpx/s** branchless IEEE-754 linear-to-dB (`< 0.0005 dB` max error, `11.2×` vs `std::log10`).
- **273.8 Mpx/s** fused GCOV and **155.7 Mpx/s** fused GUNW zero-alloc tile kernels.

```rust
use opennisar_edge::{fast_linear_to_db, fast_unshuffle_4_in_place};

let db = fast_linear_to_db(0.125); // -9.0309 dB
```

Dual-licensed under `MIT OR Apache-2.0`.
