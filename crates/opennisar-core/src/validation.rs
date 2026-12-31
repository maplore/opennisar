//! ISO/TS 19159-3 Permanent GNSS & Corner-Reflector Validation Harness (`#![forbid(unsafe_code)]`).
//!
//! Parses public permanent GNSS daily time series (Nevada Geodetic Lab `.tenv3` or generic
//! `YYYY-MM-DD,east_m,north_m,up_m` CSV), projects 3D ENU displacements into NISAR radar
//! Line-of-Sight (LOS), aligns to a common reference epoch, and computes RMS error, bias,
//! Pearson correlation, and linear velocity agreement against multi-pass `GUNW` displacements.

use chrono::NaiveDate;
use serde::{Deserialize, Serialize};

/// Radar look side relative to spacecraft along-track heading.
/// NASA–ISRO NISAR is left-looking (`LookDirection::Left`); Sentinel-1 / ALOS are right-looking.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum LookDirection {
    Left,
    Right,
}

impl LookDirection {
    pub fn parse_str(s: &str) -> Result<Self, String> {
        match s.trim().to_ascii_lowercase().as_str() {
            "left" | "l" => Ok(Self::Left),
            "right" | "r" => Ok(Self::Right),
            other => Err(format!("Unsupported look direction '{other}' (expected 'left' or 'right')")),
        }
    }
}

/// Single daily permanent GNSS station observation in local ENU coordinates (metres).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct GnssObservation {
    pub date: NaiveDate,
    pub east_m: f64,
    pub north_m: f64,
    pub up_m: f64,
}

/// Single NISAR multi-pass LOS displacement epoch (mm, positive = toward satellite / uplift).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct NisarEpoch {
    pub date: NaiveDate,
    pub los_mm: f64,
}

/// Matched NISAR vs GNSS validation epoch (re-referenced to first matched epoch `t0`).
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MatchedEpoch {
    pub nisar_date: NaiveDate,
    pub gnss_date: NaiveDate,
    pub day_offset: i64,
    pub nisar_los_mm: f64,
    pub gnss_los_mm: f64,
    pub residual_mm: f64,
}

/// ISO/TS 19159-3 validation summary comparing a NISAR displacement series against permanent GNSS.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct GnssValidationReport {
    pub standard: String,
    pub station_id: String,
    pub corridor_id: String,
    pub look_direction: LookDirection,
    pub incidence_deg: f64,
    pub heading_deg: f64,
    pub los_unit_enu: [f64; 3],
    pub max_day_gap: i64,
    pub max_rms_mm: f64,
    pub matched_epochs: usize,
    pub rms_error_mm: Option<f64>,
    pub mean_bias_mm: Option<f64>,
    pub max_abs_error_mm: Option<f64>,
    pub pearson_r: Option<f64>,
    pub nisar_velocity_mm_yr: Option<f64>,
    pub gnss_velocity_mm_yr: Option<f64>,
    pub velocity_diff_mm_yr: Option<f64>,
    pub iso_19159_3_pass: bool,
    pub epochs: Vec<MatchedEpoch>,
}

/// Compute the ENU unit vector `[u_E, u_N, u_U]` pointing from ground target toward satellite
/// (positive LOS = uplift / motion toward satellite).
pub fn los_unit_vector(incidence_deg: f64, heading_deg: f64, look: LookDirection) -> [f64; 3] {
    let inc = incidence_deg.to_radians();
    let look_az_deg = match look {
        LookDirection::Left => heading_deg - 90.0,
        LookDirection::Right => heading_deg + 90.0,
    };
    let look_az = look_az_deg.to_radians();
    let u_e = -inc.sin() * look_az.sin();
    let u_n = -inc.sin() * look_az.cos();
    let u_u = inc.cos();
    [u_e, u_n, u_u]
}

fn parse_ngl_yymmmdd(tok: &str) -> Result<NaiveDate, String> {
    if tok.len() != 7 {
        return Err(format!("Invalid NGL YYMMMDD date token: '{tok}'"));
    }
    let yy: i32 = tok[0..2]
        .parse()
        .map_err(|_| format!("Invalid year in '{tok}'"))?;
    let year = if yy >= 80 { 1900 + yy } else { 2000 + yy };
    let month = match &tok[2..5].to_ascii_uppercase()[..] {
        "JAN" => 1,
        "FEB" => 2,
        "MAR" => 3,
        "APR" => 4,
        "MAY" => 5,
        "JUN" => 6,
        "JUL" => 7,
        "AUG" => 8,
        "SEP" => 9,
        "OCT" => 10,
        "NOV" => 11,
        "DEC" => 12,
        m => return Err(format!("Invalid month '{m}' in '{tok}'")),
    };
    let day: u32 = tok[5..7]
        .parse()
        .map_err(|_| format!("Invalid day in '{tok}'"))?;
    NaiveDate::from_ymd_opt(year, month, day)
        .ok_or_else(|| format!("Invalid calendar date in '{tok}'"))
}

/// Parse Nevada Geodetic Lab `.tenv3` whitespace-delimited GNSS station time series.
/// Expected columns: `site YYMMMDD yyyy.yyyy __MJD week d reflon _e0(m) __east(m) ____n0(m) _north(m) u0(m) ____up(m) ...`
pub fn parse_ngl_tenv3(text: &str) -> Result<Vec<GnssObservation>, String> {
    let mut out = Vec::new();
    for line in text.lines() {
        let trimmed = line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') || trimmed.starts_with("site ") {
            continue;
        }
        let cols: Vec<&str> = trimmed.split_whitespace().collect();
        if cols.len() < 13 {
            continue;
        }
        let date = parse_ngl_yymmmdd(cols[1])?;
        let e0: f64 = cols[7].parse().map_err(|e| format!("bad e0: {e}"))?;
        let east: f64 = cols[8].parse().map_err(|e| format!("bad east: {e}"))?;
        let n0: f64 = cols[9].parse().map_err(|e| format!("bad n0: {e}"))?;
        let north: f64 = cols[10].parse().map_err(|e| format!("bad north: {e}"))?;
        let u0: f64 = cols[11].parse().map_err(|e| format!("bad u0: {e}"))?;
        let up: f64 = cols[12].parse().map_err(|e| format!("bad up: {e}"))?;
        let (east_m, north_m, up_m) = (e0 + east, n0 + north, u0 + up);
        if east_m.is_finite() && north_m.is_finite() && up_m.is_finite() {
            out.push(GnssObservation {
                date,
                east_m,
                north_m,
                up_m,
            });
        }
    }
    out.sort_by_key(|o| o.date);
    Ok(out)
}

/// Parse generic GNSS CSV (`date_iso,east_m,north_m,up_m`), skipping header or `#` comments.
pub fn parse_gnss_csv(text: &str) -> Result<Vec<GnssObservation>, String> {
    let mut out = Vec::new();
    for line in text.lines() {
        let trimmed = line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            continue;
        }
        let cols: Vec<&str> = trimmed.split(',').map(str::trim).collect();
        if cols.len() < 4 || cols[0].eq_ignore_ascii_case("date") || cols[0].eq_ignore_ascii_case("date_iso") {
            continue;
        }
        let date = NaiveDate::parse_from_str(cols[0], "%Y-%m-%d")
            .map_err(|e| format!("Invalid GNSS CSV date '{}': {e}", cols[0]))?;
        let east_m: f64 = cols[1].parse().map_err(|e| format!("bad east_m: {e}"))?;
        let north_m: f64 = cols[2].parse().map_err(|e| format!("bad north_m: {e}"))?;
        let up_m: f64 = cols[3].parse().map_err(|e| format!("bad up_m: {e}"))?;
        if east_m.is_finite() && north_m.is_finite() && up_m.is_finite() {
            out.push(GnssObservation {
                date,
                east_m,
                north_m,
                up_m,
            });
        }
    }
    out.sort_by_key(|o| o.date);
    Ok(out)
}

/// Parse NISAR LOS displacement CSV (`date_iso,los_mm`), skipping header or `#` comments.
pub fn parse_nisar_csv(text: &str) -> Result<Vec<NisarEpoch>, String> {
    let mut out = Vec::new();
    for line in text.lines() {
        let trimmed = line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            continue;
        }
        let cols: Vec<&str> = trimmed.split(',').map(str::trim).collect();
        if cols.len() < 2 || cols[0].eq_ignore_ascii_case("date") || cols[0].eq_ignore_ascii_case("date_iso") {
            continue;
        }
        let date = NaiveDate::parse_from_str(cols[0], "%Y-%m-%d")
            .map_err(|e| format!("Invalid NISAR CSV date '{}': {e}", cols[0]))?;
        let los_mm: f64 = cols[1].parse().map_err(|e| format!("bad los_mm: {e}"))?;
        if los_mm.is_finite() {
            out.push(NisarEpoch { date, los_mm });
        }
    }
    out.sort_by_key(|e| e.date);
    Ok(out)
}

fn linear_slope_mm_yr(xs_years: &[f64], ys_mm: &[f64]) -> Option<f64> {
    if xs_years.len() < 2 || xs_years.len() != ys_mm.len() {
        return None;
    }
    let n = xs_years.len() as f64;
    let mx = xs_years.iter().sum::<f64>() / n;
    let my = ys_mm.iter().sum::<f64>() / n;
    let mut num = 0.0;
    let mut den = 0.0;
    for (&x, &y) in xs_years.iter().zip(ys_mm.iter()) {
        let dx = x - mx;
        num += dx * (y - my);
        den += dx * dx;
    }
    if den.abs() < 1e-12 {
        None
    } else {
        Some(num / den)
    }
}

fn pearson_correlation(xs: &[f64], ys: &[f64]) -> Option<f64> {
    if xs.len() < 2 || xs.len() != ys.len() {
        return None;
    }
    let n = xs.len() as f64;
    let mx = xs.iter().sum::<f64>() / n;
    let my = ys.iter().sum::<f64>() / n;
    let mut num = 0.0;
    let mut dx2 = 0.0;
    let mut dy2 = 0.0;
    for (&x, &y) in xs.iter().zip(ys.iter()) {
        let dx = x - mx;
        let dy = y - my;
        num += dx * dy;
        dx2 += dx * dx;
        dy2 += dy * dy;
    }
    let denom = (dx2 * dy2).sqrt();
    if denom < 1e-12 {
        None
    } else {
        Some((num / denom).clamp(-1.0, 1.0))
    }
}

/// Validate a NISAR multi-pass LOS displacement series against permanent GNSS observations.
#[allow(clippy::too_many_arguments)]
pub fn validate_against_gnss(
    station_id: &str,
    corridor_id: &str,
    gnss: &[GnssObservation],
    nisar: &[NisarEpoch],
    incidence_deg: f64,
    heading_deg: f64,
    look: LookDirection,
    max_day_gap: i64,
    max_rms_mm: f64,
) -> GnssValidationReport {
    let los_unit_enu = los_unit_vector(incidence_deg, heading_deg, look);
    let mut raw_matches: Vec<(NaiveDate, NaiveDate, i64, f64, f64)> = Vec::new();

    for ne in nisar {
        if !ne.los_mm.is_finite() {
            continue;
        }
        let best = gnss
            .iter()
            .filter_map(|g| {
                let gap = (g.date - ne.date).num_days();
                if gap.abs() <= max_day_gap {
                    Some((gap.abs(), gap, g))
                } else {
                    None
                }
            })
            .min_by_key(|(abs_gap, _, _)| *abs_gap);

        if let Some((_, gap, g)) = best {
            let gnss_los_mm = (g.east_m * los_unit_enu[0]
                + g.north_m * los_unit_enu[1]
                + g.up_m * los_unit_enu[2])
                * 1000.0;
            raw_matches.push((ne.date, g.date, gap, ne.los_mm, gnss_los_mm));
        }
    }

    if raw_matches.is_empty() {
        return GnssValidationReport {
            standard: "ISO/TS 19159-3".to_string(),
            station_id: station_id.to_string(),
            corridor_id: corridor_id.to_string(),
            look_direction: look,
            incidence_deg,
            heading_deg,
            los_unit_enu,
            max_day_gap,
            max_rms_mm,
            matched_epochs: 0,
            rms_error_mm: None,
            mean_bias_mm: None,
            max_abs_error_mm: None,
            pearson_r: None,
            nisar_velocity_mm_yr: None,
            gnss_velocity_mm_yr: None,
            velocity_diff_mm_yr: None,
            iso_19159_3_pass: false,
            epochs: Vec::new(),
        };
    }

    raw_matches.sort_by_key(|m| m.0);
    let t0_date = raw_matches[0].0;
    let nisar_ref = raw_matches[0].3;
    let gnss_ref = raw_matches[0].4;

    let mut epochs = Vec::with_capacity(raw_matches.len());
    let mut ts_yr = Vec::with_capacity(raw_matches.len());
    let mut nisar_vals = Vec::with_capacity(raw_matches.len());
    let mut gnss_vals = Vec::with_capacity(raw_matches.len());
    let mut resids = Vec::with_capacity(raw_matches.len());

    for (nd, gd, gap, nl, gl) in raw_matches {
        let n_rel = nl - nisar_ref;
        let g_rel = gl - gnss_ref;
        let res = n_rel - g_rel;
        ts_yr.push((nd - t0_date).num_days() as f64 / 365.25);
        nisar_vals.push(n_rel);
        gnss_vals.push(g_rel);
        resids.push(res);
        epochs.push(MatchedEpoch {
            nisar_date: nd,
            gnss_date: gd,
            day_offset: gap,
            nisar_los_mm: n_rel,
            gnss_los_mm: g_rel,
            residual_mm: res,
        });
    }

    let n = resids.len() as f64;
    let mean_bias = resids.iter().sum::<f64>() / n;
    let rms = (resids.iter().map(|r| r * r).sum::<f64>() / n).sqrt();
    let max_abs = resids.iter().map(|r| r.abs()).fold(0.0f64, f64::max);
    let pearson_r = pearson_correlation(&nisar_vals, &gnss_vals);
    let nisar_vel = linear_slope_mm_yr(&ts_yr, &nisar_vals);
    let gnss_vel = linear_slope_mm_yr(&ts_yr, &gnss_vals);
    let vel_diff = match (nisar_vel, gnss_vel) {
        (Some(nv), Some(gv)) => Some(nv - gv),
        _ => None,
    };

    GnssValidationReport {
        standard: "ISO/TS 19159-3".to_string(),
        station_id: station_id.to_string(),
        corridor_id: corridor_id.to_string(),
        look_direction: look,
        incidence_deg,
        heading_deg,
        los_unit_enu,
        max_day_gap,
        max_rms_mm,
        matched_epochs: epochs.len(),
        rms_error_mm: Some(rms),
        mean_bias_mm: Some(mean_bias),
        max_abs_error_mm: Some(max_abs),
        pearson_r,
        nisar_velocity_mm_yr: nisar_vel,
        gnss_velocity_mm_yr: gnss_vel,
        velocity_diff_mm_yr: vel_diff,
        iso_19159_3_pass: epochs.len() >= 2 && rms <= max_rms_mm,
        epochs,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn los_unit_vector_distinguishes_nisar_left_vs_right_looking() {
        // Ascending due North (heading = 0 deg), incidence = 30 deg:
        // Left-looking (NISAR) looks West -> target-to-satellite vector points +East (+0.5) & +Up
        let left = los_unit_vector(30.0, 0.0, LookDirection::Left);
        assert!((left[0] - 0.5).abs() < 1e-9);
        assert!(left[1].abs() < 1e-9);
        assert!((left[2] - 30.0f64.to_radians().cos()).abs() < 1e-9);

        // Right-looking (Sentinel-1) looks East -> target-to-satellite vector points -East (-0.5) & +Up
        let right = los_unit_vector(30.0, 0.0, LookDirection::Right);
        assert!((right[0] + 0.5).abs() < 1e-9);
        assert!(right[1].abs() < 1e-9);
        assert!((right[2] - 30.0f64.to_radians().cos()).abs() < 1e-9);
    }

    #[test]
    fn parses_ngl_tenv3_and_validates_subsiding_corridor_within_iso_gate() {
        let tenv3 = "\
site YYMMMDD yyyy.yyyy __MJD week d reflon _e0(m) __east(m) ____n0(m) _north(m) u0(m) ____up(m) _ant(m) sig_e sig_n sig_u
RITE 26JUL01 2026.4969 61222 2425 3 -14.12 0 0.0000 0 0.0000 0  0.0000 0.0 0.001 0.001 0.002
RITE 26AUG06 2026.5955 61258 2430 4 -14.12 0 0.0000 0 0.0000 0 -0.0120 0.0 0.001 0.001 0.002
RITE 26SEP11 2026.6940 61294 2435 5 -14.12 0 0.0000 0 0.0000 0 -0.0240 0.0 0.001 0.001 0.002
RITE 26OCT17 2026.7926 61330 2440 6 -14.12 0 0.0000 0 0.0000 0 -0.0360 0.0 0.001 0.001 0.002
";
        let gnss = parse_ngl_tenv3(tenv3).expect("parse tenv3");
        assert_eq!(gnss.len(), 4);

        let cos_inc = 38.0f64.to_radians().cos();
        let nisar_csv = format!(
            "date_iso,los_mm\n\
             2026-07-01,0.0\n\
             2026-08-06,{:.3}\n\
             2026-09-12,{:.3}\n\
             2026-10-17,{:.3}\n",
            -12.0 * cos_inc - 0.4,
            -24.0 * cos_inc + 0.5,
            -36.0 * cos_inc - 0.3
        );
        let nisar = parse_nisar_csv(&nisar_csv).expect("parse nisar csv");
        let rep = validate_against_gnss(
            "RITE",
            "campi_flegrei_it",
            &gnss,
            &nisar,
            38.0,
            -12.0,
            LookDirection::Left,
            3,
            10.0,
        );
        assert_eq!(rep.matched_epochs, 4);
        assert!(rep.iso_19159_3_pass);
        assert!(rep.rms_error_mm.unwrap() < 1.0);
        assert!(rep.pearson_r.unwrap() > 0.99);
        assert!(rep.velocity_diff_mm_yr.unwrap().abs() < 3.0);
    }

    #[test]
    fn rejects_uncorrected_biased_series_and_handles_empty_overlap() {
        let gnss = parse_gnss_csv(
            "date_iso,east_m,north_m,up_m\n\
             2026-07-01,0.0,0.0,0.000\n\
             2026-09-01,0.0,0.0,-0.002\n\
             2026-11-01,0.0,0.0,-0.004\n",
        )
        .expect("parse gnss csv");
        let bad_nisar = parse_nisar_csv(
            "date_iso,los_mm\n\
             2026-07-01,0.0\n\
             2026-09-01,25.0\n\
             2026-11-01,52.0\n",
        )
        .expect("parse nisar csv");
        let fail = validate_against_gnss(
            "TEST",
            "test_corridor",
            &gnss,
            &bad_nisar,
            38.0,
            -12.0,
            LookDirection::Left,
            3,
            10.0,
        );
        assert!(!fail.iso_19159_3_pass);
        assert!(fail.rms_error_mm.unwrap() > 25.0);

        let far_nisar = parse_nisar_csv("date_iso,los_mm\n2025-01-01,0.0\n").unwrap();
        let empty = validate_against_gnss(
            "TEST",
            "test_corridor",
            &gnss,
            &far_nisar,
            38.0,
            -12.0,
            LookDirection::Left,
            3,
            10.0,
        );
        assert_eq!(empty.matched_epochs, 0);
        assert!(!empty.iso_19159_3_pass);
        assert!(empty.rms_error_mm.is_none());
    }
}
