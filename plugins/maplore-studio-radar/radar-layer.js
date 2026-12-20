/**
 * Maplore Studio Radar Tile Layer Bridge (Flywheel Asset #1)
 * Bridges `opennisar-wasm` (#![forbid(unsafe_code)] + opennisar-edge SIMD)
 * directly to MapLibre GL JS / HTML5 Canvas 2D tiles — zero server round-trip.
 */

export class OpenNisarRadarLayer {
  constructor(wasmModule, options = {}) {
    this.wasm = wasmModule;
    this.mode = options.mode || 'gunw'; // 'gunw' | 'gcov' | 'offsets'
    this.wavelengthM = options.wavelengthM || 0.2384; // L-band 23.84 cm
    this.minCoherence = options.minCoherence || 0.3;
    this.clipMm = options.clipMm || 80.0;
    this.clipM = options.clipM || 5.0;
    this.minSnr = options.minSnr || 5.0;
    this.dbMin = options.dbMin || -20.0;
    this.dbMax = options.dbMax || 0.0;
  }

  /**
   * Render a 2D radar Float32Array into an ImageData object ready for Canvas2D / WebGL.
   * Runs inside `opennisar-wasm` with zero C FFI and zero libhdf5.
   */
  renderTile(width, height, buffers) {
    let rgba;
    if (this.mode === 'gunw') {
      rgba = this.wasm.render_gunw_rgba(
        buffers.unwrappedPhase,
        buffers.coherence,
        this.wavelengthM,
        this.minCoherence,
        this.clipMm
      );
    } else if (this.mode === 'gcov') {
      rgba = this.wasm.render_gcov_rgba(
        buffers.linearPower,
        this.dbMin,
        this.dbMax
      );
    } else if (this.mode === 'offsets') {
      rgba = this.wasm.render_offsets_rgba(
        buffers.rangeOffsetM,
        buffers.snr,
        this.minSnr,
        this.clipM
      );
    } else {
      throw new Error(`Unsupported OpenNISAR radar mode: ${this.mode}`);
    }
    return new ImageData(new Uint8ClampedArray(rgba.buffer, rgba.byteOffset, rgba.byteLength), width, height);
  }

  /**
   * Reverse HDF5 4-byte byte-shuffle filter directly in WASM (25.35 GB/s native).
   */
  unshuffleF32(shuffledBytes) {
    return this.wasm.unshuffle_f32_le(shuffledBytes);
  }
}
