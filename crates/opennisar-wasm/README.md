# `opennisar-wasm`

`47.1 KB` WebAssembly radar tile renderer powered by `#![no_std]` [`opennisar-edge`](../opennisar-edge/README.md) (`#![forbid(unsafe_code)]`).

Exposes client-side RGBA8 tile rendering and HDF5 byte-unshuffle directly to JavaScript / Canvas2D / MapLibre GL JS with zero server round-trip:

- `render_gunw_rgba(unwrapped_phase, coherence, wavelength_m, min_coherence, clip_mm)`
- `render_gcov_rgba(linear_power, db_min, db_max)`
- `render_offsets_rgba(offset_m, snr, min_snr, clip_m)`
- `unshuffle_f32_le(shuffled_bytes)`

See [`plugins/maplore-studio-radar/radar-layer.js`](../../plugins/maplore-studio-radar/radar-layer.js) for the drop-in MapLibre / Maplore Studio bridge.

```bash
cargo test -p opennisar-wasm
```

Licensed under **[Apache-2.0](../../LICENSE)** · Contact: [hello@maplore.in](mailto:hello@maplore.in)
