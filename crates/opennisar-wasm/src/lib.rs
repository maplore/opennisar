//! `opennisar-wasm` — Zero-FFI (`#![cfg_attr(not(target_arch = "wasm32"), forbid(unsafe_code))]`) Radar Tile Plugin for Maplore Studio.
//!
//! Renders real NASA–ISRO NISAR `GUNW` (displacement), `GOFF` (pixel offsets), and `GCOV`
//! (dual-pol flood/canopy backscatter) float grids directly into RGBA8 tile buffers
//! (`width * height * 4` bytes) suitable for HTML5 Canvas `ImageData`, MapLibre custom
//! raster sources, and Maplore Studio print/atlas layers.

#![cfg_attr(not(target_arch = "wasm32"), forbid(unsafe_code))]

use opennisar_edge::{fast_linear_to_db, fused_gcov_classify, fused_gunw_tile_stats, MM_PER_RAD_L_BAND};

#[inline]
fn lerp_rgb(c0: [u8; 3], c1: [u8; 3], t: f32) -> [u8; 3] {
    let f = t.clamp(0.0, 1.0);
    [
        (c0[0] as f32 + (c1[0] as f32 - c0[0] as f32) * f) as u8,
        (c0[1] as f32 + (c1[1] as f32 - c0[1] as f32) * f) as u8,
        (c0[2] as f32 + (c1[2] as f32 - c0[2] as f32) * f) as u8,
    ]
}

/// Diverging crimson -> warm paper -> cobalt LUT for ground motion (mm).
#[inline]
pub fn colormap_displacement(mm: f32, vmax_mm: f32) -> [u8; 3] {
    let span = if vmax_mm.is_finite() && vmax_mm > 1e-3 {
        vmax_mm
    } else {
        30.0
    };
    let t = ((mm / span) * 0.5 + 0.5).clamp(0.0, 1.0);
    if t < 0.5 {
        lerp_rgb([178, 34, 34], [244, 241, 234], t * 2.0)
    } else {
        lerp_rgb([244, 241, 234], [29, 78, 137], (t - 0.5) * 2.0)
    }
}

/// Inferno-like sequential LUT for pixel offset magnitude (m).
#[inline]
pub fn colormap_offsets(meters: f32, vmax_m: f32) -> [u8; 3] {
    let span = if vmax_m.is_finite() && vmax_m > 1e-3 {
        vmax_m
    } else {
        6.0
    };
    let t = (meters / span).clamp(0.0, 1.0);
    if t < 0.5 {
        lerp_rgb([20, 11, 52], [188, 55, 84], t * 2.0)
    } else {
        lerp_rgb([188, 55, 84], [252, 255, 164], (t - 0.5) * 2.0)
    }
}

/// Render a `GUNW` unwrapped phase + coherence tile directly into an RGBA8 buffer
/// (transparent `alpha = 0` where masked, fill `0.0`, or `coherence < min_coherence`).
pub fn render_gunw_rgba(
    unwrapped_phase: &[f32],
    coherence: &[f32],
    phase_median: f32,
    vmax_mm: f32,
    min_coherence: f32,
) -> (Vec<u8>, opennisar_edge::GunwTileSummary) {
    let n = unwrapped_phase.len().min(coherence.len());
    let summary = fused_gunw_tile_stats(
        &unwrapped_phase[..n],
        &coherence[..n],
        None,
        phase_median,
        MM_PER_RAD_L_BAND,
        min_coherence,
        vmax_mm * 0.5,
    );
    let mut rgba = vec![0u8; n * 4];
    for i in 0..n {
        let ph = unwrapped_phase[i];
        let coh = coherence[i];
        if !ph.is_finite() || ph == 0.0 || !coh.is_finite() || coh < min_coherence {
            continue;
        }
        let mm = (ph - phase_median) * MM_PER_RAD_L_BAND;
        if !mm.is_finite() {
            continue;
        }
        let rgb = colormap_displacement(mm, vmax_mm);
        let o = i * 4;
        rgba[o] = rgb[0];
        rgba[o + 1] = rgb[1];
        rgba[o + 2] = rgb[2];
        rgba[o + 3] = 255;
    }
    (rgba, summary)
}

/// Render a `GCOV` dual-pol `(HH, HV)` tile directly into an RGBA8 cartographic surface buffer
/// (open water = cobalt, woody canopy = deep forest, urban/metallic = amber, bare = slate).
pub fn render_gcov_rgba(
    co_linear: &[f32],
    cr_linear: &[f32],
) -> (Vec<u8>, opennisar_edge::GcovClassCounts) {
    let n = co_linear.len().min(cr_linear.len());
    let counts = fused_gcov_classify(&co_linear[..n], &cr_linear[..n]);
    let mut rgba = vec![0u8; n * 4];
    for i in 0..n {
        let co_db = fast_linear_to_db(co_linear[i]);
        let cr_db = fast_linear_to_db(cr_linear[i]);
        if !co_db.is_finite() || !cr_db.is_finite() {
            continue;
        }
        let rgb = if co_db > -5.5 {
            [234, 179, 8] // metallic / urban double-bounce
        } else if (-32.0..=-14.8).contains(&co_db) && (-38.0..=-21.5).contains(&cr_db) {
            [14, 116, 144] // calm open floodwater
        } else if cr_db >= -17.5 && co_db <= -3.5 && (cr_db - co_db) >= -9.2 {
            [21, 128, 61] // woody canopy / mangrove
        } else {
            let g = (((co_db + 22.0) / 18.0).clamp(0.0, 1.0) * 180.0 + 35.0) as u8;
            [g, g, g]
        };
        let o = i * 4;
        rgba[o] = rgb[0];
        rgba[o + 1] = rgb[1];
        rgba[o + 2] = rgb[2];
        rgba[o + 3] = 255;
    }
    (rgba, counts)
}

/// Render a `GOFF` total offset magnitude tile (`meters`) into an RGBA8 buffer.
pub fn render_offsets_rgba(offset_mag_m: &[f32], vmax_m: f32) -> Vec<u8> {
    let mut rgba = vec![0u8; offset_mag_m.len() * 4];
    for (i, &m) in offset_mag_m.iter().enumerate() {
        if !m.is_finite() || m < 0.0 {
            continue;
        }
        let rgb = colormap_offsets(m, vmax_m);
        let o = i * 4;
        rgba[o] = rgb[0];
        rgba[o + 1] = rgb[1];
        rgba[o + 2] = rgb[2];
        rgba[o + 3] = 255;
    }
    rgba
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn renders_gunw_gcov_and_offsets_rgba_tiles_cleanly() {
        let ph = [0.0f32, 1.2, -1.2, f32::NAN];
        let coh = [0.9, 0.85, 0.85, 0.9];
        let (rgba, summary) = render_gunw_rgba(&ph, &coh, 0.0, 30.0, 0.28);
        assert_eq!(rgba.len(), 16);
        assert_eq!(rgba[3], 0); // fill 0.0 transparent
        assert_eq!(rgba[7], 255); // valid pixel opaque
        assert_eq!(rgba[15], 0); // NaN transparent
        assert_eq!(summary.valid_count, 2);

        let co = [0.5f32, 0.01, 0.08];
        let cr = [0.01f32, 0.002, 0.02];
        let (gcov_rgba, counts) = render_gcov_rgba(&co, &cr);
        assert_eq!(gcov_rgba.len(), 12);
        assert_eq!(counts.metallic_urban, 1);
        assert_eq!(counts.open_water, 1);
        assert_eq!(counts.woody_canopy, 1);

        let off_rgba = render_offsets_rgba(&[0.5, 5.5, f32::NAN], 6.0);
        assert_eq!(off_rgba.len(), 12);
        assert_eq!(off_rgba[3], 255);
        assert_eq!(off_rgba[7], 255);
        assert_eq!(off_rgba[11], 0);
    }

    #[test]
    fn gunw_preserves_phase_median_vmax_and_coherence_argument_order() {
        // Guards against swapping (phase_median, vmax_mm, min_coherence) with (wavelength, min_coh, clip_mm).
        let ph = [0.242f32, 0.742f32];
        let coh = [0.85f32, 0.25f32];
        let (rgba, summary) = render_gunw_rgba(&ph, &coh, 0.242, 30.0, 0.28);
        assert_eq!(rgba[3], 255); // coherence 0.85 >= 0.28 stays opaque
        assert_eq!(rgba[7], 0); // coherence 0.25 < 0.28 is masked
        assert_eq!(summary.valid_count, 1);
        // Zero relative displacement after subtracting phase_median=0.242 -> warm paper midpoint [244, 241, 234]
        assert_eq!(&rgba[0..3], &[244, 241, 234]);
    }
}

#[cfg(target_arch = "wasm32")]
pub mod wasm_exports {
    use wasm_bindgen::prelude::*;

    #[wasm_bindgen(js_name = renderGunwRgba)]
    pub fn wasm_render_gunw_rgba(
        unwrapped_phase: &[f32],
        coherence: &[f32],
        phase_median: f32,
        vmax_mm: f32,
        min_coherence: f32,
    ) -> Vec<u8> {
        crate::render_gunw_rgba(
            unwrapped_phase,
            coherence,
            phase_median,
            vmax_mm,
            min_coherence,
        )
        .0
    }

    #[wasm_bindgen(js_name = renderGcovRgba)]
    pub fn wasm_render_gcov_rgba(co_linear: &[f32], cr_linear: &[f32]) -> Vec<u8> {
        crate::render_gcov_rgba(co_linear, cr_linear).0
    }

    #[wasm_bindgen(js_name = renderOffsetsRgba)]
    pub fn wasm_render_offsets_rgba(offset_mag_m: &[f32], vmax_m: f32) -> Vec<u8> {
        crate::render_offsets_rgba(offset_mag_m, vmax_m)
    }

    #[wasm_bindgen(js_name = unshuffleF32Le)]
    pub fn wasm_unshuffle_f32_le(shuffled: &[u8]) -> Vec<u8> {
        let mut out = vec![0u8; shuffled.len()];
        opennisar_edge::unshuffle_4_fast(shuffled, &mut out);
        out
    }
}
