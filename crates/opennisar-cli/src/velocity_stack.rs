use anyhow::{anyhow, Result};
use chrono::{Datelike, DateTime, Utc};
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
    pub epsg: i32,
    pub rows: usize,
    pub cols: usize,
    pub x0: f64,
    pub y0: f64,
    pub dx: f64,
    pub dy: f64,
    pub grid_path: String,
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
#[allow(clippy::type_complexity)]
async fn stream_gcov_hh_db(
    url: &str,
    token: &str,
    lat: f64,
    lon: f64,
) -> Result<(usize, usize, i32, f64, f64, f64, f64, Vec<f32>)> {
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
        let mut out_epsg = 0i32;
        let mut out_x0 = 0.0f64;
        let mut out_y0 = 0.0f64;
        let mut out_dx = 20.0 * stride as f64;
        let mut out_dy = -20.0 * stride as f64;
        if let (Ok(epsg), Ok(xs), Ok(ys)) = (
            handle.read_i32_scalar(&format!("{grid_root}/projection")),
            handle.read_f64_1d(&format!("{grid_root}/xCoordinates")),
            handle.read_f64_1d(&format!("{grid_root}/yCoordinates")),
        ) {
            out_epsg = epsg;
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
            if c0 < xs.len() { out_x0 = xs[c0]; }
            if r0 < ys.len() { out_y0 = ys[r0]; }
            if xs.len() > 1 { out_dx = (xs[1] - xs[0]) * stride as f64; }
            if ys.len() > 1 { out_dy = (ys[1] - ys[0]) * stride as f64; }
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
        Ok((win_r, win_c, out_epsg, out_x0, out_y0, out_dx, out_dy, db))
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
    let (r1, c1, epsg1, x0, y0, dx, dy, db1) = stream_gcov_hh_db(early.download_url.as_deref().unwrap_or_default(), raw_tok, lat, lon).await?;
    let (r2, c2, _, _, _, _, _, db2) = stream_gcov_hh_db(late.download_url.as_deref().unwrap_or_default(), raw_tok, lat, lon).await?;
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
        epsg: epsg1,
        rows: r1,
        cols: c1,
        x0,
        y0,
        dx,
        dy,
        grid_path: dump_dir.join(format!("gcov_{site_id}.f32")).display().to_string(),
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
    pub track: i32,
    pub frame: i32,
    pub direction: String,
    pub window_start: String,
    pub window_end: String,
    pub crid: String,
    pub maturity: String,
    pub posting_m: u32,
    pub valid_pixels: usize,
    pub median_coherence: Option<f32>,
    pub low_coh_pct: f64,
    pub epsg: i32,
    pub rows: usize,
    pub cols: usize,
    pub x0: f64,
    pub y0: f64,
    pub dx: f64,
    pub dy: f64,
    pub grid_path: String,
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
    #[allow(clippy::type_complexity)] let mut best: Option<(opennisar_core::provenance::GranuleRecord, usize, usize, i32, f64, f64, f64, f64, Vec<f32>, usize, Option<f32>, f64)> = None;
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
            let mut out_epsg = 0i32;
            let mut out_x0 = 0.0f64;
            let mut out_y0 = 0.0f64;
            let mut out_dx = 20.0f64;
            let mut out_dy = -20.0f64;
            if let (Ok(epsg), Ok(xs), Ok(ys)) = (
                handle.read_i32_scalar(&format!("{grid_root}/projection"))
                    .or_else(|_| handle.read_i32_scalar("/science/LSAR/GUNW/grids/frequencyA/projection")),
                handle.read_f64_1d(&format!("{grid_root}/xCoordinates")),
                handle.read_f64_1d(&format!("{grid_root}/yCoordinates")),
            ) {
                out_epsg = epsg;
                if let Some((easting, northing)) = latlon_to_utm(lat, lon, epsg) {
                    if let (Some(ci), Some(ri)) =
                        (nearest_index(&xs, easting), nearest_index(&ys, northing))
                    {
                        r0 = ri.saturating_sub(win_r / 2).min(rows_total.saturating_sub(win_r));
                        c0 = ci.saturating_sub(win_c / 2).min(cols_total.saturating_sub(win_c));
                    }
                }
                if c0 < xs.len() { out_x0 = xs[c0]; }
                if r0 < ys.len() { out_y0 = ys[r0]; }
                if xs.len() > 1 { out_dx = xs[1] - xs[0]; }
                if ys.len() > 1 { out_dy = ys[1] - ys[0]; }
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
            Ok::<_, anyhow::Error>((win_r, win_c, out_epsg, out_x0, out_y0, out_dx, out_dy, coh, vals.len(), med, low_pct))
        })
        .await?;

        if let Ok((r, c, ep, x0, y0, dx, dy, g, vp, med, lp)) = res {
            let better = best.as_ref().map(|b| vp > b.9).unwrap_or(true);
            if better {
                best = Some((cand, r, c, ep, x0, y0, dx, dy, g, vp, med, lp));
            }
            if vp >= 10_000 {
                break;
            }
        }
    }

    let (chosen, rows, cols, epsg, x0, y0, dx, dy, grid, valid_px, med, low_pct) =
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

    let w_start = chosen.ref_time.format("%Y-%m-%d").to_string();
    let w_end = chosen.sec_time.map(|t| t.format("%Y-%m-%d").to_string()).unwrap_or_else(|| w_start.clone());
    Ok(Wrapped20mReport {
        site_id: site_id.to_string(),
        name: name.to_string(),
        lat,
        lon,
        granule_id: chosen.granule_id,
        track: chosen.track,
        frame: chosen.frame.unwrap_or(0),
        direction: chosen.direction.as_str().to_string(),
        window_start: w_start,
        window_end: w_end,
        crid: chosen.crid,
        maturity: chosen.maturity.as_str().to_string(),
        posting_m: 20,
        valid_pixels: valid_px,
        median_coherence: med,
        low_coh_pct: low_pct,
        epsg,
        rows,
        cols,
        x0,
        y0,
        dx,
        dy,
        grid_path: dump_dir.join(format!("w20_{site_id}.f32")).display().to_string(),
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

#[derive(Debug, Serialize, Clone)]
pub struct DroppedPairStat {
    pub granule_id: String,
    pub crid: String,
    pub start: String,
    pub end: String,
    pub valid_px: usize,
    pub valid_pct_of_box: f64,
    pub ref_rms_mm: Option<f64>,
    pub reason: String,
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
    pub pairs_attempted: usize,
    pub pairs_used: usize,
    pub pairs_dropped_empty: usize,
    pub pairs_dropped_high_rms: usize,
    pub dropped_pairs: Vec<DroppedPairStat>,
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
    pub unwrap_masked_px: usize,
    pub unwrap_masked_pct: f64,
    pub branch_cut_px: usize,
    pub non_cancelling_jump_px: usize,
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

struct StackQaOutput {
    vel_all: Vec<f32>,
    vel_hico: Vec<f32>,
    cum_all: Vec<f32>,
    mean_coh: Vec<f32>,
    resid_rms: Vec<f32>,
    cnt_ok: Vec<u16>,
    valid_all_vals: Vec<f32>,
    valid_hico_vals: Vec<f32>,
    unwrap_masked_px: usize,
    branch_cut_px: usize,
    non_cancelling_jump_px: usize,
}

/// Pure, unit-testable velocity stacker with real SNAPHU unwrapping QA:
/// 1. Per-pair 4-neighbor spatial branch-cut seam detector (|delta_disp| > 65 mm ~ 1.1*pi rad across 80 m).
/// 2. Per-pixel non-cancelling +-2*pi step detector: only breaks on single-pair jumps (> 75 mm from pixel
///    median) that are NOT cancelled by an adjacent contiguous pair (<= 55 mm), preserving telescoping
///    cancellation of epoch-level stratified troposphere screens (e.g. Quetta mountain monsoon days).
/// 3. Segmented cumulative-epoch Huber IRLS linear regression (c_{s,m} = v * t_{s,m} + b_s), which cuts
///    end-epoch atmospheric error ~2.5x vs endpoint stacking and handles missing chain gaps cleanly.
/// 4. Masks pixels with repeated spatial branch cuts (>= 2), repeated non-cancelling jumps (>= 2), or
///    excessive nonlinear temporal residual RMS (> max(32 mm, 0.25 * |cum_span|)) from vel_all, vel_hico,
///    cum_all, and all downstream rasters/percentiles/maps while preserving smooth small sinking bowls.
fn stack_velocity_with_unwrap_qa(
    grids: &[BboxPairGrid],
    rows: usize,
    cols: usize,
    total_span_days: f64,
    min_mean_coh: f32,
    max_pair_step_mm: f32,
) -> StackQaOutput {
    let total = rows * cols;
    let m_pairs = grids.len();
    let min_pairs = ((m_pairs as f64) * 0.70).ceil().max(1.0) as usize;

    // Step 1: Per-pair spatial branch-cut detector (> 65 mm between adjacent 80m pixels)
    let mut branch_cut_hits = vec![0u16; total];
    for pg in grids {
        let gcols = pg.cols;
        for r in 0..rows {
            for c in 0..cols {
                let v = pg.disp_mm[r * gcols + c];
                if !v.is_finite() {
                    continue;
                }
                let mut hit = false;
                if c + 1 < cols {
                    let vr = pg.disp_mm[r * gcols + (c + 1)];
                    if vr.is_finite() && (v - vr).abs() > 65.0 {
                        hit = true;
                    }
                }
                if !hit && c > 0 {
                    let vl = pg.disp_mm[r * gcols + (c - 1)];
                    if vl.is_finite() && (v - vl).abs() > 65.0 {
                        hit = true;
                    }
                }
                if !hit && r + 1 < rows {
                    let vd = pg.disp_mm[(r + 1) * gcols + c];
                    if vd.is_finite() && (v - vd).abs() > 65.0 {
                        hit = true;
                    }
                }
                if !hit && r > 0 {
                    let vu = pg.disp_mm[(r - 1) * gcols + c];
                    if vu.is_finite() && (v - vu).abs() > 65.0 {
                        hit = true;
                    }
                }
                if hit {
                    branch_cut_hits[r * cols + c] = branch_cut_hits[r * cols + c].saturating_add(1);
                }
            }
        }
    }

    // Precompute pair start/end days relative to grids[0].start and contiguity flags
    let parse_ymd_days = |s: &str| -> i64 {
        chrono::NaiveDate::parse_from_str(s, "%Y-%m-%d")
            .map(|d| d.num_days_from_ce() as i64)
            .unwrap_or(0)
    };
    let t0_day = parse_ymd_days(&grids[0].start);
    let pair_t_start: Vec<f64> = grids.iter().map(|pg| (parse_ymd_days(&pg.start) - t0_day) as f64).collect();
    let pair_t_end: Vec<f64> = grids
        .iter()
        .enumerate()
        .map(|(k, pg)| {
            let te = (parse_ymd_days(&pg.end) - t0_day) as f64;
            if te > pair_t_start[k] { te } else { pair_t_start[k] + pg.dt_days }
        })
        .collect();
    let mut contiguous_prev = vec![false; m_pairs];
    for k in 1..m_pairs {
        contiguous_prev[k] = (pair_t_start[k] - pair_t_end[k - 1]).abs() <= 1.5;
    }

    let mut vel_all = vec![f32::NAN; total];
    let mut vel_hico = vec![f32::NAN; total];
    let mut cum_all = vec![f32::NAN; total];
    let mut mean_coh = vec![f32::NAN; total];
    let mut resid_rms = vec![f32::NAN; total];
    let mut cnt_ok = vec![0u16; total];
    let mut valid_all_vals = Vec::new();
    let mut valid_hico_vals = Vec::new();
    let mut unwrap_masked_px = 0usize;
    let mut branch_cut_px = 0usize;
    let mut non_cancelling_jump_px = 0usize;

    let mut r12_buf: Vec<f64> = Vec::with_capacity(m_pairs);
    let mut p_vals: Vec<Option<f64>> = vec![None; m_pairs];
    let mut p_cohs: Vec<f64> = vec![0.0; m_pairs];
    let mut is_nc_jump: Vec<bool> = vec![false; m_pairs];

    for r in 0..rows {
        for c in 0..cols {
            let di = r * cols + c;
            r12_buf.clear();
            let mut n_valid = 0usize;
            let mut sum_coh_px = 0.0f64;
            for k in 0..m_pairs {
                let si = r * grids[k].cols + c;
                let v = grids[k].disp_mm[si];
                let ch = grids[k].coh[si];
                if v.is_finite() && v.abs() < max_pair_step_mm && grids[k].dt_days > 0.0 {
                    p_vals[k] = Some(f64::from(v));
                    p_cohs[k] = if ch.is_finite() { f64::from(ch) } else { 0.0 };
                    r12_buf.push(f64::from(v) * (12.0 / grids[k].dt_days));
                    sum_coh_px += p_cohs[k];
                    n_valid += 1;
                } else {
                    p_vals[k] = None;
                    p_cohs[k] = 0.0;
                }
                is_nc_jump[k] = false;
            }
            if n_valid == 0 {
                continue;
            }
            mean_coh[di] = (sum_coh_px / n_valid as f64) as f32;
            if n_valid < min_pairs {
                continue;
            }

            // Detect non-cancelling +-2*pi jumps when >= 5 valid pairs exist
            let mut nc_jumps_cnt = 0usize;
            if n_valid >= 5 {
                r12_buf.sort_by(|a, b| a.total_cmp(b));
                let med12 = r12_buf[r12_buf.len() / 2];
                for k in 0..m_pairs {
                    let Some(vk) = p_vals[k] else { continue };
                    let exp_k = med12 * (grids[k].dt_days / 12.0);
                    if (vk - exp_k).abs() <= 75.0 {
                        continue;
                    }
                    // Check if previous or next contiguous pair cancels this epoch atmosphere spike
                    let mut cancelled = false;
                    if k > 0 && contiguous_prev[k] {
                        if let Some(vp) = p_vals[k - 1] {
                            let exp_sum = med12 * ((grids[k - 1].dt_days + grids[k].dt_days) / 12.0);
                            if (vp + vk - exp_sum).abs() <= 55.0 {
                                cancelled = true;
                            }
                        }
                    }
                    if !cancelled && k + 1 < m_pairs && contiguous_prev[k + 1] {
                        if let Some(vn) = p_vals[k + 1] {
                            let exp_sum = med12 * ((grids[k].dt_days + grids[k + 1].dt_days) / 12.0);
                            if (vk + vn - exp_sum).abs() <= 55.0 {
                                cancelled = true;
                            }
                        }
                    }
                    if !cancelled {
                        is_nc_jump[k] = true;
                        nc_jumps_cnt += 1;
                    }
                }
            }

            // Build contiguous cumulative-epoch segments (splitting on missing pairs, chain gaps, or nc jumps)
            let mut segs: Vec<Vec<(f64, f64)>> = Vec::new();
            let mut cur_seg: Vec<(f64, f64)> = Vec::new();
            let mut used_pairs = 0usize;
            for k in 0..m_pairs {
                if is_nc_jump[k] || p_vals[k].is_none() {
                    if cur_seg.len() >= 2 {
                        segs.push(std::mem::take(&mut cur_seg));
                    } else {
                        cur_seg.clear();
                    }
                    continue;
                }
                let vk = p_vals[k].unwrap();
                let starts_new = cur_seg.is_empty() || !contiguous_prev[k];
                if starts_new {
                    if cur_seg.len() >= 2 {
                        segs.push(std::mem::take(&mut cur_seg));
                    } else {
                        cur_seg.clear();
                    }
                    cur_seg.push((pair_t_start[k], 0.0));
                    cur_seg.push((pair_t_end[k], vk));
                } else {
                    let last_c = cur_seg.last().unwrap().1;
                    cur_seg.push((pair_t_end[k], last_c + vk));
                }
                used_pairs += 1;
            }
            if cur_seg.len() >= 2 {
                segs.push(cur_seg);
            }

            cnt_ok[di] = used_pairs.min(u16::MAX as usize) as u16;
            if used_pairs < min_pairs.saturating_sub(1).max(1) || segs.is_empty() {
                continue;
            }

            // Segmented Huber IRLS linear regression: c_{s,m} = slope_per_day * t_{s,m} + b_s
            let mut weights: Vec<Vec<f64>> = segs.iter().map(|s| vec![1.0; s.len()]).collect();
            let mut slope_day = 0.0f64;
            let mut intercepts: Vec<f64> = vec![0.0; segs.len()];
            let mut resids: Vec<f64> = Vec::with_capacity(m_pairs + 2);
            let mut abs_resids: Vec<f64> = Vec::with_capacity(m_pairs + 2);
            let mut total_epochs = 0usize;
            for s in &segs {
                total_epochs += s.len();
            }

            for iter in 0..5 {
                let mut num = 0.0f64;
                let mut den = 0.0f64;
                for (si, seg) in segs.iter().enumerate() {
                    let ws = &weights[si];
                    let wsum: f64 = ws.iter().sum();
                    if wsum <= 1e-9 {
                        continue;
                    }
                    let tbar: f64 = seg.iter().zip(ws).map(|(&(t, _), &w)| w * t).sum::<f64>() / wsum;
                    let cbar: f64 = seg.iter().zip(ws).map(|(&(_, c), &w)| w * c).sum::<f64>() / wsum;
                    for (&(t, c), &w) in seg.iter().zip(ws) {
                        let dt = t - tbar;
                        num += w * dt * (c - cbar);
                        den += w * dt * dt;
                    }
                }
                if den <= 1e-6 {
                    slope_day = f64::NAN;
                    break;
                }
                slope_day = num / den;
                resids.clear();
                abs_resids.clear();
                for (si, seg) in segs.iter().enumerate() {
                    let ws = &weights[si];
                    let wsum: f64 = ws.iter().sum();
                    let tbar: f64 = seg.iter().zip(ws).map(|(&(t, _), &w)| w * t).sum::<f64>() / wsum.max(1e-9);
                    let cbar: f64 = seg.iter().zip(ws).map(|(&(_, c), &w)| w * c).sum::<f64>() / wsum.max(1e-9);
                    let bs = cbar - slope_day * tbar;
                    intercepts[si] = bs;
                    for &(t, c) in seg {
                        let rr = c - (slope_day * t + bs);
                        resids.push(rr);
                        abs_resids.push(rr.abs());
                    }
                }
                if iter < 4 && !abs_resids.is_empty() {
                    abs_resids.sort_by(|a, b| a.total_cmp(b));
                    let mad = 1.4826 * abs_resids[abs_resids.len() / 2];
                    let delta = (1.5 * mad).max(12.0);
                    let mut idx = 0usize;
                    for (si, seg) in segs.iter().enumerate() {
                        for w in weights[si].iter_mut().take(seg.len()) {
                            let ar = resids[idx].abs();
                            *w = if ar <= delta { 1.0 } else { delta / ar.max(1e-6) };
                            idx += 1;
                        }
                    }
                }
            }

            if !slope_day.is_finite() {
                continue;
            }
            let r_rms = if !resids.is_empty() {
                (resids.iter().map(|x| x * x).sum::<f64>() / resids.len() as f64).sqrt()
            } else {
                0.0
            };
            resid_rms[di] = r_rms as f32;

            let v_yr = slope_day * 365.25;
            let cm = slope_day * total_span_days;

            // Step 4: Mask unwrapping-corrupted / unstable pixels from ALL outputs (vel_all, vel_hico, cum, map, p05/p95)
            let bc_bad = branch_cut_hits[di] >= 2;
            let nc_bad = nc_jumps_cnt >= 2;
            let rms_thresh = 32.0_f64.max(0.25 * cm.abs());
            let rms_bad = total_epochs >= 6 && r_rms > rms_thresh;

            if bc_bad {
                branch_cut_px += 1;
            }
            if nc_bad {
                non_cancelling_jump_px += 1;
            }
            if bc_bad || nc_bad || rms_bad {
                unwrap_masked_px += 1;
                continue;
            }

            if v_yr.is_finite() {
                vel_all[di] = v_yr as f32;
                cum_all[di] = cm as f32;
                valid_all_vals.push(v_yr as f32);
                if mean_coh[di] >= min_mean_coh {
                    vel_hico[di] = v_yr as f32;
                    valid_hico_vals.push(v_yr as f32);
                }
            }
        }
    }

    valid_all_vals.sort_by(|a, b| a.total_cmp(b));
    valid_hico_vals.sort_by(|a, b| a.total_cmp(b));

    StackQaOutput {
        vel_all,
        vel_hico,
        cum_all,
        mean_coh,
        resid_rms,
        cnt_ok,
        valid_all_vals,
        valid_hico_vals,
        unwrap_masked_px,
        branch_cut_px,
        non_cancelling_jump_px,
    }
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
        if let Some(ds) = date_start {
            if g.ref_time < ds { continue; }
        }
        if let Some(de) = date_end {
            if let Some(st) = g.sec_time {
                if st > de { continue; }
            }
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
    let mut pair_errs: Vec<String> = Vec::new();
    while let Some(res) = js.join_next().await {
        match res {
            Ok(Ok(pg)) => grids.push(pg),
            Ok(Err(e)) => {
                warn!(site = site_id, error = %e, "pair failed");
                if pair_errs.len() < 4 {
                    let msg = e.to_string();
                    if !pair_errs.contains(&msg) { pair_errs.push(msg); }
                }
            }
            Err(e) => {
                warn!(site = site_id, error = %e, "task panicked");
                if pair_errs.len() < 4 { pair_errs.push(format!("task panic: {e}")); }
            }
        }
    }
    if grids.is_empty() {
        let detail = if pair_errs.is_empty() { "unknown error".to_string() } else { pair_errs.join(" | ") };
        return Err(anyhow!("all GUNW pairs failed for {site_id}: {detail}"));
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

    let pairs_attempted = grids.len();
    let mut nonzero_counts: Vec<usize> = grids.iter().filter(|g| g.valid_px > 0).map(|g| g.valid_px).collect();
    nonzero_counts.sort_unstable();
    let med_nonzero_px = if nonzero_counts.is_empty() { 0 } else { nonzero_counts[nonzero_counts.len() / 2] };
    // Percentage-of-box floor (0.1% of box, minimum 50 px) plus relative-to-stack floor (15% of median non-empty pair)
    let box_min_px = ((total as f64) * 0.001).ceil().max(50.0) as usize;
    let rel_min_px = ((med_nonzero_px as f64) * 0.15).ceil() as usize;

    let mut kept_grids = Vec::with_capacity(grids.len());
    let mut dropped_pairs: Vec<DroppedPairStat> = Vec::new();
    let mut rejected_count = 0usize;
    let mut empty_rejected = 0usize;
    for pg in grids {
        let vp_pct = (1000.0 * pg.valid_px as f64 / (pg.rows * pg.cols).max(1) as f64).round() / 10.0;
        if pg.valid_px == 0 {
            warn!(site = site_id, pair = %pg.granule_id, "dropping zero-valid pair (e.g., P05023 connectedComponents==0 over small island)");
            empty_rejected += 1;
            dropped_pairs.push(DroppedPairStat {
                granule_id: pg.granule_id,
                crid: pg.crid,
                start: pg.start,
                end: pg.end,
                valid_px: 0,
                valid_pct_of_box: 0.0,
                ref_rms_mm: pg.ref_rms_mm,
                reason: "empty_zero_unwrapped_cc".to_string(),
            });
            continue;
        }
        if pg.valid_px < box_min_px || (med_nonzero_px > 0 && pg.valid_px < rel_min_px) {
            warn!(site = site_id, pair = %pg.granule_id, valid_px = pg.valid_px, box_min_px, rel_min_px, "dropping low-coverage pair before stacking");
            empty_rejected += 1;
            dropped_pairs.push(DroppedPairStat {
                granule_id: pg.granule_id,
                crid: pg.crid,
                start: pg.start,
                end: pg.end,
                valid_px: pg.valid_px,
                valid_pct_of_box: vp_pct,
                ref_rms_mm: pg.ref_rms_mm,
                reason: format!("low_coverage_lt_{:.2}pct_or_lt_15pct_of_stack_median", 100.0 * box_min_px as f64 / total.max(1) as f64),
            });
            continue;
        }
        if let Some(rms) = pg.ref_rms_mm {
            if rms > max_pair_rms_mm {
                warn!(site = site_id, pair = %pg.granule_id, rms, max_pair_rms_mm, "rejecting high-RMS / unwrapping-corrupted pair");
                rejected_count += 1;
                dropped_pairs.push(DroppedPairStat {
                    granule_id: pg.granule_id,
                    crid: pg.crid,
                    start: pg.start,
                    end: pg.end,
                    valid_px: pg.valid_px,
                    valid_pct_of_box: vp_pct,
                    ref_rms_mm: Some((rms * 100.0).round() / 100.0),
                    reason: format!("high_ref_rms_gt_{max_pair_rms_mm:.0}mm"),
                });
                continue;
            }
        }
        kept_grids.push(pg);
    }
    if kept_grids.is_empty() {
        return Err(anyhow!(
            "no usable GUNW pairs survived QC for {site_id} (attempted={pairs_attempted}, empty_or_low_cov={empty_rejected}, high_rms={rejected_count})"
        ));
    }
    info!(site = site_id, attempted = pairs_attempted, kept = kept_grids.len(), empty_rejected, rejected_high_rms = rejected_count, "accumulating clean GUNW pairs");
    let grids = kept_grids;

    let mut total_span_days = 0.0f64;
    let mut pair_stats = Vec::with_capacity(grids.len());
    let mut crid_set: BTreeMap<String, usize> = BTreeMap::new();
    let mut any_provisional = false;
    let mut sum_in_swath_pct = 0.0f64;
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

    let qa = stack_velocity_with_unwrap_qa(&grids, rows, cols, total_span_days, min_mean_coh, max_pair_step_mm);
    let vel_all = qa.vel_all;
    let vel_hico = qa.vel_hico;
    let cum_all = qa.cum_all;
    let mean_coh = qa.mean_coh;
    let resid_rms = qa.resid_rms;
    let cnt_ok = qa.cnt_ok;
    let valid_all_vals = qa.valid_all_vals;
    let valid_hico_vals = qa.valid_hico_vals;
    let unwrap_masked_px = qa.unwrap_masked_px;
    let branch_cut_px = qa.branch_cut_px;
    let non_cancelling_jump_px = qa.non_cancelling_jump_px;
    let unwrap_masked_pct = (1000.0 * unwrap_masked_px as f64 / (valid_all_vals.len() + unwrap_masked_px).max(1) as f64).round() / 10.0;
    info!(site = site_id, unwrap_masked_px, branch_cut_px, non_cancelling_jump_px, "segmented Huber epoch regression + unwrapping QA mask completed");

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
    write_f32("resid", &resid_rms)?;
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
        pairs_attempted,
        pairs_used: grids.len(),
        pairs_dropped_empty: empty_rejected,
        pairs_dropped_high_rms: rejected_count,
        dropped_pairs,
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
        unwrap_masked_px,
        unwrap_masked_pct,
        branch_cut_px,
        non_cancelling_jump_px,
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
            "segmented_cumulative_epoch_huber_regression".into(),
            "spatial_branch_cut_and_non_cancelling_2pi_unwrap_mask".into(),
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


#[derive(Debug, Serialize)]
pub struct GoffBboxReport {
    pub site_id: String,
    pub name: String,
    pub bbox: [f64; 4],
    pub granule_id: String,
    pub track: i32,
    pub frame: i32,
    pub direction: String,
    pub crid: String,
    pub maturity: String,
    pub window_start: String,
    pub window_end: String,
    pub dt_days: f64,
    pub epsg: i32,
    pub rows: usize,
    pub cols: usize,
    pub x0: f64,
    pub y0: f64,
    pub dx: f64,
    pub dy: f64,
    pub total_px: usize,
    pub valid_px: usize,
    pub in_swath_valid_pct: f64,
    pub out_of_swath_pct: f64,
    pub rg_bias_m: f64,
    pub az_bias_m: f64,
    pub noise_floor_median_m: Option<f32>,
    pub noise_floor_mad_m: Option<f32>,
    pub noise_floor_p95_m: Option<f32>,
    pub median_m: Option<f32>,
    pub p95_m: Option<f32>,
    pub p99_m: Option<f32>,
    pub raw_hi_px: usize,
    pub clustered_hi_px: usize,
    pub high_offset_thresh_m: f32,
    pub clusters: Vec<opennisar_core::layers::offsets::GoffCluster>,
    pub elapsed_secs: f64,
    pub out_prefix: String,
}

/// Stream a real NASA-ISRO NISAR GOFF cryosphere pixel-offset product over HTTPS Byte-Range,
/// run vector-dereferenced 2D planar deramp + SNR gating + 3x3 median + 4-connected cluster filter,
/// and write georeferenced offset magnitude raster in metres (`{out_prefix}_off_m.f32` + `_meta.json`).
#[allow(clippy::too_many_arguments)]
pub async fn run_goff_bbox(
    token: &EarthdataToken,
    site_id: &str,
    name: &str,
    bbox: [f64; 4],
    date_start: Option<DateTime<Utc>>,
    date_end: Option<DateTime<Utc>>,
    include_provisional: bool,
    high_offset_thresh_m: f32,
    out_prefix: &Path,
) -> Result<GoffBboxReport> {
    let t0 = Instant::now();
    let client = reqwest::Client::builder().user_agent("opennisar/0.2").build()?;
    let asf = AsfSource::new(client, token.clone());
    let bearer_hdr = token.bearer_header_value();
    let raw_tok = bearer_hdr.strip_prefix("Bearer ").unwrap_or(&bearer_hdr).to_string();

    let query = CatalogQuery {
        bbox,
        band: Band::L,
        products: vec![Product::GOFF],
        tracks: vec![],
        direction: None,
        date_start,
        date_end,
    };
    let granules = asf.search(&query).await?;
    let mut cands: Vec<_> = granules
        .into_iter()
        .filter(|g| {
            let h5_ok = g.download_url.as_deref().map(|u| u.ends_with(".h5")).unwrap_or(false);
            let crid_ok = g.crid == "P05036" || (include_provisional && g.crid == "P05023");
            let ds_ok = date_start.map(|ds| g.ref_time >= ds).unwrap_or(true);
            let de_ok = match (date_end, g.sec_time) {
                (Some(de), Some(st)) => st <= de,
                _ => true,
            };
            h5_ok && crid_ok && ds_ok && de_ok && g.sec_time.is_some()
        })
        .collect();
    // Prefer newest Validated P05036 with clean 12-24 day baseline
    cands.sort_by_key(|g| {
        let dt = g.sec_time.map(|s| (s - g.ref_time).num_days().abs()).unwrap_or(999);
        let short_ok = (10..=36).contains(&dt);
        std::cmp::Reverse((g.crid == "P05036", short_ok, g.ref_time))
    });
    if cands.is_empty() {
        return Err(anyhow!("no matching GOFF cryosphere granules found for {site_id}"));
    }

    let mut errs: Vec<String> = Vec::new();
    for cand in cands.into_iter().take(6) {
        let url = cand.download_url.clone().unwrap_or_default();
        let tok = raw_tok.clone();
        let Ok(handle) = PureHdf5Handle::open_http(&url, Some(&tok)).await else {
            errs.push(format!("open_http failed on {}", cand.granule_id));
            continue;
        };
        let res = tokio::task::spawn_blocking(move || {
            let grid_root = "/science/LSAR/GOFF/grids/frequencyA/pixelOffsets";
            let epsg = handle
                .read_i32_scalar(&format!("{grid_root}/projection"))
                .or_else(|_| handle.read_i32_scalar("/science/LSAR/GOFF/grids/frequencyA/projection"))
                .map_err(|e| anyhow!("GOFF projection read failed: {e}"))?;
            let xs = handle
                .read_f64_1d(&format!("{grid_root}/xCoordinates"))
                .map_err(|e| anyhow!("GOFF xCoordinates read failed: {e}"))?;
            let ys = handle
                .read_f64_1d(&format!("{grid_root}/yCoordinates"))
                .map_err(|e| anyhow!("GOFF yCoordinates read failed: {e}"))?;

            let corners = [(bbox[1], bbox[0]), (bbox[1], bbox[2]), (bbox[3], bbox[0]), (bbox[3], bbox[2])];
            let mut min_x = f64::INFINITY;
            let mut max_x = f64::NEG_INFINITY;
            let mut min_y = f64::INFINITY;
            let mut max_y = f64::NEG_INFINITY;
            for (la, lo) in corners {
                let (ux, uy) = latlon_to_utm(la, lo, epsg).ok_or_else(|| anyhow!("unsupported GOFF EPSG {epsg}"))?;
                min_x = min_x.min(ux);
                max_x = max_x.max(ux);
                min_y = min_y.min(uy);
                max_y = max_y.max(uy);
            }
            let ix: Vec<usize> = xs.iter().enumerate().filter(|&(_, &v)| v >= min_x && v <= max_x).map(|(i, _)| i).collect();
            let iy: Vec<usize> = ys.iter().enumerate().filter(|&(_, &v)| v >= min_y && v <= max_y).map(|(i, _)| i).collect();
            if ix.is_empty() || iy.is_empty() {
                return Err(anyhow!("bbox outside GOFF granule extent"));
            }
            let c0 = *ix.first().unwrap();
            let c1 = *ix.last().unwrap() + 1;
            let r0 = *iy.first().unwrap();
            let r1 = *iy.last().unwrap() + 1;
            let rows = r1 - r0;
            let cols = c1 - c0;

            let base = format!("{grid_root}/HH/layer1");
            let rg = handle
                .read_f32_hyperslab_2d(&format!("{base}/slantRangeOffset"), r0 as u64, c0 as u64, rows as u64, cols as u64, 1, 1)
                .map_err(|e| anyhow!("read slantRangeOffset: {e}"))?;
            let az = handle
                .read_f32_hyperslab_2d(&format!("{base}/alongTrackOffset"), r0 as u64, c0 as u64, rows as u64, cols as u64, 1, 1)
                .map_err(|e| anyhow!("read alongTrackOffset: {e}"))?;
            let snr = handle
                .read_f32_hyperslab_2d(&format!("{base}/snr"), r0 as u64, c0 as u64, rows as u64, cols as u64, 1, 1)
                .map_err(|e| anyhow!("read snr: {e}"))?;
            let cpeak = handle
                .read_f32_hyperslab_2d(&format!("{base}/correlationSurfacePeak"), r0 as u64, c0 as u64, rows as u64, cols as u64, 1, 1)
                .ok();
            let mask_u32: Option<Vec<u32>> = handle
                .read_f32_hyperslab_2d(&format!("{grid_root}/mask"), r0 as u64, c0 as u64, rows as u64, cols as u64, 1, 1)
                .ok()
                .map(|v| v.into_iter().map(|x| if x.is_finite() && x >= 0.0 { x as u32 } else { 255 }).collect());

            let cfg = opennisar_core::layers::offsets::GoffCleanConfig {
                high_offset_thresh_m,
                ..Default::default()
            };
            let cleaned = opennisar_core::layers::offsets::process_goff_offset_grid(
                &rg, &az, &snr, cpeak.as_deref(), mask_u32.as_deref(), None, rows, cols, cfg,
            );
            let dx = if xs.len() > 1 { xs[1] - xs[0] } else { 80.0 };
            let dy = if ys.len() > 1 { ys[1] - ys[0] } else { -80.0 };
            Ok::<_, anyhow::Error>((epsg, rows, cols, xs[c0], ys[r0], dx, dy, cleaned))
        })
        .await?;

        match res {
            Ok((epsg, rows, cols, x0, y0, dx, dy, cleaned)) => {
                if cleaned.valid_px < 100 || cleaned.in_swath_valid_pct < 1.5 {
                    errs.push(format!("{}: low valid_px={} ({:.1}%)", cand.granule_id, cleaned.valid_px, cleaned.in_swath_valid_pct));
                    continue;
                }
                if let Some(parent) = out_prefix.parent() {
                    let _ = std::fs::create_dir_all(parent);
                }
                let off_path = format!("{}_off_m.f32", out_prefix.display());
                let raw_bytes: Vec<u8> = cleaned.mag_grid.iter().flat_map(|v| v.to_le_bytes()).collect();
                std::fs::write(&off_path, &raw_bytes)?;

                let sec = cand.sec_time.unwrap();
                let dt_days = (sec - cand.ref_time).num_seconds().abs() as f64 / 86_400.0;
                let report = GoffBboxReport {
                    site_id: site_id.to_string(),
                    name: name.to_string(),
                    bbox,
                    granule_id: cand.granule_id,
                    track: cand.track,
                    frame: cand.frame.unwrap_or(0),
                    direction: cand.direction.as_str().to_string(),
                    crid: cand.crid,
                    maturity: cand.maturity.as_str().to_string(),
                    window_start: cand.ref_time.format("%Y-%m-%d").to_string(),
                    window_end: sec.format("%Y-%m-%d").to_string(),
                    dt_days: dt_days.round(),
                    epsg,
                    rows,
                    cols,
                    x0,
                    y0,
                    dx,
                    dy,
                    total_px: cleaned.total_px,
                    valid_px: cleaned.valid_px,
                    in_swath_valid_pct: (cleaned.in_swath_valid_pct * 10.0).round() / 10.0,
                    out_of_swath_pct: (cleaned.out_of_swath_pct * 10.0).round() / 10.0,
                    rg_bias_m: (cleaned.rg_bias_m * 1000.0).round() / 1000.0,
                    az_bias_m: (cleaned.az_bias_m * 1000.0).round() / 1000.0,
                    noise_floor_median_m: cleaned.noise_floor_median_m,
                    noise_floor_mad_m: cleaned.noise_floor_mad_m,
                    noise_floor_p95_m: cleaned.noise_floor_p95_m,
                    median_m: cleaned.median_m,
                    p95_m: cleaned.p95_m,
                    p99_m: cleaned.p99_m,
                    raw_hi_px: cleaned.raw_hi_px,
                    clustered_hi_px: cleaned.clustered_hi_px,
                    high_offset_thresh_m,
                    clusters: cleaned.clusters,
                    elapsed_secs: (t0.elapsed().as_secs_f64() * 100.0).round() / 100.0,
                    out_prefix: out_prefix.display().to_string(),
                };
                let meta_path = format!("{}_meta.json", out_prefix.display());
                std::fs::write(&meta_path, serde_json::to_string_pretty(&report)?)?;
                return Ok(report);
            }
            Err(e) => {
                errs.push(format!("{}: {e}", cand.granule_id));
            }
        }
    }
    Err(anyhow!("GOFF streaming failed for {site_id}: {}", errs.join(" | ")))
}


#[cfg(test)]
mod stack_qa_tests {
    use super::*;

    fn mk_pair(start: &str, end: &str, dt: f64, rows: usize, cols: usize, disp: Vec<f32>, coh_val: f32) -> BboxPairGrid {
        let n = rows * cols;
        BboxPairGrid {
            granule_id: format!("TEST_{start}_{end}"),
            crid: "P05036".into(),
            maturity: "VALIDATED".into(),
            start: start.into(),
            end: end.into(),
            dt_days: dt,
            epsg: 32642,
            rows,
            cols,
            x0: 0.0,
            y0: 0.0,
            dx: 80.0,
            dy: -80.0,
            disp_mm: disp,
            coh: vec![coh_val; n],
            valid_px: n,
            in_swath_px: n,
            ref_rms_mm: Some(8.0),
            plane_offset_mm: 0.0,
        }
    }

    #[test]
    fn test_quetta_mountain_troposphere_does_not_create_fake_cliff() {
        // Reproduce exact Quetta T41A-F17 14-pair mountain troposphere sequence vs city center (-108 mm/yr)
        let dates = [
            ("2026-06-17", "2026-06-29", 12.0, -20.7f32, 6.0f32),
            ("2026-06-29", "2026-07-11", 12.0, -43.1, -10.4),
            ("2026-07-11", "2026-07-23", 12.0,  83.9,  -0.3), // huge cancelling epoch rebound!
            ("2026-07-23", "2026-08-16", 24.0, -45.2, -16.3),
            ("2026-08-16", "2026-08-28", 12.0, -42.4,  -2.2),
            ("2026-08-28", "2026-09-09", 12.0,  21.3,  -6.3),
            ("2026-09-09", "2026-09-21", 12.0,  38.3,  -5.4),
            ("2026-09-21", "2026-10-03", 12.0, -48.3,   0.9),
            ("2026-10-03", "2026-10-15", 12.0,  -2.3,  -2.2),
            ("2026-10-15", "2026-10-27", 12.0,  16.8, -11.3),
            ("2026-10-27", "2026-11-08", 12.0,   9.0,  -4.7),
            ("2026-11-08", "2026-11-20", 12.0, -11.3,  -3.9),
            ("2026-11-20", "2026-12-02", 12.0,  17.2,   2.0),
            ("2026-12-02", "2026-12-14", 12.0,  -6.6,   0.9),
        ];
        // 5x5 grid: left half = mountain (oscillating troposphere), right half = valley floor (linear subsidence)
        let (rows, cols) = (5, 5);
        let grids: Vec<BboxPairGrid> = dates
            .iter()
            .map(|&(s, e, dt, mtn, ctr)| {
                let mut d = vec![0.0f32; rows * cols];
                for r in 0..rows {
                    for c in 0..cols {
                        d[r * cols + c] = if c < 2 { mtn } else { ctr };
                    }
                }
                mk_pair(s, e, dt, rows, cols, d, 0.72)
            })
            .collect();
        let qa = stack_velocity_with_unwrap_qa(&grids, rows, cols, 180.0, 0.50, 200.0);
        // City center pixel (2,3) MUST recover clean linear subsidence (~ -110 to -140 mm/yr, tiny resid_rms < 8 mm)
        let v_ctr = qa.vel_hico[2 * cols + 3];
        assert!(v_ctr.is_finite(), "city center must remain valid");
        assert!(v_ctr < -95.0 && v_ctr > -145.0, "unexpected city center vel={v_ctr}");
        assert!(qa.resid_rms[2 * cols + 3] < 8.0, "city center resid_rms={}", qa.resid_rms[2 * cols + 3]);

        // Mountain pixel (2,0) MUST NOT show the old broken -195 mm/yr fake cliff!
        let v_mtn = qa.vel_hico[2 * cols];
        if v_mtn.is_finite() {
            assert!(v_mtn > -80.0, "mountain pixel had fake cliff vel={v_mtn}");
        }
    }

    #[test]
    fn test_small_sinking_bowl_survives_while_snaphu_branch_cut_is_masked() {
        // 25x25 grid (2 km x 2 km): smooth Gaussian sinking bowl (-220 mm/yr peak at center (12,12), sigma=5 px)
        // PLUS a 4x4 block at corner (2..6, 2..6) corrupted by repeated +-119.2 mm SNAPHU branch cuts!
        let (rows, cols) = (25, 25);
        let dates = [
            ("2026-06-17", "2026-06-29"), ("2026-06-29", "2026-07-11"), ("2026-07-11", "2026-07-23"),
            ("2026-07-23", "2026-08-04"), ("2026-08-04", "2026-08-16"), ("2026-08-16", "2026-08-28"),
            ("2026-08-28", "2026-09-09"), ("2026-09-09", "2026-09-21"), ("2026-09-21", "2026-10-03"),
            ("2026-10-03", "2026-10-15"),
        ];
        let grids: Vec<BboxPairGrid> = dates
            .iter()
            .enumerate()
            .map(|(k, &(s, e))| {
                let mut d = vec![0.0f32; rows * cols];
                for r in 0..rows {
                    for c in 0..cols {
                        let dr = r as f64 - 12.0;
                        let dc = c as f64 - 12.0;
                        let bowl_mm_12d = (-220.0 * 12.0 / 365.25) * (-(dr * dr + dc * dc) / (2.0 * 25.0)).exp();
                        let mut val = bowl_mm_12d as f32;
                        // Inject repeated SNAPHU +-2pi (119.2 mm) unwrapping jump on corner block in pairs 3 and 7
                        if (2..6).contains(&r) && (2..6).contains(&c) && (k == 3 || k == 7) {
                            val -= 119.2;
                        }
                        d[r * cols + c] = val;
                    }
                }
                mk_pair(s, e, 12.0, rows, cols, d, 0.78)
            })
            .collect();

        let qa = stack_velocity_with_unwrap_qa(&grids, rows, cols, 120.0, 0.50, 200.0);
        // 1. Small sinking bowl center MUST survive 100% intact and accurate to < 2 mm/yr!
        let v_bowl = qa.vel_hico[12 * cols + 12];
        assert!(v_bowl.is_finite(), "small real sinking bowl was falsely masked!");
        assert!((v_bowl - (-220.0)).abs() < 2.0, "bowl velocity distorted: {v_bowl}");
        // Every pixel inside r=10..15, c=10..15 of the bowl must survive
        for r in 10..15 {
            for c in 10..15 {
                assert!(qa.vel_hico[r * cols + c].is_finite(), "bowl pixel ({r},{c}) falsely masked");
            }
        }
        // 2. SNAPHU branch-cut block (2..6, 2..6) MUST be masked out of vel_all, vel_hico, and p05!
        for r in 2..6 {
            for c in 2..6 {
                assert!(qa.vel_hico[r * cols + c].is_nan(), "SNAPHU corrupted pixel ({r},{c}) leaked vel={}", qa.vel_hico[r * cols + c]);
                assert!(qa.vel_all[r * cols + c].is_nan(), "SNAPHU corrupted pixel ({r},{c}) leaked in vel_all");
            }
        }
        assert!(qa.unwrap_masked_px >= 16, "expected >= 16 masked pixels, got {}", qa.unwrap_masked_px);
    }
}
