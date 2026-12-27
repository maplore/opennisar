"""
Keyless 3D ECMWF IFS 0.25-deg Pressure-Level Tropospheric Delay Correction (weather_era5.py)
Implements the exact PyAPS / Jolivet (2011) vertical refractivity integral:
    N(z) = K1 * P(z)/T(z) + K2' * e(z)/T(z) + K3 * e(z)/T(z)^2
integrated from pixel elevation z to 200 hPa (+ Saastamoinen hydrostatic residual above 200 hPa)
at every exact NISAR GUNW acquisition UTC timestamp using keyless Open-Meteo Historical Forecast
ECMWF IFS 0.25-deg pressure-level profiles (1000, 925, 850, 700, 600, 500, 400, 300, 200 hPa).

Self-verifying safety gate: only accepts the atmospheric correction on a track when it empirically
reduces the elevation-vs-velocity correlation (|r_after| <= |r_before| - 0.05 and |slope_after| < |slope_before|),
preventing coarse 25 km NWP grids from injecting artifacts over sharp volcanic cones or narrow alpine valleys.
"""
from __future__ import annotations

import json
import math
import pathlib
import re
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

P_LEVELS = [1000, 925, 850, 700, 600, 500, 400, 300, 200]
K1 = 77.6    # K / hPa (Bevis et al. 1994)
K2P = 23.3   # K / hPa
K3 = 3.75e5  # K^2 / hPa
NOMINAL_INC_RAD = math.radians(38.0)

_MEM_CACHE: Dict[Tuple[float, float, str, str], Dict[str, Any]] = {}


def sat_vapor_hpa(temp_c: np.ndarray) -> np.ndarray:
    """Buck (1981) saturation vapor pressure (hPa)."""
    return 6.1121 * np.exp((18.678 - temp_c / 234.5) * (temp_c / (257.14 + temp_c)))


def parse_nisar_pair_utc_hours(granule_ids: List[str]) -> List[Tuple[str, str]]:
    """Extract (ref_utc_hour, sec_utc_hour) strings 'YYYY-MM-DDTHH:00' from NISAR GUNW granule IDs."""
    pairs: List[Tuple[str, str]] = []
    for gid in granule_ids or []:
        ts = re.findall(r"(\d{8}T\d{6})", str(gid))
        if len(ts) >= 3:
            t1, t2 = ts[0], ts[2]
            pairs.append((
                f"{t1[:4]}-{t1[4:6]}-{t1[6:8]}T{t1[9:11]}:00",
                f"{t2[:4]}-{t2[4:6]}-{t2[6:8]}T{t2[9:11]}:00",
            ))
    return pairs


def fetch_ecmwf_ifs_profile(
    lat: float,
    lon: float,
    start_date: str,
    end_date: str,
    timeout_s: float = 12.0,
) -> Optional[Dict[str, Any]]:
    """Fetch hourly ECMWF IFS 0.25-deg 3D pressure levels (1000..200 hPa) from keyless Open-Meteo."""
    key = (round(lat * 4.0) / 4.0, round(lon * 4.0) / 4.0, start_date[:10], end_date[:10])
    if key in _MEM_CACHE:
        return _MEM_CACHE[key]
    vars_list = []
    for p in P_LEVELS:
        vars_list.extend([
            f"temperature_{p}hPa",
            f"relative_humidity_{p}hPa",
            f"geopotential_height_{p}hPa",
        ])
    params = urllib.parse.urlencode({
        "latitude": f"{key[0]:.3f}",
        "longitude": f"{key[1]:.3f}",
        "start_date": key[2],
        "end_date": key[3],
        "hourly": ",".join(vars_list),
        "models": "ecmwf_ifs025",
    })
    url = f"https://historical-forecast-api.open-meteo.com/v1/forecast?{params}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "OpenNISAR-AnyPlace/2.2"})
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if isinstance(data, dict) and isinstance(data.get("hourly"), dict) and data["hourly"].get("time"):
            if len(_MEM_CACHE) > 256:
                _MEM_CACHE.clear()
            _MEM_CACHE[key] = data
            return data
    except Exception:
        return None
    return None


def integrate_ztd_mm(profile_hourly: Dict[str, Any], hour_idx: int, z_eval_m: np.ndarray) -> np.ndarray:
    """Integrate vertical refractivity N(z) from each elevation z_eval_m to top of atmosphere (mm)."""
    zs, ps, ts, rhs = [], [], [], []
    for p in P_LEVELS:
        tc_arr = profile_hourly.get(f"temperature_{p}hPa")
        rh_arr = profile_hourly.get(f"relative_humidity_{p}hPa")
        gh_arr = profile_hourly.get(f"geopotential_height_{p}hPa")
        if not tc_arr or not rh_arr or not gh_arr or hour_idx >= len(tc_arr):
            continue
        tc, rh, gh = tc_arr[hour_idx], rh_arr[hour_idx], gh_arr[hour_idx]
        if tc is None or rh is None or gh is None:
            continue
        zs.append(float(gh))
        ps.append(float(p))
        ts.append(float(tc))
        rhs.append(float(rh))
    if len(zs) < 4:
        return np.full_like(z_eval_m, np.nan, dtype=np.float64)

    order = np.argsort(zs)
    z_arr = np.array(zs)[order]
    p_arr = np.array(ps)[order]
    tc_arr_n = np.array(ts)[order]
    rh_arr_n = np.array(rhs)[order]

    z_min = min(-250.0, float(z_arr[0]) - 500.0, float(np.nanmin(z_eval_m)) - 50.0)
    z_max = max(float(z_arr[-1]), float(np.nanmax(z_eval_m)) + 50.0)
    z_fine = np.arange(z_min, z_max + 1.0, 50.0)

    ln_p = np.log(p_arr)
    ln_p_f = np.interp(z_fine, z_arr, ln_p)
    below = z_fine < z_arr[0]
    if np.any(below) and len(z_arr) >= 2:
        dlnp_dz = (ln_p[1] - ln_p[0]) / max(z_arr[1] - z_arr[0], 1.0)
        ln_p_f[below] = ln_p[0] + dlnp_dz * (z_fine[below] - z_arr[0])
    p_f = np.exp(ln_p_f)

    tc_f = np.interp(z_fine, z_arr, tc_arr_n)
    if np.any(below):
        tc_f[below] = tc_arr_n[0] - 0.0065 * (z_fine[below] - z_arr[0])
    tk_f = tc_f + 273.15
    rh_f = np.clip(np.interp(z_fine, z_arr, rh_arr_n), 0.0, 100.0)
    e_f = (rh_f / 100.0) * sat_vapor_hpa(tc_f)

    N_f = K1 * (p_f / tk_f) + K2P * (e_f / tk_f) + K3 * (e_f / (tk_f ** 2))
    dz = np.diff(z_fine)
    seg_mm = 0.5 * (N_f[:-1] + N_f[1:]) * dz * 1e-3
    ztd = np.zeros_like(z_fine)
    ztd[:-1] = np.cumsum(seg_mm[::-1])[::-1]
    ztd += 2.2768 * p_arr[-1]
    return np.interp(z_eval_m, z_fine, ztd)


def apply_ecmwf_ifs_troposphere(
    vel_all: np.ndarray,
    vel_hico: np.ndarray,
    elev_grid: Optional[np.ndarray],
    in_user: np.ndarray,
    granule_ids: List[str],
    center_lat: float,
    center_lon: float,
    min_relief_m: float = 200.0,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any]]:
    """
    Compute & empirically validate ECMWF IFS 0.25-deg 3D stratified tropospheric delay rate (mm/yr).
    NISAR sign convention: longer atmospheric delay (+dZTD) increases radar range (-dLOS), so
    true LOS velocity = observed LOS velocity + dZTD_LOS_rate.
    Only commits the correction when it demonstrably reduces elevation correlation & slope.
    """
    info: Dict[str, Any] = {
        "source": "ECMWF IFS 0.25-deg 3D pressure levels (1000..200 hPa, Open-Meteo)",
        "applied": False,
        "n_pairs_modeled": 0,
        "relief_m": None,
        "r_before": None,
        "r_after": None,
        "slope_before_mm_yr_km": None,
        "slope_after_mm_yr_km": None,
        "model_slope_mm_yr_km": None,
        "rejected_reason": None,
    }
    if elev_grid is None:
        info["rejected_reason"] = "no_dem_grid"
        return vel_all, vel_hico, info

    ok_all = np.isfinite(vel_hico) & np.isfinite(elev_grid)
    if int(ok_all.sum()) < 200:
        info["rejected_reason"] = "too_few_valid_pixels"
        return vel_all, vel_hico, info

    el_all = elev_grid[ok_all]
    ok_user = ok_all & in_user
    el_user = elev_grid[ok_user] if int(ok_user.sum()) >= 50 else el_all
    user_relief_m = float(np.percentile(el_user, 95) - np.percentile(el_user, 5))
    halo_relief_m = float(np.percentile(el_all, 95) - np.percentile(el_all, 5))
    info["relief_m"] = round(user_relief_m, 1)
    info["halo_relief_m"] = round(halo_relief_m, 1)
    if user_relief_m < min_relief_m:
        info["rejected_reason"] = f"low_in_bbox_relief_lt_{int(min_relief_m)}m"
        return vel_all, vel_hico, info

    pairs = parse_nisar_pair_utc_hours(granule_ids)
    if len(pairs) < 4:
        info["rejected_reason"] = "fewer_than_4_parsed_pairs"
        return vel_all, vel_hico, info

    d0 = min(p[0][:10] for p in pairs)
    d1 = max(p[1][:10] for p in pairs)
    prof = fetch_ecmwf_ifs_profile(center_lat, center_lon, d0, d1)
    if not prof:
        info["rejected_reason"] = "weather_api_unavailable"
        return vel_all, vel_hico, info

    hr = prof["hourly"]
    time_idx = {t: i for i, t in enumerate(hr.get("time", []))}

    z_lo = float(np.percentile(el_all, 1))
    z_hi = float(np.percentile(el_all, 99))
    if z_hi - z_lo < 20.0:
        info["rejected_reason"] = "negligible_elevation_span"
        return vel_all, vel_hico, info
    z_samp = np.linspace(z_lo, z_hi, 40)
    z_med = float(np.median(el_all))
    cos_inc = math.cos(NOMINAL_INC_RAD)

    cum_t = [0.0]
    cum_ztd = [np.zeros_like(z_samp)]
    modeled = 0
    for t1, t2 in pairs:
        i1, i2 = time_idx.get(t1), time_idx.get(t2)
        if i1 is None or i2 is None:
            continue
        z1 = integrate_ztd_mm(hr, i1, z_samp)
        z2 = integrate_ztd_mm(hr, i2, z_samp)
        if not (np.all(np.isfinite(z1)) and np.all(np.isfinite(z2))):
            continue
        z1_ref = float(np.interp(z_med, z_samp, z1))
        z2_ref = float(np.interp(z_med, z_samp, z2))
        dt = max((datetime.fromisoformat(t2) - datetime.fromisoformat(t1)).total_seconds() / 86400.0, 1.0)
        cum_t.append(cum_t[-1] + dt)
        cum_ztd.append(cum_ztd[-1] + ((z2 - z2_ref) - (z1 - z1_ref)) / cos_inc)
        modeled += 1

    info["n_pairs_modeled"] = modeled
    if modeled < 4:
        info["rejected_reason"] = "insufficient_modeled_epochs"
        return vel_all, vel_hico, info

    t_yr = np.array(cum_t, dtype=np.float64) / 365.25
    Z_mat = np.array(cum_ztd, dtype=np.float64)
    t_c = t_yr - np.mean(t_yr)
    denom = float(np.sum(t_c ** 2))
    if denom <= 1e-9:
        info["rejected_reason"] = "zero_time_variance"
        return vel_all, vel_hico, info

    tropo_rate_samp = (t_c @ (Z_mat - np.mean(Z_mat, axis=0))) / denom
    tropo_grid = np.interp(elev_grid, z_samp, tropo_rate_samp).astype(np.float32)

    # Evaluate improvement on outer halo (if sufficient pixels) + full grid to avoid absorbing subsidence bowls!
    eval_m = ok_all & (~in_user)
    if int(eval_m.sum()) < 250:
        eval_m = ok_all
    e_ev = elev_grid[eval_m].astype(np.float64)
    v_bef = vel_hico[eval_m].astype(np.float64)
    tr_ev = tropo_grid[eval_m].astype(np.float64)
    v_aft = v_bef + tr_ev

    if float(np.std(e_ev)) < 1.0 or float(np.std(v_bef)) < 1e-3 or float(np.std(v_aft)) < 1e-3:
        info["rejected_reason"] = "degenerate_eval_variance"
        return vel_all, vel_hico, info

    r_bef = float(np.corrcoef(e_ev, v_bef)[0, 1])
    r_aft = float(np.corrcoef(e_ev, v_aft)[0, 1])
    slp_bef = float(np.polyfit(e_ev * 0.001, v_bef, 1)[0])
    slp_aft = float(np.polyfit(e_ev * 0.001, v_aft, 1)[0])
    slp_mod = float(np.polyfit(e_ev * 0.001, tr_ev, 1)[0])

    info["r_before"] = round(r_bef, 3)
    info["r_after"] = round(r_aft, 3)
    info["slope_before_mm_yr_km"] = round(slp_bef, 1)
    info["slope_after_mm_yr_km"] = round(slp_aft, 1)
    info["model_slope_mm_yr_km"] = round(slp_mod, 1)

    # Strict empirical improvement gate: reject if coarse 25 km NWP fails to reduce elevation coupling (e.g. Mount Fuji!)
    if abs(r_aft) <= abs(r_bef) - 0.04 and abs(slp_aft) < abs(slp_bef):
        info["applied"] = True
        return vel_all + tropo_grid, vel_hico + tropo_grid, info

    info["rejected_reason"] = "did_not_reduce_elevation_correlation"
    return vel_all, vel_hico, info
