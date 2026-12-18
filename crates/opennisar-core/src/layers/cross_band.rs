//! Phase 8: Cross-Band L vs S Validation (`GUNW` Displacement)
//!
//! S-band (~9.37 cm wavelength, 3.2 GHz) has ~2.5x more phase sensitivity per mm of
//! ground motion and ~6.5x smaller ionospheric delay than L-band (~24.2 cm, 1.24 GHz).
//! Where both bands give valid displacement over the same dates and stable urban ground
//! (e.g. Delhi NCR), comparing `d_L - d_S` provides an independent physical test of the
//! L-band ionospheric correction.

use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CrossBandComparison {
    pub overlap_pixels: usize,
    pub mean_diff_mm: Option<f64>,
    pub rms_diff_mm: Option<f64>,
    pub max_abs_diff_mm: Option<f64>,
    pub agrees_within_uncertainty: bool,
    pub combined_uncertainty_mm: f64,
}

/// Compare L-band and S-band LOS displacement grids (in mm) over identical dates & geometry.
/// Returns agreement flag based on `rms_diff_mm <= sqrt(sigma_l^2 + sigma_s^2)`.
pub fn compare_l_and_s_displacement(
    l_band_los_mm: &[f32],
    s_band_los_mm: &[f32],
    l_uncertainty_mm: f64,
    s_uncertainty_mm: f64,
) -> CrossBandComparison {
    assert_eq!(l_band_los_mm.len(), s_band_los_mm.len());
    let combined_uncertainty_mm =
        (l_uncertainty_mm * l_uncertainty_mm + s_uncertainty_mm * s_uncertainty_mm).sqrt();

    let mut diffs = Vec::new();
    for (&dl, &ds) in l_band_los_mm.iter().zip(s_band_los_mm.iter()) {
        if dl.is_finite() && ds.is_finite() {
            diffs.push(f64::from(dl) - f64::from(ds));
        }
    }
    if diffs.is_empty() {
        return CrossBandComparison {
            overlap_pixels: 0,
            mean_diff_mm: None,
            rms_diff_mm: None,
            max_abs_diff_mm: None,
            agrees_within_uncertainty: false,
            combined_uncertainty_mm,
        };
    }

    let n = diffs.len() as f64;
    let mean = diffs.iter().sum::<f64>() / n;
    let rms = (diffs.iter().map(|d| d * d).sum::<f64>() / n).sqrt();
    let max_abs = diffs.iter().map(|d| d.abs()).fold(0.0f64, f64::max);

    CrossBandComparison {
        overlap_pixels: diffs.len(),
        mean_diff_mm: Some(mean),
        rms_diff_mm: Some(rms),
        max_abs_diff_mm: Some(max_abs),
        agrees_within_uncertainty: rms <= combined_uncertainty_mm,
        combined_uncertainty_mm,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cross_band_detects_ionosphere_residual_vs_corrected_agreement() {
        let s_band = [-12.0f32, -11.5, -12.2, -11.8, f32::NAN];
        // L-band with ionosphere corrected agrees within combined ~3.6 mm uncertainty
        let l_corr = [-11.4f32, -12.1, -11.9, -12.3, -10.0];
        let ok = compare_l_and_s_displacement(&l_corr, &s_band, 3.0, 2.0);
        assert_eq!(ok.overlap_pixels, 4);
        assert!(ok.agrees_within_uncertainty);
        assert!(ok.rms_diff_mm.unwrap() < 1.0);

        // L-band WITHOUT ionosphere correction shows large ~18 mm bias -> fails agreement
        let l_uncorr = [6.0f32, 6.5, 5.8, 6.2, 7.0];
        let bad = compare_l_and_s_displacement(&l_uncorr, &s_band, 3.0, 2.0);
        assert!(!bad.agrees_within_uncertainty);
        assert!(bad.mean_diff_mm.unwrap() > 17.0);
    }
}
