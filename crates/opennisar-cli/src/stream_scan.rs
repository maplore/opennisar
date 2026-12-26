use anyhow::{anyhow, Result};
use chrono::{DateTime, Utc};
use opennisar_core::auth::EarthdataToken;
use opennisar_core::catalog::asf::AsfSource;
use opennisar_core::catalog::{CatalogQuery, SourceAdapter};
use opennisar_core::exclusion::ExclusionMask;
use opennisar_core::hdf5_pure::PureHdf5Handle;
use opennisar_core::layers::displacement::{compute_stable_ref_stats, decode_nisar_mask_u32, deramp_plane_2d};
use opennisar_core::layers::offsets::{process_goff_offset_grid, GoffCleanConfig};
use opennisar_core::provenance::{Band, Product};
use serde::{Deserialize, Serialize};
use std::path::Path;
use std::time::Instant;
use tracing::{info, warn};

pub const PIPELINE_VERSION: &str = "v2-deref-cc9";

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
    pub track: Option<i32>,
    pub frame: Option<i32>,
    pub direction: Option<String>,
    pub maturity: Option<String>,
    pub ref_time_utc: Option<String>,
    pub sec_time_utc: Option<String>,
    pub valid_pixels: usize,
    pub total_pixels: usize,
    pub out_of_swath_pct: f64,
    pub in_swath_valid_pct: f64,
    pub median_m: Option<f32>,
    pub p95_m: Option<f32>,
    pub p99_m: Option<f32>,
    pub noise_floor_m: Option<f32>,
    pub noise_floor_mad_m: Option<f32>,
    pub px_ge_5m: usize,
    pub raw_px_ge_5m: usize,
    pub cluster_count: usize,
    pub stream_secs: f64,
    pub status: String,
}

#[derive(Debug, Serialize)]
pub struct ArcBatchReport {
    pub generated_utc: String,
    pub product: String,
    pub pipeline_version: String,
    pub total_sites: usize,
    pub streamed_ok: usize,
    pub total_elapsed_secs: f64,
    pub sites: Vec<SiteScanReport>,
}

#[derive(Debug)]
struct StreamWindowOut {
    valid_px: usize,
    total_px: usize,
    out_of_swath_pct: f64,
    in_swath_valid_pct: f64,
    median: Option<f32>,
    p95: Option<f32>,
    p99: Option<f32>,
    noise_floor_med: Option<f32>,
    noise_floor_mad: Option<f32>,
    rg_bias_m: f64,
    az_bias_m: f64,
    clustered_hi_px: usize,
    raw_hi_px: usize,
    cluster_count: usize,
    win_r: usize,
    win_c: usize,
    grid: Vec<f32>,
}

fn percentile_sorted(sorted: &[f32], p: f64) -> Option<f32> {
    if sorted.is_empty() {
        return None;
    }
    let idx = ((sorted.len() - 1) as f64 * p).round() as usize;
    sorted.get(idx.min(sorted.len() - 1)).copied()
}

/// WGS84 (lat, lon) -> projected (x, y) metres for UTM (EPSG 32601..32660 / 32701..32760),
/// North Polar Stereographic (EPSG 3413, lat_ts=+70, lon_0=-45), and
/// Antarctic Polar Stereographic (EPSG 3031, lat_ts=-71, lon_0=0).
pub(crate) fn latlon_to_utm(lat_deg: f64, lon_deg: f64, epsg: i32) -> Option<(f64, f64)> {
    if epsg == 3413 || epsg == 3031 {
        let a = 6_378_137.0_f64;
        let f: f64 = 1.0 / 298.257_223_563;
        let e: f64 = (f * (2.0_f64 - f)).sqrt();
        let south = epsg == 3031;
        let phi_c = if south { 71.0_f64.to_radians() } else { 70.0_f64.to_radians() };
        let lon0 = if south { 0.0_f64 } else { -45.0_f64.to_radians() };
        let phi = if south { -lat_deg.to_radians() } else { lat_deg.to_radians() };
        let t_fn = |p: f64| -> f64 {
            let es = e * p.sin();
            (std::f64::consts::FRAC_PI_4 - 0.5 * p).tan() / ((1.0 - es) / (1.0 + es)).powf(0.5 * e)
        };
        let mc = phi_c.cos() / (1.0 - e * e * phi_c.sin().powi(2)).sqrt();
        let tc = t_fn(phi_c);
        let rho = a * mc * t_fn(phi) / tc;
        let dlon = lon_deg.to_radians() - lon0;
        let x = rho * dlon.sin();
        let y = if south { rho * dlon.cos() } else { -rho * dlon.cos() };
        return Some((x, y));
    }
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
    let lon0_deg = ((zone - 1) * 6 - 180 + 3) as f64;
    let mut dlon_deg = lon_deg - lon0_deg;
    while dlon_deg > 180.0 {
        dlon_deg -= 360.0;
    }
    while dlon_deg < -180.0 {
        dlon_deg += 360.0;
    }
    let dlon = dlon_deg.to_radians();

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

/// Stream a 160x160 (~12.8 km) vector-dereferenced, SNR+cpeak-gated, 3x3 median & CC>=9 cleaned GOFF window.
async fn stream_goff_window(url: &str, token: &str, lat: f64, lon: f64) -> Result<StreamWindowOut> {
    let handle = PureHdf5Handle::open_http(url, Some(token))
        .await
        .map_err(|e| anyhow!("open_http failed: {e}"))?;

    tokio::task::spawn_blocking(move || {
        let grid_root = "/science/LSAR/GOFF/grids/frequencyA";
        let base = format!("{grid_root}/pixelOffsets/HH/layer1");
        let slant_path = format!("{base}/slantRangeOffset");
        let along_path = format!("{base}/alongTrackOffset");
        let snr_path = format!("{base}/snr");
        let cpeak_path = format!("{base}/correlationSurfacePeak");
        let mask_path = format!("{grid_root}/pixelOffsets/mask");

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
            handle
                .read_i32_scalar(&format!("{grid_root}/pixelOffsets/projection"))
                .or_else(|_| handle.read_i32_scalar(&format!("{grid_root}/projection"))),
            handle
                .read_f64_1d(&format!("{grid_root}/pixelOffsets/xCoordinates"))
                .or_else(|_| handle.read_f64_1d(&format!("{grid_root}/xCoordinates"))),
            handle
                .read_f64_1d(&format!("{grid_root}/pixelOffsets/yCoordinates"))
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
        let cpeak = handle
            .read_f32_hyperslab_2d(&cpeak_path, r0 as u64, c0 as u64, win_r as u64, win_c as u64, 1, 1)
            .ok();
        let mask_u32: Option<Vec<u32>> = handle
            .read_f32_hyperslab_2d(&mask_path, r0 as u64, c0 as u64, win_r as u64, win_c as u64, 1, 1)
            .ok()
            .map(|v| v.into_iter().map(|x| if x.is_finite() && x >= 0.0 { x as u32 } else { 255 }).collect());

        let clean = process_goff_offset_grid(
            &slant,
            &along,
            &snr,
            cpeak.as_deref(),
            mask_u32.as_deref(),
            None,
            win_r,
            win_c,
            GoffCleanConfig::default(),
        );

        Ok(StreamWindowOut {
            valid_px: clean.valid_px,
            total_px: clean.total_px,
            out_of_swath_pct: clean.out_of_swath_pct,
            in_swath_valid_pct: clean.in_swath_valid_pct,
            median: clean.median_m,
            p95: clean.p95_m,
            p99: clean.p99_m,
            noise_floor_med: clean.noise_floor_median_m,
            noise_floor_mad: clean.noise_floor_mad_m,
            rg_bias_m: clean.rg_bias_m,
            az_bias_m: clean.az_bias_m,
            clustered_hi_px: clean.clustered_hi_px,
            raw_hi_px: clean.raw_hi_px,
            cluster_count: clean.clusters.len(),
            win_r,
            win_c,
            grid: clean.mag_grid,
        })
    })
    .await?
}

/// Stream a 160x160 (~12.8 km) ionosphere-corrected, cc>0 & water-masked, 2D-deramped GUNW LOS displacement window (mm).
async fn stream_gunw_window(url: &str, token: &str, lat: f64, lon: f64) -> Result<StreamWindowOut> {
    let handle = PureHdf5Handle::open_http(url, Some(token))
        .await
        .map_err(|e| anyhow!("open_http failed: {e}"))?;

    tokio::task::spawn_blocking(move || {
        let grid_root = "/science/LSAR/GUNW/grids/frequencyA";
        let base = format!("{grid_root}/unwrappedInterferogram/HH");
        let phase_path = format!("{base}/unwrappedPhase");
        let coh_path = format!("{base}/coherenceMagnitude");
        let iono_path = format!("{base}/ionospherePhaseScreen");
        let cc_path = format!("{base}/connectedComponents");
        let mask_path = format!("{grid_root}/unwrappedInterferogram/mask");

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
            handle
                .read_i32_scalar(&format!("{grid_root}/unwrappedInterferogram/projection"))
                .or_else(|_| handle.read_i32_scalar(&format!("{grid_root}/projection"))),
            handle
                .read_f64_1d(&format!("{grid_root}/unwrappedInterferogram/xCoordinates"))
                .or_else(|_| handle.read_f64_1d(&format!("{grid_root}/xCoordinates"))),
            handle
                .read_f64_1d(&format!("{grid_root}/unwrappedInterferogram/yCoordinates"))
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
        let cc = handle
            .read_f32_hyperslab_2d(&cc_path, r0 as u64, c0 as u64, win_r as u64, win_c as u64, 1, 1)
            .ok();
        let mask_u32: Option<Vec<u32>> = handle
            .read_f32_hyperslab_2d(&mask_path, r0 as u64, c0 as u64, win_r as u64, win_c as u64, 1, 1)
            .ok()
            .map(|v| v.into_iter().map(|x| if x.is_finite() && x >= 0.0 { x as u32 } else { 255 }).collect());

        // NISAR L-band GUNW (lambda = 238.4 mm): positive LOS = toward satellite (uplift), negative = away (subsidence)
        let scale_mm = -238.4_f32 / (4.0 * std::f32::consts::PI);
        let total = win_r * win_c;
        let mut grid = vec![f32::NAN; total];
        let mut ref_mask = vec![false; total];
        let mut in_swath_px = 0usize;

        for i in 0..phase.len().min(coh.len()).min(total) {
            let (in_sw, is_water, _) = match &mask_u32 {
                Some(m) if i < m.len() => decode_nisar_mask_u32(m[i]),
                _ => (phase[i].is_finite() && phase[i] != 0.0, false, false),
            };
            if in_sw {
                in_swath_px += 1;
            }
            let cc_ok = match &cc {
                Some(cv) if i < cv.len() => cv[i].is_finite() && cv[i] >= 1.0,
                _ => true,
            };
            let ph = phase[i];
            let c = coh[i];
            if in_sw && !is_water && cc_ok && ph.is_finite() && ph != 0.0 && c.is_finite() && c >= 0.35 {
                let ph_corr = match &iono {
                    Some(iv) if i < iv.len() && iv[i].is_finite() => ph - iv[i],
                    _ => ph,
                };
                let mm = ph_corr * scale_mm;
                if mm.is_finite() {
                    grid[i] = mm;
                    if c >= 0.50 {
                        ref_mask[i] = true;
                    }
                }
            }
        }

        // Remove residual orbital & atmospheric planar ramp tied to high-coherence reference pixels
        let _ = deramp_plane_2d(&mut grid, &ref_mask, win_r, win_c);
        let (_, rms_mm, _) = compute_stable_ref_stats(&grid, &ref_mask);

        let mut vals: Vec<f32> = Vec::with_capacity(total);
        let mut ge_20mm = 0usize;
        for &v in &grid {
            if v.is_finite() {
                if v.abs() >= 20.0 {
                    ge_20mm += 1;
                }
                vals.push(v);
            }
        }
        vals.sort_by(|a, b| a.total_cmp(b));
        let valid_px = vals.len();
        let out_of_swath_pct = (1000.0 * total.saturating_sub(in_swath_px) as f64 / total.max(1) as f64).round() / 10.0;
        let in_swath_valid_pct = if in_swath_px > 0 {
            (1000.0 * valid_px as f64 / in_swath_px as f64).round() / 10.0
        } else {
            0.0
        };

        Ok(StreamWindowOut {
            valid_px,
            total_px: total,
            out_of_swath_pct,
            in_swath_valid_pct,
            median: percentile_sorted(&vals, 0.50),
            p95: percentile_sorted(&vals, 0.95),
            p99: percentile_sorted(&vals, 0.99),
            noise_floor_med: rms_mm.map(|r| r as f32),
            noise_floor_mad: None,
            rg_bias_m: 0.0,
            az_bias_m: 0.0,
            clustered_hi_px: ge_20mm,
            raw_hi_px: ge_20mm,
            cluster_count: 0,
            win_r,
            win_c,
            grid,
        })
    })
    .await?
}

fn empty_report(site_id: String, name: String, lat: f64, lon: f64, excluded: bool, secs: f64, status: String) -> SiteScanReport {
    SiteScanReport {
        site_id,
        name,
        lat,
        lon,
        excluded_by_policy: excluded,
        granule_id: None,
        crid: None,
        track: None,
        frame: None,
        direction: None,
        maturity: None,
        ref_time_utc: None,
        sec_time_utc: None,
        valid_pixels: 0,
        total_pixels: 0,
        out_of_swath_pct: 0.0,
        in_swath_valid_pct: 0.0,
        median_m: None,
        p95_m: None,
        p99_m: None,
        noise_floor_m: None,
        noise_floor_mad_m: None,
        px_ge_5m: 0,
        raw_px_ge_5m: 0,
        cluster_count: 0,
        stream_secs: (secs * 100.0).round() / 100.0,
        status,
    }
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
            reports.push(empty_report(site.site_id.into(), site.name.into(), site.lat, site.lon, true, t0.elapsed().as_secs_f64(), "excluded_by_policy".into()));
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
                reports.push(empty_report(site.site_id.into(), site.name.into(), site.lat, site.lon, false, t0.elapsed().as_secs_f64(), format!("cmr_error: {e}")));
                continue;
            }
        };
        let chosen = granules
            .into_iter()
            .filter(|g| g.download_url.as_deref().map(|u| u.ends_with(".h5")).unwrap_or(false))
            .max_by_key(|g| (g.crid == "P05036", g.ref_time));
        let Some(granule) = chosen else {
            reports.push(empty_report(site.site_id.into(), site.name.into(), site.lat, site.lon, false, t0.elapsed().as_secs_f64(), "no_granule_in_window".into()));
            continue;
        };
        let url = granule.download_url.as_deref().unwrap_or_default();
        let stream_res = match site.mode {
            ScanMode::Goff => stream_goff_window(url, raw_tok, site.lat, site.lon).await,
            ScanMode::Gunw => stream_gunw_window(url, raw_tok, site.lat, site.lon).await,
        };
        match stream_res {
            Ok(out) => {
                streamed_ok += 1;
                let secs = t0.elapsed().as_secs_f64();
                let dump_dir = Path::new("/scratch/live_grids");
                let _ = std::fs::create_dir_all(dump_dir);
                let raw_bytes: Vec<u8> = out.grid.iter().flat_map(|v| v.to_le_bytes()).collect();
                let _ = std::fs::write(dump_dir.join(format!("{}.f32", site.site_id)), &raw_bytes);
                let meta = serde_json::json!({
                    "pipeline_version": PIPELINE_VERSION,
                    "site_id": site.site_id,
                    "name": site.name,
                    "mode": format!("{:?}", site.mode),
                    "rows": out.win_r,
                    "cols": out.win_c,
                    "granule": granule.granule_id,
                    "crid": granule.crid,
                    "maturity": granule.maturity.as_str(),
                    "track": granule.track,
                    "frame": granule.frame,
                    "direction": granule.direction.as_str(),
                    "ref_time_utc": granule.ref_time.to_rfc3339(),
                    "sec_time_utc": granule.sec_time.map(|t| t.to_rfc3339()),
                    "valid_px": out.valid_px,
                    "total_px": out.total_px,
                    "out_of_swath_pct": out.out_of_swath_pct,
                    "in_swath_valid_pct": out.in_swath_valid_pct,
                    "median": out.median.unwrap_or(0.0),
                    "p95": out.p95.unwrap_or(0.0),
                    "p99": out.p99.unwrap_or(0.0),
                    "noise_floor_m": out.noise_floor_med.unwrap_or(0.0),
                    "noise_floor_mad_m": out.noise_floor_mad.unwrap_or(0.0),
                    "rg_bias_m": (out.rg_bias_m * 1000.0).round() / 1000.0,
                    "az_bias_m": (out.az_bias_m * 1000.0).round() / 1000.0,
                    "px_ge_5m": out.clustered_hi_px,
                    "raw_px_ge_5m": out.raw_hi_px,
                    "cluster_count": out.cluster_count,
                    "stream_secs": (secs * 100.0).round() / 100.0
                });
                let _ = std::fs::write(dump_dir.join(format!("{}.meta.json", site.site_id)), meta.to_string() + "\n");
                reports.push(SiteScanReport {
                    site_id: site.site_id.into(),
                    name: site.name.into(),
                    lat: site.lat,
                    lon: site.lon,
                    excluded_by_policy: false,
                    granule_id: Some(granule.granule_id),
                    crid: Some(granule.crid),
                    track: Some(granule.track),
                    frame: granule.frame,
                    direction: Some(granule.direction.as_str().to_string()),
                    maturity: Some(granule.maturity.as_str().to_string()),
                    ref_time_utc: Some(granule.ref_time.to_rfc3339()),
                    sec_time_utc: granule.sec_time.map(|t| t.to_rfc3339()),
                    valid_pixels: out.valid_px,
                    total_pixels: out.total_px,
                    out_of_swath_pct: out.out_of_swath_pct,
                    in_swath_valid_pct: out.in_swath_valid_pct,
                    median_m: out.median,
                    p95_m: out.p95,
                    p99_m: out.p99,
                    noise_floor_m: out.noise_floor_med,
                    noise_floor_mad_m: out.noise_floor_mad,
                    px_ge_5m: out.clustered_hi_px,
                    raw_px_ge_5m: out.raw_hi_px,
                    cluster_count: out.cluster_count,
                    stream_secs: (secs * 100.0).round() / 100.0,
                    status: "ok".to_string(),
                });
            }
            Err(e) => {
                reports.push(empty_report(site.site_id.into(), site.name.into(), site.lat, site.lon, false, t0.elapsed().as_secs_f64(), format!("stream_error: {e}")));
            }
        }
    }

    let batch = ArcBatchReport {
        generated_utc: Utc::now().to_rfc3339(),
        product: "GOFF".to_string(),
        pipeline_version: PIPELINE_VERSION.to_string(),
        total_sites: HIMALAYA_ARC_TARGETS.len(),
        streamed_ok,
        total_elapsed_secs: (t_all.elapsed().as_secs_f64() * 100.0).round() / 100.0,
        sites: reports,
    };
    if let Some(path) = out_path {
        std::fs::write(path, serde_json::to_string_pretty(&batch)? + "\n")?;
    }
    Ok(batch)
}

#[derive(Debug, Clone, Deserialize)]
pub struct ManifestSite {
    pub site_id: String,
    pub name: String,
    pub lat: f64,
    pub lon: f64,
    #[serde(default = "default_mode")]
    pub mode: String,
}

fn default_mode() -> String {
    "goff".to_string()
}

pub async fn run_manifest_stream(
    token: &EarthdataToken,
    manifest_path: &Path,
    date_start: Option<DateTime<Utc>>,
    date_end: Option<DateTime<Utc>>,
    out_path: Option<&Path>,
    concurrency: usize,
    update_if_newer: bool,
) -> Result<ArcBatchReport> {
    let raw = std::fs::read_to_string(manifest_path)?;
    let sites: Vec<ManifestSite> = serde_json::from_str(&raw)?;
    let total_sites = sites.len();
    let t_all = Instant::now();
    let sem = std::sync::Arc::new(tokio::sync::Semaphore::new(concurrency.max(1)));
    let bearer_hdr = token.bearer_header_value();
    let token_str = std::sync::Arc::new(bearer_hdr.strip_prefix("Bearer ").unwrap_or(&bearer_hdr).to_string());
    let client = reqwest::Client::builder().user_agent("opennisar/0.1").build()?;
    let asf_shared = std::sync::Arc::new(AsfSource::new(client, token.clone()));
    let mut join_set = tokio::task::JoinSet::new();

    for site in sites {
        let permit = sem.clone().acquire_owned().await?;
        let tok = token_str.clone();
        let asf = asf_shared.clone();
        join_set.spawn(async move {
            let _permit = permit;
            let t0 = Instant::now();
            let dump_dir = Path::new("/scratch/live_grids");
            let f32_path = dump_dir.join(format!("{}.f32", site.site_id));
            let meta_path = dump_dir.join(format!("{}.meta.json", site.site_id));

            let cached_meta: Option<serde_json::Value> = meta_path
                .exists()
                .then(|| std::fs::read_to_string(&meta_path).ok())
                .flatten()
                .and_then(|s| serde_json::from_str::<serde_json::Value>(&s).ok());
            let cached_granule: Option<String> = cached_meta
                .as_ref()
                .and_then(|v| v.get("granule").and_then(|g| g.as_str()).map(|g| g.to_string()));
            let cached_v2: bool = cached_meta
                .as_ref()
                .and_then(|v| v.get("pipeline_version").and_then(|g| g.as_str()))
                .map(|v| v == PIPELINE_VERSION)
                .unwrap_or(false);

            if site.site_id.ends_with("_vel48")
                || site.site_id == "delhi_20m_coh"
                || site.site_id == "amazon_rondonia_gcov"
                || (!update_if_newer && cached_v2 && f32_path.exists() && meta_path.exists())
            {
                return empty_report(site.site_id, site.name, site.lat, site.lon, false, 0.0, "cached".into());
            }

            if !ExclusionMask::default_baseline().is_permitted(site.lat, site.lon) {
                return empty_report(site.site_id, site.name, site.lat, site.lon, true, t0.elapsed().as_secs_f64(), "excluded_by_policy".into());
            }

            let mode = if site.mode.eq_ignore_ascii_case("gunw") { ScanMode::Gunw } else { ScanMode::Goff };
            let product = match mode { ScanMode::Goff => Product::GOFF, ScanMode::Gunw => Product::GUNW };
            let query = CatalogQuery {
                bbox: [site.lon - 0.12, site.lat - 0.12, site.lon + 0.12, site.lat + 0.12],
                band: Band::L,
                products: vec![product],
                tracks: vec![],
                direction: None,
                date_start,
                date_end,
            };
            let mut granules = match asf.search(&query).await {
                Ok(g) => g,
                Err(e) => return empty_report(site.site_id, site.name, site.lat, site.lon, false, t0.elapsed().as_secs_f64(), format!("cmr_error: {e}")),
            };
            granules.retain(|g| g.download_url.as_deref().map(|u| u.ends_with(".h5")).unwrap_or(false));
            granules.sort_by(|a, b| (b.crid == "P05036").cmp(&(a.crid == "P05036")).then_with(|| b.ref_time.cmp(&a.ref_time)));

            if update_if_newer && cached_v2 && f32_path.exists() {
                if let (Some(ref cg), Some(newest)) = (&cached_granule, granules.first()) {
                    if cg == &newest.granule_id {
                        return empty_report(site.site_id, site.name, site.lat, site.lon, false, t0.elapsed().as_secs_f64(), "up_to_date".into());
                    }
                }
            }
            if granules.is_empty() {
                return empty_report(site.site_id, site.name, site.lat, site.lon, false, t0.elapsed().as_secs_f64(), "no_granule_in_window".into());
            }

            let mut best: Option<(opennisar_core::provenance::GranuleRecord, StreamWindowOut)> = None;
            let mut last_err = String::new();
            for g in granules.into_iter().take(3) {
                let url = g.download_url.as_deref().unwrap_or_default();
                let res = match mode {
                    ScanMode::Goff => stream_goff_window(url, &tok, site.lat, site.lon).await,
                    ScanMode::Gunw => stream_gunw_window(url, &tok, site.lat, site.lon).await,
                };
                match res {
                    Ok(out) => {
                        let better = best.as_ref().map(|b| out.valid_px > b.1.valid_px).unwrap_or(true);
                        if better {
                            let vp = out.valid_px;
                            best = Some((g, out));
                            if vp >= 1500 {
                                break;
                            }
                        }
                    }
                    Err(e) => last_err = e.to_string(),
                }
            }

            if let Some((granule, out)) = best {
                if out.valid_px >= 200 {
                    let secs = t0.elapsed().as_secs_f64();
                    let _ = std::fs::create_dir_all(dump_dir);
                    let raw_bytes: Vec<u8> = out.grid.iter().flat_map(|v| v.to_le_bytes()).collect();
                    let _ = std::fs::write(&f32_path, &raw_bytes);
                    let meta = serde_json::json!({
                        "pipeline_version": PIPELINE_VERSION,
                        "site_id": site.site_id,
                        "name": site.name,
                        "mode": format!("{:?}", mode),
                        "rows": out.win_r,
                        "cols": out.win_c,
                        "granule": granule.granule_id,
                        "crid": granule.crid,
                        "maturity": granule.maturity.as_str(),
                        "track": granule.track,
                        "frame": granule.frame,
                        "direction": granule.direction.as_str(),
                        "ref_time_utc": granule.ref_time.to_rfc3339(),
                        "sec_time_utc": granule.sec_time.map(|t| t.to_rfc3339()),
                        "valid_px": out.valid_px,
                        "total_px": out.total_px,
                        "out_of_swath_pct": out.out_of_swath_pct,
                        "in_swath_valid_pct": out.in_swath_valid_pct,
                        "median": out.median.unwrap_or(0.0),
                        "p95": out.p95.unwrap_or(0.0),
                        "p99": out.p99.unwrap_or(0.0),
                        "noise_floor_m": out.noise_floor_med.unwrap_or(0.0),
                        "noise_floor_mad_m": out.noise_floor_mad.unwrap_or(0.0),
                        "rg_bias_m": (out.rg_bias_m * 1000.0).round() / 1000.0,
                        "az_bias_m": (out.az_bias_m * 1000.0).round() / 1000.0,
                        "px_ge_5m": out.clustered_hi_px,
                        "raw_px_ge_5m": out.raw_hi_px,
                        "cluster_count": out.cluster_count,
                        "stream_secs": (secs * 100.0).round() / 100.0
                    });
                    let _ = std::fs::write(&meta_path, meta.to_string() + "\n");
                    info!(site = %site.site_id, valid_px = out.valid_px, nf = ?out.noise_floor_med, cl_hi = out.clustered_hi_px, raw_hi = out.raw_hi_px, "v2 manifest site ok");
                    return SiteScanReport {
                        site_id: site.site_id,
                        name: site.name,
                        lat: site.lat,
                        lon: site.lon,
                        excluded_by_policy: false,
                        granule_id: Some(granule.granule_id),
                        crid: Some(granule.crid),
                        track: Some(granule.track),
                        frame: granule.frame,
                        direction: Some(granule.direction.as_str().to_string()),
                        maturity: Some(granule.maturity.as_str().to_string()),
                        ref_time_utc: Some(granule.ref_time.to_rfc3339()),
                        sec_time_utc: granule.sec_time.map(|t| t.to_rfc3339()),
                        valid_pixels: out.valid_px,
                        total_pixels: out.total_px,
                        out_of_swath_pct: out.out_of_swath_pct,
                        in_swath_valid_pct: out.in_swath_valid_pct,
                        median_m: out.median,
                        p95_m: out.p95,
                        p99_m: out.p99,
                        noise_floor_m: out.noise_floor_med,
                        noise_floor_mad_m: out.noise_floor_mad,
                        px_ge_5m: out.clustered_hi_px,
                        raw_px_ge_5m: out.raw_hi_px,
                        cluster_count: out.cluster_count,
                        stream_secs: (secs * 100.0).round() / 100.0,
                        status: "ok".to_string(),
                    };
                }
            }
            empty_report(site.site_id, site.name, site.lat, site.lon, false, t0.elapsed().as_secs_f64(), format!("stream_error: {last_err}"))
        });
    }

    let mut reports = Vec::with_capacity(total_sites);
    let mut streamed_ok = 0usize;
    while let Some(res) = join_set.join_next().await {
        if let Ok(rep) = res {
            if rep.status == "ok" || rep.status == "cached" || rep.status == "up_to_date" {
                streamed_ok += 1;
            }
            reports.push(rep);
        }
    }
    reports.sort_by(|a, b| a.site_id.cmp(&b.site_id));

    let batch = ArcBatchReport {
        generated_utc: Utc::now().to_rfc3339(),
        product: "MIXED".to_string(),
        pipeline_version: PIPELINE_VERSION.to_string(),
        total_sites,
        streamed_ok,
        total_elapsed_secs: (t_all.elapsed().as_secs_f64() * 100.0).round() / 100.0,
        sites: reports,
    };
    if let Some(path) = out_path {
        std::fs::write(path, serde_json::to_string_pretty(&batch)? + "\n")?;
    }
    Ok(batch)
}

#[cfg(test)]
mod proj_tests {
    use super::latlon_to_utm;

    #[test]
    fn test_polar_stereographic_3413_and_3031() {
        // Grindavik, Iceland (63.844 N, -22.433 E) -> EPSG:3413 verified against PROJ/rasterio
        let (x_gr, y_gr) = latlon_to_utm(63.844, -22.433, 3413).expect("EPSG:3413 supported");
        assert!((x_gr - 1_105_882.024).abs() < 0.05, "x_gr={x_gr}");
        assert!((y_gr - (-2_661_029.810)).abs() < 0.05, "y_gr={y_gr}");

        // McMurdo, Antarctica (-77.85 S, 166.67 E) -> EPSG:3031 verified against PROJ/rasterio
        let (x_mc, y_mc) = latlon_to_utm(-77.85, 166.67, 3031).expect("EPSG:3031 supported");
        assert!((x_mc - 305_467.163).abs() < 0.05, "x_mc={x_mc}");
        assert!((y_mc - (-1_289_201.538)).abs() < 0.05, "y_mc={y_mc}");

        // Both sides of 60N: Oslo (59.91 N -> UTM 32632) vs Fairbanks (64.84 N -> Polar 3413)
        let (x_oslo, y_oslo) = latlon_to_utm(59.91, 10.75, 32632).expect("UTM 32632 supported");
        assert!(x_oslo > 590_000.0 && x_oslo < 605_000.0 && y_oslo > 6_635_000.0 && y_oslo < 6_650_000.0);
        let (x_fb, y_fb) = latlon_to_utm(64.84, -147.72, 3413).expect("EPSG:3413 Fairbanks supported");
        assert!(x_fb.is_finite() && y_fb.is_finite() && x_fb < -2_000_000.0);

        // Both sides of 60S: Ushuaia (-54.80 S -> UTM 32719) vs Pine Island (-75.15 S -> Polar 3031)
        let (x_ush, y_ush) = latlon_to_utm(-54.80, -68.30, 32719).expect("UTM 32719 supported");
        assert!(x_ush > 540_000.0 && x_ush < 555_000.0 && y_ush > 3_920_000.0 && y_ush < 3_935_000.0);
        let (x_pig, y_pig) = latlon_to_utm(-75.15, -100.00, 3031).expect("EPSG:3031 Pine Island supported");
        assert!(x_pig < -1_500_000.0 && y_pig < 0.0);

        // Antimeridian 180 deg continuity: Taveuni, Fiji (+179.95 E and -179.95 W) in UTM 60S (32760) & 1S (32701)
        let (x_w60, y_w60) = latlon_to_utm(-16.83, 179.95, 32760).expect("UTM 60S east");
        let (x_e60, y_e60) = latlon_to_utm(-16.83, -179.95, 32760).expect("UTM 60S west wrap");
        assert!(((x_e60 - x_w60) - 10_650.0).abs() < 300.0, "60S antimeridian dx={}", x_e60 - x_w60);
        assert!((y_e60 - y_w60).abs() < 250.0);

        let (x_w1, y_w1) = latlon_to_utm(-16.83, 179.95, 32701).expect("UTM 1S east wrap");
        let (x_e1, y_e1) = latlon_to_utm(-16.83, -179.95, 32701).expect("UTM 1S west");
        assert!(((x_e1 - x_w1) - 10_650.0).abs() < 300.0, "1S antimeridian dx={}", x_e1 - x_w1);
        assert!((y_e1 - y_w1).abs() < 250.0);
    }
}
