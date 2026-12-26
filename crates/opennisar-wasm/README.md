# `opennisar-wasm`

`47.1 KB` WebAssembly radar tile renderer powered by `#![no_std]` [`opennisar-edge`](../opennisar-edge/README.md) (`#![forbid(unsafe_code)]`).

Exposes client-side RGBA8 tile rendering and HDF5 byte-unshuffle directly to JavaScript / Canvas2D / MapLibre GL JS with zero server round-trip.

## JavaScript (`wasm-bindgen`) Exports

- `renderGunwRgba(unwrappedPhase, coherence, phaseMedian, vmaxMm, minCoherence)` → `Uint8Array` (`RGBA8`)
- `renderGcovRgba(coLinear, crLinear)` → `Uint8Array` (`RGBA8` dual-pol `HH`/`HV` classification)
- `renderOffsetsRgba(offsetMagM, vmaxM)` → `Uint8Array` (`RGBA8`)
- `unshuffleF32Le(shuffledBytes)` → `Uint8Array`

## Rust API

- `render_gunw_rgba(unwrapped_phase, coherence, phase_median, vmax_mm, min_coherence)` → `(Vec<u8>, GunwTileSummary)`
- `render_gcov_rgba(co_linear, cr_linear)` → `(Vec<u8>, GcovClassCounts)`
- `render_offsets_rgba(offset_mag_m, vmax_m)` → `Vec<u8>`

See [`plugins/maplore-studio-radar/radar-layer.js`](../../plugins/maplore-studio-radar/radar-layer.js) for the drop-in MapLibre / Maplore Studio bridge.

```bash
cargo test -p opennisar-wasm
```

Licensed under **[Apache-2.0](../../LICENSE)** · Contact: [hello@maplore.in](mailto:hello@maplore.in)
