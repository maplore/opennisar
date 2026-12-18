//! Phase 8: Local Drop-Folder SourceAdapter (`ManualDropSource`)
//!
//! Enables immediate S-band (`NISAR_S2_*`) and offline L-band (`NISAR_L2_*`) processing
//! before Bhoonidhi API access is granted. Scans a directory recursively for `.h5` granules,
//! parses full provenance from official filenames, and returns `GranuleRecord`s behind the
//! exact same `SourceAdapter` trait as ASF/CMR.

use crate::catalog::{CatalogQuery, SourceAdapter};
use crate::error::Result;
use crate::provenance::{parse_nisar_filename, GranuleRecord, Maturity};
use async_trait::async_trait;
use std::path::{Path, PathBuf};
use tracing::warn;

pub struct ManualDropSource {
    dir: PathBuf,
}

impl ManualDropSource {
    pub fn new(dir: impl Into<PathBuf>) -> Self {
        Self { dir: dir.into() }
    }

    fn collect_h5(dir: &Path, out: &mut Vec<PathBuf>) {
        let Ok(entries) = std::fs::read_dir(dir) else {
            return;
        };
        for entry in entries.flatten() {
            let p = entry.path();
            if p.is_dir() {
                Self::collect_h5(&p, out);
            } else if p.extension().and_then(|s| s.to_str()) == Some("h5") {
                out.push(p);
            }
        }
    }
}

#[async_trait]
impl SourceAdapter for ManualDropSource {
    fn name(&self) -> &'static str {
        "manual_drop"
    }

    async fn search(&self, query: &CatalogQuery) -> Result<Vec<GranuleRecord>> {
        let mut files = Vec::new();
        Self::collect_h5(&self.dir, &mut files);
        files.sort();

        let mut records = Vec::new();
        for path in files {
            let fname = path
                .file_name()
                .and_then(|s| s.to_str())
                .unwrap_or_default();
            if fname.ends_with("_QA_STATS.h5") {
                continue;
            }
            let parsed = match parse_nisar_filename(fname) {
                Ok(p) => p,
                Err(err) => {
                    warn!(file = %fname, %err, "Skipping non-NISAR .h5 in drop folder");
                    continue;
                }
            };
            if parsed.band != query.band {
                continue;
            }
            if !query.products.is_empty() && !query.products.contains(&parsed.product) {
                continue;
            }
            if !query.tracks.is_empty() && !query.tracks.contains(&parsed.track) {
                continue;
            }
            if let Some(dir) = query.direction {
                if parsed.direction != dir {
                    continue;
                }
            }
            let size_bytes = std::fs::metadata(&path).ok().map(|m| m.len() as i64);
            records.push(GranuleRecord {
                granule_id: parsed.granule_id,
                source: "manual_drop".to_string(),
                band: parsed.band,
                product: parsed.product,
                proc_type: parsed.proc_type,
                maturity: Maturity::PROVISIONAL,
                crid: parsed.crid,
                cycle: parsed.cycle,
                track: parsed.track,
                direction: parsed.direction,
                frame: parsed.frame,
                bandwidth_mode: parsed.bandwidth_mode,
                polarization: parsed.polarization,
                ref_time: parsed.ref_time,
                sec_time: parsed.sec_time,
                download_url: Some(format!("file://{}", path.display())),
                s3_url: None,
                size_bytes,
                footprint_wkt: None,
                raw_meta: serde_json::json!({ "local_path": path }),
            });
        }
        records.sort_by(|a, b| a.ref_time.cmp(&b.ref_time).then(a.granule_id.cmp(&b.granule_id)));
        Ok(records)
    }
}
