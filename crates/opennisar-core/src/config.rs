use crate::error::{OpenNisarError, Result};
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ReferenceRegion {
    pub name: String,
    pub lon: f64,
    pub lat: f64,
    #[serde(default = "default_ref_radius")]
    pub radius_m: f64,
}

fn default_ref_radius() -> f64 {
    1500.0
}

fn default_min_pairs() -> usize {
    4
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AoiConfig {
    pub id: String,
    pub name: String,
    #[serde(default)]
    pub description: String,
    /// `[min_lon, min_lat, max_lon, max_lat]` in WGS84.
    pub bbox: [f64; 4],
    #[serde(default)]
    pub bands: Vec<String>,
    #[serde(default)]
    pub layers: Vec<String>,
    #[serde(default)]
    pub primary_tracks: Vec<i32>,
    #[serde(default)]
    pub date_start: Option<String>,
    #[serde(default)]
    pub date_end: Option<String>,
    #[serde(default = "default_min_pairs")]
    pub min_pairs_for_velocity: usize,
    #[serde(default)]
    pub reference: Option<ReferenceRegion>,
    #[serde(default)]
    pub polygons_geojson: Option<PathBuf>,
}

impl AoiConfig {
    pub fn from_file(path: &Path) -> Result<Self> {
        let raw = std::fs::read_to_string(path)?;
        let cfg: Self = toml::from_str(&raw)
            .map_err(|e| OpenNisarError::Config(format!("{}: {e}", path.display())))?;
        cfg.validate()?;
        Ok(cfg)
    }

    pub fn load_all_from_dir(dir: &Path) -> Result<Vec<Self>> {
        let mut out = Vec::new();
        for entry in std::fs::read_dir(dir)? {
            let path = entry?.path();
            if path.extension().and_then(|s| s.to_str()) == Some("toml") {
                out.push(Self::from_file(&path)?);
            }
        }
        out.sort_by(|a, b| a.id.cmp(&b.id));
        Ok(out)
    }

    pub fn validate(&self) -> Result<()> {
        let [min_lon, min_lat, max_lon, max_lat] = self.bbox;
        if !(min_lon < max_lon && min_lat < max_lat) {
            return Err(OpenNisarError::Config(format!(
                "AOI {} has invalid bbox {:?}",
                self.id, self.bbox
            )));
        }
        if min_lon < -180.0 || max_lon > 180.0 || min_lat < -90.0 || max_lat > 90.0 {
            return Err(OpenNisarError::Config(format!(
                "AOI {} bbox out of WGS84 bounds {:?}",
                self.id, self.bbox
            )));
        }
        Ok(())
    }

    pub fn bbox_wkt(&self) -> String {
        let [w, s, e, n] = self.bbox;
        format!("POLYGON(({w} {s},{e} {s},{e} {n},{w} {n},{w} {s}))")
    }
}
