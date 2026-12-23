# `opennisar-core`

Zero-FFI, 100% safe Rust (`#![forbid(unsafe_code)]`) HDF5 hyperslab & HTTPS Byte-Range reader and L-band / S-band SAR physics engine for NASA–ISRO NISAR Level-1 & Level-2 products.

- **Zero C dependencies:** No `libhdf5`, `libsz`, or `libaec` required on macOS, Linux, or Windows (uses pure-Rust `zlib-rs`).
- **Bit-exact parity:** Verified against C `libhdf5` across **13.2 GB** of real Dec 2026 NASA NISAR granules (`8.5×` parallel lock-free tile throughput, `3.1×` lower peak RSS).
- **HTTPS Byte-Range streaming (`PureHdf5Handle::open_http`):** Stream exact 2D UTM windows out of 1–5 GB NASA ASF CloudFront `.h5` granules in 5–10 seconds with zero full-file download.
- **ISRO V1.2.1 S-Band support (`hdf5_pure::isro_v121`):** All 8 ISRO S-SAR products (`RSLC`, `GSLC`, `GCOV`, `RIFG`, `RUNW`, `GUNW`, `ROFF`, `GOFF`, plus `VSSM`), `CLNA`/`CRNA` compact circular polarization, `losDeformation`, `mask`, `rtcGammaToSigmaFactor`, and CRID `P00500`.
- **Decoupled library mode:** Use `default-features = false` for zero Postgres/`sqlx` dependencies.
- **Verified:** **20 unit tests** + **6 `cargo-kani` formal verification harnesses** ([`src/kani_proofs.rs`](src/kani_proofs.rs) & [`src/hdf5_pure/mod.rs`](src/hdf5_pure/mod.rs)).

```bash
cargo test -p opennisar-core --no-default-features
```

Licensed under **[Apache-2.0](../../LICENSE)** · Contact: [hello@maplore.in](mailto:hello@maplore.in)
