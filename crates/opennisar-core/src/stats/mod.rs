use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Copy, Serialize, Deserialize)]
pub struct ZonalSummary {
    pub mean: Option<f64>,
    pub median: Option<f64>,
    pub p10: Option<f64>,
    pub p90: Option<f64>,
    pub std: Option<f64>,
    pub valid_px: usize,
    pub total_px: usize,
    pub valid_share: f64,
}

fn percentile_sorted(sorted: &[f64], p: f64) -> f64 {
    debug_assert!(!sorted.is_empty());
    if sorted.len() == 1 {
        return sorted[0];
    }
    let idx = p.clamp(0.0, 1.0) * (sorted.len() - 1) as f64;
    let lo = idx.floor() as usize;
    let hi = idx.ceil() as usize;
    let frac = idx - lo as f64;
    sorted[lo] * (1.0 - frac) + sorted[hi] * frac
}

/// Compute robust zonal summary statistics over a slice of pixel samples, ignoring NaN/Inf.
pub fn compute_zonal_stats(samples: &[f32]) -> ZonalSummary {
    let total_px = samples.len();
    if total_px == 0 {
        return ZonalSummary {
            mean: None,
            median: None,
            p10: None,
            p90: None,
            std: None,
            valid_px: 0,
            total_px: 0,
            valid_share: 0.0,
        };
    }

    let mut valid: Vec<f64> = samples
        .iter()
        .copied()
        .filter(|v| v.is_finite())
        .map(f64::from)
        .collect();
    let valid_px = valid.len();
    let valid_share = valid_px as f64 / total_px as f64;

    if valid_px == 0 {
        return ZonalSummary {
            mean: None,
            median: None,
            p10: None,
            p90: None,
            std: None,
            valid_px: 0,
            total_px,
            valid_share: 0.0,
        };
    }

    valid.sort_by(|a, b| a.total_cmp(b));
    let mean = valid.iter().sum::<f64>() / valid_px as f64;
    let var = valid.iter().map(|v| (v - mean).powi(2)).sum::<f64>() / valid_px as f64;

    ZonalSummary {
        mean: Some(mean),
        median: Some(percentile_sorted(&valid, 0.50)),
        p10: Some(percentile_sorted(&valid, 0.10)),
        p90: Some(percentile_sorted(&valid, 0.90)),
        std: Some(var.sqrt()),
        valid_px,
        total_px,
        valid_share,
    }
}
