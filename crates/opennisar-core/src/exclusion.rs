//! Sensitive-site exclusion mask for OpenNISAR (ONR-CORE & ONR-COORDINATOR).
//!
//! Enforces border-zone and restricted-facility exclusions at both Work-Unit dispatch
//! and MCP query boundaries before any high-resolution radar tile is surfaced publicly.

use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct ExclusionZone {
    pub id: String,
    pub reason: String,
    pub min_lon: f64,
    pub min_lat: f64,
    pub max_lon: f64,
    pub max_lat: f64,
}

impl ExclusionZone {
    #[inline]
    pub fn contains(&self, lat: f64, lon: f64) -> bool {
        lat.is_finite()
            && lon.is_finite()
            && lat >= self.min_lat
            && lat <= self.max_lat
            && lon >= self.min_lon
            && lon <= self.max_lon
    }
}

#[derive(Clone, Debug, Default)]
pub struct ExclusionMask {
    zones: Vec<ExclusionZone>,
}

impl ExclusionMask {
    pub fn new(zones: Vec<ExclusionZone>) -> Self {
        Self { zones }
    }

    /// Default conservative baseline exclusion mask (placeholder strategic border buffers
    /// until agency/legal polygon pack is loaded from config).
    pub fn default_baseline() -> Self {
        Self {
            zones: vec![ExclusionZone {
                id: "buffer-lac-high-altitude-01".into(),
                reason: "Sensitive international border buffer (policy review)".into(),
                min_lon: 78.20,
                min_lat: 33.40,
                max_lon: 79.90,
                max_lat: 35.60,
            }],
        }
    }

    /// Returns `Some(&ExclusionZone)` if `(lat, lon)` falls inside an excluded zone or is non-finite.
    pub fn check_point(&self, lat: f64, lon: f64) -> Option<&ExclusionZone> {
        if !lat.is_finite() || !lon.is_finite() {
            return self.zones.first();
        }
        self.zones.iter().find(|z| z.contains(lat, lon))
    }

    /// Returns `true` if `(lat, lon)` is permitted for public Work-Unit dispatch and MCP queries.
    pub fn is_permitted(&self, lat: f64, lon: f64) -> bool {
        lat.is_finite() && lon.is_finite() && self.zones.iter().all(|z| !z.contains(lat, lon))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exclusion_mask_blocks_restricted_zone_and_allows_interior_himalayas() {
        let mask = ExclusionMask::default_baseline();
        // Interior Uttarakhand (Joshimath) & Nepal (Bhote Koshi) are permitted
        assert!(mask.is_permitted(30.55, 79.56));
        assert!(mask.is_permitted(28.27, 85.37));
        // Point inside restricted buffer is blocked
        assert!(!mask.is_permitted(34.20, 78.90));
        assert!(mask.check_point(34.20, 78.90).is_some());
        // Non-finite coordinates are never permitted
        assert!(!mask.is_permitted(f64::NAN, 79.56));
    }
}
