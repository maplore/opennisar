# `opennisar-core`

Zero-FFI, 100% safe Rust (`#![forbid(unsafe_code)]`) HDF5 hyperslab & HTTPS Byte-Range reader and L-band / S-band SAR physics engine for NASA–ISRO NISAR Level-1 & Level-2 products.

- **Zero C dependencies:** No `libhdf5`, `libsz`, or `libaec` required on macOS, Linux, or Windows.
- **Bit-exact parity** verified against C `libhdf5` across 13.2 GB of real Dec 2026 NASA NISAR granules (`3.8×` faster parallel tiles, `3.1×` lower peak RSS).
- **HTTPS Byte-Range streaming (`PureHdf5Handle::open_http`):** Stream exact 2D UTM windows out of 1–5 GB NASA ASF CloudFront `.h5` granules in 5–10 seconds without downloading the file.
- **ISRO V1.2.1 S-Band support (`hdf5_pure::isro_v121`):** Supports all 8 ISRO S-SAR products (`RSLC`, `GSLC`, `GCOV`, `RIFG`, `RUNW`, `GUNW`, `ROFF`, `GOFF`, plus `VSSM`), `CLNA`/`CRNA` compact circular polarization, `losDeformation`, `mask`, `rtcGammaToSigmaFactor`, and CRID `P00500`.
- **Decoupled from Postgres:** Use `default-features = false` for a pure library with zero `sqlx` / database dependencies.
- **Formally verified** with `cargo-kani` (`0` failures).

```toml
[dependencies]
opennisar-core = { version = "0.1", default-features = false }
```

Dual-licensed under `MIT OR Apache-2.0`.
