//! Phase 2: Displacement Layer (`GUNW` L-band & S-band)
//!
//! Physics & conventions:
//! - Wavelength is ALWAYS derived from HDF5 metadata `centerFrequency` (Hz): `lambda = C / f`.
//! - Sign convention (NISAR L2 GUNW spec 1.6.0, empirically verified on Mexico City & Campi Flegrei):
//!   positive unwrapped phase = range increase (away from radar / subsidence);
//!   `delta_LOS_mm = -(lambda / (4*pi)) * delta_phase_rad` so positive LOS = toward satellite (uplift),
//!   negative LOS = away from satellite (subsidence).
//! - Ionosphere, troposphere (hydrostatic + wet), and solid Earth tide screens are NOT
//!   pre-applied in NISAR GUNW and are subtracted here with independent on/off toggles.
//! - Sequential 12-day pairs have no triplet closure: cumulative displacement is a chain sum
//!   that detects gaps (breaking the chain, never silently interpolating) and whole-cycle
//!   unwrapping jumps (`~k * lambda / 2`).
//! - Ascending and Descending tracks remain strictly separate until explicit 2D (Vertical / E-W)
//!   decomposition using real `losUnitVectorX/Y` metadata.

use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use std::f64::consts::PI;

pub const SPEED_OF_LIGHT_M_S: f64 = 299_792_458.0;

/// Compute exact radar wavelength in metres from `centerFrequency` (Hz) read from HDF5 metadata.
pub fn wavelength_from_center_freq_hz(center_freq_hz: f64) -> Option<f64> {
    if !center_freq_hz.is_finite() || center_freq_hz <= 0.0 {
        return None;
    }
    Some(SPEED_OF_LIGHT_M_S / center_freq_hz)
}

/// Convert corrected unwrapped phase (radians) to line-of-sight displacement (mm).
/// NISAR L2 GUNW convention: positive `unwrappedPhase` = range increase (subsidence).
/// Output LOS sign: Positive = toward satellite (uplift); Negative = away from satellite (subsidence).
pub fn phase_rad_to_los_mm(phase_rad: f64, wavelength_m: f64) -> f64 {
    -phase_rad * (wavelength_m / (4.0 * PI)) * 1000.0
}

/// Toggleable atmospheric & geophysical phase screen corrections.
#[derive(Debug, Clone, Copy, Serialize, Deserialize)]
pub struct CorrectionFlags {
    pub ionosphere: bool,
    pub troposphere: bool,
    pub solid_earth_tide: bool,
}

impl Default for CorrectionFlags {
    fn default() -> Self {
        Self {
            ionosphere: true,
            troposphere: true,
            solid_earth_tide: true,
        }
    }
}

/// Per-pixel mask thresholds for GUNW displacement.
#[derive(Debug, Clone, Copy, Serialize, Deserialize)]
pub struct MaskConfig {
    pub min_coherence: f32,
    pub require_connected_component_nonzero: bool,
    pub mask_water_layover_shadow: bool,
}

impl Default for MaskConfig {
    fn default() -> Self {
        Self {
            min_coherence: 0.30,
            require_connected_component_nonzero: true,
            mask_water_layover_shadow: true,
        }
    }
}

/// 3D `metadata/radarGrid` lookup table `(nz, ny, nx)` with trilinear interpolation.
#[derive(Debug, Clone)]
pub struct RadarGridLut3D {
    pub heights_m: Vec<f64>,
    pub ys: Vec<f64>,
    pub xs: Vec<f64>,
    /// Row-major `[iz * ny * nx + iy * nx + ix]`.
    pub values: Vec<f64>,
}

impl RadarGridLut3D {
    pub fn sample_trilinear(&self, h_m: f64, y: f64, x: f64) -> Option<f64> {
        let nz = self.heights_m.len();
        let ny = self.ys.len();
        let nx = self.xs.len();
        if nz == 0 || ny == 0 || nx == 0 || self.values.len() != nz * ny * nx {
            return None;
        }
        let (iz0, iz1, tz) = bracket(&self.heights_m, h_m);
        let (iy0, iy1, ty) = bracket(&self.ys, y);
        let (ix0, ix1, tx) = bracket(&self.xs, x);

        let get = |iz: usize, iy: usize, ix: usize| -> f64 {
            self.values[iz * ny * nx + iy * nx + ix]
        };

        let c000 = get(iz0, iy0, ix0);
        let c001 = get(iz0, iy0, ix1);
        let c010 = get(iz0, iy1, ix0);
        let c011 = get(iz0, iy1, ix1);
        let c100 = get(iz1, iy0, ix0);
        let c101 = get(iz1, iy0, ix1);
        let c110 = get(iz1, iy1, ix0);
        let c111 = get(iz1, iy1, ix1);

        let c00 = c000 * (1.0 - tx) + c001 * tx;
        let c01 = c010 * (1.0 - tx) + c011 * tx;
        let c10 = c100 * (1.0 - tx) + c101 * tx;
        let c11 = c110 * (1.0 - tx) + c111 * tx;

        let c0 = c00 * (1.0 - ty) + c01 * ty;
        let c1 = c10 * (1.0 - ty) + c11 * ty;
        let v = c0 * (1.0 - tz) + c1 * tz;
        v.is_finite().then_some(v)
    }
}

/// Find bracketing indices `(i0, i1, t)` in either ascending or descending monotonic coordinates.
fn bracket(coords: &[f64], target: f64) -> (usize, usize, f64) {
    let n = coords.len();
    if n <= 1 {
        return (0, 0, 0.0);
    }
    let ascending = coords[n - 1] >= coords[0];
    if ascending {
        if target <= coords[0] {
            return (0, 0, 0.0);
        }
        if target >= coords[n - 1] {
            return (n - 1, n - 1, 0.0);
        }
        let mut lo = 0usize;
        let mut hi = n - 1;
        while lo + 1 < hi {
            let mid = (lo + hi) / 2;
            if coords[mid] <= target {
                lo = mid;
            } else {
                hi = mid;
            }
        }
        let denom = (coords[hi] - coords[lo]).abs().max(1e-12);
        (lo, hi, ((target - coords[lo]) / denom).clamp(0.0, 1.0))
    } else {
        if target >= coords[0] {
            return (0, 0, 0.0);
        }
        if target <= coords[n - 1] {
            return (n - 1, n - 1, 0.0);
        }
        let mut lo = 0usize;
        let mut hi = n - 1;
        while lo + 1 < hi {
            let mid = (lo + hi) / 2;
            if coords[mid] >= target {
                lo = mid;
            } else {
                hi = mid;
            }
        }
        let denom = (coords[lo] - coords[hi]).abs().max(1e-12);
        (lo, hi, ((coords[lo] - target) / denom).clamp(0.0, 1.0))
    }
}

/// Apply masking and toggleable phase screen corrections to one pixel.
/// Returns `None` if masked out, or `Some(corrected_los_mm)`.
#[allow(clippy::too_many_arguments)]
pub fn correct_and_mask_pixel(
    unwrapped_phase_rad: f32,
    coherence: f32,
    connected_component: u16,
    valid_data_mask: u8,
    water_layover_shadow_masked: bool,
    iono_phase_rad: Option<f32>,
    tropo_hyd_rad: Option<f64>,
    tropo_wet_rad: Option<f64>,
    solid_earth_tide_rad: Option<f64>,
    wavelength_m: f64,
    flags: CorrectionFlags,
    mask_cfg: MaskConfig,
) -> Option<f64> {
    if !unwrapped_phase_rad.is_finite() || !coherence.is_finite() {
        return None;
    }
    if valid_data_mask == 0 {
        return None;
    }
    if coherence < mask_cfg.min_coherence {
        return None;
    }
    if mask_cfg.require_connected_component_nonzero && connected_component == 0 {
        return None;
    }
    if mask_cfg.mask_water_layover_shadow && water_layover_shadow_masked {
        return None;
    }
    // NISAR GUNW fill value for unwrappedPhase is 0.0 when disconnected.
    if unwrapped_phase_rad == 0.0 && connected_component == 0 {
        return None;
    }

    let mut ph = f64::from(unwrapped_phase_rad);
    if flags.ionosphere {
        if let Some(iono) = iono_phase_rad {
            if iono.is_finite() {
                ph -= f64::from(iono);
            }
        }
    }
    if flags.troposphere {
        if let Some(hyd) = tropo_hyd_rad {
            if hyd.is_finite() {
                ph -= hyd;
            }
        }
        if let Some(wet) = tropo_wet_rad {
            if wet.is_finite() {
                ph -= wet;
            }
        }
    }
    if flags.solid_earth_tide {
        if let Some(tide) = solid_earth_tide_rad {
            if tide.is_finite() {
                ph -= tide;
            }
        }
    }

    Some(phase_rad_to_los_mm(ph, wavelength_m))
}

/// Subtract fixed reference region median displacement from a 2D displacement raster (in-place).
/// Returns `(ref_median_mm, ref_valid_count, low_coverage_flag)`.
pub fn apply_fixed_reference(
    los_mm: &mut [f32],
    ref_indices: &[usize],
    min_ref_pixels: usize,
) -> (Option<f64>, usize, bool) {
    let mut ref_vals: Vec<f64> = ref_indices
        .iter()
        .filter_map(|&idx| los_mm.get(idx).copied())
        .filter(|v| v.is_finite())
        .map(f64::from)
        .collect();

    let count = ref_vals.len();
    if count == 0 {
        return (None, 0, true);
    }
    ref_vals.sort_by(|a, b| a.total_cmp(b));
    let median = if count.is_multiple_of(2) {
        0.5 * (ref_vals[count / 2 - 1] + ref_vals[count / 2])
    } else {
        ref_vals[count / 2]
    };

    for v in los_mm.iter_mut() {
        if v.is_finite() {
            *v = (f64::from(*v) - median) as f32;
        }
    }
    (Some(median), count, count < min_ref_pixels)
}

/// One sequential interferometric pair observation for a polygon or pixel.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PairObservation {
    pub granule_id: String,
    pub ref_time: DateTime<Utc>,
    pub sec_time: DateTime<Utc>,
    pub los_mm: f64,
    pub uncertainty_mm: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ChainPoint {
    pub segment_id: usize,
    pub epoch: DateTime<Utc>,
    pub cumulative_mm: f64,
    pub cumulative_sigma_mm: f64,
    pub flags: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ChainSeriesResult {
    pub points: Vec<ChainPoint>,
    pub segment_count: usize,
    pub gap_count: usize,
    pub jump_count: usize,
    pub flags: Vec<String>,
}

/// Build cumulative displacement via sequential chain sum (no triplet closure).
/// - Missing sequential pair breaks the chain (`CHAIN_GAP`, increments `segment_id`, resets cumulative to 0).
/// - Never interpolates across gaps.
/// - Flags whole-cycle unwrapping jumps (`WHOLE_CYCLE_JUMP`) when a pair's step is within
///   `jump_tol_frac` of a non-zero integer multiple of `lambda / 2` (in mm) AND exceeds `min_jump_mm`.
pub fn build_sequential_chain(
    pairs: &[PairObservation],
    wavelength_m: f64,
    max_gap_tolerance_hours: i64,
) -> ChainSeriesResult {
    if pairs.is_empty() {
        return ChainSeriesResult {
            points: Vec::new(),
            segment_count: 0,
            gap_count: 0,
            jump_count: 0,
            flags: Vec::new(),
        };
    }

    let mut ordered = pairs.to_vec();
    ordered.sort_by(|a, b| a.ref_time.cmp(&b.ref_time).then(a.sec_time.cmp(&b.sec_time)));

    let half_wave_mm = (wavelength_m * 0.5) * 1000.0;
    let mut points = Vec::new();
    let mut segment_id = 0usize;
    let mut gap_count = 0usize;
    let mut jump_count = 0usize;
    let mut cum_mm = 0.0f64;
    let mut cum_var = 0.0f64;

    // Anchor first epoch of segment 0 at 0.0 mm
    points.push(ChainPoint {
        segment_id,
        epoch: ordered[0].ref_time,
        cumulative_mm: 0.0,
        cumulative_sigma_mm: 0.0,
        flags: Vec::new(),
    });

    for (i, p) in ordered.iter().enumerate() {
        let mut pt_flags = Vec::new();
        if i > 0 {
            let prev_sec = ordered[i - 1].sec_time;
            let gap_hours = (p.ref_time - prev_sec).num_hours().abs();
            if gap_hours > max_gap_tolerance_hours {
                // Gap breaks the chain: start a new segment anchored at 0.0 (never interpolate!)
                segment_id += 1;
                gap_count += 1;
                cum_mm = 0.0;
                cum_var = 0.0;
                points.push(ChainPoint {
                    segment_id,
                    epoch: p.ref_time,
                    cumulative_mm: 0.0,
                    cumulative_sigma_mm: 0.0,
                    flags: vec!["CHAIN_GAP".to_string()],
                });
            }
        }

        if is_whole_cycle_jump(p.los_mm, half_wave_mm) {
            jump_count += 1;
            pt_flags.push("WHOLE_CYCLE_JUMP".to_string());
        }

        cum_mm += p.los_mm;
        cum_var += p.uncertainty_mm * p.uncertainty_mm;
        points.push(ChainPoint {
            segment_id,
            epoch: p.sec_time,
            cumulative_mm: cum_mm,
            cumulative_sigma_mm: cum_var.sqrt(),
            flags: pt_flags,
        });
    }

    let mut flags = Vec::new();
    if gap_count > 0 {
        flags.push("CHAIN_GAP".to_string());
    }
    if jump_count > 0 {
        flags.push("WHOLE_CYCLE_JUMP".to_string());
    }

    ChainSeriesResult {
        points,
        segment_count: segment_id + 1,
        gap_count,
        jump_count,
        flags,
    }
}

/// Detect whether a displacement step is suspiciously close to a non-zero integer multiple
/// of `lambda / 2` (1 unwrapping cycle = `2*pi` radians = `lambda / 2` LOS displacement).
pub fn is_whole_cycle_jump(step_mm: f64, half_wave_mm: f64) -> bool {
    if !step_mm.is_finite() || !half_wave_mm.is_finite() || half_wave_mm <= 0.0 {
        return false;
    }
    let k = (step_mm / half_wave_mm).round();
    if k.abs() < 1.0 {
        return false;
    }
    let residual = (step_mm - k * half_wave_mm).abs();
    residual <= 0.12 * half_wave_mm
}

/// Result of 2D Ascending + Descending LOS decomposition into Vertical and East–West.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum DecompositionResult {
    VerticalEastWest {
        vertical_mm: f64,
        east_mm: f64,
        vertical_sigma_mm: f64,
        east_sigma_mm: f64,
    },
    LosOnly {
        direction: String,
        los_mm: f64,
        los_sigma_mm: f64,
    },
}

/// Decompose Ascending and Descending LOS measurements using real radarGrid unit vectors
/// `(los_east, los_up)` pointing from ground toward satellite.
/// Falls back to `LosOnly` if either direction is missing or geometry is ill-conditioned.
pub fn decompose_asc_desc(
    asc: Option<(f64, f64, f64, f64)>,  // (los_mm, sigma_mm, u_east, u_up)
    desc: Option<(f64, f64, f64, f64)>, // (los_mm, sigma_mm, u_east, u_up)
) -> Option<DecompositionResult> {
    match (asc, desc) {
        (Some((la, sa, ea, ua)), Some((ld, sd, ed, ud))) => {
            let det = ea * ud - ua * ed;
            if det.abs() < 0.05 {
                return Some(DecompositionResult::LosOnly {
                    direction: "A".into(),
                    los_mm: la,
                    los_sigma_mm: sa,
                });
            }
            let east_mm = (la * ud - ua * ld) / det;
            let vertical_mm = (ea * ld - la * ed) / det;
            let east_sigma_mm = ((ud * sa).powi(2) + (ua * sd).powi(2)).sqrt() / det.abs();
            let vertical_sigma_mm = ((ed * sa).powi(2) + (ea * sd).powi(2)).sqrt() / det.abs();
            Some(DecompositionResult::VerticalEastWest {
                vertical_mm,
                east_mm,
                vertical_sigma_mm,
                east_sigma_mm,
            })
        }
        (Some((la, sa, _, _)), None) => Some(DecompositionResult::LosOnly {
            direction: "A".into(),
            los_mm: la,
            los_sigma_mm: sa,
        }),
        (None, Some((ld, sd, _, _))) => Some(DecompositionResult::LosOnly {
            direction: "D".into(),
            los_mm: ld,
            los_sigma_mm: sd,
        }),
        (None, None) => None,
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum VelocityResult {
    Fitted {
        velocity_mm_yr: f64,
        uncertainty_mm_yr: f64,
        pair_count: usize,
        span_days: f64,
    },
    InsufficientPairs {
        found: usize,
        required: usize,
    },
}

/// Fit linear velocity (`mm/year`) and standard error over a continuous chain segment.
/// Refuses to output `mm/year` when `pair_count < min_pairs`.
pub fn fit_velocity_mm_per_year(
    segment_points: &[ChainPoint],
    min_pairs: usize,
) -> VelocityResult {
    let pair_count = segment_points.len().saturating_sub(1);
    if pair_count < min_pairs || segment_points.len() < 2 {
        return VelocityResult::InsufficientPairs {
            found: pair_count,
            required: min_pairs,
        };
    }

    let t0 = segment_points[0].epoch;
    let xs: Vec<f64> = segment_points
        .iter()
        .map(|p| (p.epoch - t0).num_seconds() as f64 / (365.25 * 86_400.0))
        .collect();
    let ys: Vec<f64> = segment_points.iter().map(|p| p.cumulative_mm).collect();

    let n = xs.len() as f64;
    let mx = xs.iter().sum::<f64>() / n;
    let my = ys.iter().sum::<f64>() / n;
    let sxx: f64 = xs.iter().map(|x| (x - mx).powi(2)).sum();
    if sxx <= 1e-12 {
        return VelocityResult::InsufficientPairs {
            found: pair_count,
            required: min_pairs,
        };
    }
    let sxy: f64 = xs.iter().zip(ys.iter()).map(|(x, y)| (x - mx) * (y - my)).sum();
    let slope = sxy / sxx;
    let intercept = my - slope * mx;

    let dof = (xs.len() as f64 - 2.0).max(1.0);
    let rss: f64 = xs
        .iter()
        .zip(ys.iter())
        .map(|(x, y)| (y - (intercept + slope * x)).powi(2))
        .sum();
    let sigma_y = (rss / dof).sqrt();
    let uncertainty_mm_yr = sigma_y / sxx.sqrt();
    let span_days = (segment_points.last().unwrap().epoch - t0).num_seconds() as f64 / 86_400.0;

    VelocityResult::Fitted {
        velocity_mm_yr: slope,
        uncertainty_mm_yr,
        pair_count,
        span_days,
    }
}


/// Decode NASA NISAR L2 32-bit `mask` pixel value:
/// Returns `(in_swath, is_water, has_anomaly)`.
pub fn decode_nisar_mask_u32(val: u32) -> (bool, bool, bool) {
    crate::layers::offsets::decode_nisar_mask(val)
}

/// Fit and subtract an iteratively-reweighted 2D plane (`a + b*x + c*y`) over `ref_mask` in-place.
/// Removes residual orbital and long-wavelength atmospheric/ionospheric ramps anchored to a stable area.
pub fn deramp_plane_2d(
    grid: &mut [f32],
    ref_mask: &[bool],
    rows: usize,
    cols: usize,
) -> Option<(f64, f64, f64)> {
    crate::layers::offsets::deramp_plane_2d_f32(grid, ref_mask, rows, cols)
}

fn solve_4x4(mut a: [[f64; 4]; 4], mut b: [f64; 4]) -> Option<[f64; 4]> {
    for col in 0..4 {
        let mut piv = col;
        for r in (col + 1)..4 {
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
        for r in (col + 1)..4 {
            let f = a[r][col] / div;
            for c in col..4 {
                a[r][c] -= f * a[col][c];
            }
            b[r] -= f * b[col];
        }
    }
    let mut x = [0.0f64; 4];
    for r in (0..4).rev() {
        let mut s = b[r];
        for c in (r + 1)..4 {
            s -= a[r][c] * x[c];
        }
        x[r] = s / a[r][r];
    }
    x.iter().all(|v| v.is_finite()).then_some(x)
}

/// Jointly fit and subtract an iteratively-reweighted 2D plane + topography-correlated term
/// (`a + b*x + c*y + d*h_km`) over `ref_mask` in-place to remove both orbital ramp and
/// stratified tropospheric delay correlated with elevation.
pub fn deramp_plane_and_topo(
    grid: &mut [f32],
    elev_m: &[f32],
    ref_mask: &[bool],
    rows: usize,
    cols: usize,
) -> Option<(f64, f64, f64, f64)> {
    assert_eq!(grid.len(), rows * cols);
    assert_eq!(elev_m.len(), rows * cols);
    assert_eq!(ref_mask.len(), rows * cols);
    let rf = rows.max(1) as f64;
    let cf = cols.max(1) as f64;
    let mut pts: Vec<(f64, f64, f64, f64)> = Vec::new();
    for r in 0..rows {
        let y = (r as f64 - 0.5 * rf) / rf;
        for c in 0..cols {
            let i = r * cols + c;
            if ref_mask[i] && grid[i].is_finite() && elev_m[i].is_finite() {
                let x = (c as f64 - 0.5 * cf) / cf;
                let h = f64::from(elev_m[i]) * 0.001; // km
                pts.push((x, y, h, f64::from(grid[i])));
            }
        }
    }
    if pts.len() < 30 {
        return deramp_plane_2d(grid, ref_mask, rows, cols).map(|(a, b, c)| (a, b, c, 0.0));
    }
    let fit = |subset: &[(f64, f64, f64, f64)]| -> Option<[f64; 4]> {
        let mut ata = [[0.0f64; 4]; 4];
        let mut atb = [0.0f64; 4];
        for &(x, y, h, z) in subset {
            let row = [1.0, x, y, h];
            for i in 0..4 {
                atb[i] += row[i] * z;
                for j in 0..4 {
                    ata[i][j] += row[i] * row[j];
                }
            }
        }
        solve_4x4(ata, atb)
    };
    let mut coef = fit(&pts)?;
    let res: Vec<f64> = pts
        .iter()
        .map(|&(x, y, h, z)| z - (coef[0] + coef[1] * x + coef[2] * y + coef[3] * h))
        .collect();
    let mut rs = res.clone();
    rs.sort_by(|a, b| a.total_cmp(b));
    let med = rs[rs.len() / 2];
    let mut devs: Vec<f64> = res.iter().map(|&r| (r - med).abs()).collect();
    devs.sort_by(|a, b| a.total_cmp(b));
    let mad = 1.4826 * devs[devs.len() / 2];
    let tol = (2.5 * mad).max(0.5);
    let inl: Vec<(f64, f64, f64, f64)> = pts
        .iter()
        .zip(res.iter())
        .filter(|(_, r)| (*r - med).abs() <= tol)
        .map(|(&p, _)| p)
        .collect();
    if inl.len() >= 30 {
        if let Some(c2) = fit(&inl) {
            coef = c2;
        }
    }
    for r in 0..rows {
        let y = (r as f64 - 0.5 * rf) / rf;
        for c in 0..cols {
            let i = r * cols + c;
            if grid[i].is_finite() && elev_m[i].is_finite() {
                let x = (c as f64 - 0.5 * cf) / cf;
                let h = f64::from(elev_m[i]) * 0.001;
                let model = coef[0] + coef[1] * x + coef[2] * y + coef[3] * h;
                grid[i] = (f64::from(grid[i]) - model) as f32;
            }
        }
    }
    Some((coef[0], coef[1], coef[2], coef[3]))
}

/// Compute `(median_mm, rms_mm, count)` over finite pixels inside `ref_mask` for empirical uncertainty estimation.
pub fn compute_stable_ref_stats(grid: &[f32], ref_mask: &[bool]) -> (Option<f64>, Option<f64>, usize) {
    let mut vals: Vec<f64> = grid
        .iter()
        .zip(ref_mask.iter())
        .filter(|(&v, &m)| m && v.is_finite())
        .map(|(&v, _)| f64::from(v))
        .collect();
    let n = vals.len();
    if n == 0 {
        return (None, None, 0);
    }
    vals.sort_by(|a, b| a.total_cmp(b));
    let med = vals[n / 2];
    let rms = (vals.iter().map(|v| v * v).sum::<f64>() / n as f64).sqrt();
    (Some(med), Some(rms), n)
}

#[cfg(test)]
mod tests {
    use super::*;
    use chrono::TimeZone;

    #[test]
    fn wavelength_and_sign_convention_with_iono_toggle() {
        let lam_l = wavelength_from_center_freq_hz(1_239_000_000.0).unwrap();
        assert!((lam_l - 0.241963).abs() < 1e-4);

        // Subsidence = positive unwrapped phase (range increase) -> negative LOS mm
        let mm_no_corr = correct_and_mask_pixel(
            2.0,
            0.75,
            1,
            1,
            false,
            Some(-0.5),
            Some(0.1),
            Some(0.05),
            Some(0.02),
            lam_l,
            CorrectionFlags {
                ionosphere: false,
                troposphere: false,
                solid_earth_tide: false,
            },
            MaskConfig::default(),
        )
        .unwrap();
        assert!(mm_no_corr < -38.0 && mm_no_corr > -39.0);

        // With ionosphere (+0.5 rad) subtracted -> phase = +1.5 rad -> ~-28.88 mm
        let mm_iono = correct_and_mask_pixel(
            2.0,
            0.75,
            1,
            1,
            false,
            Some(0.5),
            None,
            None,
            None,
            lam_l,
            CorrectionFlags {
                ionosphere: true,
                troposphere: false,
                solid_earth_tide: false,
            },
            MaskConfig::default(),
        )
        .unwrap();
        assert!((mm_iono - phase_rad_to_los_mm(1.5, lam_l)).abs() < 1e-6);

        // Masked when connected_component == 0 or coherence < min or water/layover/shadow
        assert!(correct_and_mask_pixel(
            -2.0, 0.75, 0, 1, false, None, None, None, None, lam_l,
            CorrectionFlags::default(), MaskConfig::default()
        ).is_none());
        assert!(correct_and_mask_pixel(
            -2.0, 0.15, 1, 1, false, None, None, None, None, lam_l,
            CorrectionFlags::default(), MaskConfig::default()
        ).is_none());
        assert!(correct_and_mask_pixel(
            -2.0, 0.75, 1, 1, true, None, None, None, None, lam_l,
            CorrectionFlags::default(), MaskConfig::default()
        ).is_none());
    }

    #[test]
    fn trilinear_radar_grid_lut_interpolation() {
        let lut = RadarGridLut3D {
            heights_m: vec![0.0, 1000.0],
            ys: vec![100.0, 0.0], // descending UTM northings
            xs: vec![0.0, 100.0],
            // f(h, y, x) = h/1000 + y/100 + x/100
            values: vec![
                1.0, 2.0, 0.0, 1.0, // h=0: (y=100,x=0)=1, (100,100)=2, (0,0)=0, (0,100)=1
                2.0, 3.0, 1.0, 2.0, // h=1000
            ],
        };
        let v = lut.sample_trilinear(500.0, 50.0, 50.0).unwrap();
        assert!((v - 1.5).abs() < 1e-9);
    }

    #[test]
    fn fixed_reference_subtraction_and_low_coverage_flag() {
        let mut grid = vec![10.0f32, 12.0, 14.0, -20.0, f32::NAN];
        let (med, cnt, low) = apply_fixed_reference(&mut grid, &[0, 1, 2], 5);
        assert_eq!(cnt, 3);
        assert!(low);
        assert!((med.unwrap() - 12.0).abs() < 1e-6);
        assert!((grid[3] - (-32.0)).abs() < 1e-5);
        assert!(grid[4].is_nan());
    }

    #[test]
    fn sequential_chain_flags_gap_and_whole_cycle_jump_without_interpolating() {
        let lam_l = wavelength_from_center_freq_hz(1_239_000_000.0).unwrap(); // half-wave ~120.98 mm
        let d = |day: u32| Utc.with_ymd_and_hms(2026, 10, day, 0, 0, 0).unwrap();
        let pairs = vec![
            PairObservation { granule_id: "p1".into(), ref_time: d(1), sec_time: d(13), los_mm: -10.0, uncertainty_mm: 2.0 },
            // Missing Oct 13 -> Oct 25! Next pair starts Nov 6 (gap!)
            PairObservation {
                granule_id: "p2".into(),
                ref_time: Utc.with_ymd_and_hms(2026, 11, 6, 0, 0, 0).unwrap(),
                sec_time: Utc.with_ymd_and_hms(2026, 11, 18, 0, 0, 0).unwrap(),
                los_mm: 121.0, // ~1 L-band half-wavelength jump!
                uncertainty_mm: 2.0,
            },
        ];
        let res = build_sequential_chain(&pairs, lam_l, 24);
        assert_eq!(res.segment_count, 2);
        assert_eq!(res.gap_count, 1);
        assert_eq!(res.jump_count, 1);
        assert!(res.flags.contains(&"CHAIN_GAP".to_string()));
        assert!(res.flags.contains(&"WHOLE_CYCLE_JUMP".to_string()));
        // Segment 1 re-anchored at 0.0 (never interpolated across the gap!)
        let seg1_start = res.points.iter().find(|p| p.segment_id == 1).unwrap();
        assert!((seg1_start.cumulative_mm - 0.0).abs() < 1e-9);
    }

    #[test]
    fn asc_desc_decomposition_and_velocity_min_pairs_gate() {
        // True motion: vertical = -50 mm (subsidence), east = +10 mm
        // Typical NISAR left-looking incidence ~38 deg: u_up ~ 0.788, u_east ~ +/-0.60
        let (ea, ua) = (-0.60, 0.788);
        let (ed, ud) = (0.60, 0.788);
        let la = ea * 10.0 + ua * (-50.0);
        let ld = ed * 10.0 + ud * (-50.0);
        let dec = decompose_asc_desc(Some((la, 2.0, ea, ua)), Some((ld, 2.0, ed, ud))).unwrap();
        match dec {
            DecompositionResult::VerticalEastWest { vertical_mm, east_mm, .. } => {
                assert!((vertical_mm - (-50.0)).abs() < 1e-6);
                assert!((east_mm - 10.0).abs() < 1e-6);
            }
            _ => panic!("expected VerticalEastWest"),
        }

        // Single direction falls back cleanly to LosOnly
        let single = decompose_asc_desc(Some((la, 2.0, ea, ua)), None).unwrap();
        assert!(matches!(single, DecompositionResult::LosOnly { direction, .. } if direction == "A"));

        // Velocity fit refuses below min_pairs_for_velocity
        let t0 = Utc.with_ymd_and_hms(2026, 1, 1, 0, 0, 0).unwrap();
        let pts: Vec<ChainPoint> = (0..5)
            .map(|i| ChainPoint {
                segment_id: 0,
                epoch: t0 + chrono::Duration::days(12 * i),
                cumulative_mm: -2.0 * (i as f64), // -2 mm per 12 days = -60.875 mm/yr
                cumulative_sigma_mm: 1.5,
                flags: Vec::new(),
            })
            .collect();
        assert!(matches!(
            fit_velocity_mm_per_year(&pts[..3], 4),
            VelocityResult::InsufficientPairs { found: 2, required: 4 }
        ));
        match fit_velocity_mm_per_year(&pts, 4) {
            VelocityResult::Fitted { velocity_mm_yr, pair_count, .. } => {
                assert_eq!(pair_count, 4);
                assert!((velocity_mm_yr - (-60.875)).abs() < 0.05);
            }
            other => panic!("expected Fitted, got {other:?}"),
        }
    }

    #[test]
    fn planar_and_topo_deramp_strips_ramp_and_stratified_tropo() {
        let rows = 16usize;
        let cols = 16usize;
        let mut grid = vec![0.0f32; rows * cols];
        let mut elev = vec![0.0f32; rows * cols];
        let mut ref_m = vec![true; rows * cols];
        for r in 0..rows {
            for c in 0..cols {
                let i = r * cols + c;
                let x = (c as f64 - 8.0) / 16.0;
                let y = (r as f64 - 8.0) / 16.0;
                // Synthetic volcanic rim elevation (0 to 500 m)
                let h_m = ((r as f64 - 8.0).hypot(c as f64 - 8.0) * 60.0).min(500.0);
                elev[i] = h_m as f32;
                // Synthetic planar ramp + 30 mm/km stratified troposphere + localized +25 mm uplift in center
                let mut v = 12.0 + 40.0 * x - 25.0 * y + 30.0 * (h_m * 0.001);
                if (r as isize - 8).abs() <= 1 && (c as isize - 8).abs() <= 1 {
                    v += 25.0;
                    ref_m[i] = false;
                }
                grid[i] = v as f32;
            }
        }
        let coef = deramp_plane_and_topo(&mut grid, &elev, &ref_m, rows, cols).unwrap();
        assert!((coef.3 - 30.0).abs() < 0.5, "stratified tropo slope recovered: {}", coef.3);
        let (_, rms, _) = compute_stable_ref_stats(&grid, &ref_m);
        assert!(rms.unwrap() < 0.1, "stable reference RMS collapsed to ~0: {:?}", rms);
        assert!((grid[8 * cols + 8] - 25.0).abs() < 0.2, "central uplift signal preserved: {}", grid[8 * cols + 8]);
    }
}
