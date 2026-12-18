//! Phase 4: Pixel Offsets Layer (`GOFF` and `GUNW` blended pixel offsets)
//!
//! - Filters raw offsets by SNR / correlation surface peak, removes MAD outliers,
//!   and applies a 2D spatial median filter.
//! - Converts pixel offsets to metres using spacing from metadata (or preserves metre units
//!   when already reported in metres, as in GUNW `pixelOffsets`).
//! - Cross-checks range offsets against unwrapped phase displacement where both are valid,
//!   and promotes offsets as the primary answer where phase decorrelates.

use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Copy, Serialize, Deserialize)]
pub struct OffsetFilterConfig {
    pub min_snr: f32,
    pub mad_outlier_sigma: f32,
    pub median_window_radius: usize,
    pub max_abs_offset_m: f32,
}

impl Default for OffsetFilterConfig {
    fn default() -> Self {
        Self {
            min_snr: 4.0,
            mad_outlier_sigma: 3.5,
            median_window_radius: 1, // 3x3 median filter
            max_abs_offset_m: 50.0,
        }
    }
}

/// Convert raw offset grid to metres (using `spacing_m = 1.0` when already in metres),
/// mask low-SNR and extreme outliers, remove MAD outliers, and apply a 2D median filter.
pub fn filter_offset_grid(
    raw_offsets: &[f32],
    snr: &[f32],
    rows: usize,
    cols: usize,
    spacing_m: f32,
    cfg: OffsetFilterConfig,
) -> Vec<f32> {
    assert_eq!(raw_offsets.len(), rows * cols);
    assert_eq!(snr.len(), rows * cols);

    // 1. Scale to metres + SNR & physical-bound mask
    let mut scaled = vec![f32::NAN; rows * cols];
    let mut valid_vals = Vec::new();
    for i in 0..(rows * cols) {
        let v = raw_offsets[i];
        let s = snr[i];
        if v.is_finite() && s.is_finite() && s >= cfg.min_snr {
            let m = v * spacing_m;
            if m.abs() <= cfg.max_abs_offset_m {
                scaled[i] = m;
                valid_vals.push(m);
            }
        }
    }

    // 2. Global robust MAD outlier rejection
    if valid_vals.len() >= 5 {
        valid_vals.sort_by(|a, b| a.total_cmp(b));
        let med = valid_vals[valid_vals.len() / 2];
        let mut devs: Vec<f32> = valid_vals.iter().map(|v| (v - med).abs()).collect();
        devs.sort_by(|a, b| a.total_cmp(b));
        let mad_sigma = 1.4826 * devs[devs.len() / 2];
        if mad_sigma > 1e-4 {
            let max_dev = cfg.mad_outlier_sigma * mad_sigma;
            for v in &mut scaled {
                if v.is_finite() && (*v - med).abs() > max_dev {
                    *v = f32::NAN;
                }
            }
        }
    }

    // 3. 2D spatial median filter
    let rad = cfg.median_window_radius;
    if rad == 0 {
        return scaled;
    }
    let mut out = vec![f32::NAN; rows * cols];
    let mut buf = Vec::with_capacity((2 * rad + 1) * (2 * rad + 1));
    for r in 0..rows {
        for c in 0..cols {
            if !scaled[r * cols + c].is_finite() {
                continue;
            }
            buf.clear();
            let r0 = r.saturating_sub(rad);
            let r1 = (r + rad).min(rows - 1);
            let c0 = c.saturating_sub(rad);
            let c1 = (c + rad).min(cols - 1);
            for rr in r0..=r1 {
                for cc in c0..=c1 {
                    let v = scaled[rr * cols + cc];
                    if v.is_finite() {
                        buf.push(v);
                    }
                }
            }
            if !buf.is_empty() {
                buf.sort_by(|a, b| a.total_cmp(b));
                out[r * cols + c] = buf[buf.len() / 2];
            }
        }
    }
    out
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PhaseOffsetCrossCheck {
    pub overlap_pixels: usize,
    pub mean_diff_m: Option<f64>,
    pub rms_diff_m: Option<f64>,
    pub offset_only_pixels: usize,
    pub disagreement_flagged: bool,
}

/// Compare range offsets (metres) against unwrapped phase LOS displacement (metres).
/// Flags `disagreement_flagged = true` if RMS disagreement exceeds `max_rms_m`.
pub fn cross_check_phase_and_offsets(
    phase_los_m: &[f32],
    range_offset_m: &[f32],
    max_rms_m: f64,
) -> PhaseOffsetCrossCheck {
    assert_eq!(phase_los_m.len(), range_offset_m.len());
    let mut diffs = Vec::new();
    let mut offset_only_pixels = 0usize;

    for (&ph, &off) in phase_los_m.iter().zip(range_offset_m.iter()) {
        match (ph.is_finite(), off.is_finite()) {
            (true, true) => diffs.push(f64::from(off) - f64::from(ph)),
            (false, true) => offset_only_pixels += 1,
            _ => {}
        }
    }
    if diffs.is_empty() {
        return PhaseOffsetCrossCheck {
            overlap_pixels: 0,
            mean_diff_m: None,
            rms_diff_m: None,
            offset_only_pixels,
            disagreement_flagged: false,
        };
    }
    let n = diffs.len() as f64;
    let mean = diffs.iter().sum::<f64>() / n;
    let rms = (diffs.iter().map(|d| d * d).sum::<f64>() / n).sqrt();
    PhaseOffsetCrossCheck {
        overlap_pixels: diffs.len(),
        mean_diff_m: Some(mean),
        rms_diff_m: Some(rms),
        offset_only_pixels,
        disagreement_flagged: rms > max_rms_m,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn offset_filtering_removes_low_snr_and_outliers_and_crosschecks_phase() {
        // 5x5 grid with true 0.60 m coseismic shift, 1 low-SNR pixel, 1 huge outlier
        let mut raw = vec![0.60f32; 25];
        let mut snr = vec![8.0f32; 25];
        raw[0] = 12.0; // outlier
        snr[1] = 1.5;  // low SNR
        let filtered = filter_offset_grid(&raw, &snr, 5, 5, 1.0, OffsetFilterConfig::default());
        assert!(filtered[1].is_nan(), "low-SNR pixel must be masked");
        assert!((filtered[12] - 0.60).abs() < 1e-4, "center shift preserved");

        let mut phase = vec![0.58f32; 25];
        phase[12] = f32::NAN; // decorrelated core where offsets become the answer
        let chk = cross_check_phase_and_offsets(&phase, &filtered, 0.15);
        assert!(chk.overlap_pixels >= 20);
        assert_eq!(chk.offset_only_pixels, 1);
        assert!(!chk.disagreement_flagged);
        assert!(chk.rms_diff_m.unwrap() < 0.05);
    }
}
