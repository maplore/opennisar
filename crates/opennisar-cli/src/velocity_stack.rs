use anyhow::{anyhow, Result};
use chrono::{DateTime, Utc};
use opennisar_core::auth::EarthdataToken;
use opennisar_core::catalog::asf::AsfSource;
use opennisar_core::catalog::{CatalogQuery, SourceAdapter};
use opennisar_core::exclusion::ExclusionMask;
use opennisar_core::hdf5_pure::PureHdf5Handle;
use opennisar_core::provenance::{Band, Product};
use serde::Serialize;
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
        // Dereference each pass by its median so stacked passes share a zero-median reference frame
        valid.sort_by(|a, b| a.total_cmp(b));
        let med = pct_sorted(&valid, 0.50).unwrap_or(0.0);
        for v in &mut grid {
            if v.is_finite() {
                *v -= med;
            }
        }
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
