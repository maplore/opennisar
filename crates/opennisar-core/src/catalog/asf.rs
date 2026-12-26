use crate::auth::EarthdataToken;
use crate::catalog::{CatalogQuery, SourceAdapter};
use crate::error::{OpenNisarError, Result};
use crate::provenance::{parse_nisar_filename, Band, GranuleRecord, Maturity, Product};
use async_trait::async_trait;
use serde::Deserialize;
use std::collections::HashMap;
use tracing::{debug, warn};

const CMR_GRANULES_URL: &str = "https://cmr.earthdata.nasa.gov/search/granules.json";

pub struct AsfSource {
    client: reqwest::Client,
    token: EarthdataToken,
}

impl AsfSource {
    pub fn new(client: reqwest::Client, token: EarthdataToken) -> Self {
        Self { client, token }
    }

    fn collections_for(product: Product) -> &'static [&'static str] {
        match product {
            Product::GUNW => &[
                "NISAR_L2_GUNW_V1",
                "NISAR_L2_GUNW_PROVISIONAL_V1",
                "NISAR_L2_GUNW_BETA_V1",
            ],
            Product::GOFF => &[
                "NISAR_L2_GOFF_V1",
                "NISAR_L2_GOFF_PROVISIONAL_V1",
                "NISAR_L2_GOFF_BETA_V1",
            ],
            Product::GCOV => &[
                "NISAR_L2_GCOV_V1",
                "NISAR_L2_GCOV_PROVISIONAL_V1",
                "NISAR_L2_GCOV_BETA_V1",
            ],
            Product::SME2 => &[
                "NISAR_L3_SME2_PROVISIONAL_V1",
                "NISAR_L3_SME2_BETA_V1",
            ],
            Product::RSLC | Product::GSLC | Product::RIFG | Product::RUNW | Product::ROFF | Product::VSSM => &[],
        }
    }
}

#[derive(Deserialize)]
struct CmrResponse {
    feed: CmrFeed,
}

#[derive(Deserialize)]
struct CmrFeed {
    #[serde(default)]
    entry: Vec<CmrEntry>,
}

#[derive(Deserialize)]
struct CmrEntry {
    title: String,
    #[serde(default)]
    dataset_id: Option<String>,
    #[serde(default)]
    granule_size: Option<String>,
    #[serde(default)]
    links: Vec<CmrLink>,
    #[serde(default)]
    polygons: Vec<Vec<String>>,
}

#[derive(Deserialize)]
struct CmrLink {
    #[serde(default)]
    href: String,
}

fn cmr_polygon_to_wkt(polygons: &[Vec<String>]) -> Option<String> {
    let ring = polygons.first()?.first()?;
    let nums: Vec<f64> = ring
        .split_whitespace()
        .filter_map(|t| t.parse::<f64>().ok())
        .collect();
    if nums.len() < 6 || !nums.len().is_multiple_of(2) {
        return None;
    }
    let mut coords = Vec::with_capacity(nums.len() / 2 + 1);
    for pair in nums.as_chunks::<2>().0 {
        coords.push(format!("{} {}", pair[1], pair[0]));
    }
    if coords.first() != coords.last() {
        coords.push(coords[0].clone());
    }
    Some(format!("POLYGON(({}))", coords.join(",")))
}

#[async_trait]
impl SourceAdapter for AsfSource {
    fn name(&self) -> &'static str {
        "asf"
    }

    async fn search(&self, query: &CatalogQuery) -> Result<Vec<GranuleRecord>> {
        if query.band != Band::L {
            return Ok(Vec::new());
        }

        let [w, s, e, n] = query.bbox;
        let bbox_strs: Vec<String> = if w > e {
            vec![format!("{w},{s},180,{n}"), format!("-180,{s},{e},{n}")]
        } else {
            vec![format!("{w},{s},{e},{n}")]
        };
        let temporal = match (query.date_start, query.date_end) {
            (Some(a), Some(b)) => Some(format!(
                "{},{}",
                a.format("%Y-%m-%dT%H:%M:%SZ"),
                b.format("%Y-%m-%dT%H:%M:%SZ")
            )),
            (Some(a), None) => Some(format!("{},", a.format("%Y-%m-%dT%H:%M:%SZ"))),
            (None, Some(b)) => Some(format!(",{}", b.format("%Y-%m-%dT%H:%M:%SZ"))),
            (None, None) => None,
        };

        let mut dedup: HashMap<String, GranuleRecord> = HashMap::new();

        for bbox_str in &bbox_strs {
        for &product in &query.products {
            for &short_name in Self::collections_for(product) {
                let maturity = Maturity::from_collection_short_name(short_name);
                let mut page = 1u32;
                loop {
                    let mut params: Vec<(&str, String)> = vec![
                        ("short_name", short_name.to_string()),
                        ("bounding_box", bbox_str.clone()),
                        ("page_size", "500".to_string()),
                        ("page_num", page.to_string()),
                    ];
                    if let Some(ref t) = temporal {
                        params.push(("temporal", t.clone()));
                    }

                    let resp = self
                        .client
                        .get(CMR_GRANULES_URL)
                        .query(&params)
                        .header(
                            reqwest::header::AUTHORIZATION,
                            self.token.bearer_header_value(),
                        )
                        .send()
                        .await?;

                    let status = resp.status().as_u16();
                    if status == 401 || status == 403 {
                        return Err(OpenNisarError::AuthRejected { status });
                    }
                    if !resp.status().is_success() {
                        return Err(OpenNisarError::TransientUpstream {
                            status,
                            attempts: 1,
                            url: CMR_GRANULES_URL.into(),
                        });
                    }

                    let body: CmrResponse = resp.json().await?;
                    let count = body.feed.entry.len();
                    debug!(short_name, page, count, "CMR granules page fetched");

                    for entry in body.feed.entry {
                        let parsed = match parse_nisar_filename(&entry.title) {
                            Ok(p) => p,
                            Err(err) => {
                                warn!(title = %entry.title, %err, "Skipping unparseable granule title");
                                continue;
                            }
                        };
                        if !query.tracks.is_empty() && !query.tracks.contains(&parsed.track) {
                            continue;
                        }
                        if let Some(dir) = query.direction {
                            if parsed.direction != dir {
                                continue;
                            }
                        }

                        let mut download_url = None;
                        let mut s3_url = None;
                        for l in &entry.links {
                            if l.href.ends_with(".h5") && !l.href.ends_with("_QA_STATS.h5") {
                                if l.href.starts_with("https://") && download_url.is_none() {
                                    download_url = Some(l.href.clone());
                                } else if l.href.starts_with("s3://") && s3_url.is_none() {
                                    s3_url = Some(l.href.clone());
                                }
                            }
                        }
                        let size_bytes = entry
                            .granule_size
                            .as_deref()
                            .and_then(|s| s.parse::<f64>().ok())
                            .map(|mb| (mb * 1_048_576.0) as i64);
                        let footprint_wkt = cmr_polygon_to_wkt(&entry.polygons);

                        let rec = GranuleRecord {
                            granule_id: parsed.granule_id.clone(),
                            source: "asf".to_string(),
                            band: parsed.band,
                            product: parsed.product,
                            proc_type: parsed.proc_type,
                            maturity,
                            crid: parsed.crid,
                            cycle: parsed.cycle,
                            track: parsed.track,
                            direction: parsed.direction,
                            frame: parsed.frame,
                            bandwidth_mode: parsed.bandwidth_mode,
                            polarization: parsed.polarization,
                            ref_time: parsed.ref_time,
                            sec_time: parsed.sec_time,
                            download_url,
                            s3_url,
                            size_bytes,
                            footprint_wkt,
                            raw_meta: serde_json::json!({
                                "collection": short_name,
                                "dataset_id": entry.dataset_id,
                            }),
                        };
                        dedup
                            .entry(rec.granule_id.clone())
                            .and_modify(|existing| {
                                if rec.maturity > existing.maturity {
                                    *existing = rec.clone();
                                }
                            })
                            .or_insert(rec);
                    }

                    if count < 500 {
                        break;
                    }
                    page += 1;
                }
            }
        }
        }

        let mut out: Vec<GranuleRecord> = dedup.into_values().collect();
        out.sort_by(|a, b| a.ref_time.cmp(&b.ref_time).then(a.granule_id.cmp(&b.granule_id)));
        Ok(out)
    }
}
