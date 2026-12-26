/**
 * Maplore Studio Radar Tile Layer Bridge (Flywheel Asset #1)
 * Bridges `opennisar-wasm` (#![forbid(unsafe_code)] + opennisar-edge SIMD)
 * directly to MapLibre GL JS / HTML5 Canvas 2D tiles — zero server round-trip.
 */

export class OpenNisarRadarLayer {
  constructor(wasmModule, options = {}) {
    this.wasm = wasmModule;
    this.mode = options.mode ?? 'gunw'; // 'gunw' | 'gcov' | 'offsets'
    this.phaseMedian = options.phaseMedian ?? 0.0; // reference unwrapped phase (rad)
    this.minCoherence = options.minCoherence ?? 0.28;
    this.clipMm = options.clipMm ?? 80.0;
    this.clipM = options.clipM ?? 6.0;
  }

  /**
   * Render 2D radar Float32Array buffers into an ImageData object ready for Canvas2D / WebGL.
   * Runs inside `opennisar-wasm` with zero C FFI and zero libhdf5.
   */
  renderTile(width, height, buffers) {
    let rgba;
    if (this.mode === 'gunw') {
      rgba = this.wasm.renderGunwRgba(
        buffers.unwrappedPhase,
        buffers.coherence,
        buffers.phaseMedian ?? this.phaseMedian,
        this.clipMm,
        this.minCoherence
      );
    } else if (this.mode === 'gcov') {
      rgba = this.wasm.renderGcovRgba(
        buffers.coLinear,
        buffers.crLinear
      );
    } else if (this.mode === 'offsets') {
      rgba = this.wasm.renderOffsetsRgba(
        buffers.offsetMagM,
        this.clipM
      );
    } else {
      throw new Error(`Unsupported OpenNISAR radar mode: ${this.mode}`);
    }
    return new ImageData(new Uint8ClampedArray(rgba.buffer, rgba.byteOffset, rgba.byteLength), width, height);
  }

  /**
   * Reverse HDF5 4-byte byte-shuffle filter directly in WASM.
   */
  unshuffleF32(shuffledBytes) {
    return this.wasm.unshuffleF32Le(shuffledBytes);
  }
}
