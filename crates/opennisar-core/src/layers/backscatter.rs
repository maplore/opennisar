//! Phase 5: Backscatter Change Layer (`GCOV` L-band & S-band)
//!
//! - Works in dB on terrain-flattened gamma-0 power (`10 * log10(gamma0)`).
//! - Enforces strict like-with-like comparison (`LikeKey`: same band, track, frame,
//!   direction, bandwidth mode, and polarization).
//! - Reduces speckle with a multi-date pixelwise median baseline, gated by `numberOfLooks`
//!   and `mask`.
//! - Emits BOTH darkening (open water / inundation) and brightening (flooded vegetation
//!   double-bounce at L-band), plus HV/HH cross-pol ratio where dual-pol exists.

use crate::error::{OpenNisarError, Result};
use crate::provenance::{GranuleRecord, LikeKey};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// Default L-band / S-band NESZ noise floor guard (eoPortal baseline -25 dB, safety floor -32 dB).
pub const NESZ_FLOOR_DB: f32 = -32.0;

#[derive(Debug, Clone, Copy, Serialize, Deserialize)]
pub struct BackscatterConfig {
    pub min_looks: f32,
    pub darkening_threshold_db: f32,
    pub brightening_threshold_db: f32,
}

impl Default for BackscatterConfig {
    fn default() -> Self {
        Self {
            min_looks: 4.0,
            darkening_threshold_db: -2.5,
            brightening_threshold_db: 2.5,
        }
    }
}

pub fn linear_power_to_db(power: f32) -> f32 {
    if !power.is_finite() || power <= 1e-10 {
        return f32::NAN;
    }
    let db = 10.0 * power.log10();
    if db < NESZ_FLOOR_DB {
        f32::NAN
    } else {
        db
    }
}

/// Cross-polarization ratio `HV / HH` in dB (`10 * log10(hv / hh)`), vegetation volume signal.
pub fn cross_pol_ratio_db(co_pol_power: f32, cross_pol_power: f32) -> f32 {
    let co_db = linear_power_to_db(co_pol_power);
    let cr_db = linear_power_to_db(cross_pol_power);
    if co_db.is_finite() && cr_db.is_finite() {
        cr_db - co_db
    } else {
        f32::NAN
    }
}

/// Group granules strictly by `LikeKey` (same band, product, track, direction, frame,
/// bandwidth mode, polarization) so unlike acquisitions are never compared.
pub fn group_like_with_like(granules: &[GranuleRecord]) -> BTreeMap<LikeKey, Vec<GranuleRecord>> {
    let mut groups: BTreeMap<LikeKey, Vec<GranuleRecord>> = BTreeMap::new();
    for g in granules {
        groups.entry(g.like_key()).or_default().push(g.clone());
    }
    for list in groups.values_mut() {
        list.sort_by_key(|g| g.ref_time);
    }
    groups
}

/// Assert that all granules in a backscatter comparison share the exact same `LikeKey`.
pub fn assert_like_with_like(granules: &[GranuleRecord]) -> Result<LikeKey> {
    let Some(first) = granules.first() else {
        return Err(OpenNisarError::EmptySeries);
    };
    let key = first.like_key();
    for g in &granules[1..] {
        if g.like_key() != key {
            return Err(OpenNisarError::Config(format!(
                "Backscatter like-with-like violation: {:?} != {:?}",
                g.like_key(),
                key
            )));
        }
    }
    Ok(key)
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum BackscatterClass {
    NoData,
    Unchanged,
    Darkening,   // Open water / flooding / clearing
    Brightening, // Flooded vegetation double-bounce / new metallic/urban structure
}

/// Compute multi-date median dB baseline per pixel, then classify a target acquisition's
/// log-ratio change (`target_db - baseline_db`) gated by `numberOfLooks` and `mask == 0` (valid).
pub fn compute_backscatter_change(
    baseline_power_stack: &[&[f32]],
    target_power: &[f32],
    target_looks: &[f32],
    target_mask: &[u8],
    cfg: BackscatterConfig,
) -> (Vec<f32>, Vec<BackscatterClass>) {
    let n = target_power.len();
    let mut delta_db = vec![f32::NAN; n];
    let mut classes = vec![BackscatterClass::NoData; n];
    let mut buf = Vec::with_capacity(baseline_power_stack.len());

    for i in 0..n {
        if target_mask[i] != 0 || !target_looks[i].is_finite() || target_looks[i] < cfg.min_looks {
            continue;
        }
        let tgt_db = linear_power_to_db(target_power[i]);
        if !tgt_db.is_finite() {
            continue;
        }
        buf.clear();
        for slice in baseline_power_stack {
            let db = linear_power_to_db(slice[i]);
            if db.is_finite() {
                buf.push(db);
            }
        }
        if buf.is_empty() {
            continue;
        }
        buf.sort_by(|a, b| a.total_cmp(b));
        let base_db = buf[buf.len() / 2];
        let d = tgt_db - base_db;
        delta_db[i] = d;
        classes[i] = if d <= cfg.darkening_threshold_db {
            BackscatterClass::Darkening
        } else if d >= cfg.brightening_threshold_db {
            BackscatterClass::Brightening
        } else {
            BackscatterClass::Unchanged
        };
    }

    (delta_db, classes)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn backscatter_detects_both_open_water_darkening_and_flooded_veg_brightening() {
        let b1 = [0.10f32, 0.10, 0.10, 0.10]; // -10 dB baseline
        let b2 = [0.11f32, 0.09, 0.10, 0.10];
        let b3 = [0.09f32, 0.11, 0.10, 0.10];
        // px0: open water flood (-16 dB -> -6 dB darkening)
        // px1: flooded vegetation double-bounce (-6 dB -> +4 dB brightening)
        // px2: unchanged (-10 dB)
        // px3: low looks -> masked NoData
        let target = [0.025f32, 0.25, 0.10, 0.01];
        let looks = [12.0f32, 12.0, 12.0, 2.0];
        let mask = [0u8, 0, 0, 0];

        let (delta, cls) = compute_backscatter_change(
            &[&b1, &b2, &b3],
            &target,
            &looks,
            &mask,
            BackscatterConfig::default(),
        );
        assert_eq!(cls[0], BackscatterClass::Darkening);
        assert!(delta[0] < -5.0);
        assert_eq!(cls[1], BackscatterClass::Brightening);
        assert!(delta[1] > 3.0);
        assert_eq!(cls[2], BackscatterClass::Unchanged);
        assert_eq!(cls[3], BackscatterClass::NoData);

        let ratio = cross_pol_ratio_db(0.10, 0.025);
        assert!((ratio - (-6.0206)).abs() < 0.05);
    }
}
