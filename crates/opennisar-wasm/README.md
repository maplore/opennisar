# `opennisar-wasm`

Browser & Maplore Studio WebAssembly radar tile layer powered by `#![no_std]` `opennisar-edge` (`#![forbid(unsafe_code)]`).

Exposes client-side RGBA8 tile rendering and HDF5 byte-unshuffle directly to JavaScript / Canvas2D / MapLibre GL JS with zero server round-trip:

- `render_gunw_rgba(unwrapped_phase, coherence, wavelength_m, min_coherence, clip_mm)`
- `render_gcov_rgba(linear_power, db_min, db_max)`
- `render_offsets_rgba(offset_m, snr, min_snr, clip_m)`
- `unshuffle_f32_le(shuffled_bytes)`

See `plugins/maplore-studio-radar/radar-layer.js` for the drop-in Maplore Studio bridge.

Dual-licensed under `MIT OR Apache-2.0`.
