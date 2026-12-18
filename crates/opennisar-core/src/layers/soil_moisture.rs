//! Phase 6: Soil Moisture Layer (`SME2`, L-band only, 200 m EASE-Grid 2.0)
//!
//! - Honours every quality/retrieval flag (dense vegetation, rain, urban, snow,
//!   ice, water, frozen ground).
//! - Unconditionally labels all outputs `PROVISIONAL` until a validated collection exists.

use crate::stats::{compute_zonal_stats, ZonalSummary};
use serde::{Deserialize, Serialize};

/// Bit flags for SME2 retrieval quality & exclusion conditions.
pub mod sme2_flags {
    pub const DENSE_VEGETATION: u16 = 1 << 0;
    pub const RAIN_EVENT: u16 = 1 << 1;
    pub const URBAN: u16 = 1 << 2;
    pub const SNOW_OR_ICE: u16 = 1 << 3;
    pub const OPEN_WATER: u16 = 1 << 4;
    pub const FROZEN_GROUND: u16 = 1 << 5;
    pub const ALL_EXCLUSIONS: u16 =
        DENSE_VEGETATION | RAIN_EVENT | URBAN | SNOW_OR_ICE | OPEN_WATER | FROZEN_GROUND;
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SoilMoisturePolygonOutput {
    pub summary: ZonalSummary,
    pub maturity_label: String,
    pub flags: Vec<String>,
    pub excluded_by_quality_px: usize,
}

/// Filter SME2 volumetric soil moisture (`m^3/m^3`, valid physical range `[0.0, 0.60]`)
/// honouring every quality flag, aggregate to polygon summary, and stamp `PROVISIONAL`.
pub fn aggregate_sme2_polygon(
    sm_m3_m3: &[f32],
    quality_flags: &[u16],
    is_validated_collection: bool,
) -> SoilMoisturePolygonOutput {
    assert_eq!(sm_m3_m3.len(), quality_flags.len());
    let mut filtered = vec![f32::NAN; sm_m3_m3.len()];
    let mut excluded_by_quality_px = 0usize;

    for i in 0..sm_m3_m3.len() {
        let v = sm_m3_m3[i];
        let q = quality_flags[i];
        if (q & sme2_flags::ALL_EXCLUSIONS) != 0 {
            excluded_by_quality_px += 1;
            continue;
        }
        if v.is_finite() && (0.0..=0.60).contains(&v) {
            filtered[i] = v;
        }
    }

    let summary = compute_zonal_stats(&filtered);
    let maturity_label = if is_validated_collection {
        "VALIDATED".to_string()
    } else {
        "PROVISIONAL".to_string()
    };
    let mut flags = Vec::new();
    if !is_validated_collection {
        flags.push("PROVISIONAL".to_string());
    }
    if excluded_by_quality_px > 0 {
        flags.push("QUALITY_MASKED".to_string());
    }

    SoilMoisturePolygonOutput {
        summary,
        maturity_label,
        flags,
        excluded_by_quality_px,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sme2_honours_all_flags_and_stamps_provisional() {
        let sm = [0.22f32, 0.28, 0.50, 0.15, 0.30];
        let q = [
            0u16,
            0,
            sme2_flags::OPEN_WATER,
            sme2_flags::URBAN,
            sme2_flags::DENSE_VEGETATION | sme2_flags::RAIN_EVENT,
        ];
        let out = aggregate_sme2_polygon(&sm, &q, false);
        assert_eq!(out.maturity_label, "PROVISIONAL");
        assert!(out.flags.contains(&"PROVISIONAL".to_string()));
        assert_eq!(out.excluded_by_quality_px, 3);
        assert_eq!(out.summary.valid_px, 2);
        assert!((out.summary.mean.unwrap() - 0.25).abs() < 1e-6);
    }
}
