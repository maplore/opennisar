use anyhow::{anyhow, Result};
use chrono::{DateTime, Utc};
use opennisar_core::auth::EarthdataToken;
use opennisar_core::catalog::asf::AsfSource;
use opennisar_core::catalog::{CatalogQuery, SourceAdapter};
use opennisar_core::exclusion::ExclusionMask;
use opennisar_core::hdf5_pure::PureHdf5Handle;
use opennisar_core::provenance::{Band, Product};
use serde::Serialize;
use std::path::Path;
use std::time::Instant;
use tracing::{info, warn};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ScanMode {
    Goff,
    Gunw,
}

#[derive(Debug, Clone)]
pub struct TargetSite {
    pub site_id: &'static str,
    pub name: &'static str,
    pub lat: f64,
    pub lon: f64,
    pub mode: ScanMode,
}

pub const HIMALAYA_ARC_TARGETS: &[TargetSite] = &[
    TargetSite {
        site_id: "bhote_koshi",
        name: "Bhote Koshi / Rasuwa, Nepal",
        lat: 28.271,
        lon: 85.377,
        mode: ScanMode::Goff,
    },
    TargetSite {
        site_id: "south_lhonak",
        name: "South Lhonak Moraine Dam, Sikkim",
        lat: 27.912,
        lon: 88.193,
        mode: ScanMode::Goff,
    },
    TargetSite {
        site_id: "kinnaur_nigulsari",
        name: "Kinnaur Nigulsari Corridor, Himachal",
        lat: 31.529,
        lon: 78.268,
        mode: ScanMode::Goff,
    },
    TargetSite {
        site_id: "imja_tsho",
        name: "Imja Tsho Moraine, Khumbu Nepal",
        lat: 28.004,
        lon: 86.853,
        mode: ScanMode::Goff,
    },
    TargetSite {
        site_id: "san_joaquin_ca",
        name: "San Joaquin Valley Aquifer, California",
        lat: 36.112,
        lon: -119.584,
        mode: ScanMode::Gunw,
    },
    TargetSite {
        site_id: "campi_flegrei_it",
        name: "Campi Flegrei Caldera, Naples Italy",
        lat: 40.827,
        lon: 14.139,
        mode: ScanMode::Gunw,
    },
];

#[derive(Debug, Serialize)]
pub struct SiteScanReport {
    pub site_id: String,
    pub name: String,
    pub lat: f64,
    pub lon: f64,
    pub excluded_by_policy: bool,
    pub granule_id: Option<String>,
    pub crid: Option<String>,
    pub ref_time_utc: Option<String>,
    pub sec_time_utc: Option<String>,
    pub valid_pixels: usize,
    pub total_pixels: usize,
    pub median_m: Option<f32>,
    pub p95_m: Option<f32>,
    pub p99_m: Option<f32>,
    pub px_ge_5m: usize,
    pub stream_secs: f64,
    pub status: String,
}

#[derive(Debug, Serialize)]
pub struct ArcBatchReport {
    pub generated_utc: String,
    pub product: String,
    pub total_sites: usize,
    pub streamed_ok: usize,
    pub total_elapsed_secs: f64,
    pub sites: Vec<SiteScanReport>,
}

fn percentile_sorted(sorted: &[f32], p: f64) -> Option<f32> {
    if sorted.is_empty() {
        return None;
    }
    let idx = ((sorted.len() - 1) as f64 * p).round() as usize;
    sorted.get(idx.min(sorted.len() - 1)).copied()
}

/// Standard Transverse Mercator WGS84 (lat, lon) -> UTM (easting, northing) for EPSG 32601..32660 / 32701..32760.
pub(crate) fn latlon_to_utm(lat_deg: f64, lon_deg: f64, epsg: i32) -> Option<(f64, f64)> {
    let (zone, south) = if (32601..=32660).contains(&epsg) {
        (epsg - 32600, false)
    } else if (32701..=32760).contains(&epsg) {
        (epsg - 32700, true)
    } else {
        return None;
    };
    let a = 6_378_137.0_f64;
    let f = 1.0 / 298.257_223_563;
    let e2 = f * (2.0 - f);
    let ep2 = e2 / (1.0 - e2);
    let k0 = 0.9996_f64;

    let lat = lat_deg.to_radians();
    let lon0 = (((zone - 1) * 6 - 180 + 3) as f64).to_radians();
    let dlon = lon_deg.to_radians() - lon0;

    let sin_lat = lat.sin();
    let cos_lat = lat.cos();
    let tan_lat = lat.tan();
    let n = a / (1.0 - e2 * sin_lat * sin_lat).sqrt();
    let t = tan_lat * tan_lat;
    let c = ep2 * cos_lat * cos_lat;
    let aa = cos_lat * dlon;

    let m = a
        * ((1.0 - e2 / 4.0 - 3.0 * e2 * e2 / 64.0 - 5.0 * e2.powi(3) / 256.0) * lat
            - (3.0 * e2 / 8.0 + 3.0 * e2 * e2 / 32.0 + 45.0 * e2.powi(3) / 1024.0) * (2.0 * lat).sin()
            + (15.0 * e2 * e2 / 256.0 + 45.0 * e2.powi(3) / 1024.0) * (4.0 * lat).sin()
            - (35.0 * e2.powi(3) / 3072.0) * (6.0 * lat).sin());

    let easting = 500_000.0
        + k0 * n
            * (aa
                + (1.0 - t + c) * aa.powi(3) / 6.0
                + (5.0 - 18.0 * t + t * t + 72.0 * c - 58.0 * ep2) * aa.powi(5) / 120.0);
    let mut northing = k0
        * (m + n
            * tan_lat
            * (aa * aa / 2.0
                + (5.0 - t + 9.0 * c + 4.0 * c * c) * aa.powi(4) / 24.0
                + (61.0 - 58.0 * t + t * t + 600.0 * c - 330.0 * ep2) * aa.powi(6) / 720.0));
    if south {
        northing += 10_000_000.0;
    }
    Some((easting, northing))
}

pub(crate) fn nearest_index(coords: &[f64], target: f64) -> Option<usize> {
    if coords.is_empty() {
        return None;
    }
    let mut best_i = 0usize;
    let mut best_d = (coords[0] - target).abs();
    for (i, &v) in coords.iter().enumerate().skip(1) {
        let d = (v - target).abs();
        if d < best_d {
            best_d = d;
            best_i = i;
        }
    }
    Some(best_i)
}

/// Stream a 160x160 (~12.8 km) SNR-filtered GOFF pixel-offset window centered on
/// the exact target `(lat, lon)` directly from NASA ASF CloudFront over HTTPS Byte-Range.
/// Returns `(valid_px, total_px, median, p95, p99, ge_5m, win_r, win_c, grid_f32)`.
async fn stream_goff_window(
    url: &str,
    token: &str,
    lat: f64,
    lon: f64,
) -> Result<(usize, usize, Option<f32>, Option<f32>, Option<f32>, usize, usize, usize, Vec<f32>)> {
    let handle = PureHdf5Handle::open_http(url, Some(token))
        .await
        .map_err(|e| anyhow!("open_http failed: {e}"))?;

    tokio::task::spawn_blocking(move || {
        let grid_root = "/science/LSAR/GOFF/grids/frequencyA";
        let base = format!("{grid_root}/pixelOffsets/HH/layer1");
        let slant_path = format!("{base}/slantRangeOffset");
        let along_path = format!("{base}/alongTrackOffset");
        let snr_path = format!("{base}/snr");

        let dims = handle
            .dims(&slant_path)
            .map_err(|e| anyhow!("dims failed on {slant_path}: {e}"))?;
        if dims.len() < 2 {
            return Err(anyhow!("unexpected GOFF dims: {dims:?}"));
        }
        let rows_total = dims[0] as usize;
        let cols_total = dims[1] as usize;
        let win_r = 160usize.min(rows_total);
        let win_c = 160usize.min(cols_total);

        let (mut r0, mut c0) = (
            rows_total.saturating_sub(win_r) / 2,
            cols_total.saturating_sub(win_c) / 2,
        );
        if let (Ok(epsg), Ok(xs), Ok(ys)) = (
            handle.read_i32_scalar(&format!("{grid_root}/pixelOffsets/projection"))
                .or_else(|_| handle.read_i32_scalar(&format!("{grid_root}/projection"))),
            handle.read_f64_1d(&format!("{grid_root}/pixelOffsets/xCoordinates"))
                .or_else(|_| handle.read_f64_1d(&format!("{grid_root}/xCoordinates"))),
            handle.read_f64_1d(&format!("{grid_root}/pixelOffsets/yCoordinates"))
                .or_else(|_| handle.read_f64_1d(&format!("{grid_root}/yCoordinates"))),
        ) {
            if let Some((easting, northing)) = latlon_to_utm(lat, lon, epsg) {
                if let (Some(ci), Some(ri)) = (nearest_index(&xs, easting), nearest_index(&ys, northing)) {
                    r0 = ri.saturating_sub(win_r / 2).min(rows_total.saturating_sub(win_r));
                    c0 = ci.saturating_sub(win_c / 2).min(cols_total.saturating_sub(win_c));
                }
            }
        }

        let slant = handle
            .read_f32_hyperslab_2d(&slant_path, r0 as u64, c0 as u64, win_r as u64, win_c as u64, 1, 1)
            .map_err(|e| anyhow!("read slantRangeOffset: {e}"))?;
        let along = handle
            .read_f32_hyperslab_2d(&along_path, r0 as u64, c0 as u64, win_r as u64, win_c as u64, 1, 1)
            .map_err(|e| anyhow!("read alongTrackOffset: {e}"))?;
        let snr = handle
            .read_f32_hyperslab_2d(&snr_path, r0 as u64, c0 as u64, win_r as u64, win_c as u64, 1, 1)
            .map_err(|e| anyhow!("read snr: {e}"))?;

        let total = win_r * win_c;
        let mut grid = vec![f32::NAN; total];
        let mut mags: Vec<f32> = Vec::with_capacity(total);
        let mut ge_5m = 0usize;
        for i in 0..slant.len().min(along.len()).min(snr.len()).min(total) {
            let s = slant[i];
            let a = along[i];
            let q = snr[i];
            if s.is_finite() && a.is_finite() && q.is_finite() && q >= 5.0 {
                let m = s.hypot(a);
                if m.is_finite() && m < 200.0 {
                    grid[i] = m;
                    if m >= 5.0 {
                        ge_5m += 1;
                    }
                    mags.push(m);
                }
            }
        }
        mags.sort_by(|a, b| a.total_cmp(b));
        let med = percentile_sorted(&mags, 0.50);
        let p95 = percentile_sorted(&mags, 0.95);
        let p99 = percentile_sorted(&mags, 0.99);
        Ok((mags.len(), total, med, p95, p99, ge_5m, win_r, win_c, grid))
    })
    .await?
}

/// Stream a 160x160 (~12.8 km) coherence-masked GUNW unwrapped displacement window (mm)
/// centered on exact `(lat, lon)` over HTTPS Byte-Range, subtracting NISAR ionosphere phase when available.
async fn stream_gunw_window(
    url: &str,
    token: &str,
    lat: f64,
    lon: f64,
) -> Result<(usize, usize, Option<f32>, Option<f32>, Option<f32>, usize, usize, usize, Vec<f32>)> {
    let handle = PureHdf5Handle::open_http(url, Some(token))
        .await
        .map_err(|e| anyhow!("open_http failed: {e}"))?;

    tokio::task::spawn_blocking(move || {
        let grid_root = "/science/LSAR/GUNW/grids/frequencyA";
        let base = format!("{grid_root}/unwrappedInterferogram/HH");
        let phase_path = format!("{base}/unwrappedPhase");
        let coh_path = format!("{base}/coherenceMagnitude");
        let iono_path = format!("{base}/ionospherePhaseScreen");

        let dims = handle
            .dims(&phase_path)
            .map_err(|e| anyhow!("dims failed on {phase_path}: {e}"))?;
        if dims.len() < 2 {
            return Err(anyhow!("unexpected GUNW dims: {dims:?}"));
        }
        let rows_total = dims[0] as usize;
        let cols_total = dims[1] as usize;
        let win_r = 160usize.min(rows_total);
        let win_c = 160usize.min(cols_total);

        let (mut r0, mut c0) = (
            rows_total.saturating_sub(win_r) / 2,
            cols_total.saturating_sub(win_c) / 2,
        );
        if let (Ok(epsg), Ok(xs), Ok(ys)) = (
            handle.read_i32_scalar(&format!("{grid_root}/unwrappedInterferogram/projection"))
                .or_else(|_| handle.read_i32_scalar(&format!("{grid_root}/projection"))),
            handle.read_f64_1d(&format!("{grid_root}/unwrappedInterferogram/xCoordinates"))
                .or_else(|_| handle.read_f64_1d(&format!("{grid_root}/xCoordinates"))),
            handle.read_f64_1d(&format!("{grid_root}/unwrappedInterferogram/yCoordinates"))
                .or_else(|_| handle.read_f64_1d(&format!("{grid_root}/yCoordinates"))),
        ) {
            if let Some((easting, northing)) = latlon_to_utm(lat, lon, epsg) {
                if let (Some(ci), Some(ri)) = (nearest_index(&xs, easting), nearest_index(&ys, northing)) {
                    r0 = ri.saturating_sub(win_r / 2).min(rows_total.saturating_sub(win_r));
                    c0 = ci.saturating_sub(win_c / 2).min(cols_total.saturating_sub(win_c));
                }
            }
        }

        let phase = handle
            .read_f32_hyperslab_2d(&phase_path, r0 as u64, c0 as u64, win_r as u64, win_c as u64, 1, 1)
            .map_err(|e| anyhow!("read unwrappedPhase: {e}"))?;
        let coh = handle
            .read_f32_hyperslab_2d(&coh_path, r0 as u64, c0 as u64, win_r as u64, win_c as u64, 1, 1)
            .map_err(|e| anyhow!("read coherenceMagnitude: {e}"))?;
        let iono = handle
            .read_f32_hyperslab_2d(&iono_path, r0 as u64, c0 as u64, win_r as u64, win_c as u64, 1, 1)
            .ok();

        // L-band wavelength 23.84 cm -> displacement_mm = -phase * (238.4 / (4*pi))
        let scale_mm = -238.4_f32 / (4.0 * std::f32::consts::PI);
        let total = win_r * win_c;
        let mut grid = vec![f32::NAN; total];
        let mut vals: Vec<f32> = Vec::with_capacity(total);
        let mut ge_20mm = 0usize;

        for i in 0..phase.len().min(coh.len()).min(total) {
            let ph = phase[i];
            let c = coh[i];
            if ph.is_finite() && ph != 0.0 && c.is_finite() && c >= 0.30 {
                let ph_corr = match &iono {
                    Some(iv) if i < iv.len() && iv[i].is_finite() => ph - iv[i],
                    _ => ph,
                };
                if ph_corr.is_finite() {
                    let mm = ph_corr * scale_mm;
                    if mm.is_finite() {
                        grid[i] = mm;
                        if mm.abs() >= 20.0 {
                            ge_20mm += 1;
                        }
                        vals.push(mm);
                    }
                }
            }
        }
        vals.sort_by(|a, b| a.total_cmp(b));
        let med = percentile_sorted(&vals, 0.50);
        let p95 = percentile_sorted(&vals, 0.95);
        let p99 = percentile_sorted(&vals, 0.99);
        Ok((vals.len(), total, med, p95, p99, ge_20mm, win_r, win_c, grid))
    })
    .await?
}

pub async fn run_himalaya_arc_scan(
    token: &EarthdataToken,
    date_start: Option<DateTime<Utc>>,
    date_end: Option<DateTime<Utc>>,
    out_path: Option<&Path>,
) -> Result<ArcBatchReport> {
    let t_all = Instant::now();
    let client = reqwest::Client::builder().user_agent("opennisar/0.1").build()?;
    let asf = AsfSource::new(client, token.clone());
    let mask = ExclusionMask::default_baseline();
    let bearer_hdr = token.bearer_header_value();
    let raw_tok = bearer_hdr.strip_prefix("Bearer ").unwrap_or(&bearer_hdr);
    let mut reports = Vec::with_capacity(HIMALAYA_ARC_TARGETS.len());
    let mut streamed_ok = 0usize;

    for site in HIMALAYA_ARC_TARGETS {
        let t0 = Instant::now();
        if !mask.is_permitted(site.lat, site.lon) {
            warn!(site = site.site_id, "blocked by sensitive-site exclusion mask");
            reports.push(SiteScanReport {
                site_id: site.site_id.to_string(),
                name: site.name.to_string(),
                lat: site.lat,
                lon: site.lon,
                excluded_by_policy: true,
                granule_id: None,
                crid: None,
                ref_time_utc: None,
                sec_time_utc: None,
                valid_pixels: 0,
                total_pixels: 0,
                median_m: None,
                p95_m: None,
                p99_m: None,
                px_ge_5m: 0,
                stream_secs: t0.elapsed().as_secs_f64(),
                status: "excluded_by_policy".to_string(),
            });
            continue;
        }

        let product = match site.mode {
            ScanMode::Goff => Product::GOFF,
            ScanMode::Gunw => Product::GUNW,
        };
        let query = CatalogQuery {
            bbox: [site.lon - 0.12, site.lat - 0.12, site.lon + 0.12, site.lat + 0.12],
            band: Band::L,
            products: vec![product],
            tracks: vec![],
            direction: None,
            date_start,
            date_end,
        };

        let granules = match asf.search(&query).await {
            Ok(g) => g,
            Err(e) => {
                warn!(site = site.site_id, error = %e, "ASF search failed");
                reports.push(SiteScanReport {
                    site_id: site.site_id.to_string(),
                    name: site.name.to_string(),
                    lat: site.lat,
                    lon: site.lon,
                    excluded_by_policy: false,
                    granule_id: None,
                    crid: None,
                    ref_time_utc: None,
                    sec_time_utc: None,
                    valid_pixels: 0,
                    total_pixels: 0,
                    median_m: None,
                    p95_m: None,
                    p99_m: None,
                    px_ge_5m: 0,
                    stream_secs: t0.elapsed().as_secs_f64(),
                    status: format!("cmr_error: {e}"),
                });
                continue;
            }
        };

        let chosen = granules
            .into_iter()
            .filter(|g| g.download_url.as_deref().map(|u| u.ends_with(".h5")).unwrap_or(false))
            .max_by_key(|g| g.ref_time);

        let Some(granule) = chosen else {
            reports.push(SiteScanReport {
                site_id: site.site_id.to_string(),
                name: site.name.to_string(),
                lat: site.lat,
                lon: site.lon,
                excluded_by_policy: false,
                granule_id: None,
                crid: None,
                ref_time_utc: None,
                sec_time_utc: None,
                valid_pixels: 0,
                total_pixels: 0,
                median_m: None,
                p95_m: None,
                p99_m: None,
                px_ge_5m: 0,
                stream_secs: t0.elapsed().as_secs_f64(),
                status: "no_goff_granule_in_window".to_string(),
            });
            continue;
        };

        let url = granule.download_url.as_deref().unwrap_or_default();
        info!(site = site.site_id, granule = %granule.granule_id, crid = %granule.crid, "streaming window over HTTPS Byte-Range");

        let stream_res = match site.mode {
            ScanMode::Goff => stream_goff_window(url, raw_tok, site.lat, site.lon).await,
            ScanMode::Gunw => stream_gunw_window(url, raw_tok, site.lat, site.lon).await,
        };

        match stream_res {
            Ok((valid_px, total_px, med, p95, p99, ge5, win_r, win_c, grid)) => {
                streamed_ok += 1;
                let secs = t0.elapsed().as_secs_f64();
                // Export raw f32 grid artifact beside out_path (or /scratch/live_grids) for cartographic rendering
                let dump_dir = Path::new("/scratch/live_grids");
                let _ = std::fs::create_dir_all(dump_dir);
                let raw_bytes: Vec<u8> = grid.iter().flat_map(|v| v.to_le_bytes()).collect();
                let _ = std::fs::write(dump_dir.join(format!("{}.f32", site.site_id)), &raw_bytes);
                let _ = std::fs::write(
                    dump_dir.join(format!("{}.meta.json", site.site_id)),
                    format!(
                        "{{\"site_id\":\"{}\",\"name\":\"{}\",\"mode\":\"{:?}\",\"rows\":{},\"cols\":{},\"granule\":\"{}\",\"crid\":\"{}\",\"valid_px\":{},\"median\":{:?},\"p99\":{:?}}}\n",
                        site.site_id, site.name, site.mode, win_r, win_c, granule.granule_id, granule.crid, valid_px, med.unwrap_or(0.0), p99.unwrap_or(0.0)
                    ),
                );
                info!(
                    site = site.site_id,
                    valid_px,
                    median_m = ?med,
                    p99_m = ?p99,
                    px_ge_5m = ge5,
                    secs = format!("{secs:.2}"),
                    "HTTPS-Range GOFF stream complete"
                );
                reports.push(SiteScanReport {
                    site_id: site.site_id.to_string(),
                    name: site.name.to_string(),
                    lat: site.lat,
                    lon: site.lon,
                    excluded_by_policy: false,
                    granule_id: Some(granule.granule_id),
                    crid: Some(granule.crid),
                    ref_time_utc: Some(granule.ref_time.to_rfc3339()),
                    sec_time_utc: granule.sec_time.map(|t| t.to_rfc3339()),
                    valid_pixels: valid_px,
                    total_pixels: total_px,
                    median_m: med,
                    p95_m: p95,
                    p99_m: p99,
                    px_ge_5m: ge5,
                    stream_secs: (secs * 100.0).round() / 100.0,
                    status: "ok".to_string(),
                });
            }
            Err(e) => {
                warn!(site = site.site_id, error = %e, "HTTPS-Range stream failed");
                reports.push(SiteScanReport {
                    site_id: site.site_id.to_string(),
                    name: site.name.to_string(),
                    lat: site.lat,
                    lon: site.lon,
                    excluded_by_policy: false,
                    granule_id: Some(granule.granule_id),
                    crid: Some(granule.crid),
                    ref_time_utc: Some(granule.ref_time.to_rfc3339()),
                    sec_time_utc: granule.sec_time.map(|t| t.to_rfc3339()),
                    valid_pixels: 0,
                    total_pixels: 0,
                    median_m: None,
                    p95_m: None,
                    p99_m: None,
                    px_ge_5m: 0,
                    stream_secs: (t0.elapsed().as_secs_f64() * 100.0).round() / 100.0,
                    status: format!("stream_error: {e}"),
                });
            }
        }
    }

    let batch = ArcBatchReport {
        generated_utc: Utc::now().to_rfc3339(),
        product: "GOFF".to_string(),
        total_sites: HIMALAYA_ARC_TARGETS.len(),
        streamed_ok,
        total_elapsed_secs: (t_all.elapsed().as_secs_f64() * 100.0).round() / 100.0,
        sites: reports,
    };

    if let Some(path) = out_path {
        let json = serde_json::to_string_pretty(&batch)?;
        std::fs::write(path, json + "\n")?;
        info!(path = %path.display(), "wrote Himalayan arc live scan report");
    }

    Ok(batch)
}
