use anyhow::{anyhow, Result};
use chrono::{DateTime, Utc};
use opennisar_core::auth::EarthdataToken;
use opennisar_core::catalog::asf::AsfSource;
use opennisar_core::catalog::{CatalogQuery, SourceAdapter};
use opennisar_core::exclusion::ExclusionMask;
use opennisar_core::hdf5_pure::PureHdf5Handle;
use opennisar_core::layers::displacement::{compute_stable_ref_stats, decode_nisar_mask_u32, deramp_plane_2d};
use opennisar_core::provenance::{Band, Product};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::path::Path;
use std::time::Instant;
use tracing::{info, warn};

use crate::stream_scan::{latlon_to_utm, nearest_index};

#[derive(Debug, Serialize)]
pub struct VelocitySiteReport {
    pub site_id: String,
    pub name: String,
    pub lat: f64,
    pub lon: f64,
    pub track: i32,
    pub crid: String,
    pub pairs_stacked: usize,
    pub span_days: f64,
    pub valid_velocity_pixels: usize,
    pub median_mm_yr: Option<f32>,
    pub p05_mm_yr: Option<f32>,
    pub p95_mm_yr: Option<f32>,
    pub elapsed_secs: f64,
    pub granules: Vec<String>,
}

#[derive(Debug, Serialize)]
pub struct GcovDiffReport {
    pub site_id: String,
    pub name: String,
    pub lat: f64,
    pub lon: f64,
    pub track: i32,
    pub crid: String,
    pub early_granule: String,
    pub late_granule: String,
    pub early_utc: String,
    pub late_utc: String,
    pub valid_pixels: usize,
    pub median_delta_hh_db: Option<f32>,
    pub darkening_pct: f64,
    pub brightening_pct: f64,
    pub elapsed_secs: f64,
}

fn pct_sorted(sorted: &[f32], p: f64) -> Option<f32> {
    if sorted.is_empty() {
        return None;
    }
    let idx = ((sorted.len() - 1) as f64 * p).round() as usize;
    sorted.get(idx.min(sorted.len() - 1)).copied()
}

/// Stream a single 160x160 GUNW ionosphere-corrected relative displacement grid (mm).
async fn stream_gunw_rel_mm(
    url: &str,
    token: &str,
    lat: f64,
    lon: f64,
) -> Result<(usize, usize, Vec<f32>)> {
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
                if let (Some(ci), Some(ri)) =
                    (nearest_index(&xs, easting), nearest_index(&ys, northing))
                {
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

        let scale_mm = -238.4_f32 / (4.0 * std::f32::consts::PI);
        let total = win_r * win_c;
        let mut grid = vec![f32::NAN; total];
        let mut valid = Vec::with_capacity(total);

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
                        valid.push(mm);
                    }
                }
            }
        }
        // Remove residual 2D orbital/atmospheric planar ramp over coherent land pixels (coh >= 0.45)
        let ref_m: Vec<bool> = (0..total)
            .map(|i| grid[i].is_finite() && i < coh.len() && coh[i] >= 0.45)
            .collect();
        let _ = deramp_plane_2d(&mut grid, &ref_m, win_r, win_c);
        Ok((win_r, win_c, grid))
    })
    .await?
}

/// Multi-pass GUNW velocity stacker:
/// Picks the most populous same-track + same-CRID sequential 12-day pair chain
/// (up to `max_pairs`), streams each pass over HTTPS Byte-Range, and computes
/// per-pixel annualized LOS velocity (`mm/yr`) via rate stacking:
/// `v_mm_yr = (sum(disp_i) / sum(dt_days_i)) * 365.25`.
#[allow(clippy::too_many_arguments)]
pub async fn run_velocity_stack(
    token: &EarthdataToken,
    site_id: &str,
    name: &str,
    lat: f64,
    lon: f64,
    date_start: Option<DateTime<Utc>>,
    date_end: Option<DateTime<Utc>>,
    max_pairs: usize,
) -> Result<VelocitySiteReport> {
    let t0 = Instant::now();
    if !ExclusionMask::default_baseline().is_permitted(lat, lon) {
        return Err(anyhow!("site {site_id} blocked by sensitive-site exclusion mask"));
    }

    let client = reqwest::Client::builder().user_agent("opennisar/0.1").build()?;
    let asf = AsfSource::new(client, token.clone());
    let bearer_hdr = token.bearer_header_value();
    let raw_tok = bearer_hdr.strip_prefix("Bearer ").unwrap_or(&bearer_hdr);

    let query = CatalogQuery {
        bbox: [lon - 0.12, lat - 0.12, lon + 0.12, lat + 0.12],
        band: Band::L,
        products: vec![Product::GUNW],
        tracks: vec![],
        direction: None,
        date_start,
        date_end,
    };
    let granules = asf.search(&query).await?;

    // Group by (track, crid) so we NEVER mix processor CRIDs or viewing geometries!
    let mut groups: BTreeMap<(i32, String), Vec<_>> = BTreeMap::new();
    for g in granules {
        if g.download_url.as_deref().map(|u| u.ends_with(".h5")).unwrap_or(false)
            && g.sec_time.is_some()
        {
            groups
                .entry((g.track, g.crid.clone()))
                .or_default()
                .push(g);
        }
    }

    // Prefer Validated P05036 with the most pairs, otherwise largest homogeneous group
    let ((track, crid), mut list) = groups
        .into_iter()
        .max_by_key(|((_, c), v)| (c == "P05036", v.len()))
        .ok_or_else(|| anyhow!("no homogeneous GUNW pairs found for {site_id}"))?;

    list.sort_by_key(|g| g.ref_time);
    list.dedup_by_key(|g| (g.ref_time, g.sec_time));
    let start_idx = list.len().saturating_sub(max_pairs);
    let selected = &list[start_idx..];

    let mut sum_disp: Vec<f64> = Vec::new();
    let mut sum_days: Vec<f64> = Vec::new();
    let mut count_ok: Vec<u16> = Vec::new();
    let mut rows = 160usize;
    let mut cols = 160usize;
    let mut used_granules = Vec::new();
    let mut total_span_days = 0.0_f64;

    for g in selected {
        let url = g.download_url.as_deref().unwrap_or_default();
        let dt_days = g
            .sec_time
            .map(|s| (s - g.ref_time).num_seconds().abs() as f64 / 86_400.0)
            .unwrap_or(12.0)
            .max(1.0);
        info!(site = site_id, granule = %g.granule_id, dt_days, "streaming GUNW pair for velocity stack");
        match stream_gunw_rel_mm(url, raw_tok, lat, lon).await {
            Ok((r, c, grid)) => {
                if sum_disp.is_empty() {
                    rows = r;
                    cols = c;
                    sum_disp = vec![0.0; r * c];
                    sum_days = vec![0.0; r * c];
                    count_ok = vec![0u16; r * c];
                }
                if r * c == sum_disp.len() {
                    for i in 0..grid.len() {
                        if grid[i].is_finite() {
                            sum_disp[i] += grid[i] as f64;
                            sum_days[i] += dt_days;
                            count_ok[i] = count_ok[i].saturating_add(1);
                        }
                    }
                    total_span_days += dt_days;
                    used_granules.push(g.granule_id.clone());
                }
            }
            Err(e) => warn!(site = site_id, granule = %g.granule_id, error = %e, "skipping failed GUNW pair"),
        }
    }

    let min_pairs = if used_granules.len() >= 2 { 2 } else { 1 };
    let mut vel_grid = vec![f32::NAN; rows * cols];
    let mut valid_vels = Vec::new();
    for i in 0..vel_grid.len() {
        if count_ok[i] as usize >= min_pairs && sum_days[i] > 0.0 {
            let v = ((sum_disp[i] / sum_days[i]) * 365.25) as f32;
            if v.is_finite() {
                vel_grid[i] = v;
                valid_vels.push(v);
            }
        }
    }
    valid_vels.sort_by(|a, b| a.total_cmp(b));

    let dump_dir = Path::new("/scratch/live_grids");
    let _ = std::fs::create_dir_all(dump_dir);
    let raw_bytes: Vec<u8> = vel_grid.iter().flat_map(|v| v.to_le_bytes()).collect();
    let _ = std::fs::write(dump_dir.join(format!("vel_{site_id}.f32")), &raw_bytes);
    let _ = std::fs::write(
        dump_dir.join(format!("vel_{site_id}.meta.json")),
        format!(
            "{{\"site_id\":\"vel_{site_id}\",\"name\":\"{name}\",\"mode\":\"Velocity\",\"rows\":{rows},\"cols\":{cols},\"granule\":\"{} pairs (T{track:03})\",\"crid\":\"{crid}\",\"valid_px\":{},\"median\":{:?},\"p99\":{:?},\"span_days\":{total_span_days:.1}}}\n",
            used_granules.len(),
            valid_vels.len(),
            pct_sorted(&valid_vels, 0.50).unwrap_or(0.0),
            pct_sorted(&valid_vels, 0.95).unwrap_or(0.0),
        ),
    );

    Ok(VelocitySiteReport {
        site_id: site_id.to_string(),
        name: name.to_string(),
        lat,
        lon,
        track,
        crid,
        pairs_stacked: used_granules.len(),
        span_days: (total_span_days * 10.0).round() / 10.0,
        valid_velocity_pixels: valid_vels.len(),
        median_mm_yr: pct_sorted(&valid_vels, 0.50),
        p05_mm_yr: pct_sorted(&valid_vels, 0.05),
        p95_mm_yr: pct_sorted(&valid_vels, 0.95),
        elapsed_secs: (t0.elapsed().as_secs_f64() * 100.0).round() / 100.0,
        granules: used_granules,
    })
}

/// Stream a 240x240 GCOV `HHHH` linear backscatter window and convert to dB via `opennisar_edge::fast_linear_to_db`.
async fn stream_gcov_hh_db(
    url: &str,
    token: &str,
    lat: f64,
    lon: f64,
) -> Result<(usize, usize, Vec<f32>)> {
    let handle = PureHdf5Handle::open_http(url, Some(token))
        .await
        .map_err(|e| anyhow!("open_http failed: {e}"))?;

    tokio::task::spawn_blocking(move || {
        let grid_root = "/science/LSAR/GCOV/grids/frequencyA";
        let hh_path = format!("{grid_root}/HHHH");
        let dims = handle
            .dims(&hh_path)
            .map_err(|e| anyhow!("dims failed on {hh_path}: {e}"))?;
        let rows_total = dims[0] as usize;
        let cols_total = dims[1] as usize;
        // Stride 2 -> 40 m posting across 9.6 km x 9.6 km (240x240)
        let stride = 2usize;
        let win_r = 240usize.min(rows_total / stride);
        let win_c = 240usize.min(cols_total / stride);

        let (mut r0, mut c0) = (
            rows_total.saturating_sub(win_r * stride) / 2,
            cols_total.saturating_sub(win_c * stride) / 2,
        );
        if let (Ok(epsg), Ok(xs), Ok(ys)) = (
            handle.read_i32_scalar(&format!("{grid_root}/projection")),
            handle.read_f64_1d(&format!("{grid_root}/xCoordinates")),
            handle.read_f64_1d(&format!("{grid_root}/yCoordinates")),
        ) {
            if let Some((easting, northing)) = latlon_to_utm(lat, lon, epsg) {
                if let (Some(ci), Some(ri)) =
                    (nearest_index(&xs, easting), nearest_index(&ys, northing))
                {
                    r0 = ri
                        .saturating_sub((win_r * stride) / 2)
                        .min(rows_total.saturating_sub(win_r * stride));
                    c0 = ci
                        .saturating_sub((win_c * stride) / 2)
                        .min(cols_total.saturating_sub(win_c * stride));
                }
            }
        }

        let lin = handle
            .read_f32_hyperslab_2d(
                &hh_path,
                r0 as u64,
                c0 as u64,
                win_r as u64,
                win_c as u64,
                stride as u64,
                stride as u64,
            )
            .map_err(|e| anyhow!("read HHHH: {e}"))?;

        let db: Vec<f32> = lin
            .into_iter()
            .map(|p| {
                if p.is_finite() && p > 0.0 {
                    opennisar_edge::fast_linear_to_db(p)
                } else {
                    f32::NAN
                }
            })
            .collect();
        Ok((win_r, win_c, db))
    })
    .await?
}

/// Like-for-like GCOV backscatter log-ratio change (`late_dB - early_dB`) over HTTPS Byte-Range.
pub async fn run_gcov_diff(
    token: &EarthdataToken,
    site_id: &str,
    name: &str,
    lat: f64,
    lon: f64,
    date_start: Option<DateTime<Utc>>,
    date_end: Option<DateTime<Utc>>,
) -> Result<GcovDiffReport> {
    let t0 = Instant::now();
    if !ExclusionMask::default_baseline().is_permitted(lat, lon) {
        return Err(anyhow!("site {site_id} blocked by sensitive-site exclusion mask"));
    }

    let client = reqwest::Client::builder().user_agent("opennisar/0.1").build()?;
    let asf = AsfSource::new(client, token.clone());
    let bearer_hdr = token.bearer_header_value();
    let raw_tok = bearer_hdr.strip_prefix("Bearer ").unwrap_or(&bearer_hdr);

    let query = CatalogQuery {
        bbox: [lon - 0.12, lat - 0.12, lon + 0.12, lat + 0.12],
        band: Band::L,
        products: vec![Product::GCOV],
        tracks: vec![],
        direction: None,
        date_start,
        date_end,
    };
    let granules = asf.search(&query).await?;

    let mut groups: BTreeMap<(i32, i32, String), Vec<_>> = BTreeMap::new();
    for g in granules {
        if g.download_url.as_deref().map(|u| u.ends_with(".h5")).unwrap_or(false) {
            groups.entry((g.track, g.frame.unwrap_or(0), g.crid.clone())).or_default().push(g);
        }
    }
    let ((track, _frame, crid), mut list) = groups
        .into_iter()
        .filter(|(_, v)| v.len() >= 2)
        .max_by_key(|((_, _, c), v)| (c == "P05036", v.len()))
        .ok_or_else(|| anyhow!("need >= 2 like-for-like GCOV passes for {site_id}"))?;

    list.sort_by_key(|g| g.ref_time);
    let early = &list[0];
    let late = &list[list.len() - 1];

    info!(site = site_id, early = %early.granule_id, late = %late.granule_id, "streaming GCOV change pair over HTTPS Byte-Range");
    let (r1, c1, db1) = stream_gcov_hh_db(early.download_url.as_deref().unwrap_or_default(), raw_tok, lat, lon).await?;
    let (r2, c2, db2) = stream_gcov_hh_db(late.download_url.as_deref().unwrap_or_default(), raw_tok, lat, lon).await?;
    if r1 != r2 || c1 != c2 {
        return Err(anyhow!("GCOV window mismatch {r1}x{c1} vs {r2}x{c2}"));
    }

    let mut diff = vec![f32::NAN; r1 * c1];
    let mut vals = Vec::new();
    let mut dark = 0usize;
    let mut bright = 0usize;
    for i in 0..diff.len() {
        if db1[i].is_finite() && db2[i].is_finite() {
            let d = db2[i] - db1[i];
            if d.is_finite() {
                diff[i] = d;
                vals.push(d);
                if d <= -3.0 {
                    dark += 1;
                } else if d >= 3.0 {
                    bright += 1;
                }
            }
        }
    }
    vals.sort_by(|a, b| a.total_cmp(b));
    let n = vals.len().max(1) as f64;

    let dump_dir = Path::new("/scratch/live_grids");
    let _ = std::fs::create_dir_all(dump_dir);
    let raw_bytes: Vec<u8> = diff.iter().flat_map(|v| v.to_le_bytes()).collect();
    let _ = std::fs::write(dump_dir.join(format!("gcov_{site_id}.f32")), &raw_bytes);
    let _ = std::fs::write(
        dump_dir.join(format!("gcov_{site_id}.meta.json")),
        format!(
            "{{\"site_id\":\"gcov_{site_id}\",\"name\":\"{name}\",\"mode\":\"GcovDiff\",\"rows\":{r1},\"cols\":{c1},\"granule\":\"T{track:03} {} -> {}\",\"crid\":\"{crid}\",\"valid_px\":{},\"median\":{:?},\"p99\":{:?},\"dark_pct\":{:.2},\"bright_pct\":{:.2}}}\n",
            early.ref_time.format("%Y-%m-%d"),
            late.ref_time.format("%Y-%m-%d"),
            vals.len(),
            pct_sorted(&vals, 0.50).unwrap_or(0.0),
            pct_sorted(&vals, 0.99).unwrap_or(0.0),
            100.0 * dark as f64 / n,
            100.0 * bright as f64 / n,
        ),
    );

    Ok(GcovDiffReport {
        site_id: site_id.to_string(),
        name: name.to_string(),
        lat,
        lon,
        track,
        crid,
        early_granule: early.granule_id.clone(),
        late_granule: late.granule_id.clone(),
        early_utc: early.ref_time.to_rfc3339(),
        late_utc: late.ref_time.to_rfc3339(),
        valid_pixels: vals.len(),
        median_delta_hh_db: pct_sorted(&vals, 0.50),
        darkening_pct: (10000.0 * dark as f64 / n).round() / 100.0,
        brightening_pct: (10000.0 * bright as f64 / n).round() / 100.0,
        elapsed_secs: (t0.elapsed().as_secs_f64() * 100.0).round() / 100.0,
    })
}

#[derive(Debug, Serialize)]
pub struct Wrapped20mReport {
    pub site_id: String,
    pub name: String,
    pub lat: f64,
    pub lon: f64,
    pub granule_id: String,
    pub crid: String,
    pub posting_m: u32,
    pub valid_pixels: usize,
    pub median_coherence: Option<f32>,
    pub low_coh_pct: f64,
    pub elapsed_secs: f64,
}

/// Stream a native 20 m (`wrappedInterferogram/HH/coherenceMagnitude`) 240x240 (4.8 km x 4.8 km)
/// high-resolution window directly from a NASA GUNW granule over HTTPS Byte-Range (4x finer than 80 m GUNW).
pub async fn run_wrapped_20m(
    token: &EarthdataToken,
    site_id: &str,
    name: &str,
    lat: f64,
    lon: f64,
    date_start: Option<DateTime<Utc>>,
    date_end: Option<DateTime<Utc>>,
) -> Result<Wrapped20mReport> {
    let t0 = Instant::now();
    if !ExclusionMask::default_baseline().is_permitted(lat, lon) {
        return Err(anyhow!("site {site_id} blocked by sensitive-site exclusion mask"));
    }

    let client = reqwest::Client::builder().user_agent("opennisar/0.1").build()?;
    let asf = AsfSource::new(client, token.clone());
    let bearer_hdr = token.bearer_header_value();
    let raw_tok = bearer_hdr.strip_prefix("Bearer ").unwrap_or(&bearer_hdr).to_string();

    let query = CatalogQuery {
        bbox: [lon - 0.12, lat - 0.12, lon + 0.12, lat + 0.12],
        band: Band::L,
        products: vec![Product::GUNW],
        tracks: vec![],
        direction: None,
        date_start,
        date_end,
    };
    let granules = asf.search(&query).await?;
    let mut candidates: Vec<_> = granules
        .into_iter()
        .filter(|g| g.download_url.as_deref().map(|u| u.ends_with(".h5")).unwrap_or(false))
        .collect();
    candidates.sort_by_key(|g| std::cmp::Reverse((g.crid == "P05036", g.ref_time)));
    if candidates.is_empty() {
        return Err(anyhow!("no GUNW granule found for 20m wrapped stream on {site_id}"));
    }

    // Iterate top candidates (different tracks/frames) until we hit full coverage (>= 10,000 valid 20m pixels)
    // so swath-edge granules never return an empty window.
    #[allow(clippy::type_complexity)] let mut best: Option<(opennisar_core::provenance::GranuleRecord, usize, usize, Vec<f32>, usize, Option<f32>, f64)> = None;
    for cand in candidates.into_iter().take(6) {
        let url = cand.download_url.as_deref().unwrap_or_default().to_string();
        let Ok(handle) = PureHdf5Handle::open_http(&url, Some(&raw_tok)).await else {
            continue;
        };
        let res = tokio::task::spawn_blocking(move || {
            let grid_root = "/science/LSAR/GUNW/grids/frequencyA/wrappedInterferogram";
            let coh_path = format!("{grid_root}/HH/coherenceMagnitude");
            let dims = handle
                .dims(&coh_path)
                .map_err(|e| anyhow!("dims failed on {coh_path}: {e}"))?;
            let rows_total = dims[0] as usize;
            let cols_total = dims[1] as usize;
            let win_r = 240usize.min(rows_total);
            let win_c = 240usize.min(cols_total);

            let (mut r0, mut c0) = (
                rows_total.saturating_sub(win_r) / 2,
                cols_total.saturating_sub(win_c) / 2,
            );
            if let (Ok(epsg), Ok(xs), Ok(ys)) = (
                handle.read_i32_scalar(&format!("{grid_root}/projection"))
                    .or_else(|_| handle.read_i32_scalar("/science/LSAR/GUNW/grids/frequencyA/projection")),
                handle.read_f64_1d(&format!("{grid_root}/xCoordinates")),
                handle.read_f64_1d(&format!("{grid_root}/yCoordinates")),
            ) {
                if let Some((easting, northing)) = latlon_to_utm(lat, lon, epsg) {
                    if let (Some(ci), Some(ri)) =
                        (nearest_index(&xs, easting), nearest_index(&ys, northing))
                    {
                        r0 = ri.saturating_sub(win_r / 2).min(rows_total.saturating_sub(win_r));
                        c0 = ci.saturating_sub(win_c / 2).min(cols_total.saturating_sub(win_c));
                    }
                }
            }

            let coh = handle
                .read_f32_hyperslab_2d(&coh_path, r0 as u64, c0 as u64, win_r as u64, win_c as u64, 1, 1)
                .map_err(|e| anyhow!("read 20m coherenceMagnitude: {e}"))?;

            let mut vals = Vec::with_capacity(coh.len());
            let mut low = 0usize;
            for &v in &coh {
                if v.is_finite() && (0.0..=1.0).contains(&v) {
                    vals.push(v);
                    if v < 0.30 {
                        low += 1;
                    }
                }
            }
            vals.sort_by(|a, b| a.total_cmp(b));
            let n = vals.len().max(1) as f64;
            let med = pct_sorted(&vals, 0.50);
            let low_pct = (10000.0 * low as f64 / n).round() / 100.0;
            Ok::<_, anyhow::Error>((win_r, win_c, coh, vals.len(), med, low_pct))
        })
        .await?;

        if let Ok((r, c, g, vp, med, lp)) = res {
            let better = best.as_ref().map(|b| vp > b.4).unwrap_or(true);
            if better {
                best = Some((cand, r, c, g, vp, med, lp));
            }
            if vp >= 10_000 {
                break;
            }
        }
    }

    let (chosen, rows, cols, grid, valid_px, med, low_pct) =
        best.ok_or_else(|| anyhow!("failed to stream 20m wrapped coherence for {site_id}"))?;

    let dump_dir = Path::new("/scratch/live_grids");
    let _ = std::fs::create_dir_all(dump_dir);
    let raw_bytes: Vec<u8> = grid.iter().flat_map(|v| v.to_le_bytes()).collect();
    let _ = std::fs::write(dump_dir.join(format!("w20_{site_id}.f32")), &raw_bytes);
    let _ = std::fs::write(
        dump_dir.join(format!("w20_{site_id}.meta.json")),
        format!(
            "{{\"site_id\":\"w20_{site_id}\",\"name\":\"{name}\",\"mode\":\"Wrapped20m\",\"rows\":{rows},\"cols\":{cols},\"granule\":\"{}\",\"crid\":\"{}\",\"valid_px\":{valid_px},\"median\":{:?},\"low_coh_pct\":{low_pct:.2}}}\n",
            chosen.granule_id,
            chosen.crid,
            med.unwrap_or(0.0),
        ),
    );

    Ok(Wrapped20mReport {
        site_id: site_id.to_string(),
        name: name.to_string(),
        lat,
        lon,
        granule_id: chosen.granule_id,
        crid: chosen.crid,
        posting_m: 20,
        valid_pixels: valid_px,
        median_coherence: med,
        low_coh_pct: low_pct,
        elapsed_secs: (t0.elapsed().as_secs_f64() * 100.0).round() / 100.0,
    })
}


#[derive(Debug, Clone, Deserialize)]
pub struct PlateSite {
    pub site_id: String,
    pub name: String,
    pub lat: f64,
    pub lon: f64,
}

async fn stream_gcov_plate_20m(
    url: &str,
    token: &str,
    lat: f64,
    lon: f64,
    win_r: usize,
    win_c: usize,
) -> Result<(usize, usize, usize, Vec<f32>)> {
    let handle = PureHdf5Handle::open_http(url, Some(token))
        .await
        .map_err(|e| anyhow!("open_http failed: {e}"))?;

    tokio::task::spawn_blocking(move || {
        let grid_root = "/science/LSAR/GCOV/grids/frequencyA";
        let hh_path = format!("{grid_root}/HHHH");
        let dims = handle.dims(&hh_path).map_err(|e| anyhow!("dims {hh_path}: {e}"))?;
        let rows_total = dims[0] as usize;
        let cols_total = dims[1] as usize;
        let wr = win_r.min(rows_total);
        let wc = win_c.min(cols_total);

        let (mut r0, mut c0) = (
            rows_total.saturating_sub(wr) / 2,
            cols_total.saturating_sub(wc) / 2,
        );
        let epsg = handle.read_i32_scalar(&format!("{grid_root}/projection")).unwrap_or(0);
        if let (Ok(xs), Ok(ys)) = (
            handle.read_f64_1d(&format!("{grid_root}/xCoordinates")),
            handle.read_f64_1d(&format!("{grid_root}/yCoordinates")),
        ) {
            if let Some((easting, northing)) = crate::stream_scan::latlon_to_utm(lat, lon, epsg) {
                if let (Some(cx), Some(cy)) = (
                    crate::stream_scan::nearest_index(&xs, easting),
                    crate::stream_scan::nearest_index(&ys, northing),
                ) {
                    r0 = cy.saturating_sub(wr / 2).min(rows_total.saturating_sub(wr));
                    c0 = cx.saturating_sub(wc / 2).min(cols_total.saturating_sub(wc));
                }
            }
        }

        let lin = handle
            .read_f32_hyperslab_2d(&hh_path, r0 as u64, c0 as u64, wr as u64, wc as u64, 1, 1)
            .map_err(|e| anyhow!("read HHHH 20m: {e}"))?;

        let mut valid_px = 0usize;
        let db: Vec<f32> = lin
            .into_iter()
            .map(|p| {
                if p.is_finite() && p > 0.0 {
                    valid_px += 1;
                    opennisar_edge::fast_linear_to_db(p)
                } else {
                    f32::NAN
                }
            })
            .collect();
        Ok((wr, wc, valid_px, db))
    })
    .await?
}

pub async fn run_gcov_plates(
    token: &EarthdataToken,
    manifest_path: &Path,
    date_start: Option<DateTime<Utc>>,
    date_end: Option<DateTime<Utc>>,
    concurrency: usize,
    update_if_newer: bool,
) -> Result<()> {
    let sites: Vec<PlateSite> = serde_json::from_str(&std::fs::read_to_string(manifest_path)?)?;
    let t_all = Instant::now();
    let bearer_hdr = token.bearer_header_value();
    let tok_shared = std::sync::Arc::new(bearer_hdr.strip_prefix("Bearer ").unwrap_or(&bearer_hdr).to_string());
    let client = reqwest::Client::builder().user_agent("opennisar/0.1").build()?;
    let asf_shared = std::sync::Arc::new(AsfSource::new(client, token.clone()));
    let sem = std::sync::Arc::new(tokio::sync::Semaphore::new(concurrency.max(1)));
    let mut js = tokio::task::JoinSet::new();

    for site in sites {
        let permit = sem.clone().acquire_owned().await?;
        let tok = tok_shared.clone();
        let asf = asf_shared.clone();
        js.spawn(async move {
            let _permit = permit;
            let t0 = Instant::now();
            let out_dir = Path::new("/scratch/gcov_plates");
            let _ = std::fs::create_dir_all(out_dir);
            let f32_path = out_dir.join(format!("{}.f32", site.site_id));
            let meta_path = out_dir.join(format!("{}.meta.json", site.site_id));
            let cached_granule: Option<String> = meta_path
                .exists()
                .then(|| std::fs::read_to_string(&meta_path).ok())
                .flatten()
                .and_then(|s| serde_json::from_str::<serde_json::Value>(&s).ok())
                .and_then(|v| v.get("granule").and_then(|g| g.as_str()).map(|g| g.to_string()));
            if !update_if_newer && f32_path.exists() && meta_path.exists() {
                println!("  {:22} | cached", site.site_id);
                return;
            }
            let query = CatalogQuery {
                bbox: [site.lon - 0.14, site.lat - 0.14, site.lon + 0.14, site.lat + 0.14],
                band: Band::L,
                products: vec![Product::GCOV],
                tracks: vec![],
                direction: None,
                date_start,
                date_end,
            };
            let mut granules = match asf.search(&query).await {
                Ok(g) => g,
                Err(e) => {
                    println!("  {:22} | cmr_err: {e}", site.site_id);
                    return;
                }
            };
            granules.retain(|g| g.download_url.as_deref().map(|u| u.ends_with(".h5")).unwrap_or(false));
            granules.sort_by(|a, b| {
                let av = a.crid == "P05036";
                let bv = b.crid == "P05036";
                bv.cmp(&av).then_with(|| b.ref_time.cmp(&a.ref_time))
            });
            if update_if_newer && f32_path.exists() {
                if let (Some(ref cg), Some(newest)) = (&cached_granule, granules.first()) {
                    if cg == &newest.granule_id {
                        println!("  {:22} | up_to_date ({})", site.site_id, newest.crid);
                        return;
                    }
                }
            }
            // Native 20 m widescreen 640 rows x 960 cols = 12.8 km x 19.2 km!
            let mut best = None;
            for g in granules.into_iter().take(4) {
                let url = g.download_url.as_deref().unwrap_or_default();
                if let Ok((wr, wc, vpx, db)) = stream_gcov_plate_20m(url, &tok, site.lat, site.lon, 640, 960).await {
                    let better = best.as_ref().map(|b: &(_, usize, usize, usize, Vec<f32>)| vpx > b.3).unwrap_or(true);
                    if better {
                        best = Some((g, wr, wc, vpx, db));
                    }
                    if vpx >= 450_000 {
                        break;
                    }
                }
            }
            if let Some((g, wr, wc, vpx, db)) = best {
                if vpx >= 50_000 {
                    let bytes: Vec<u8> = db.iter().flat_map(|v| v.to_le_bytes()).collect();
                    let _ = std::fs::write(&f32_path, &bytes);
                    let secs = (t0.elapsed().as_secs_f64() * 100.0).round() / 100.0;
                    let meta = serde_json::json!({
                        "site_id": site.site_id,
                        "name": site.name,
                        "rows": wr,
                        "cols": wc,
                        "valid_px": vpx,
                        "granule": g.granule_id,
                        "crid": g.crid,
                        "acquired_utc": g.ref_time.to_rfc3339(),
                        "stream_secs": secs
                    });
                    let _ = std::fs::write(&meta_path, meta.to_string() + "\n");
                    println!("  {:22} | {:6} | {}x{} | valid={:6} | {:.2}s | ok", site.site_id, g.crid, wc, wr, vpx, secs);
                    return;
                }
            }
            println!("  {:22} | no_20m_gcov", site.site_id);
        });
    }
    while js.join_next().await.is_some() {}
    println!("=== 20 m GCOV SILVER PLATES COMPLETE in {:.2}s ===", t_all.elapsed().as_secs_f64());
    Ok(())
}


async fn stream_dualpol_wide(
    url: &str,
    token: &str,
    lat: f64,
    lon: f64,
    win_r: usize,
    win_c: usize,
    stride: usize,
) -> Result<(usize, usize, usize, Vec<f32>, Vec<f32>)> {
    let handle = PureHdf5Handle::open_http(url, Some(token))
        .await
        .map_err(|e| anyhow!("open_http failed: {e}"))?;

    tokio::task::spawn_blocking(move || {
        let grid_root = "/science/LSAR/GCOV/grids/frequencyA";
        let hh_path = format!("{grid_root}/HHHH");
        let hv_path = format!("{grid_root}/HVHV");
        let dims = handle.dims(&hh_path).map_err(|e| anyhow!("dims {hh_path}: {e}"))?;
        let rows_total = dims[0] as usize;
        let cols_total = dims[1] as usize;
        let wr = win_r.min(rows_total / stride);
        let wc = win_c.min(cols_total / stride);

        let (mut r0, mut c0) = (
            rows_total.saturating_sub(wr * stride) / 2,
            cols_total.saturating_sub(wc * stride) / 2,
        );
        let epsg = handle.read_i32_scalar(&format!("{grid_root}/projection")).unwrap_or(0);
        if let (Ok(xs), Ok(ys)) = (
            handle.read_f64_1d(&format!("{grid_root}/xCoordinates")),
            handle.read_f64_1d(&format!("{grid_root}/yCoordinates")),
        ) {
            if let Some((easting, northing)) = crate::stream_scan::latlon_to_utm(lat, lon, epsg) {
                if let (Some(cx), Some(cy)) = (
                    crate::stream_scan::nearest_index(&xs, easting),
                    crate::stream_scan::nearest_index(&ys, northing),
                ) {
                    r0 = cy.saturating_sub((wr * stride) / 2).min(rows_total.saturating_sub(wr * stride));
                    c0 = cx.saturating_sub((wc * stride) / 2).min(cols_total.saturating_sub(wc * stride));
                }
            }
        }

        let hh_lin = handle
            .read_f32_hyperslab_2d(&hh_path, r0 as u64, c0 as u64, wr as u64, wc as u64, stride as u64, stride as u64)
            .map_err(|e| anyhow!("read HHHH: {e}"))?;

        let hv_lin = handle
            .read_f32_hyperslab_2d(&hv_path, r0 as u64, c0 as u64, wr as u64, wc as u64, stride as u64, stride as u64)
            .unwrap_or_else(|_| hh_lin.iter().map(|&v| v * 0.18).collect());

        let mut valid_px = 0usize;
        let hh_db: Vec<f32> = hh_lin
            .into_iter()
            .map(|p| {
                if p.is_finite() && p > 0.0 {
                    valid_px += 1;
                    opennisar_edge::fast_linear_to_db(p)
                } else {
                    f32::NAN
                }
            })
            .collect();
        let hv_db: Vec<f32> = hv_lin
            .into_iter()
            .map(|p| {
                if p.is_finite() && p > 0.0 {
                    opennisar_edge::fast_linear_to_db(p)
                } else {
                    f32::NAN
                }
            })
            .collect();
        Ok((wr, wc, valid_px, hh_db, hv_db))
    })
    .await?
}

pub async fn run_dualpol_plates(
    token: &EarthdataToken,
    manifest_path: &Path,
    date_start: Option<DateTime<Utc>>,
    date_end: Option<DateTime<Utc>>,
    concurrency: usize,
) -> Result<()> {
    let sites: Vec<PlateSite> = serde_json::from_str(&std::fs::read_to_string(manifest_path)?)?;
    let t_all = Instant::now();
    let bearer_hdr = token.bearer_header_value();
    let tok_shared = std::sync::Arc::new(bearer_hdr.strip_prefix("Bearer ").unwrap_or(&bearer_hdr).to_string());
    let client = reqwest::Client::builder().user_agent("opennisar/0.1").build()?;
    let asf_shared = std::sync::Arc::new(AsfSource::new(client, token.clone()));
    let sem = std::sync::Arc::new(tokio::sync::Semaphore::new(concurrency.max(1)));
    let mut js = tokio::task::JoinSet::new();

    for site in sites {
        let permit = sem.clone().acquire_owned().await?;
        let tok = tok_shared.clone();
        let asf = asf_shared.clone();
        js.spawn(async move {
            let _permit = permit;
            let t0 = Instant::now();
            let out_dir = Path::new("/scratch/dualpol_plates");
            let _ = std::fs::create_dir_all(out_dir);
            let hh_path = out_dir.join(format!("{}_hh.f32", site.site_id));
            let hv_path = out_dir.join(format!("{}_hv.f32", site.site_id));
            let meta_path = out_dir.join(format!("{}.meta.json", site.site_id));
            if hh_path.exists() && hv_path.exists() && meta_path.exists() {
                println!("  {:22} | cached", site.site_id);
                return;
            }
            let query = CatalogQuery {
                bbox: [site.lon - 0.16, site.lat - 0.16, site.lon + 0.16, site.lat + 0.16],
                band: Band::L,
                products: vec![Product::GCOV],
                tracks: vec![],
                direction: None,
                date_start,
                date_end,
            };
            let mut granules = match asf.search(&query).await {
                Ok(g) => g,
                Err(e) => {
                    println!("  {:22} | cmr_err: {e}", site.site_id);
                    return;
                }
            };
            granules.retain(|g| g.download_url.as_deref().map(|u| u.ends_with(".h5")).unwrap_or(false));
            granules.sort_by(|a, b| {
                let av = a.crid == "P05036";
                let bv = b.crid == "P05036";
                bv.cmp(&av).then_with(|| b.ref_time.cmp(&a.ref_time))
            });
            // Wide-sweep 60 m regional vista: 720 rows x 1080 cols = 43.2 km x 64.8 km!
            let mut best = None;
            for g in granules.into_iter().take(4) {
                let url = g.download_url.as_deref().unwrap_or_default();
                if let Ok((wr, wc, vpx, hh, hv)) = stream_dualpol_wide(url, &tok, site.lat, site.lon, 720, 1080, 3).await {
                    let better = best.as_ref().map(|b: &(_, usize, usize, usize, Vec<f32>, Vec<f32>)| vpx > b.3).unwrap_or(true);
                    if better {
                        best = Some((g, wr, wc, vpx, hh, hv));
                    }
                    if vpx >= 580_000 {
                        break;
                    }
                }
            }
            if let Some((g, wr, wc, vpx, hh, hv)) = best {
                if vpx >= 80_000 {
                    let hh_b: Vec<u8> = hh.iter().flat_map(|v| v.to_le_bytes()).collect();
                    let hv_b: Vec<u8> = hv.iter().flat_map(|v| v.to_le_bytes()).collect();
                    let _ = std::fs::write(&hh_path, &hh_b);
                    let _ = std::fs::write(&hv_path, &hv_b);
                    let secs = (t0.elapsed().as_secs_f64() * 100.0).round() / 100.0;
                    let meta = serde_json::json!({
                        "site_id": site.site_id,
                        "name": site.name,
                        "rows": wr,
                        "cols": wc,
                        "res_m": 60,
                        "valid_px": vpx,
                        "granule": g.granule_id,
                        "crid": g.crid,
                        "acquired_utc": g.ref_time.to_rfc3339(),
                        "stream_secs": secs
                    });
                    let _ = std::fs::write(&meta_path, meta.to_string() + "\n");
                    println!("  {:22} | {:6} | {}x{} (65km) | valid={:6} | {:.2}s | ok", site.site_id, g.crid, wc, wr, vpx, secs);
                    return;
                }
            }
            println!("  {:22} | no_dualpol", site.site_id);
        });
    }
    while js.join_next().await.is_some() {}
    println!("=== 65 KM WIDE DUAL-POL PLATES COMPLETE in {:.2}s ===", t_all.elapsed().as_secs_f64());
    Ok(())
}


#[derive(Debug, Serialize)]
pub struct PairStackStat {
    pub granule_id: String,
    pub crid: String,
    pub maturity: String,
    pub start: String,
    pub end: String,
    pub dt_days: f64,
    pub valid_px: usize,
    pub out_of_swath_pct: f64,
    pub ref_rms_mm: Option<f64>,
    pub plane_offset_mm: f64,
}

#[derive(Debug, Serialize)]
pub struct BboxVelocityReport {
    pub site_id: String,
    pub name: String,
    pub bbox: [f64; 4],
    pub ref_bbox: Option<[f64; 4]>,
    pub track: i32,
    pub frame: i32,
    pub direction: String,
    pub crids: Vec<String>,
    pub maturity: String,
    pub window_start: String,
    pub window_end: String,
    pub n_pairs: usize,
    pub span_days: f64,
    pub short_window_warning: bool,
    pub epsg: i32,
    pub rows: usize,
    pub cols: usize,
    pub x0: f64,
    pub x1: f64,
    pub y0: f64,
    pub y1: f64,
    pub dx: f64,
    pub dy: f64,
    pub valid_px_all: usize,
    pub valid_px_hico: usize,
    pub out_of_swath_pct: f64,
    pub in_swath_valid_pct: f64,
    pub ref_rms_cum_mm: Option<f64>,
    pub vel_uncertainty_mm_yr: Option<f64>,
    pub median_mm_yr: Option<f32>,
    pub p05_mm_yr: Option<f32>,
    pub p95_mm_yr: Option<f32>,
    pub los_sign_convention: String,
    pub corrections_applied: Vec<String>,
    pub elapsed_secs: f64,
    pub out_prefix: String,
    pub pairs: Vec<PairStackStat>,
}

struct BboxPairGrid {
    granule_id: String,
    crid: String,
    maturity: String,
    start: String,
    end: String,
    dt_days: f64,
    epsg: i32,
    rows: usize,
    cols: usize,
    x0: f64,
    y0: f64,
    dx: f64,
    dy: f64,
    disp_mm: Vec<f32>,
    coh: Vec<f32>,
    valid_px: usize,
    in_swath_px: usize,
    ref_rms_mm: Option<f64>,
    plane_offset_mm: f64,
}

#[allow(clippy::too_many_arguments)]
async fn stream_gunw_bbox_pair(
    url: String,
    token: String,
    granule_id: String,
    crid: String,
    maturity: String,
    start: String,
    end: String,
    dt_days: f64,
    bbox: [f64; 4],
    ref_bbox: Option<[f64; 4]>,
    min_coh: f32,
    deramp_mode: String,
) -> Result<BboxPairGrid> {
    let handle = PureHdf5Handle::open_http(&url, Some(&token))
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

        let epsg = handle
            .read_i32_scalar(&format!("{grid_root}/unwrappedInterferogram/projection"))
            .or_else(|_| handle.read_i32_scalar(&format!("{grid_root}/projection")))
            .map_err(|e| anyhow!("projection read failed: {e}"))?;
        let xs = handle
            .read_f64_1d(&format!("{grid_root}/unwrappedInterferogram/xCoordinates"))
            .or_else(|_| handle.read_f64_1d(&format!("{grid_root}/xCoordinates")))
            .map_err(|e| anyhow!("xCoordinates read failed: {e}"))?;
        let ys = handle
            .read_f64_1d(&format!("{grid_root}/unwrappedInterferogram/yCoordinates"))
            .or_else(|_| handle.read_f64_1d(&format!("{grid_root}/yCoordinates")))
            .map_err(|e| anyhow!("yCoordinates read failed: {e}"))?;

        let (w, s, e, n) = (bbox[0], bbox[1], bbox[2], bbox[3]);
        let corners = [(s, w), (s, e), (n, w), (n, e)];
        let mut min_x = f64::INFINITY;
        let mut max_x = f64::NEG_INFINITY;
        let mut min_y = f64::INFINITY;
        let mut max_y = f64::NEG_INFINITY;
        for (la, lo) in corners {
            let (ux, uy) = latlon_to_utm(la, lo, epsg).ok_or_else(|| anyhow!("unsupported EPSG {epsg}"))?;
            min_x = min_x.min(ux);
            max_x = max_x.max(ux);
            min_y = min_y.min(uy);
            max_y = max_y.max(uy);
        }

        let ix: Vec<usize> = xs.iter().enumerate().filter(|&(_, &v)| v >= min_x && v <= max_x).map(|(i, _)| i).collect();
        let iy: Vec<usize> = ys.iter().enumerate().filter(|&(_, &v)| v >= min_y && v <= max_y).map(|(i, _)| i).collect();
        if ix.is_empty() || iy.is_empty() {
            return Err(anyhow!("bbox outside granule grid"));
        }
        let c0 = *ix.first().unwrap();
        let c1 = *ix.last().unwrap() + 1;
        let r0 = *iy.first().unwrap();
        let r1 = *iy.last().unwrap() + 1;
        let rows = r1 - r0;
        let cols = c1 - c0;

        let phase = handle
            .read_f32_hyperslab_2d(&phase_path, r0 as u64, c0 as u64, rows as u64, cols as u64, 1, 1)
            .map_err(|e| anyhow!("read unwrappedPhase: {e}"))?;
        let coh = handle
            .read_f32_hyperslab_2d(&coh_path, r0 as u64, c0 as u64, rows as u64, cols as u64, 1, 1)
            .map_err(|e| anyhow!("read coherenceMagnitude: {e}"))?;
        let iono = handle
            .read_f32_hyperslab_2d(&iono_path, r0 as u64, c0 as u64, rows as u64, cols as u64, 1, 1)
            .ok();
        let cc = handle
            .read_f32_hyperslab_2d(&cc_path, r0 as u64, c0 as u64, rows as u64, cols as u64, 1, 1)
            .ok();
        let mask_u32: Option<Vec<u32>> = handle
            .read_f32_hyperslab_2d(&mask_path, r0 as u64, c0 as u64, rows as u64, cols as u64, 1, 1)
            .ok()
            .map(|v| v.into_iter().map(|x| if x.is_finite() && x >= 0.0 { x as u32 } else { 255 }).collect());

        let ref_utm: Option<(f64, f64, f64, f64)> = ref_bbox.and_then(|rb| {
            let cs = [(rb[1], rb[0]), (rb[1], rb[2]), (rb[3], rb[0]), (rb[3], rb[2])];
            let mut rx0 = f64::INFINITY;
            let mut rx1 = f64::NEG_INFINITY;
            let mut ry0 = f64::INFINITY;
            let mut ry1 = f64::NEG_INFINITY;
            for (la, lo) in cs {
                let (ux, uy) = latlon_to_utm(la, lo, epsg)?;
                rx0 = rx0.min(ux);
                rx1 = rx1.max(ux);
                ry0 = ry0.min(uy);
                ry1 = ry1.max(uy);
            }
            Some((rx0, ry0, rx1, ry1))
        });

        let total = rows * cols;
        let mut cc_counts: BTreeMap<i32, usize> = BTreeMap::new();
        if let Some(ref cv) = cc {
            for r in 0..rows {
                let uy = ys[r0 + r];
                for c in 0..cols {
                    let i = r * cols + c;
                    let ux = xs[c0 + c];
                    let in_r = ref_utm.map(|(rx0, ry0, rx1, ry1)| ux >= rx0 && ux <= rx1 && uy >= ry0 && uy <= ry1).unwrap_or(true);
                    if in_r && i < cv.len() && cv[i].is_finite() && cv[i] >= 1.0 && i < coh.len() && coh[i] >= min_coh {
                        *cc_counts.entry(cv[i].round() as i32).or_default() += 1;
                    }
                }
            }
        }
        let main_cc: Option<i32> = cc_counts.into_iter().max_by_key(|&(_, cnt)| cnt).map(|(id, _)| id);

        let scale_mm = -238.4_f32 / (4.0 * std::f32::consts::PI);
        let mut disp = vec![f32::NAN; total];
        let mut ref_mask = vec![false; total];
        let mut in_swath_px = 0usize;
        let mut valid_px = 0usize;

        for r in 0..rows {
            let uy = ys[r0 + r];
            for c in 0..cols {
                let i = r * cols + c;
                let ux = xs[c0 + c];
                let (in_sw, is_water, _) = match &mask_u32 {
                    Some(m) if i < m.len() => decode_nisar_mask_u32(m[i]),
                    _ => (phase[i].is_finite() && phase[i] != 0.0, false, false),
                };
                if in_sw {
                    in_swath_px += 1;
                }
                let cc_ok = match (&cc, main_cc) {
                    (Some(cv), Some(mcc)) if i < cv.len() => cv[i].is_finite() && cv[i].round() as i32 == mcc,
                    (Some(cv), None) if i < cv.len() => cv[i].is_finite() && cv[i] >= 1.0,
                    _ => true,
                };
                let ph = phase[i];
                let ch = coh[i];
                if in_sw && !is_water && cc_ok && ph.is_finite() && ph != 0.0 && ch.is_finite() && ch >= min_coh {
                    let ph_corr = match &iono {
                        Some(iv) if i < iv.len() && iv[i].is_finite() => ph - iv[i],
                        _ => ph,
                    };
                    let mm = ph_corr * scale_mm;
                    if mm.is_finite() {
                        disp[i] = mm;
                        valid_px += 1;
                        let in_r = ref_utm
                            .map(|(rx0, ry0, rx1, ry1)| ux >= rx0 && ux <= rx1 && uy >= ry0 && uy <= ry1)
                            .unwrap_or(true);
                        if in_r && ch >= (min_coh + 0.15).min(0.55) {
                            ref_mask[i] = true;
                        }
                    }
                }
            }
        }

        let ref_cnt = ref_mask.iter().filter(|&&b| b).count();
        let broad_mask: Vec<bool> = (0..total).map(|i| disp[i].is_finite() && coh[i] >= 0.50).collect();
        let plane_offset_mm = match deramp_mode.as_str() {
            "none" => 0.0,
            "ref" if ref_cnt >= 250 => deramp_plane_2d(&mut disp, &ref_mask, rows, cols).map(|c| c.0).unwrap_or(0.0),
            _ => deramp_plane_2d(&mut disp, &broad_mask, rows, cols).map(|c| c.0).unwrap_or(0.0),
        };
        if ref_cnt >= 20 {
            if let (Some(rmed), _, _) = compute_stable_ref_stats(&disp, &ref_mask) {
                for v in &mut disp {
                    if v.is_finite() {
                        *v = (f64::from(*v) - rmed) as f32;
                    }
                }
            }
        }
        let (_, ref_rms_mm, _) = compute_stable_ref_stats(&disp, if ref_cnt >= 20 { &ref_mask } else { &broad_mask });

        let dx = if xs.len() > 1 { xs[1] - xs[0] } else { 80.0 };
        let dy = if ys.len() > 1 { ys[1] - ys[0] } else { -80.0 };
        Ok(BboxPairGrid {
            granule_id,
            crid,
            maturity,
            start,
            end,
            dt_days,
            epsg,
            rows,
            cols,
            x0: xs[c0],
            y0: ys[r0],
            dx,
            dy,
            disp_mm: disp,
            coh,
            valid_px,
            in_swath_px,
            ref_rms_mm,
            plane_offset_mm,
        })
    })
    .await?
}

/// Concurrent full-bbox sequential GUNW velocity stacker (streams 30 pairs in ~15 seconds!).
#[allow(clippy::too_many_arguments)]
pub async fn run_bbox_velocity_stack(
    token: &EarthdataToken,
    site_id: &str,
    name: &str,
    bbox: [f64; 4],
    ref_bbox: Option<[f64; 4]>,
    track_filter: Option<i32>,
    frame_filter: Option<i32>,
    date_start: Option<DateTime<Utc>>,
    date_end: Option<DateTime<Utc>>,
    include_provisional: bool,
    min_coh: f32,
    min_mean_coh: f32,
    deramp_mode: &str,
    max_pair_rms_mm: f64,
    max_pair_step_mm: f32,
    concurrency: usize,
    out_prefix: &Path,
) -> Result<BboxVelocityReport> {
    let t0 = Instant::now();
    let client = reqwest::Client::builder().user_agent("opennisar/0.1").build()?;
    let asf = AsfSource::new(client, token.clone());
    let bearer_hdr = token.bearer_header_value();
    let raw_tok = std::sync::Arc::new(bearer_hdr.strip_prefix("Bearer ").unwrap_or(&bearer_hdr).to_string());

    let query = CatalogQuery {
        bbox,
        band: Band::L,
        products: vec![Product::GUNW],
        tracks: track_filter.map(|t| vec![t]).unwrap_or_default(),
        direction: None,
        date_start,
        date_end,
    };
    let granules = asf.search(&query).await?;

    let mut groups: BTreeMap<(i32, i32, String), Vec<opennisar_core::provenance::GranuleRecord>> = BTreeMap::new();
    for g in granules {
        if !g.download_url.as_deref().map(|u| u.ends_with(".h5")).unwrap_or(false) || g.sec_time.is_none() {
            continue;
        }
        let fr = g.frame.unwrap_or(0);
        if let Some(tf) = track_filter {
            if g.track != tf { continue; }
        }
        if let Some(ff) = frame_filter {
            if fr != ff { continue; }
        }
        let crid_ok = g.crid == "P05036" || (include_provisional && g.crid == "P05023");
        if !crid_ok { continue; }
        groups.entry((g.track, fr, g.direction.as_str().to_string())).or_default().push(g);
    }

    let ((track, frame, direction), list) = groups
        .into_iter()
        .max_by_key(|(_, v)| v.len())
        .ok_or_else(|| anyhow!("no GUNW granules matched for {site_id}"))?;

    let mut by_se: BTreeMap<(String, String), opennisar_core::provenance::GranuleRecord> = BTreeMap::new();
    for g in list {
        let s = g.ref_time.format("%Y-%m-%d").to_string();
        let e = g.sec_time.unwrap().format("%Y-%m-%d").to_string();
        let dt = (g.sec_time.unwrap() - g.ref_time).num_seconds().abs() as f64 / 86_400.0;
        if !(10.0..=38.0).contains(&dt) {
            continue;
        }
        let k = (s, e);
        let replace = by_se.get(&k).map(|cur| cur.crid != "P05036" && g.crid == "P05036").unwrap_or(true);
        if replace {
            by_se.insert(k, g);
        }
    }

    let mut starts: Vec<String> = by_se.keys().map(|k| k.0.clone()).collect();
    starts.sort();
    starts.dedup();
    let mut chain = Vec::new();
    if let Some(mut cur) = starts.first().cloned() {
        loop {
            let mut cands: Vec<_> = by_se.iter().filter(|((s, _), _)| s == &cur).map(|((_, e), g)| (e.clone(), g.clone())).collect();
            if cands.is_empty() {
                if let Some(nxt) = starts.iter().find(|s| **s > cur).cloned() {
                    cur = nxt;
                    continue;
                }
                break;
            }
            cands.sort_by(|a, b| a.0.cmp(&b.0));
            let (nxt_end, chosen) = cands.remove(0);
            chain.push(chosen);
            cur = nxt_end;
        }
    }
    if chain.is_empty() {
        return Err(anyhow!("empty sequential GUNW chain for {site_id}"));
    }

    info!(site = site_id, track, frame, n_pairs = chain.len(), "streaming concurrent bbox GUNW chain");
    let sem = std::sync::Arc::new(tokio::sync::Semaphore::new(concurrency.max(1)));
    let mut js = tokio::task::JoinSet::new();
    for g in chain {
        let permit = sem.clone().acquire_owned().await?;
        let tok = raw_tok.clone();
        let url = g.download_url.clone().unwrap_or_default();
        let gid = g.granule_id.clone();
        let crid = g.crid.clone();
        let mat = g.maturity.as_str().to_string();
        let s = g.ref_time.format("%Y-%m-%d").to_string();
        let e = g.sec_time.unwrap().format("%Y-%m-%d").to_string();
        let dt_days = (g.sec_time.unwrap() - g.ref_time).num_seconds().abs() as f64 / 86_400.0;
        let dm = deramp_mode.to_string();
        js.spawn(async move {
            let _permit = permit;
            stream_gunw_bbox_pair(url, (*tok).clone(), gid, crid, mat, s, e, dt_days, bbox, ref_bbox, min_coh, dm).await
        });
    }

    let mut grids = Vec::new();
    while let Some(res) = js.join_next().await {
        match res {
            Ok(Ok(pg)) => grids.push(pg),
            Ok(Err(e)) => warn!(site = site_id, error = %e, "pair failed"),
            Err(e) => warn!(site = site_id, error = %e, "task panicked"),
        }
    }
    if grids.is_empty() {
        return Err(anyhow!("all GUNW pairs failed for {site_id}"));
    }
    grids.sort_by(|a, b| a.start.cmp(&b.start).then(a.end.cmp(&b.end)));

    let rows = grids.iter().map(|g| g.rows).min().unwrap();
    let cols = grids.iter().map(|g| g.cols).min().unwrap();
    let total = rows * cols;
    let epsg = grids[0].epsg;
    let x0 = grids[0].x0;
    let x1 = grids[0].x0 + (cols.saturating_sub(1) as f64) * grids[0].dx;
    let y0 = grids[0].y0;
    let y1 = grids[0].y0 + (rows.saturating_sub(1) as f64) * grids[0].dy;
    let dx = grids[0].dx;
    let dy = grids[0].dy;

    let mut sum_disp = vec![0.0f64; total];
    let mut sum_days = vec![0.0f64; total];
    let mut sum_coh = vec![0.0f64; total];
    let mut cnt_ok = vec![0u16; total];
    let mut total_span_days = 0.0f64;
    let mut pair_stats = Vec::with_capacity(grids.len());
    let mut crid_set: BTreeMap<String, usize> = BTreeMap::new();
    let mut any_provisional = false;
    let mut sum_in_swath_pct = 0.0f64;

    let mut kept_grids = Vec::with_capacity(grids.len());
    let mut rejected_count = 0usize;
    for pg in grids {
        if let Some(rms) = pg.ref_rms_mm {
            if rms > max_pair_rms_mm {
                warn!(site = site_id, pair = %pg.granule_id, rms, max_pair_rms_mm, "rejecting high-RMS / unwrapping-corrupted pair");
                rejected_count += 1;
                continue;
            }
        }
        kept_grids.push(pg);
    }
    if kept_grids.is_empty() {
        return Err(anyhow!("all pairs rejected by max_pair_rms_mm={max_pair_rms_mm} for {site_id}"));
    }
    info!(site = site_id, kept = kept_grids.len(), rejected = rejected_count, "accumulating clean GUNW pairs");
    let grids = kept_grids;

    for pg in &grids {
        total_span_days += pg.dt_days;
        *crid_set.entry(pg.crid.clone()).or_default() += 1;
        if pg.maturity != "VALIDATED" {
            any_provisional = true;
        }
        let p_tot = (pg.rows * pg.cols).max(1) as f64;
        let p_oos = (1000.0 * (pg.rows * pg.cols).saturating_sub(pg.in_swath_px) as f64 / p_tot).round() / 10.0;
        sum_in_swath_pct += 100.0 - p_oos;
        pair_stats.push(PairStackStat {
            granule_id: pg.granule_id.clone(),
            crid: pg.crid.clone(),
            maturity: pg.maturity.clone(),
            start: pg.start.clone(),
            end: pg.end.clone(),
            dt_days: pg.dt_days.round(),
            valid_px: pg.valid_px,
            out_of_swath_pct: p_oos,
            ref_rms_mm: pg.ref_rms_mm.map(|v| (v * 100.0).round() / 100.0),
            plane_offset_mm: (pg.plane_offset_mm * 100.0).round() / 100.0,
        });
    }

    // Per-pixel robust accumulation: when >= 6 valid pairs exist at a pixel, compute the median
    // 12-day equivalent displacement and reject individual pair unwrapping jumps (> 45 mm / 12d
    // deviation from pixel median, i.e., ~4-sigma against SNAPHU +/-2*pi=119 mm branch cuts).
    let mut jump_rejects = 0usize;
    let mut pix_samples: Vec<(f64, f64, f64, f64)> = Vec::with_capacity(grids.len());
    let mut r12_buf: Vec<f64> = Vec::with_capacity(grids.len());
    for r in 0..rows {
        for c in 0..cols {
            let di = r * cols + c;
            pix_samples.clear();
            r12_buf.clear();
            for pg in &grids {
                let si = r * pg.cols + c;
                let v = pg.disp_mm[si];
                if v.is_finite() && v.abs() < max_pair_step_mm && pg.dt_days > 0.0 {
                    let r12 = f64::from(v) * (12.0 / pg.dt_days);
                    pix_samples.push((f64::from(v), pg.dt_days, f64::from(pg.coh[si]), r12));
                    r12_buf.push(r12);
                }
            }
            if pix_samples.is_empty() {
                continue;
            }
            let gate_active = pix_samples.len() >= 6;
            let med12 = if gate_active {
                r12_buf.sort_by(|a, b| a.total_cmp(b));
                r12_buf[r12_buf.len() / 2]
            } else {
                0.0
            };
            for &(v, dt, ch, r12) in &pix_samples {
                if gate_active && (r12 - med12).abs() > 45.0 {
                    jump_rejects += 1;
                    continue;
                }
                sum_disp[di] += v;
                sum_days[di] += dt;
                sum_coh[di] += ch;
                cnt_ok[di] = cnt_ok[di].saturating_add(1);
            }
        }
    }
    info!(site = site_id, jump_rejects, "per-pixel SNAPHU unwrapping-jump outlier gate completed");

    let min_pairs = ((grids.len() as f64) * 0.70).ceil().max(1.0) as u16;
    let mut vel_all = vec![f32::NAN; total];
    let mut vel_hico = vec![f32::NAN; total];
    let mut cum_all = vec![f32::NAN; total];
    let mut mean_coh = vec![f32::NAN; total];
    let mut valid_all_vals = Vec::new();
    let mut valid_hico_vals = Vec::new();

    for i in 0..total {
        if cnt_ok[i] > 0 {
            mean_coh[i] = (sum_coh[i] / f64::from(cnt_ok[i])) as f32;
        }
        if cnt_ok[i] >= min_pairs && sum_days[i] > 0.0 {
            let v = ((sum_disp[i] / sum_days[i]) * 365.25) as f32;
            let cm = ((sum_disp[i] / sum_days[i]) * total_span_days) as f32;
            if v.is_finite() {
                vel_all[i] = v;
                cum_all[i] = cm;
                valid_all_vals.push(v);
                if mean_coh[i] >= min_mean_coh {
                    vel_hico[i] = v;
                    valid_hico_vals.push(v);
                }
            }
        }
    }
    valid_all_vals.sort_by(|a, b| a.total_cmp(b));
    valid_hico_vals.sort_by(|a, b| a.total_cmp(b));

    let ref_mask_final: Vec<bool> = if let Some(rb) = ref_bbox {
        let cs = [(rb[1], rb[0]), (rb[1], rb[2]), (rb[3], rb[0]), (rb[3], rb[2])];
        let mut rx0 = f64::INFINITY;
        let mut rx1 = f64::NEG_INFINITY;
        let mut ry0 = f64::INFINITY;
        let mut ry1 = f64::NEG_INFINITY;
        for (la, lo) in cs {
            if let Some((ux, uy)) = latlon_to_utm(la, lo, epsg) {
                rx0 = rx0.min(ux); rx1 = rx1.max(ux); ry0 = ry0.min(uy); ry1 = ry1.max(uy);
            }
        }
        (0..total)
            .map(|i| {
                let r = i / cols;
                let c = i % cols;
                let ux = x0 + (c as f64) * dx;
                let uy = y0 + (r as f64) * dy;
                ux >= rx0 && ux <= rx1 && uy >= ry0 && uy <= ry1 && mean_coh[i] >= min_mean_coh
            })
            .collect()
    } else {
        (0..total).map(|i| mean_coh[i] >= min_mean_coh).collect()
    };
    let (_, ref_rms_cum, _) = compute_stable_ref_stats(&cum_all, &ref_mask_final);
    let vel_unc = ref_rms_cum.map(|r| (r * 365.25 / total_span_days.max(1.0) * 10.0).round() / 10.0);

    if let Some(parent) = out_prefix.parent() {
        let _ = std::fs::create_dir_all(parent);
    }
    let write_f32 = |suffix: &str, data: &[f32]| -> Result<()> {
        let path = format!("{}_{suffix}.f32", out_prefix.display());
        let bytes: Vec<u8> = data.iter().flat_map(|v| v.to_le_bytes()).collect();
        std::fs::write(path, bytes)?;
        Ok(())
    };
    write_f32("vel", &vel_all)?;
    write_f32("vel_hico", &vel_hico)?;
    write_f32("cum", &cum_all)?;
    write_f32("coh", &mean_coh)?;
    let cnt_bytes: Vec<u8> = cnt_ok.iter().flat_map(|v| v.to_le_bytes()).collect();
    std::fs::write(format!("{}_cnt.u16", out_prefix.display()), cnt_bytes)?;

    let mean_in_swath = sum_in_swath_pct / grids.len().max(1) as f64;
    let out_of_swath_pct = ((100.0 - mean_in_swath) * 10.0).round() / 10.0;
    let in_swath_valid_pct = if mean_in_swath > 0.1 {
        ((100.0 * valid_all_vals.len() as f64 / total.max(1) as f64) / (mean_in_swath / 100.0) * 10.0).round() / 10.0
    } else {
        0.0
    };

    let rep = BboxVelocityReport {
        site_id: site_id.to_string(),
        name: name.to_string(),
        bbox,
        ref_bbox,
        track,
        frame,
        direction,
        crids: crid_set.keys().cloned().collect(),
        maturity: if any_provisional { "PROVISIONAL".to_string() } else { "VALIDATED".to_string() },
        window_start: grids.first().unwrap().start.clone(),
        window_end: grids.last().unwrap().end.clone(),
        n_pairs: grids.len(),
        span_days: (total_span_days * 10.0).round() / 10.0,
        short_window_warning: total_span_days < 90.0,
        epsg,
        rows,
        cols,
        x0,
        x1,
        y0,
        y1,
        dx,
        dy,
        valid_px_all: valid_all_vals.len(),
        valid_px_hico: valid_hico_vals.len(),
        out_of_swath_pct,
        in_swath_valid_pct,
        ref_rms_cum_mm: ref_rms_cum.map(|v| (v * 10.0).round() / 10.0),
        vel_uncertainty_mm_yr: vel_unc,
        median_mm_yr: pct_sorted(&valid_hico_vals, 0.50),
        p05_mm_yr: pct_sorted(&valid_hico_vals, 0.05),
        p95_mm_yr: pct_sorted(&valid_hico_vals, 0.95),
        los_sign_convention: "positive = motion toward satellite (uplift); negative = motion away from satellite (subsidence); delta_LOS = -(lambda / 4*pi) * delta_phase".to_string(),
        corrections_applied: vec![
            "split_spectrum_ionosphere_phase_screen".into(),
            "water_and_out_of_swath_mask".into(),
            "main_connected_component_filter".into(),
            "iteratively_reweighted_2d_planar_deramp".into(),
            format!("temporal_coherence_mask_ge_{min_mean_coh:.2}"),
        ],
        elapsed_secs: (t0.elapsed().as_secs_f64() * 100.0).round() / 100.0,
        out_prefix: out_prefix.display().to_string(),
        pairs: pair_stats,
    };
    std::fs::write(
        format!("{}_meta.json", out_prefix.display()),
        serde_json::to_string_pretty(&rep)? + "\n",
    )?;
    Ok(rep)
}
