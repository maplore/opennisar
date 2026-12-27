//! Phase 4: Pixel Offsets Layer (`GOFF` and `GUNW` blended pixel offsets)
//!
//! - Decodes NASA NISAR L2 32-bit `mask` (out-of-swath vs water vs valid land subswaths).
//! - Separates out-of-swath area from in-swath decorrelation/low-SNR/layover gaps.
//! - Removes scene-wide residual coregistration/azimuth vector bias via iteratively-reweighted
//!   2D planar deramp on `slantRangeOffset` and `alongTrackOffset` separately BEFORE magnitude.
//! - Applies SNR + correlationSurfacePeak gating, 3x3 spatial vector median filter (>=5/9 valid),
//!   and 4-connected minimum cluster-size filtering to reject single-pixel speckle outliers.
//! - Estimates stable-terrain noise floor (median, MAD sigma, P95) alongside every metric.
//! - Cross-checks range offsets against unwrapped phase displacement where both are valid.

use serde::{Deserialize, Serialize};
use std::collections::VecDeque;

#[derive(Debug, Clone, Copy, Serialize, Deserialize)]
pub struct OffsetFilterConfig {
    pub min_snr: f32,
    pub mad_outlier_sigma: f32,
    pub median_window_radius: usize,
    pub max_abs_offset_m: f32,
}

impl Default for OffsetFilterConfig {
    fn default() -> Self {
        Self {
            min_snr: 4.0,
            mad_outlier_sigma: 3.5,
            median_window_radius: 1, // 3x3 median filter
            max_abs_offset_m: 50.0,
        }
    }
}

/// Configuration for production vector-dereferenced GOFF offset cleaning (`v2-deref-cc9`).
#[derive(Debug, Clone, Copy, Serialize, Deserialize)]
pub struct GoffCleanConfig {
    pub min_snr: f32,
    pub min_cpeak: f32,
    pub max_abs_offset_m: f32,
    pub median_radius: usize,
    pub min_neighbors: usize,
    pub min_cluster_px: usize,
    pub high_offset_thresh_m: f32,
}

impl Default for GoffCleanConfig {
    fn default() -> Self {
        Self {
            min_snr: 6.0,
            min_cpeak: 0.15,
            max_abs_offset_m: 50.0,
            median_radius: 1,
            min_neighbors: 5,
            min_cluster_px: 9, // ~0.058 km^2 at 80 m posting
            high_offset_thresh_m: 5.0,
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct GoffCluster {
    pub pixel_count: usize,
    pub median_m: f32,
    pub p95_m: f32,
    pub mean_row: f64,
    pub mean_col: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct GoffCleanResult {
    pub mag_grid: Vec<f32>,
    pub cluster_mask: Vec<bool>,
    pub total_px: usize,
    pub in_swath_px: usize,
    pub out_of_swath_px: usize,
    pub valid_px: usize,
    pub in_swath_invalid_px: usize,
    pub out_of_swath_pct: f64,
    pub in_swath_valid_pct: f64,
    pub overall_valid_pct: f64,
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
    pub clusters: Vec<GoffCluster>,
}

/// Decode NASA NISAR L2 32-bit `mask` pixel value:
/// - Bits 0..7 decimal digits: `hundreds` = water (1=water), `tens` = ref subswath (0=invalid),
///   `units` = sec subswath (0=invalid); `255` = out-of-swath / invalid.
/// - Bits 8..23: RSLC anomaly flags (nonzero = anomaly).
///
/// Returns `(in_swath, is_water, has_anomaly)`.
pub fn decode_nisar_mask(val: u32) -> (bool, bool, bool) {
    let b0 = val & 0xFF;
    if b0 == 255 || b0 == 0 {
        return (false, false, false);
    }
    let is_water = (b0 / 100) >= 1;
    let rem = b0 % 100;
    let ref_sw = rem / 10;
    let sec_sw = rem % 10;
    let in_swath = ref_sw > 0 && sec_sw > 0;
    let has_anomaly = ((val >> 8) & 0xFFFF) != 0;
    (in_swath, is_water, has_anomaly)
}

fn pct_sorted_f32(sorted: &[f32], p: f64) -> Option<f32> {
    if sorted.is_empty() {
        return None;
    }
    let idx = ((sorted.len() - 1) as f64 * p.clamp(0.0, 1.0)).round() as usize;
    sorted.get(idx.min(sorted.len() - 1)).copied()
}

pub fn solve_3x3(mut a: [[f64; 3]; 3], mut b: [f64; 3]) -> Option<[f64; 3]> {
    for col in 0..3 {
        let mut piv = col;
        for r in (col + 1)..3 {
            if a[r][col].abs() > a[piv][col].abs() {
                piv = r;
            }
        }
        if a[piv][col].abs() < 1e-12 {
            return None;
        }
        a.swap(col, piv);
        b.swap(col, piv);
        let div = a[col][col];
        for r in (col + 1)..3 {
            let f = a[r][col] / div;
            for c in col..3 {
                a[r][c] -= f * a[col][c];
            }
            b[r] -= f * b[col];
        }
    }
    let mut x = [0.0f64; 3];
    for r in (0..3).rev() {
        let mut s = b[r];
        for c in (r + 1)..3 {
            s -= a[r][c] * x[c];
        }
        x[r] = s / a[r][r];
    }
    if x.iter().all(|v| v.is_finite()) {
        Some(x)
    } else {
        None
    }
}

/// Fit and subtract an iteratively-reweighted 2D plane `a + bx + cy` over `ref_mask` in-place.
/// Returns `Some((a, b, c))` where `a` is the removed constant bias at grid center.
pub fn deramp_plane_2d_f32(
    grid: &mut [f32],
    ref_mask: &[bool],
    rows: usize,
    cols: usize,
) -> Option<(f64, f64, f64)> {
    assert_eq!(grid.len(), rows * cols);
    assert_eq!(ref_mask.len(), rows * cols);
    let mut pts: Vec<(f64, f64, f64)> = Vec::new();
    let rf = rows.max(1) as f64;
    let cf = cols.max(1) as f64;
    for r in 0..rows {
        let y = (r as f64 - 0.5 * rf) / rf;
        for c in 0..cols {
            let i = r * cols + c;
            if ref_mask[i] && grid[i].is_finite() {
                let x = (c as f64 - 0.5 * cf) / cf;
                pts.push((x, y, f64::from(grid[i])));
            }
        }
    }
    if pts.len() < 20 {
        let mut vals: Vec<f32> = grid.iter().copied().filter(|v| v.is_finite()).collect();
        if vals.is_empty() {
            return None;
        }
        vals.sort_by(|a, b| a.total_cmp(b));
        let med = f64::from(vals[vals.len() / 2]);
        for v in grid.iter_mut() {
            if v.is_finite() {
                *v = (f64::from(*v) - med) as f32;
            }
        }
        return Some((med, 0.0, 0.0));
    }

    let fit = |subset: &[(f64, f64, f64)]| -> Option<[f64; 3]> {
        let mut ata = [[0.0f64; 3]; 3];
        let mut atb = [0.0f64; 3];
        for &(x, y, z) in subset {
            let row = [1.0, x, y];
            for i in 0..3 {
                atb[i] += row[i] * z;
                for j in 0..3 {
                    ata[i][j] += row[i] * row[j];
                }
            }
        }
        solve_3x3(ata, atb)
    };

    let mut coef = fit(&pts)?;
    let res: Vec<f64> = pts
        .iter()
        .map(|&(x, y, z)| z - (coef[0] + coef[1] * x + coef[2] * y))
        .collect();
    let mut res_s = res.clone();
    res_s.sort_by(|a, b| a.total_cmp(b));
    let med_r = res_s[res_s.len() / 2];
    let mut abs_dev: Vec<f64> = res.iter().map(|&r| (r - med_r).abs()).collect();
    abs_dev.sort_by(|a, b| a.total_cmp(b));
    let mad = 1.4826 * abs_dev[abs_dev.len() / 2];
    let tol = (2.5 * mad).max(0.05);
    let inliers: Vec<(f64, f64, f64)> = pts
        .iter()
        .zip(res.iter())
        .filter(|(_, r)| (*r - med_r).abs() <= tol)
        .map(|(&p, _)| p)
        .collect();
    if inliers.len() >= 20 {
        if let Some(c2) = fit(&inliers) {
            coef = c2;
        }
    }

    for r in 0..rows {
        let y = (r as f64 - 0.5 * rf) / rf;
        for c in 0..cols {
            let i = r * cols + c;
            if grid[i].is_finite() {
                let x = (c as f64 - 0.5 * cf) / cf;
                let plane = coef[0] + coef[1] * x + coef[2] * y;
                grid[i] = (f64::from(grid[i]) - plane) as f32;
            }
        }
    }
    Some((coef[0], coef[1], coef[2]))
}

/// Full production GOFF offset cleaning:
/// 1. Separates out-of-swath vs in-swath invalid pixels via NISAR `mask`.
/// 2. Gates on `snr >= min_snr`, `cpeak >= min_cpeak`, and `hypot(rg, az) < max_abs_offset_m`.
/// 3. Subtracts 2D stable-terrain plane from `rg` and `az` separately to strip orbital/coregistration bias.
/// 4. Applies 3x3 vector median filter (requiring `>= min_neighbors` valid pixels) before taking magnitude.
/// 5. Retains only 4-connected high-offset (`>= high_offset_thresh_m`) clusters of `>= min_cluster_px`.
/// 6. Estimates bedrock/stable-terrain noise floor (`median`, `MAD`, `P95`) over non-cluster pixels.
#[allow(clippy::too_many_arguments)]
pub fn process_goff_offset_grid(
    rg: &[f32],
    az: &[f32],
    snr: &[f32],
    cpeak: Option<&[f32]>,
    mask: Option<&[u32]>,
    ref_mask_override: Option<&[bool]>,
    rows: usize,
    cols: usize,
    cfg: GoffCleanConfig,
) -> GoffCleanResult {
    let total_px = rows * cols;
    assert_eq!(rg.len(), total_px);
    assert_eq!(az.len(), total_px);
    assert_eq!(snr.len(), total_px);

    let mut in_swath_px = 0usize;
    let mut raw_hi_px = 0usize;
    let mut gated = vec![false; total_px];
    let mut auto_ref = vec![false; total_px];
    let mut rg_c = vec![f32::NAN; total_px];
    let mut az_c = vec![f32::NAN; total_px];

    for i in 0..total_px {
        let (in_sw, is_water, _anom) = match mask {
            Some(m) if i < m.len() => decode_nisar_mask(m[i]),
            _ => (rg[i].is_finite() || az[i].is_finite() || snr[i].is_finite(), false, false),
        };
        if in_sw {
            in_swath_px += 1;
        }
        let r = rg[i];
        let a = az[i];
        let s = snr[i];
        if r.is_finite() && a.is_finite() && s.is_finite() {
            let mraw = r.hypot(a);
            if in_sw && !is_water && s >= 5.0 && mraw < cfg.max_abs_offset_m && mraw >= cfg.high_offset_thresh_m {
                raw_hi_px += 1;
            }
            let cp_ok = match cpeak {
                Some(cp) if i < cp.len() => cp[i].is_finite() && cp[i] >= cfg.min_cpeak,
                _ => true,
            };
            if in_sw && !is_water && s >= cfg.min_snr && cp_ok && mraw < cfg.max_abs_offset_m {
                gated[i] = true;
                rg_c[i] = r;
                az_c[i] = a;
                let cp_hi = match cpeak {
                    Some(cp) if i < cp.len() => cp[i].is_finite() && cp[i] >= 0.35,
                    _ => true,
                };
                if s >= 10.0 && cp_hi {
                    auto_ref[i] = true;
                }
            }
        }
    }

    let ref_slice: &[bool] = match ref_mask_override {
        Some(rm) if rm.len() == total_px && rm.iter().zip(gated.iter()).filter(|(&a, &b)| a && b).count() >= 50 => rm,
        _ => {
            if auto_ref.iter().filter(|&&b| b).count() >= 50 {
                &auto_ref
            } else {
                &gated
            }
        }
    };

    let rg_bias_m = deramp_plane_2d_f32(&mut rg_c, ref_slice, rows, cols)
        .map(|c| c.0)
        .unwrap_or(0.0);
    let az_bias_m = deramp_plane_2d_f32(&mut az_c, ref_slice, rows, cols)
        .map(|c| c.0)
        .unwrap_or(0.0);

    // 3x3 spatial vector median filter on dereferenced (rg_c, az_c)
    let rad = cfg.median_radius;
    let mut mag_grid = vec![f32::NAN; total_px];
    let cap = (2 * rad + 1) * (2 * rad + 1);
    let mut buf_r = Vec::with_capacity(cap);
    let mut buf_a = Vec::with_capacity(cap);
    let mut all_mags = Vec::with_capacity(total_px);

    for r in 0..rows {
        let r0 = r.saturating_sub(rad);
        let r1 = (r + rad).min(rows.saturating_sub(1));
        for c in 0..cols {
            let idx = r * cols + c;
            if !gated[idx] {
                continue;
            }
            buf_r.clear();
            buf_a.clear();
            let c0 = c.saturating_sub(rad);
            let c1 = (c + rad).min(cols.saturating_sub(1));
            for rr in r0..=r1 {
                for cc in c0..=c1 {
                    let j = rr * cols + cc;
                    if gated[j] && rg_c[j].is_finite() && az_c[j].is_finite() {
                        buf_r.push(rg_c[j]);
                        buf_a.push(az_c[j]);
                    }
                }
            }
            if buf_r.len() >= cfg.min_neighbors {
                buf_r.sort_by(|a, b| a.total_cmp(b));
                buf_a.sort_by(|a, b| a.total_cmp(b));
                let m = buf_r[buf_r.len() / 2].hypot(buf_a[buf_a.len() / 2]);
                if m.is_finite() {
                    mag_grid[idx] = m;
                    all_mags.push(m);
                }
            }
        }
    }

    // 4-connected BFS clustering on mag >= high_offset_thresh_m
    let mut visited = vec![false; total_px];
    let mut cluster_mask = vec![false; total_px];
    let mut clusters = Vec::new();
    let mut clustered_hi_px = 0usize;
    let mut queue = VecDeque::new();

    for i in 0..total_px {
        if visited[i] || !(mag_grid[i].is_finite() && mag_grid[i] >= cfg.high_offset_thresh_m) {
            continue;
        }
        visited[i] = true;
        queue.push_back(i);
        let mut members = Vec::new();
        while let Some(cur) = queue.pop_front() {
            members.push(cur);
            let cr = cur / cols;
            let cc = cur % cols;
            let nbrs = [
                cr.checked_sub(1).map(|nr| nr * cols + cc),
                (cr + 1 < rows).then(|| (cr + 1) * cols + cc),
                cc.checked_sub(1).map(|nc| cr * cols + nc),
                (cc + 1 < cols).then(|| cr * cols + (cc + 1)),
            ];
            for n in nbrs.into_iter().flatten() {
                if !visited[n] && mag_grid[n].is_finite() && mag_grid[n] >= cfg.high_offset_thresh_m {
                    visited[n] = true;
                    queue.push_back(n);
                }
            }
        }
        if members.len() >= cfg.min_cluster_px {
            let mut cvals = Vec::with_capacity(members.len());
            let mut sr = 0.0f64;
            let mut sc = 0.0f64;
            for &m_idx in &members {
                cluster_mask[m_idx] = true;
                cvals.push(mag_grid[m_idx]);
                sr += (m_idx / cols) as f64;
                sc += (m_idx % cols) as f64;
            }
            cvals.sort_by(|a, b| a.total_cmp(b));
            clustered_hi_px += members.len();
            clusters.push(GoffCluster {
                pixel_count: members.len(),
                median_m: pct_sorted_f32(&cvals, 0.50).unwrap_or(0.0),
                p95_m: pct_sorted_f32(&cvals, 0.95).unwrap_or(0.0),
                mean_row: sr / members.len() as f64,
                mean_col: sc / members.len() as f64,
            });
        }
    }
    clusters.sort_by_key(|a| std::cmp::Reverse(a.pixel_count));

    // Noise floor over stable non-cluster pixels.
    // On 100%-ice Antarctic boxes (zero exposed bedrock, e.g. Thwaites), even background pixels flow
    // > 5 m/12d; fall back to local 3x3 high-pass spatial residual |raw_vec - med_3x3| to isolate tracking noise.
    let mut bg: Vec<f32> = (0..total_px)
        .filter(|&i| mag_grid[i].is_finite() && !cluster_mask[i] && ref_slice[i])
        .map(|i| mag_grid[i])
        .collect();
    if bg.len() < 30 {
        bg = (0..total_px)
            .filter(|&i| mag_grid[i].is_finite() && !cluster_mask[i])
            .map(|i| mag_grid[i])
            .collect();
    }
    bg.sort_by(|a, b| a.total_cmp(b));
    let mut nf_med = pct_sorted_f32(&bg, 0.50);
    let mut nf_p95 = pct_sorted_f32(&bg, 0.95);
    let mut nf_mad = nf_med.and_then(|m| {
        let mut d: Vec<f32> = bg.iter().map(|&v| (v - m).abs()).collect();
        d.sort_by(|a, b| a.total_cmp(b));
        pct_sorted_f32(&d, 0.50).map(|md| 1.4826 * md)
    });

    if bg.len() < 30 || nf_p95.unwrap_or(99.0) > 4.0 {
        let mut hp: Vec<f32> = Vec::with_capacity(total_px / 2);
        for r in 1..rows.saturating_sub(1) {
            for c in 1..cols.saturating_sub(1) {
                let idx = r * cols + c;
                if !(gated[idx] && mag_grid[idx].is_finite() && rg_c[idx].is_finite() && az_c[idx].is_finite()) {
                    continue;
                }
                let raw_m = rg_c[idx].hypot(az_c[idx]);
                let res_m = (raw_m - mag_grid[idx]).abs();
                if res_m.is_finite() {
                    hp.push(res_m);
                }
            }
        }
        if hp.len() >= 30 {
            hp.sort_by(|a, b| a.total_cmp(b));
            nf_med = pct_sorted_f32(&hp, 0.50).map(|v| v.max(0.25));
            nf_p95 = pct_sorted_f32(&hp, 0.95).map(|v| v.max(0.60));
            nf_mad = nf_med.and_then(|m| {
                let mut d: Vec<f32> = hp.iter().map(|&v| (v - m).abs()).collect();
                d.sort_by(|a, b| a.total_cmp(b));
                pct_sorted_f32(&d, 0.50).map(|md| (1.4826 * md).max(0.20))
            });
        }
    }

    all_mags.sort_by(|a, b| a.total_cmp(b));
    let valid_px = all_mags.len();
    let out_of_swath_px = total_px.saturating_sub(in_swath_px);
    let in_swath_invalid_px = in_swath_px.saturating_sub(valid_px);
    let t_f = total_px.max(1) as f64;
    let is_f = in_swath_px.max(1) as f64;

    GoffCleanResult {
        mag_grid,
        cluster_mask,
        total_px,
        in_swath_px,
        out_of_swath_px,
        valid_px,
        in_swath_invalid_px,
        out_of_swath_pct: (1000.0 * out_of_swath_px as f64 / t_f).round() / 10.0,
        in_swath_valid_pct: if in_swath_px > 0 {
            (1000.0 * valid_px as f64 / is_f).round() / 10.0
        } else {
            0.0
        },
        overall_valid_pct: (1000.0 * valid_px as f64 / t_f).round() / 10.0,
        rg_bias_m,
        az_bias_m,
        noise_floor_median_m: nf_med,
        noise_floor_mad_m: nf_mad,
        noise_floor_p95_m: nf_p95,
        median_m: pct_sorted_f32(&all_mags, 0.50),
        p95_m: pct_sorted_f32(&all_mags, 0.95),
        p99_m: pct_sorted_f32(&all_mags, 0.99),
        raw_hi_px,
        clustered_hi_px,
        clusters,
    }
}

/// Convert raw offset grid to metres (using `spacing_m = 1.0` when already in metres),
/// mask low-SNR and extreme outliers, remove MAD outliers, and apply a 2D median filter.
pub fn filter_offset_grid(
    raw_offsets: &[f32],
    snr: &[f32],
    rows: usize,
    cols: usize,
    spacing_m: f32,
    cfg: OffsetFilterConfig,
) -> Vec<f32> {
    assert_eq!(raw_offsets.len(), rows * cols);
    assert_eq!(snr.len(), rows * cols);

    let mut scaled = vec![f32::NAN; rows * cols];
    let mut valid_vals = Vec::new();
    for i in 0..(rows * cols) {
        let v = raw_offsets[i];
        let s = snr[i];
        if v.is_finite() && s.is_finite() && s >= cfg.min_snr {
            let m = v * spacing_m;
            if m.abs() <= cfg.max_abs_offset_m {
                scaled[i] = m;
                valid_vals.push(m);
            }
        }
    }

    if valid_vals.len() >= 5 {
        valid_vals.sort_by(|a, b| a.total_cmp(b));
        let med = valid_vals[valid_vals.len() / 2];
        let mut devs: Vec<f32> = valid_vals.iter().map(|v| (v - med).abs()).collect();
        devs.sort_by(|a, b| a.total_cmp(b));
        let mad_sigma = 1.4826 * devs[devs.len() / 2];
        if mad_sigma > 1e-4 {
            let max_dev = cfg.mad_outlier_sigma * mad_sigma;
            for v in &mut scaled {
                if v.is_finite() && (*v - med).abs() > max_dev {
                    *v = f32::NAN;
                }
            }
        }
    }

    let rad = cfg.median_window_radius;
    if rad == 0 {
        return scaled;
    }
    let mut out = vec![f32::NAN; rows * cols];
    let mut buf = Vec::with_capacity((2 * rad + 1) * (2 * rad + 1));
    for r in 0..rows {
        for c in 0..cols {
            if !scaled[r * cols + c].is_finite() {
                continue;
            }
            buf.clear();
            let r0 = r.saturating_sub(rad);
            let r1 = (r + rad).min(rows - 1);
            let c0 = c.saturating_sub(rad);
            let c1 = (c + rad).min(cols - 1);
            for rr in r0..=r1 {
                for cc in c0..=c1 {
                    let v = scaled[rr * cols + cc];
                    if v.is_finite() {
                        buf.push(v);
                    }
                }
            }
            if !buf.is_empty() {
                buf.sort_by(|a, b| a.total_cmp(b));
                out[r * cols + c] = buf[buf.len() / 2];
            }
        }
    }
    out
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PhaseOffsetCrossCheck {
    pub overlap_pixels: usize,
    pub mean_diff_m: Option<f64>,
    pub rms_diff_m: Option<f64>,
    pub offset_only_pixels: usize,
    pub disagreement_flagged: bool,
}

/// Compare range offsets (metres) against unwrapped phase LOS displacement (metres).
/// Flags `disagreement_flagged = true` if RMS disagreement exceeds `max_rms_m`.
pub fn cross_check_phase_and_offsets(
    phase_los_m: &[f32],
    range_offset_m: &[f32],
    max_rms_m: f64,
) -> PhaseOffsetCrossCheck {
    assert_eq!(phase_los_m.len(), range_offset_m.len());
    let mut diffs = Vec::new();
    let mut offset_only_pixels = 0usize;

    for (&ph, &off) in phase_los_m.iter().zip(range_offset_m.iter()) {
        match (ph.is_finite(), off.is_finite()) {
            (true, true) => diffs.push(f64::from(off) - f64::from(ph)),
            (false, true) => offset_only_pixels += 1,
            _ => {}
        }
    }
    if diffs.is_empty() {
        return PhaseOffsetCrossCheck {
            overlap_pixels: 0,
            mean_diff_m: None,
            rms_diff_m: None,
            offset_only_pixels,
            disagreement_flagged: false,
        };
    }
    let n = diffs.len() as f64;
    let mean = diffs.iter().sum::<f64>() / n;
    let rms = (diffs.iter().map(|d| d * d).sum::<f64>() / n).sqrt();
    PhaseOffsetCrossCheck {
        overlap_pixels: diffs.len(),
        mean_diff_m: Some(mean),
        rms_diff_m: Some(rms),
        offset_only_pixels,
        disagreement_flagged: rms > max_rms_m,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn offset_filtering_removes_low_snr_and_outliers_and_crosschecks_phase() {
        let mut raw = vec![0.60f32; 25];
        let mut snr = vec![8.0f32; 25];
        raw[0] = 12.0;
        snr[1] = 1.5;
        let filtered = filter_offset_grid(&raw, &snr, 5, 5, 1.0, OffsetFilterConfig::default());
        assert!(filtered[1].is_nan(), "low-SNR pixel must be masked");
        assert!((filtered[12] - 0.60).abs() < 1e-4, "center shift preserved");

        let mut phase = vec![0.58f32; 25];
        phase[12] = f32::NAN;
        let chk = cross_check_phase_and_offsets(&phase, &filtered, 0.15);
        assert!(chk.overlap_pixels >= 20);
        assert_eq!(chk.offset_only_pixels, 1);
        assert!(!chk.disagreement_flagged);
        assert!(chk.rms_diff_m.unwrap() < 0.05);
    }

    #[test]
    fn goff_clean_strips_coregistration_bias_rejects_speckle_preserves_cluster() {
        let rows = 20;
        let cols = 20;
        let n = rows * cols;
        // Scene-wide 2.40 m range + -0.80 m azimuth coregistration bias on stationary rock
        let mut rg = vec![2.40f32; n];
        let mut az = vec![-0.80f32; n];
        let snr = vec![15.0f32; n];
        let cp = vec![0.60f32; n];
        let mut mask = vec![11u32; n];
        // Mark row 0 out-of-swath (255)
        mask[..cols].fill(255);
        // Inject 3 isolated single-pixel 22 m outliers
        rg[4 * cols + 4] += 22.0;
        rg[6 * cols + 15] += 18.0;
        az[15 * cols + 3] -= 19.0;
        // Inject a coherent 4x4 (16 px) 6.5 m failure cluster at rows 10..14, cols 10..14
        for r in 10..14 {
            for c in 10..14 {
                rg[r * cols + c] += 6.5;
            }
        }
        let res = process_goff_offset_grid(
            &rg,
            &az,
            &snr,
            Some(&cp),
            Some(&mask),
            None,
            rows,
            cols,
            GoffCleanConfig::default(),
        );
        assert!((res.rg_bias_m - 2.40).abs() < 0.05, "rg bias stripped: {}", res.rg_bias_m);
        assert!((res.az_bias_m + 0.80).abs() < 0.05, "az bias stripped: {}", res.az_bias_m);
        assert!(res.noise_floor_median_m.unwrap() < 0.05, "bedrock noise floor ~0: {:?}", res.noise_floor_median_m);
        assert_eq!(res.out_of_swath_px, cols);
        assert_eq!(res.clusters.len(), 1, "only coherent 4x4 cluster survives, not 3 isolated outliers");
        assert!(res.clustered_hi_px >= 12 && res.clustered_hi_px <= 16);
        assert!((res.clusters[0].median_m - 6.5).abs() < 0.25);
    }

    #[test]
    fn goff_all_ice_antarctic_box_uses_spatial_highpass_noise_floor() {
        let rows = 20;
        let cols = 20;
        let n = rows * cols;
        // 100%-ice glacier: smooth 12..25 m shear field across entire box, ZERO stationary bedrock, +-0.3 m noise
        let mut rg = vec![0.0f32; n];
        let mut az = vec![0.0f32; n];
        let snr = vec![14.0f32; n];
        let cp = vec![0.45f32; n];
        let mask = vec![11u32; n];
        for r in 0..rows {
            for c in 0..cols {
                let i = r * cols + c;
                let jitter = if (r + c) % 2 == 0 { 0.30 } else { -0.30 };
                // Non-linear shear (quadratic so planar deramp leaves coherent ~10 m cluster!)
                rg[i] = 12.0 + 0.08 * (r as f32 - 10.0).powi(2) + jitter;
                az[i] = 5.0 + jitter * 0.5;
            }
        }
        let res = process_goff_offset_grid(&rg, &az, &snr, Some(&cp), Some(&mask), None, rows, cols, GoffCleanConfig::default());
        assert!(res.noise_floor_p95_m.unwrap_or(99.0) < 3.0, "all-ice box must not inflate noise floor: {:?}", res.noise_floor_p95_m);
    }
}
