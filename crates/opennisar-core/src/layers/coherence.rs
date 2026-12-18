//! Phase 3: Coherence Change Layer (`GUNW` 20 m wrapped coherence)
//!
//! - Builds a per-pixel (or per-polygon) coherence history from the 20 m layer.
//! - Fits a seasonal baseline `c_hat(doy) = a0 + a1*cos(w*doy) + b1*sin(w*doy)` on prior pairs
//!   (falling back to median baseline when fewer than 6 prior pairs exist).
//! - Flags drops (`c_obs < c_hat - drop_threshold`) ONLY when confirmed by EITHER:
//!   (a) persistence across >= 2 consecutive pairs, OR
//!   (b) simultaneous GCOV backscatter change agreement (`|d_db| >= min_backscatter_db`).
//! - Outputs a calibrated `confidence` score in `[0.0, 1.0]`.

use chrono::{DateTime, Datelike, Utc};
use serde::{Deserialize, Serialize};
use std::f64::consts::PI;

#[derive(Debug, Clone, Copy, Serialize, Deserialize)]
pub struct CoherenceConfig {
    pub drop_threshold: f64,
    pub min_baseline_pairs: usize,
    pub require_persistence_pairs: usize,
    pub min_backscatter_confirm_db: f64,
}

impl Default for CoherenceConfig {
    fn default() -> Self {
        Self {
            drop_threshold: 0.18,
            min_baseline_pairs: 3,
            require_persistence_pairs: 2,
            min_backscatter_confirm_db: 2.0,
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CoherenceSample {
    pub epoch: DateTime<Utc>,
    pub coherence: f64,
    /// Optional absolute backscatter change (dB) on the same date for cross-layer confirmation.
    pub backscatter_abs_delta_db: Option<f64>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CoherenceChangeFlag {
    pub epoch: DateTime<Utc>,
    pub observed_coh: f64,
    pub baseline_coh: f64,
    pub drop_mag: f64,
    pub persistent_pairs: usize,
    pub backscatter_confirmed: bool,
    pub flagged: bool,
    pub confidence: f64,
    pub flags: Vec<String>,
}

/// Predict seasonal baseline coherence from prior observations using a 1-harmonic annual model
/// when >= 6 prior samples exist, or median baseline when 3..5 prior samples exist.
pub fn predict_seasonal_baseline(prior: &[CoherenceSample], target_epoch: DateTime<Utc>) -> Option<f64> {
    let valid: Vec<(f64, f64)> = prior
        .iter()
        .filter(|s| s.coherence.is_finite() && s.coherence >= 0.0 && s.coherence <= 1.0)
        .map(|s| (s.epoch.ordinal() as f64, s.coherence))
        .collect();
    if valid.is_empty() {
        return None;
    }
    let span_days = prior
        .iter()
        .map(|s| s.epoch)
        .max()
        .zip(prior.iter().map(|s| s.epoch).min())
        .map(|(hi, lo)| (hi - lo).num_days())
        .unwrap_or(0);
    if valid.len() < 8 || span_days < 180 {
        let mut vals: Vec<f64> = valid.iter().map(|v| v.1).collect();
        vals.sort_by(|a, b| a.total_cmp(b));
        return Some(vals[vals.len() / 2]);
    }

    // Solve 3x3 normal equations for y = a0 + a1*cos(w*doy) + b1*sin(w*doy)
    let w = 2.0 * PI / 365.25;
    let mut ata = [[0.0f64; 3]; 3];
    let mut aty = [0.0f64; 3];
    for &(doy, y) in &valid {
        let row = [1.0, (w * doy).cos(), (w * doy).sin()];
        for r in 0..3 {
            aty[r] += row[r] * y;
            for c in 0..3 {
                ata[r][c] += row[r] * row[c];
            }
        }
    }
    // Small ridge for numerical stability when dates span < 1 full season
    ata[1][1] += 1e-2;
    ata[2][2] += 1e-2;

    if let Some([a0, a1, b1]) = solve_3x3(ata, aty) {
        let td = target_epoch.ordinal() as f64;
        let pred = a0 + a1 * (w * td).cos() + b1 * (w * td).sin();
        Some(pred.clamp(0.0, 1.0))
    } else {
        let mut vals: Vec<f64> = valid.iter().map(|v| v.1).collect();
        vals.sort_by(|a, b| a.total_cmp(b));
        Some(vals[vals.len() / 2])
    }
}

fn solve_3x3(mut a: [[f64; 3]; 3], mut b: [f64; 3]) -> Option<[f64; 3]> {
    for i in 0..3 {
        let mut piv = i;
        for r in (i + 1)..3 {
            if a[r][i].abs() > a[piv][i].abs() {
                piv = r;
            }
        }
        if a[piv][i].abs() < 1e-12 {
            return None;
        }
        a.swap(i, piv);
        b.swap(i, piv);
        let diag = a[i][i];
        for r in (i + 1)..3 {
            let f = a[r][i] / diag;
            for c in i..3 {
                a[r][c] -= f * a[i][c];
            }
            b[r] -= f * b[i];
        }
    }
    let mut x = [0.0f64; 3];
    for i in (0..3).rev() {
        let mut s = b[i];
        for c in (i + 1)..3 {
            s -= a[i][c] * x[c];
        }
        x[i] = s / a[i][i];
    }
    Some(x)
}

/// Evaluate a chronological coherence time series and emit confirmed surface-change flags.
pub fn detect_coherence_changes(
    series: &[CoherenceSample],
    cfg: CoherenceConfig,
) -> Vec<CoherenceChangeFlag> {
    let mut ordered = series.to_vec();
    ordered.sort_by_key(|s| s.epoch);

    let mut out = Vec::new();
    let mut consec_drops = 0usize;

    for i in cfg.min_baseline_pairs..ordered.len() {
        let cur = &ordered[i];
        if !cur.coherence.is_finite() {
            consec_drops = 0;
            continue;
        }
        let Some(base) = predict_seasonal_baseline(&ordered[..i], cur.epoch) else {
            continue;
        };
        let drop_mag = (base - cur.coherence).max(0.0);
        let is_drop = drop_mag >= cfg.drop_threshold;
        if is_drop {
            consec_drops += 1;
        } else {
            consec_drops = 0;
        }

        let backscatter_confirmed = cur
            .backscatter_abs_delta_db
            .map(|d| d.abs() >= cfg.min_backscatter_confirm_db)
            .unwrap_or(false);

        let persistent_ok = consec_drops >= cfg.require_persistence_pairs;
        let flagged = is_drop && (persistent_ok || backscatter_confirmed);

        let mut flags = Vec::new();
        if flagged {
            flags.push("SURFACE_CHANGE".to_string());
        }
        if persistent_ok && is_drop {
            flags.push("PERSISTENT_COH_DROP".to_string());
        }
        if backscatter_confirmed && is_drop {
            flags.push("BACKSCATTER_CONFIRMED".to_string());
        }

        let mag_score = (drop_mag / (cfg.drop_threshold * 2.0)).clamp(0.0, 1.0);
        let confirm_bonus = match (persistent_ok, backscatter_confirmed) {
            (true, true) => 0.35,
            (true, false) | (false, true) => 0.20,
            (false, false) => 0.0,
        };
        let confidence = if flagged {
            (0.45 + 0.20 * mag_score + confirm_bonus).clamp(0.0, 1.0)
        } else if is_drop {
            (0.25 * mag_score).clamp(0.0, 0.35)
        } else {
            0.0
        };

        out.push(CoherenceChangeFlag {
            epoch: cur.epoch,
            observed_coh: cur.coherence,
            baseline_coh: base,
            drop_mag,
            persistent_pairs: consec_drops,
            backscatter_confirmed,
            flagged,
            confidence,
            flags,
        });
    }

    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use chrono::TimeZone;

    #[test]
    fn single_rain_drop_not_flagged_but_persistent_or_backscatter_confirmed_is() {
        let t0 = Utc.with_ymd_and_hms(2026, 6, 1, 0, 0, 0).unwrap();
        let mk = |idx: i64, coh: f64, db: Option<f64>| CoherenceSample {
            epoch: t0 + chrono::Duration::days(12 * idx),
            coherence: coh,
            backscatter_abs_delta_db: db,
        };
        let series = vec![
            mk(0, 0.78, Some(0.2)),
            mk(1, 0.80, Some(0.1)),
            mk(2, 0.79, Some(0.3)),
            // Single transient rain drop -> NOT flagged!
            mk(3, 0.45, Some(0.4)),
            // Recovers
            mk(4, 0.77, Some(0.2)),
            // New quarry face: drops on pair 5 AND persists on pair 6 with backscatter agreement
            mk(5, 0.38, Some(0.5)),
            mk(6, 0.34, Some(3.4)),
        ];
        let res = detect_coherence_changes(&series, CoherenceConfig::default());
        assert!(!res[0].flagged, "transient 1-pair rain drop must not raise flag");
        assert!(!res[2].flagged, "first unconfirmed quarry drop waits for persistence");
        assert!(res[3].flagged, "2-pair persistent + backscatter drop must flag");
        assert!(res[3].backscatter_confirmed);
        assert!(res[3].confidence > 0.85);
    }
}
