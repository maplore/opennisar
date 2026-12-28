# OpenNISAR Browser HDF5 Drop-Zone (`opennisar-wasm`)

Minimal zero-backend HTML/JS example demonstrating **client-side** NASA–ISRO NISAR `.h5` superblock inspection, filename provenance decoding (including ISRO V1.2.1 S-band `CLNA`/`CRNA`), HTTP Range remote probing, and Canvas2D rendering via `opennisar-wasm` (`47.1 KB`, `#![forbid(unsafe_code)]`, zero `libhdf5` / GDAL).

## Quick Start

1. Build the WebAssembly package (optional — the page also runs with a built-in synthetic fallback so you can test immediately):
   ```bash
   wasm-pack build crates/opennisar-wasm --target web --out-dir ../../examples/wasm-dropzone/pkg
   ```
2. Serve the folder over HTTP (required for ES modules & WASM):
   ```bash
   python3 -m http.server 8080 --directory examples/wasm-dropzone
   ```
3. Open `http://localhost:8080/` and:
   - **Drop any local NISAR `.h5` file** (only the first 64 KB are sliced locally in memory — zero upload), or
   - **Paste a public `.h5` granule URL** (fetches only `Range: bytes=0-65535` to inspect the HDF5 superblock), or
   - Click **Render Synthetic Preview** to exercise `renderGunwRgba`, `renderGcovRgba`, and `renderOffsetsRgba` directly on HTML5 Canvas2D.

Licensed under **Apache-2.0**.
