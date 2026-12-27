"""
OpenNISAR Any-Place Core Analysis Engine (services/anyplace/core.py)
Single source of truth for REST (/api/v2), OGC API - Processes (/ogc), and MCP (/mcp).

Enforces all 9 fixed rules:
 1. No forced numbers (hard gates on coverage, pair count, span, coherence, and SNR).
 2. Trust labels: REVIEWED | AUTOMATIC | INCONCLUSIVE (in JSON, text, STAC, and baked onto PNG).
 3. Full context: LOS sign, dates, pair count, uncertainty, statistic, typical + extremes.
 4. Tracks stay separate (never mix tracks; report both Asc & Desc + 2D V/E-W decomposition).
 5. Automatic reference-area selection + 3-alternative sensitivity ensemble recorded & folded into sigma.
 6. Neighbourhood H3-7 (~5.16 km2) scale only — never single-building or single-field.
 7. Secrets (EARTHDATA_TOKEN, DB creds, signed CloudFront URLs) scrubbed everywhere.
 8. Cost control: area <= 2500 km2, quantized cache key, concurrency/queue/daily caps.
 9. Burnt-field mapping strictly gated to validated Punjab & Haryana belts.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
import pathlib
import re
import subprocess
import textwrap
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

import h3
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import rasterio
from PIL import Image
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject, transform as rio_transform

import layers_extra
import weather_era5

# ---------------------------------------------------------------------------
# Constants & Scientifically Grounded Thresholds (Documented, Not Site-Tuned)
# ---------------------------------------------------------------------------
ENGINE_VERSION = "2.2.1"
MAX_AREA_KM2 = 2500.0
SINGLE_TRACK_CROPLAND_REFUSAL_PCT = 50.0
# Mountain-weather guard (v2.1.3): when no weather model (ERA5/GACOS) is subtracted,
# stratified troposphere affects both Asc & Desc identically -> cannot separate atmosphere from vertical motion.
MOUNTAIN_BOX_RELIEF_M = 600.0
MOUNTAIN_CELL_RELIEF_M = 200.0
MOUNTAIN_CELL_REF_ELEV_DIFF_M = 400.0
MOUNTAIN_ELEV_CORR_BOX_MIN_M = 350.0
MOUNTAIN_ELEV_CORR_PIX_R = 0.45
MOUNTAIN_ELEV_CORR_H3_R = 0.50
MIN_HEADLINE_H3_PX = 120
# Empirically grounded from DEV-only B4 uncertainty calibration (within_2sig >= 88%, never tuned on held_out)
ALT_REF_MAX_SHIFT_ALPHA = 0.35
MIN_SIDE_KM = 2.0
DEFAULT_RADIUS_KM = 10.0

MIN_VELOCITY_PAIRS = 4
MIN_VELOCITY_SPAN_DAYS = 48.0
MIN_IN_SWATH_VALID_PCT = 20.0
MIN_MEDIAN_COHERENCE = 0.35
MIN_HICO_PIXELS = 150
HICO_COH_THRESHOLD = 0.50
REF_COH_THRESHOLD = 0.55
MAX_ACCEPTABLE_SIGMA_MM_YR = 65.0
MOVEMENT_SNR_THRESHOLD = 2.0
MOVEMENT_SNR_PEAK_THRESHOLD = 2.5
TOPO_RELIEF_MIN_M = 600.0
IRLS_RAMP_MIN_QUADRANTS = 3
IRLS_RAMP_MIN_R2 = 0.18
IRLS_RAMP_MIN_PTP_MM_YR = 20.0
IRLS_RAMP_MAX_GRAD_MM_YR_KM = 2.5
FLAT_PLAIN_RELIEF_MAX_M = 400.0
PC_STAC_SEARCH_URL = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
TOPO_CORR_MIN_R = 0.45
TOPO_MAX_SLOPE_MM_YR_KM = 45.0
REF_UPLAND_RELIEF_MIN_M = 150.0

# Validated Punjab & Haryana burnt-field belt (Fixed Rule #9)
BURNT_BELT_BBOX = (73.8, 29.0, 77.2, 32.2)

LOS_SIGN_CONVENTION = (
    "Positive (+mm/yr) = motion toward satellite (uplift in vertical); "
    "Negative (-mm/yr) = motion away from satellite (subsidence in vertical); "
    "delta_LOS = -(lambda / (4*pi)) * delta_phase (L-band lambda = 238.4 mm)."
)
SCALE_POLICY = (
    "Neighbourhood scale only (H3 resolution-7 ~5.16 km2 cells and area-wide aggregates); "
    "no single-building, single-field, or per-owner claims."
)

CMR_URL = "https://cmr.earthdata.nasa.gov/search/granules.json"
OPENNISAR_BIN = os.environ.get("OPENNISAR_BIN", "/target/release/opennisar")
ARTIFACTS_ROOT = pathlib.Path(os.environ.get("ANYPLACE_ARTIFACTS_DIR", "/scratch/anyplace_staging/artifacts"))
EVIDENCE_CARDS_PATH = pathlib.Path(os.environ.get("EVIDENCE_CARDS_PATH", "/assets/mcp/evidence_cards.json"))

# ---------------------------------------------------------------------------
# Secret Scrubbing (Fixed Rule #7)
# ---------------------------------------------------------------------------
def scrub_secrets(text: str) -> str:
    if not text:
        return ""
    tok = os.environ.get("EARTHDATA_TOKEN", "").strip()
    out = str(text)
    if tok and len(tok) > 12:
        out = out.replace(tok, "[REDACTED_TOKEN]")
    out = re.sub(r"Bearer\s+[A-Za-z0-9._\-]+", "Bearer [REDACTED]", out)
    out = re.sub(r"Signature=[A-Za-z0-9_~\-%]+", "Signature=[REDACTED]", out)
    out = re.sub(r"postgres(?:ql)?://[^\s'\"]+", "postgresql://[REDACTED]", out)
    return out


# ---------------------------------------------------------------------------
# Geometry & Cache Key Helpers
# ---------------------------------------------------------------------------
def _wrap_lon(lon: float) -> float:
    while lon > 180.0:
        lon -= 360.0
    while lon < -180.0:
        lon += 360.0
    return lon


def _lon_span_deg(w: float, e: float) -> float:
    return (e - w) if e >= w else ((e + 360.0) - w)


def _point_in_bbox(lat: float, lon: float, bbox: List[float]) -> bool:
    w, s, e, n = bbox
    if not (s <= lat <= n):
        return False
    if w > e:
        return (lon >= w) or (lon <= e)
    return w <= lon <= e


def validate_date_window(date_start: Optional[str], date_end: Optional[str]) -> Tuple[str, str]:
    """Strict ISO-8601 date validation (rejects malformed, reversed, or future-only windows — B6)."""
    today = datetime.now(timezone.utc).date()
    ds = (date_start or "2026-06-17").strip()
    de = (date_end or today.strftime("%Y-%m-%d")).strip()
    try:
        d0 = datetime.strptime(ds, "%Y-%m-%d").date()
    except Exception:
        raise ValueError(f"Invalid date_start '{ds}': expected YYYY-MM-DD (e.g. '2026-06-17').")
    try:
        d1 = datetime.strptime(de, "%Y-%m-%d").date()
    except Exception:
        raise ValueError(f"Invalid date_end '{de}': expected YYYY-MM-DD (e.g. '{today.strftime('%Y-%m-%d')}').")
    if d0 >= d1:
        raise ValueError(f"Invalid date window: date_start ({ds}) must be strictly earlier than date_end ({de}).")
    if d0 > today:
        raise ValueError(f"Invalid date window: date_start ({ds}) is in the future (today is {today.strftime('%Y-%m-%d')}).")
    if d0.year < 2025:
        raise ValueError(f"Invalid date_start ({ds}): NISAR launched in 2025; no NISAR data exists before 2025-09-01.")
    return ds, de


def bbox_area_km2(bbox: List[float]) -> float:
    w, s, e, n = bbox
    lat_mid = math.radians(0.5 * (s + n))
    dlon = _lon_span_deg(w, e)
    width_km = abs(dlon) * 111.32 * max(math.cos(lat_mid), 0.05)
    height_km = abs(n - s) * 110.57
    return width_km * height_km


def normalize_place(
    bbox: Optional[List[float]] = None,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    radius_km: float = DEFAULT_RADIUS_KM,
) -> Tuple[List[float], List[str]]:
    """Validate and normalize bbox or (lat, lon, radius_km) with lossless 180 deg antimeridian wrapping."""
    notes: List[str] = []
    if bbox is not None:
        if len(bbox) != 4:
            raise ValueError("bbox must have exactly 4 numbers: [west, south, east, north] in WGS84 degrees.")
        w, s, e, n = [float(x) for x in bbox]
        if any(not math.isfinite(v) for v in (w, s, e, n)):
            raise ValueError("bbox contains non-finite coordinates.")
        if (abs(s) > 90.0 or abs(n) > 90.0) and abs(w) <= 90.0 and abs(e) <= 90.0:
            raise ValueError("bbox latitude values exceed +-90 while longitudes are within +-90 — did you pass [south, west, north, east] instead of [west, south, east, north]?")
    elif lat is not None and lon is not None:
        lat_f, lon_f = float(lat), float(lon)
        if not (math.isfinite(lat_f) and math.isfinite(lon_f)):
            raise ValueError("lat and lon must be finite numbers.")
        if abs(lat_f) > 90.0 and abs(lon_f) <= 90.0:
            raise ValueError(
                f"lat={lat_f} is outside [-90, 90] while lon={lon_f} is inside [-90, 90] — did you swap lat and lon? "
                f"Try lat={lon_f}, lon={lat_f}."
            )
        if not (-82.0 <= lat_f <= 82.0) or not (-180.0 <= lon_f <= 180.0):
            raise ValueError("Invalid coordinates: require -82 <= lat <= 82 and -180 <= lon <= 180.")
        r_km = max(1.5, min(float(radius_km or DEFAULT_RADIUS_KM), 25.0))
        dlat = r_km / 110.57
        dlon = r_km / (111.32 * max(math.cos(math.radians(lat_f)), 0.1))
        w = _wrap_lon(lon_f - dlon)
        e = _wrap_lon(lon_f + dlon)
        s = max(-82.0, lat_f - dlat)
        n = min(82.0, lat_f + dlat)
        if w > e:
            notes.append("Bounding box crosses the 180 deg antimeridian; queries split and merge both hemispheres without clamping.")
    else:
        raise ValueError("Provide 'place' name, 'bbox' ([west, south, east, north]), or both 'lat' and 'lon'.")

    if not (-180.0 <= w <= 180.0 and -180.0 <= e <= 180.0) or not (-82.0 <= s < n <= 82.0):
        raise ValueError("Invalid coordinates: require -180 <= west,east <= 180 and -82 <= south < north <= 82.")
    dlon_deg = _lon_span_deg(w, e)
    if dlon_deg <= 0.0:
        raise ValueError("Invalid bbox: east and west longitudes are identical (zero width).")
    if w > e and dlon_deg > 10.0:
        raise ValueError(
            f"Invalid bbox: west ({w}) > east ({e}) spans {dlon_deg:.1f} deg across the antimeridian. "
            "Did you swap west and east longitudes?"
        )

    # Enforce neighbourhood minimum size (Fixed Rule #6)
    lat_mid = 0.5 * (s + n)
    cos_lat = max(math.cos(math.radians(lat_mid)), 0.1)
    w_km = dlon_deg * 111.32 * cos_lat
    h_km = (n - s) * 110.57
    if w_km < MIN_SIDE_KM or h_km < MIN_SIDE_KM:
        cx = _wrap_lon(w + 0.5 * dlon_deg)
        cy = 0.5 * (s + n)
        min_dlat = max(h_km, 3.0) / 2.0 / 110.57
        min_dlon = max(w_km, 3.0) / 2.0 / (111.32 * cos_lat)
        w, e = _wrap_lon(cx - min_dlon), _wrap_lon(cx + min_dlon)
        s, n = max(-82.0, cy - min_dlat), min(82.0, cy + min_dlat)
        notes.append("Expanded tiny request to minimum 3x3 km neighbourhood window (scale policy: no single-building/field results).")

    area = bbox_area_km2([w, s, e, n])
    if area > MAX_AREA_KM2:
        raise ValueError(
            f"Requested area ({area:.0f} km2) exceeds the {MAX_AREA_KM2:.0f} km2 per-job cap. "
            f"Reduce bbox size (up to ~50x50 km) to keep streaming fast and stay within cost limits."
        )

    return [round(w, 5), round(s, 5), round(e, 5), round(n, 5)], notes


def make_cache_key(
    layer: str,
    bbox: List[float],
    date_start: str,
    date_end: str,
    include_provisional: bool = True,
    include_beta: bool = False,
    engine_version: str = ENGINE_VERSION,
) -> str:
    """Engine-versioned spatial-quantized (0.01 deg ~1 km) cache key so v2.0 results are never reused under v2.1."""
    qb = [round(round(v / 0.01) * 0.01, 2) for v in bbox]
    raw = json.dumps(
        {
            "v": 2,
            "engine_version": engine_version,
            "layer": layer,
            "bbox_q": qb,
            "start": date_start,
            "end": date_end,
            "prov": bool(include_provisional),
            "beta": bool(include_beta),
        },
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


# ---------------------------------------------------------------------------
# Layer Catalog (list_layers)
# ---------------------------------------------------------------------------
def list_layers() -> Dict[str, Any]:
    return {
        "schema_version": "opennisar.layers.v2",
        "scale_policy": SCALE_POLICY,
        "maturity_windows": {
            "VALIDATED": "NISAR L-band CRID P05036 acquisitions from 2026-10-21 onward (fully calibrated).",
            "PROVISIONAL": "NISAR L-band CRID P05023 acquisitions from 2026-06-17 onward (calibrated, limited-site validation).",
            "BETA": "Pre-2026-06-17 commissioning acquisitions (not fully calibrated; excluded by default unless older dates are explicitly requested).",
            "S_BAND_NOTE": "NISAR S-band (10 cm) comes from ISRO Bhoonidhi over India and selected sites; L-band (24 cm) is global via NASA ASF.",
        },
        "layers": [
            {
                "id": "displacement",
                "name": "Ground Displacement Velocity (InSAR LOS)",
                "units": "mm/yr",
                "nisar_product": "GUNW",
                "coverage": "Global land (12-day nearest-pass interferograms)",
                "what_it_shows": "Multi-pass line-of-sight (LOS) ground velocity: subsidence, volcanic inflation/deflation, and slow tectonic/slope motion.",
                "where_it_works": "Urban areas, bare rock, arid basins, roads/canals, and coherent terrain (mean coherence >= 0.35; hard targets >= 0.50).",
                "where_it_fails": "Open ocean, dense tropical rainforest, deep snow/ice melt, flooded ground, or stacks with < 4 pairs / < 48 days. Cropped farmland can carry L-band soil-moisture phase bias; high-coherence targets are reported separately.",
                "min_requirements": {"pairs": MIN_VELOCITY_PAIRS, "span_days": MIN_VELOCITY_SPAN_DAYS, "min_median_coherence": MIN_MEDIAN_COHERENCE},
            },
            {
                "id": "coherence",
                "name": "Surface Coherence (20 m Wrapped Interferometric)",
                "units": "dimensionless [0, 1]",
                "nisar_product": "GUNW",
                "coverage": "Global land (native 20 m wrapped interferogram)",
                "what_it_shows": "Surface phase stability between 12-day passes. Persistent drops (< 0.35) on dry rock/bare land highlight excavation, quarrying, earthworks, or severe damage.",
                "where_it_works": "Dry ridges, quarries, urban zones, infrastructure corridors, and post-event damage screening.",
                "where_it_fails": "Dense vegetation, windy water, and snow naturally decorrelate regardless of human disturbance.",
                "min_requirements": {"pairs": 1, "span_days": 12},
            },
            {
                "id": "backscatter",
                "name": "Radar Backscatter Change (RTC Gamma-0)",
                "units": "dB",
                "nisar_product": "GCOV",
                "coverage": "Global land (native 20 m L-band HH/HV)",
                "what_it_shows": "Changes in radar reflectivity caused by flooding (specular darkening <= -3 dB or flooded-vegetation double-bounce brightening >= +3 dB), major clearing, or moisture shifts.",
                "where_it_works": "Global land including cloudy monsoons and dense forests where interferometric coherence fails.",
                "where_it_fails": "Seasonal wet-up/dry-down alters backscatter by 1–2 dB; single-pair brightening in wet-season forests reflects moisture, not necessarily deforestation.",
                "min_requirements": {"passes": 2, "same_track": True},
            },
            {
                "id": "offsets",
                "name": "Glacier & Rapid Slope Offsets (2D Pixel Tracking)",
                "units": "m (over 12–24 days)",
                "nisar_product": "GOFF",
                "coverage": "Cryosphere regions ONLY (glaciers, ice sheets, high-mountain cryosphere)",
                "what_it_shows": "Metre-scale horizontal + range motion on glaciers, surging ice, and rapid rock-ice detachments where InSAR phase aliases.",
                "where_it_works": "Glaciated basins and alpine cryosphere covered by NASA ASF GOFF products.",
                "where_it_fails": "Not produced outside cryosphere regions; snow decorrelation and layover require bedrock dereferencing and connected-cluster filtering.",
                "min_requirements": {"pairs": 1, "cryosphere_only": True},
            },
            {
                "id": "burnt_field",
                "name": "Post-Harvest Burnt Paddy Share (H3-7 Neighbourhood Pilot)",
                "units": "% of paddy per H3-7 cell",
                "nisar_product": "GCOV + GUNW (+ Sentinel-1 C-band)",
                "coverage": "RESTRICTED: Validated Punjab & Haryana paddy belts only (73.8–77.2 E, 29.0–32.2 N)",
                "what_it_shows": "Post-burn H3-7 (~5.16 km2) neighbourhood share of burnt paddy stubble. Never per-field or per-owner.",
                "where_it_works": "Kharif paddy harvest season (Sep–Dec) in validated Punjab & Haryana belts.",
                "where_it_fails": "Refused outside Punjab/Haryana until validated elsewhere. Ploughed unburnt soil is a known confuser (+9 pp bias). Post-burn only (no real-time flame alerts, not emissions).",
                "min_requirements": {"region_bbox": list(BURNT_BELT_BBOX)},
            },
        ],
    }


# ---------------------------------------------------------------------------
# CMR Metadata Discovery & check_place (Zero Processing, ~0.4-1.0s)
# ---------------------------------------------------------------------------
def _parse_nisar_granule_meta(entry: Dict[str, Any], product: str, maturity: str) -> Optional[Dict[str, Any]]:
    title = entry.get("title", "")
    m = re.match(
        r"NISAR_L2_(PR|UR)_(GUNW|GCOV|GOFF)_(\d{3})_(\d{3})_([AD])_(\d{3})_.*?(P\d{5})",
        title,
    )
    if not m:
        return None
    proc_type, prod, cycle, track_s, direction, frame_s, crid = m.groups()
    links = [l.get("href", "") for l in entry.get("links", []) if l.get("href", "").endswith(".h5") and l.get("href", "").startswith("https://")]
    if not links:
        return None
    t_start = entry.get("time_start", "")
    t_end = entry.get("time_end", "")
    ts_matches = re.findall(r"(202\d\d{4}T\d{6})", title)
    if prod in ("GUNW", "GOFF") and len(ts_matches) >= 4:
        d1 = f"{ts_matches[0][:4]}-{ts_matches[0][4:6]}-{ts_matches[0][6:8]}"
        d2 = f"{ts_matches[2][:4]}-{ts_matches[2][4:6]}-{ts_matches[2][6:8]}"
    elif len(ts_matches) >= 1:
        d1 = f"{ts_matches[0][:4]}-{ts_matches[0][4:6]}-{ts_matches[0][6:8]}"
        d2 = d1
    else:
        d1 = t_start[:10]
        d2 = t_end[:10]
    try:
        dt_days = abs((datetime.strptime(d2, "%Y-%m-%d") - datetime.strptime(d1, "%Y-%m-%d")).days)
    except Exception:
        dt_days = 0
    return {
        "granule_id": title,
        "product": prod,
        "proc_type": proc_type,
        "maturity": maturity,
        "crid": crid,
        "cycle": int(cycle),
        "track": int(track_s),
        "frame": int(frame_s),
        "direction": direction,
        "date_start": d1,
        "date_end": d2,
        "dt_days": dt_days,
        "time_start": t_start,
        "download_url": links[0],
        "size_mb": round(float(entry.get("granule_size") or 0.0), 1),
    }


def cmr_search_product(
    bbox: List[float],
    product: str,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    include_provisional: bool = True,
    include_beta: bool = False,
) -> List[Dict[str, Any]]:
    colls: List[Tuple[str, str]] = [(f"NISAR_L2_{product}_V1", "VALIDATED")]
    if include_provisional:
        colls.append((f"NISAR_L2_{product}_PROVISIONAL_V1", "PROVISIONAL"))
    if include_beta:
        colls.append((f"NISAR_L2_{product}_BETA_V1", "BETA"))

    # Lossless 180 deg antimeridian split: query both hemispheres and merge by granule_id (Change #6)
    w, s, e, n = bbox
    bb_strs = [f"{w},{s},180,{n}", f"-180,{s},{e},{n}"] if w > e else [f"{w},{s},{e},{n}"]
    temporal = None
    if date_start or date_end:
        t0 = f"{date_start}T00:00:00Z" if date_start else "2025-09-01T00:00:00Z"
        t1 = f"{date_end}T23:59:59Z" if date_end else "2027-01-01T00:00:00Z"
        temporal = f"{t0},{t1}"

    def _fetch_one(sn: str, mat: str, bbs: str) -> List[Dict[str, Any]]:
        params = {"short_name": sn, "bounding_box": bbs, "page_size": 200}
        if temporal:
            params["temporal"] = temporal
        u = CMR_URL + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(u, headers={"User-Agent": f"OpenNISAR-AnyPlace/{ENGINE_VERSION}"})
        with urllib.request.urlopen(req, timeout=20) as r:
            ents = json.loads(r.read().decode("utf-8")).get("feed", {}).get("entry", [])
        out = []
        for ent in ents:
            rec = _parse_nisar_granule_meta(ent, product, mat)
            if not rec:
                continue
            # Strict pair-start & pair-end window filter so pre-window pairs (e.g. Kilauea 2026-05-26) never leak (A11)
            if date_start and rec["date_start"] < date_start:
                continue
            if date_end and rec["date_end"] > date_end:
                continue
            out.append(rec)
        return out

    dedup: Dict[str, Dict[str, Any]] = {}
    prio = {"VALIDATED": 3, "PROVISIONAL": 2, "BETA": 1}
    jobs = [(sn, mat, bbs) for sn, mat in colls for bbs in bb_strs]
    with ThreadPoolExecutor(max_workers=max(len(jobs), 1)) as pool:
        futs = [pool.submit(_fetch_one, sn, mat, bbs) for sn, mat, bbs in jobs]
        for fut in as_completed(futs):
            try:
                for rec in fut.result():
                    gid = rec["granule_id"]
                    cur = dedup.get(gid)
                    if cur is None or prio.get(rec["maturity"], 0) > prio.get(cur["maturity"], 0):
                        dedup[gid] = rec
            except Exception:
                pass
    return list(dedup.values())


def _build_sequential_chain(granules: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    prio = {"VALIDATED": 3, "PROVISIONAL": 2, "BETA": 1}
    by_se: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for g in granules:
        if not (10 <= g["dt_days"] <= 38):
            continue
        k = (g["date_start"], g["date_end"])
        cur = by_se.get(k)
        if cur is None or prio.get(g["maturity"], 0) > prio.get(cur["maturity"], 0):
            by_se[k] = g
    if not by_se:
        return []
    starts = sorted({k[0] for k in by_se})
    chain: List[Dict[str, Any]] = []
    cur_d = starts[0]
    visited = set()
    while cur_d not in visited:
        visited.add(cur_d)
        cands = sorted([(e, g) for (s, e), g in by_se.items() if s == cur_d], key=lambda x: x[0])
        if not cands:
            nxt = next((s for s in starts if s > cur_d), None)
            if nxt is None:
                break
            cur_d = nxt
            continue
        nxt_end, chosen = cands[0]
        chain.append(chosen)
        cur_d = nxt_end
    return chain


def _find_reviewed_matches(bbox: List[float]) -> List[Dict[str, Any]]:
    if not EVIDENCE_CARDS_PATH.exists():
        return []
    try:
        cards = json.loads(EVIDENCE_CARDS_PATH.read_text())
    except Exception:
        return []
    w, s, e, n = bbox
    hits = []
    for aid, c in cards.items():
        cb = c.get("bbox")
        if not cb or len(cb) != 4:
            continue
        cw, cs, ce, cn = cb
        if not (e < cw or w > ce or n < cs or s > cn):
            hits.append({
                "aoi_id": aid,
                "aoi_name": c.get("aoi_name", aid),
                "trust_label": "REVIEWED",
                "headline": c.get("headline", ""),
                "metric": c.get("metric"),
                "window": c.get("window"),
                "stac_item_url": c.get("stac_item_url"),
            })
    return hits[:5]


def check_sentinel1_history(bbox: List[float], timeout: float = 4.5) -> Dict[str, Any]:
    """Keyless, $0 Sentinel-1 long-history cross-check hook via Microsoft Planetary Computer STAC (sentinel-1-rtc)."""
    try:
        body = json.dumps({
            "collections": ["sentinel-1-rtc"],
            "bbox": bbox,
            "limit": 100,
            "fields": {
                "include": ["id", "properties.datetime", "properties.sat:relative_orbit", "properties.sat:orbit_state"],
                "exclude": ["assets", "links", "geometry"],
            },
        }).encode()
        req = urllib.request.Request(
            PC_STAC_SEARCH_URL,
            data=body,
            headers={"Content-Type": "application/json", "User-Agent": "OpenNISAR/2.0"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
        feats = data.get("features", [])
        if not feats:
            return {
                "available": False, "source": "Microsoft Planetary Computer STAC (sentinel-1-rtc)",
                "recent_passes_sampled": 0, "note": "No Sentinel-1 RTC scenes returned for this bbox.",
            }
        dates = sorted(f["properties"]["datetime"][:10] for f in feats if f.get("properties", {}).get("datetime"))
        orbits = sorted(set(int(f["properties"]["sat:relative_orbit"]) for f in feats if f.get("properties", {}).get("sat:relative_orbit") is not None))
        states = sorted(set(str(f["properties"]["sat:orbit_state"]).lower() for f in feats if f.get("properties", {}).get("sat:orbit_state")))
        return {
            "available": True,
            "source": "Microsoft Planetary Computer STAC (sentinel-1-rtc) + ASF HyP3 C-band InSAR",
            "recent_passes_sampled": len(feats),
            "sample_date_range": {"earliest": dates[0], "latest": dates[-1]} if dates else None,
            "relative_orbits": orbits[:8],
            "orbit_directions": states,
            "historical_archive": "2014-10 to present (C-band 5.55 cm, 6-12 day repeat)",
            "crosscheck_hook": "Use ASF HyP3 / ARIA S1-GUNW or Planetary Computer sentinel-1-rtc to validate multi-year trends when NISAR span < 90 days.",
        }
    except Exception:
        return {
            "available": False,
            "source": "Microsoft Planetary Computer STAC (sentinel-1-rtc)",
            "note": "Sentinel-1 STAC metadata lookup temporarily unavailable; NISAR analysis unaffected.",
        }


def discover_nearby(
    lat: float,
    lon: float,
    radius_km: float = 200.0,
    mode: str = "moving",
    public_base: str = "https://api.opennisar.org",
) -> Dict[str, Any]:
    """Answer 'What is moving near me?' or 'What changed this month?' across REVIEWED cards + saved PostGIS AUTOMATIC jobs."""
    from datetime import timedelta
    cutoff_month = (datetime.now(timezone.utc) - timedelta(days=35)).strftime("%Y-%m-%d")

    cards = json.loads(EVIDENCE_CARDS_PATH.read_text()) if EVIDENCE_CARDS_PATH.exists() else {}
    matches = []
    for aid, c in cards.items():
        cb = c.get("bbox")
        if not cb or len(cb) != 4:
            continue
        clon, clat = 0.5 * (cb[0] + cb[2]), 0.5 * (cb[1] + cb[3])
        d_km = math.hypot((clon - lon) * 111.32 * math.cos(math.radians(lat)), (clat - lat) * 110.57)
        if d_km <= radius_km:
            win = c.get("window") or {}
            if mode == "changed_this_month" and str(win.get("end", "")) < cutoff_month:
                continue
            matches.append({
                "source": "reviewed_catalog",
                "aoi_id": aid,
                "aoi_name": c.get("aoi_name", aid),
                "distance_km": round(d_km, 1),
                "trust_label": "REVIEWED",
                "headline": c.get("headline", ""),
                "metric": c.get("metric"),
                "window": win,
                "stac_item_url": c.get("stac_item_url"),
            })

    db_url = os.environ.get("DATABASE_URL")
    if db_url:
        try:
            import psycopg2, psycopg2.extras
            with psycopg2.connect(db_url) as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("""
                    SELECT job_id, layer, bbox_wgs84, trust_label, result_json, finished_at
                    FROM anyplace_jobs
                    WHERE status = 'completed' AND trust_label = 'AUTOMATIC' AND result_json IS NOT NULL
                    ORDER BY finished_at DESC
                    LIMIT 250
                """)
                seen_cells = set()
                for row in cur.fetchall():
                    bb = row.get("bbox_wgs84")
                    if not bb or len(bb) != 4:
                        continue
                    clon, clat = 0.5 * (bb[0] + bb[2]), 0.5 * (bb[1] + bb[3])
                    d_km = math.hypot((clon - lon) * 111.32 * math.cos(math.radians(lat)), (clat - lat) * 110.57)
                    if d_km > radius_km:
                        continue
                    rj = row["result_json"] if isinstance(row["result_json"], dict) else json.loads(row["result_json"])
                    fstat = rj.get("finding_status", "")
                    if mode == "moving" and fstat != "movement_detected":
                        continue
                    win = rj.get("window") or {}
                    if mode == "changed_this_month" and str(win.get("end", "")) < cutoff_month:
                        continue
                    qkey = (round(clat, 2), round(clon, 2), row["layer"])
                    if qkey in seen_cells:
                        continue
                    seen_cells.add(qkey)
                    jid = row["job_id"]
                    matches.append({
                        "source": "anyplace_saved",
                        "job_id": jid,
                        "layer": row["layer"],
                        "bbox": bb,
                        "distance_km": round(d_km, 1),
                        "trust_label": row["trust_label"],
                        "finding_status": fstat,
                        "headline": rj.get("plain_text", "")[:220],
                        "metric": rj.get("metric"),
                        "window": win,
                        "permalink": f"{public_base.rstrip('/')}/a/{jid}",
                        "embed_url": f"{public_base.rstrip('/')}/embed/{jid}",
                    })
        except Exception:
            pass

    matches.sort(key=lambda x: (0 if x["trust_label"] == "REVIEWED" else 1, x["distance_km"]))
    n_rev = sum(1 for m in matches if m["trust_label"] == "REVIEWED")
    n_auto = sum(1 for m in matches if m["trust_label"] == "AUTOMATIC")
    return {
        "schema_version": "opennisar.discover_nearby.v2",
        "query": {"lat": lat, "lon": lon, "radius_km": radius_km, "mode": mode},
        "count": len(matches),
        "reviewed_count": n_rev,
        "automatic_saved_count": n_auto,
        "matches": matches[:20],
        "suggestion": (
            f"Found {n_rev} human-REVIEWED corridor(s) and {n_auto} saved AUTOMATIC any-place analysis result(s) within {radius_km:.0f} km. "
            f"Call request_analysis(lat={lat}, lon={lon}) to run a fresh NISAR analysis at your exact coordinates."
            if matches
            else f"No saved or reviewed moving areas within {radius_km:.0f} km of ({lat}, {lon}). "
                 f"Call check_place or request_analysis(lat={lat}, lon={lon}) to screen this location live."
        ),
    }


def check_place(
    bbox: Optional[List[float]] = None,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    radius_km: float = DEFAULT_RADIUS_KM,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    include_provisional: bool = True,
    include_beta: bool = False,
) -> Dict[str, Any]:
    """Zero-processing data availability & feasibility check for any place on Earth."""
    t0 = time.monotonic()
    norm_bbox, notes = normalize_place(bbox=bbox, lat=lat, lon=lon, radius_km=radius_km)
    d_start, d_end = validate_date_window(date_start, date_end)
    date_start, date_end = d_start, d_end
    area_km2 = round(bbox_area_km2(norm_bbox), 1)
    eff_beta = bool(include_beta or (date_start < "2026-06-17"))

    with ThreadPoolExecutor(max_workers=4) as pool:
        f_gunw = pool.submit(cmr_search_product, norm_bbox, "GUNW", date_start, date_end, include_provisional, eff_beta)
        f_gcov = pool.submit(cmr_search_product, norm_bbox, "GCOV", date_start, date_end, include_provisional, eff_beta)
        f_goff = pool.submit(cmr_search_product, norm_bbox, "GOFF", date_start, date_end, include_provisional, eff_beta)
        f_s1 = pool.submit(check_sentinel1_history, norm_bbox)
        gunw_recs = f_gunw.result()
        gcov_recs = f_gcov.result()
        goff_recs = f_goff.result()
        s1_info = f_s1.result()

    gunw_by_tf: Dict[Tuple[int, int, str], List[Dict[str, Any]]] = defaultdict(list)
    for g in gunw_recs:
        gunw_by_tf[(g["track"], g["frame"], g["direction"])].append(g)

    gunw_tracks = []
    for (tr, fr, dr), lst in sorted(gunw_by_tf.items()):
        chain = _build_sequential_chain(lst)
        span = sum(c["dt_days"] for c in chain)
        mats = sorted({c["maturity"] for c in chain})
        gunw_tracks.append({
            "track": tr, "frame": fr, "direction": dr,
            "sequential_pairs": len(chain),
            "span_days": span,
            "date_start": chain[0]["date_start"] if chain else None,
            "date_end": chain[-1]["date_end"] if chain else None,
            "maturities": mats,
            "velocity_feasible": len(chain) >= MIN_VELOCITY_PAIRS and span >= MIN_VELOCITY_SPAN_DAYS,
        })
    gunw_tracks.sort(key=lambda x: (-x["sequential_pairs"], -x["span_days"]))

    gcov_by_tf: Dict[Tuple[int, int, str], set] = defaultdict(set)
    for g in gcov_recs:
        gcov_by_tf[(g["track"], g["frame"], g["direction"])].add(g["date_start"])
    gcov_max_passes = max((len(v) for v in gcov_by_tf.values()), default=0)

    vel_tracks_ok = [t for t in gunw_tracks if t["velocity_feasible"]]
    asc_ok = any(t["direction"] == "A" for t in vel_tracks_ok)
    desc_ok = any(t["direction"] == "D" for t in vel_tracks_ok)
    w, s, e, n = norm_bbox
    in_burnt_belt = (w >= BURNT_BELT_BBOX[0] and e <= BURNT_BELT_BBOX[2] and s >= BURNT_BELT_BBOX[1] and n <= BURNT_BELT_BBOX[3])

    layers_status = {
        "displacement": {
            "available": len(vel_tracks_ok) > 0,
            "dual_geometry_asc_desc": bool(asc_ok and desc_ok),
            "qualifying_tracks": len(vel_tracks_ok),
            "best_track_pairs": gunw_tracks[0]["sequential_pairs"] if gunw_tracks else 0,
            "best_track_span_days": gunw_tracks[0]["span_days"] if gunw_tracks else 0,
            "estimated_runtime_secs": 55 if len(vel_tracks_ok) == 1 else (95 if len(vel_tracks_ok) >= 2 else 0),
            "reason": (
                f"{len(vel_tracks_ok)} qualifying track(s) ({'Asc+Desc available for 2D V/E-W decomposition' if (asc_ok and desc_ok) else 'single look geometry'}). Note: coherence and water screening run during analysis."
                if vel_tracks_ok
                else (
                    "No NISAR L-band GUNW land coverage at this location (open ocean or outside swath)."
                    if not gunw_recs
                    else f"Too few sequential GUNW pairs ({gunw_tracks[0]['sequential_pairs'] if gunw_tracks else 0} pairs, {gunw_tracks[0]['span_days'] if gunw_tracks else 0} days; need >= {MIN_VELOCITY_PAIRS} pairs and >= {int(MIN_VELOCITY_SPAN_DAYS)} days)."
                )
            ),
        },
        "coherence": {
            "available": len(gunw_recs) >= 1,
            "granule_count": len(gunw_recs),
            "estimated_runtime_secs": 20 if gunw_recs else 0,
            "reason": f"{len(gunw_recs)} GUNW interferogram(s) available." if gunw_recs else "No GUNW land coverage at this location.",
        },
        "backscatter": {
            "available": gcov_max_passes >= 2,
            "granule_count": len(gcov_recs),
            "max_same_track_passes": gcov_max_passes,
            "estimated_runtime_secs": 22 if gcov_max_passes >= 2 else 0,
            "reason": f"Up to {gcov_max_passes} same-track GCOV passes available for like-for-like backscatter change." if gcov_max_passes >= 2 else "Fewer than 2 same-track GCOV passes available here.",
        },
        "offsets": {
            "available": len(goff_recs) >= 1,
            "granule_count": len(goff_recs),
            "estimated_runtime_secs": 25 if goff_recs else 0,
            "reason": f"{len(goff_recs)} cryosphere GOFF pair(s) available." if goff_recs else "No GOFF coverage here — NISAR GOFF pixel offsets are produced for cryosphere regions only.",
        },
        "burnt_field": {
            "available": bool(in_burnt_belt and gcov_max_passes >= 2),
            "reason": "Inside validated Punjab & Haryana paddy-belt pilot zone." if in_burnt_belt else "Outside validated Punjab & Haryana paddy belts (73.8–77.2 E, 29.0–32.2 N); burnt-field mapping is restricted until validated elsewhere.",
        },
    }

    reviewed_matches = _find_reviewed_matches(norm_bbox)
    has_any_data = bool(gunw_recs or gcov_recs or goff_recs)
    elapsed_ms = int((time.monotonic() - t0) * 1000)

    plain = (
        f"Place check ({norm_bbox}, {area_km2} km2): "
        + (
            "NO NISAR L-band land coverage found (likely open ocean or outside L2 swath)."
            if not has_any_data
            else f"Found {len(gunw_recs)} GUNW, {len(gcov_recs)} GCOV, {len(goff_recs)} GOFF granules. "
                 f"Displacement velocity: {'AVAILABLE' if layers_status['displacement']['available'] else 'UNAVAILABLE'} "
                 f"({layers_status['displacement']['reason']}). "
                 f"Backscatter: {'AVAILABLE' if layers_status['backscatter']['available'] else 'UNAVAILABLE'}. "
                 f"GOFF offsets: {'AVAILABLE (cryosphere)' if layers_status['offsets']['available'] else 'UNAVAILABLE (cryosphere only)'}."
        )
    )
    if reviewed_matches:
        plain += f" Overlaps {len(reviewed_matches)} human-REVIEWED corridor(s): {', '.join(m['aoi_id'] for m in reviewed_matches)}."

    return {
        "schema_version": "opennisar.place_check.v2",
        "bbox": norm_bbox,
        "area_km2": area_km2,
        "has_nisar_land_coverage": has_any_data,
        "granule_counts": {"GUNW": len(gunw_recs), "GCOV": len(gcov_recs), "GOFF": len(goff_recs)},
        "gunw_tracks": gunw_tracks[:6],
        "layers": layers_status,
        "reviewed_matches": reviewed_matches,
        "sentinel1_crosscheck": {
            **s1_info,
            "recommended_for_crosscheck": bool((not gunw_tracks) or (gunw_tracks[0]["span_days"] < 90)),
        },
        "notes": notes,
        "scale_policy": SCALE_POLICY,
        "elapsed_ms": elapsed_ms,
        "plain_text": plain,
    }


# ---------------------------------------------------------------------------
# Free AWS Terrarium DEM Loader (for Automatic Stratified Troposphere Removal)
# ---------------------------------------------------------------------------
def _fetch_terrarium_dem(lon_grid: np.ndarray, lat_grid: np.ndarray, zoom: int = 10) -> Optional[np.ndarray]:
    try:
        min_lon, max_lon = float(np.nanmin(lon_grid)), float(np.nanmax(lon_grid))
        min_lat, max_lat = float(np.nanmin(lat_grid)), float(np.nanmax(lat_grid))
        n = 2 ** zoom

        def ll2tile(la: float, lo: float) -> Tuple[int, int]:
            tx = int((lo + 180.0) / 360.0 * n)
            lr = math.radians(max(-85.0, min(85.0, la)))
            ty = int((1.0 - math.log(math.tan(lr) + 1.0 / math.cos(lr)) / math.pi) / 2.0 * n)
            return max(0, min(n - 1, tx)), max(0, min(n - 1, ty))

        x0, y1 = ll2tile(min_lat, min_lon)
        x1, y0 = ll2tile(max_lat, max_lon)
        if (x1 - x0 + 1) * (y1 - y0 + 1) > 16:
            return _fetch_terrarium_dem(lon_grid, lat_grid, zoom=max(8, zoom - 1))

        mosaic = np.full(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256), np.nan, dtype=np.float32)

        def _get_tile(tx: int, ty: int) -> Tuple[int, int, Optional[np.ndarray]]:
            url = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{zoom}/{tx}/{ty}.png"
            req = urllib.request.Request(url, headers={"User-Agent": "OpenNISAR-AnyPlace/2.0"})
            with urllib.request.urlopen(req, timeout=12) as r:
                img = Image.open(io.BytesIO(r.read())).convert("RGB")
            arr = np.asarray(img, dtype=np.float32)
            elev = (arr[..., 0] * 256.0 + arr[..., 1] + arr[..., 2] / 256.0) - 32768.0
            return tx, ty, elev

        with ThreadPoolExecutor(max_workers=6) as pool:
            futs = [pool.submit(_get_tile, tx, ty) for tx in range(x0, x1 + 1) for ty in range(y0, y1 + 1)]
            for fut in as_completed(futs):
                try:
                    tx, ty, elev = fut.result()
                    ry = (ty - y0) * 256
                    rx = (tx - x0) * 256
                    mosaic[ry:ry + 256, rx:rx + 256] = elev
                except Exception:
                    pass

        px_x = ((lon_grid + 180.0) / 360.0 * n - x0) * 256.0
        lat_rad = np.radians(np.clip(lat_grid, -85.0, 85.0))
        px_y = ((1.0 - np.log(np.tan(lat_rad) + 1.0 / np.cos(lat_rad)) / math.pi) / 2.0 * n - y0) * 256.0
        ix = np.clip(np.round(px_x).astype(np.int32), 0, mosaic.shape[1] - 1)
        iy = np.clip(np.round(px_y).astype(np.int32), 0, mosaic.shape[0] - 1)
        return mosaic[iy, ix]
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Automatic Reference-Area Selection + 3-Alternative Ensemble (Fixed Rule #5)
# ---------------------------------------------------------------------------
def _remove_outer_halo_irls_ramp(
    vel_all: np.ndarray,
    vel_hico: np.ndarray,
    coh: np.ndarray,
    lon_grid: np.ndarray,
    lat_grid: np.ndarray,
    user_bbox: List[float],
) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any]]:
    """
    Robust Huber/IRLS 2D planar ramp removal strictly on outer-halo pixels (~in_user).
    Requires >= 3 of 4 compass quadrants around user_bbox to have coherent outer-halo land
    pixels so coastal/peninsula sites (e.g. Campi Flegrei, Jakarta) are NEVER extrapolated across sea.
    Huber IRLS down-weights localized deformation lobes extending into one outer quadrant.
    """
    uw, us, ue, un = user_bbox
    if uw > ue:
        cx = _wrap_lon(0.5 * (uw + ue + 360.0))
        in_user = ((lon_grid >= uw) | (lon_grid <= ue)) & (lat_grid >= us) & (lat_grid <= un)
    else:
        cx = 0.5 * (uw + ue)
        in_user = (lon_grid >= uw) & (lon_grid <= ue) & (lat_grid >= us) & (lat_grid <= un)
    cy = 0.5 * (us + un)
    outer = (~in_user) & np.isfinite(vel_hico) & (coh >= HICO_COH_THRESHOLD)

    info: Dict[str, Any] = {
        "applied": False, "quadrants_populated": 0, "r2_weighted": None,
        "grad_mm_yr_km": None, "outer_ptp_mm_yr": None,
    }
    if int(outer.sum()) < 400:
        info["skip_reason"] = "insufficient_outer_halo_pixels"
        return vel_all, vel_hico, info

    cos_lat = max(math.cos(math.radians(cy)), 0.1)
    dx_km = (lon_grid - cx) * 111.32 * cos_lat
    dy_km = (lat_grid - cy) * 110.57

    q_counts = [
        int((outer & (dx_km >= 0) & (dy_km >= 0)).sum()),
        int((outer & (dx_km < 0) & (dy_km >= 0)).sum()),
        int((outer & (dx_km >= 0) & (dy_km < 0)).sum()),
        int((outer & (dx_km < 0) & (dy_km < 0)).sum()),
    ]
    n_quads = sum(1 for q in q_counts if q >= 80)
    info["quadrants_populated"] = n_quads
    if n_quads < IRLS_RAMP_MIN_QUADRANTS:
        info["skip_reason"] = "coastal_or_one_sided_halo_avoiding_extrapolation"
        return vel_all, vel_hico, info

    ox = dx_km[outer]
    oy = dy_km[outer]
    ov = vel_hico[outer].astype(np.float64)
    step = max(1, len(ov) // 8000)
    ox, oy, ov = ox[::step], oy[::step], ov[::step]

    A = np.column_stack([np.ones_like(ox), ox, oy])
    w = np.ones_like(ov)
    beta = np.zeros(3, dtype=np.float64)
    for _ in range(6):
        Aw = A * w[:, None]
        bw = ov * w
        try:
            beta, *_ = np.linalg.lstsq(Aw, bw, rcond=None)
        except np.linalg.LinAlgError:
            info["skip_reason"] = "lstsq_failed"
            return vel_all, vel_hico, info
        resid = ov - (A @ beta)
        mad = float(1.4826 * np.median(np.abs(resid - np.median(resid))))
        delta = max(1.5 * mad, 8.0)
        abs_r = np.abs(resid)
        w = np.where(abs_r <= delta, 1.0, delta / np.maximum(abs_r, 1e-6))

    pred = A @ beta
    w_mean = float(np.sum(w * ov) / max(np.sum(w), 1e-6))
    ss_tot = float(np.sum(w * (ov - w_mean) ** 2))
    ss_res = float(np.sum(w * (ov - pred) ** 2))
    r2 = 1.0 - (ss_res / max(ss_tot, 1e-6))
    grad_mag = float(math.hypot(beta[1], beta[2]))
    ptp = float(np.percentile(pred, 95) - np.percentile(pred, 5))

    info["r2_weighted"] = round(r2, 3)
    info["grad_mm_yr_km"] = round(grad_mag, 3)
    info["outer_ptp_mm_yr"] = round(ptp, 1)

    if r2 >= IRLS_RAMP_MIN_R2 and ptp >= IRLS_RAMP_MIN_PTP_MM_YR and grad_mag <= IRLS_RAMP_MAX_GRAD_MM_YR_KM:
        plane = (beta[1] * dx_km + beta[2] * dy_km).astype(np.float32)
        info["applied"] = True
        info["slope_e_mm_yr_km"] = round(float(beta[1]), 3)
        info["slope_n_mm_yr_km"] = round(float(beta[2]), 3)
        return vel_all - plane, vel_hico - plane, info

    info["skip_reason"] = "no_significant_regional_planar_ramp"
    return vel_all, vel_hico, info


def _select_reference_ensemble(
    vel_grid: np.ndarray,
    coh_grid: np.ndarray,
    lon_grid: np.ndarray,
    lat_grid: np.ndarray,
    elev_grid: Optional[np.ndarray],
    user_bbox: List[float],
) -> Optional[Dict[str, Any]]:
    H, W = vel_grid.shape
    uw, us, ue, un = user_bbox
    if uw > ue:
        in_user = ((lon_grid >= uw) | (lon_grid <= ue)) & (lat_grid >= us) & (lat_grid <= un)
    else:
        in_user = (lon_grid >= uw) & (lon_grid <= ue) & (lat_grid >= us) & (lat_grid <= un)

    all_v = vel_grid[np.isfinite(vel_grid) & (coh_grid >= HICO_COH_THRESHOLD)]
    if all_v.size < 100:
        return None
    global_med = float(np.median(all_v))

    gy, gx = np.gradient(np.nan_to_num(vel_grid, nan=global_med))
    grad_mag = np.hypot(gx, gy)

    n_grid = 6
    bh = max(1, H // n_grid)
    bw = max(1, W // n_grid)
    valid_elev = elev_grid[np.isfinite(elev_grid) & np.isfinite(vel_grid)] if elev_grid is not None else np.array([])
    relief_m = float(np.percentile(valid_elev, 95) - np.percentile(valid_elev, 5)) if valid_elev.size > 100 else 0.0
    elev_p60 = float(np.percentile(valid_elev, 60)) if valid_elev.size > 100 else 0.0

    candidates = []
    for coh_floor in (REF_COH_THRESHOLD, 0.45, 0.38):
        candidates.clear()
        for r in range(n_grid):
            for c in range(n_grid):
                r0, r1 = r * bh, (r + 1) * bh if r < n_grid - 1 else H
                c0, c1 = c * bw, (c + 1) * bw if c < n_grid - 1 else W
                sub_v = vel_grid[r0:r1, c0:c1]
                sub_c = coh_grid[r0:r1, c0:c1]
                sub_g = grad_mag[r0:r1, c0:c1]
                sub_u = in_user[r0:r1, c0:c1]
                m = np.isfinite(sub_v) & (sub_c >= coh_floor)
                n_ok = int(m.sum())
                if n_ok < 40:
                    continue
                vals = sub_v[m]
                med_v = float(np.median(vals))
                iqr_v = float(np.percentile(vals, 75) - np.percentile(vals, 25))
                rms_local = float(np.sqrt(np.mean((vals - med_v) ** 2)))
                med_coh = float(np.median(sub_c[m]))
                med_grad = float(np.median(sub_g[m]))
                outside_frac = float((~sub_u[m]).mean())
                med_elev = float(np.nanmedian(elev_grid[r0:r1, c0:c1][m])) if elev_grid is not None else 0.0

                score = (
                    med_coh * 4.0
                    - (iqr_v / 35.0)
                    - (med_grad / 15.0)
                    + outside_frac * 1.4
                    - min(abs(med_v - global_med) / 80.0, 1.5)
                )
                if relief_m >= REF_UPLAND_RELIEF_MIN_M and med_elev >= elev_p60:
                    score += 0.9

                clat = float(np.mean(lat_grid[r0:r1, c0:c1][m]))
                clon = float(np.mean(lon_grid[r0:r1, c0:c1][m]))
                cbbox = [
                    round(float(np.min(lon_grid[r0:r1, c0:c1][m])), 4),
                    round(float(np.min(lat_grid[r0:r1, c0:c1][m])), 4),
                    round(float(np.max(lon_grid[r0:r1, c0:c1][m])), 4),
                    round(float(np.max(lat_grid[r0:r1, c0:c1][m])), 4),
                ]
                candidates.append({
                    "grid_rc": (r, c),
                    "bbox": cbbox,
                    "center_lat": round(clat, 4),
                    "center_lon": round(clon, 4),
                    "n_px": n_ok,
                    "median_coh": round(med_coh, 3),
                    "median_elev_m": round(med_elev, 0),
                    "raw_median_mm_yr": med_v,
                    "local_rms_mm_yr": round(rms_local, 1),
                    "local_iqr_mm_yr": round(iqr_v, 1),
                    "outside_user_frac": round(outside_frac, 2),
                    "score": round(score, 3),
                })
        if len(candidates) >= 4:
            break

    if not candidates:
        return None

    candidates.sort(key=lambda x: -x["score"])
    primary = candidates[0]

    alts = []
    for min_dist_km in (12.0, 7.0, 3.0, 0.0):
        for cand in candidates[1:]:
            if cand in alts:
                continue
            ok_sep = True
            for chosen in [primary] + alts:
                d_km = math.hypot(
                    (cand["center_lon"] - chosen["center_lon"]) * 111.32 * math.cos(math.radians(cand["center_lat"])),
                    (cand["center_lat"] - chosen["center_lat"]) * 110.57,
                )
                if d_km < min_dist_km:
                    ok_sep = False
                    break
            if ok_sep:
                alts.append(cand)
            if len(alts) == 3:
                break
        if len(alts) == 3:
            break

    return {"primary": primary, "alternatives": alts, "relief_m": round(relief_m, 1)}


# ---------------------------------------------------------------------------
# Pure Unit-Testable Scientific QA Rules (Changes #1, #2, #3, #4, A2-A8)
# ---------------------------------------------------------------------------
def reanchor_outlier_primary(
    primary: Dict[str, Any],
    alternatives: List[Dict[str, Any]],
) -> Tuple[Dict[str, Any], List[Dict[str, Any]], bool]:
    """
    Protect against primary reference landing inside a moving/subsiding basin (e.g. Eloy, AZ).
    If >= 2 spatially separated alternatives ALL lie on the same side of primary by > 20 mm/yr,
    select the ensemble-median candidate as the primary anchor instead.
    """
    if len(alternatives) < 2:
        return primary, alternatives, False
    p_val = float(primary["raw_median_mm_yr"])
    diffs = [float(a["raw_median_mm_yr"]) - p_val for a in alternatives]
    all_pos = all(d > 20.0 for d in diffs)
    all_neg = all(d < -20.0 for d in diffs)
    if not (all_pos or all_neg):
        return primary, alternatives, False
    # Guard against one-sided coastal ramps: only re-anchor if alternatives span >= 2 compass quadrants around primary
    # (or if primary sits inside user_bbox itself)!
    plat, plon = float(primary.get("center_lat", 0.0)), float(primary.get("center_lon", 0.0))
    alats = [float(a.get("center_lat", 0.0)) for a in alternatives]
    alons = [float(a.get("center_lon", 0.0)) for a in alternatives]
    quads = set((alat >= plat, alon >= plon) for alat, alon in zip(alats, alons))
    one_sided_half_plane = (
        all(lo > plon for lo in alons)
        or all(lo < plon for lo in alons)
        or all(la > plat for la in alats)
        or all(la < plat for la in alats)
    )
    if (len(quads) < 2 or one_sided_half_plane) and float(primary.get("outside_user_frac", 1.0)) >= 0.5:
        return primary, alternatives, False
    pool = [primary] + list(alternatives)
    ens_med = float(np.median([float(c["raw_median_mm_yr"]) for c in pool]))
    new_prim = min(pool, key=lambda c: abs(float(c["raw_median_mm_yr"]) - ens_med))
    if new_prim is primary:
        return primary, alternatives, False
    new_alts = [c for c in pool if c is not new_prim]
    return new_prim, new_alts, True


def classify_dual_track_agreement(
    asc_track: Dict[str, Any],
    desc_track: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Exact, unambiguous 3-way classification: 'agree' | 'conflict' | 'can_t_tell' (Owner Change #3, A4, A5).
    Compares Asc & Desc cell-by-cell over shared interior eligible H3-7 cells and never reports
    'agree' when combined uncertainty is wide (> 45 mm/yr) or typical/cell rates diverge.
    """
    d_asc = float(asc_track["typical_median_mm_yr"])
    d_desc = float(desc_track["typical_median_mm_yr"])
    sig_asc = float(asc_track["uncertainty_mm_yr"])
    sig_desc = float(desc_track["uncertainty_mm_yr"])
    p_asc = float((asc_track.get("peak_h3_7_cell") or {}).get("median_mm_yr", d_asc))
    p_desc = float((desc_track.get("peak_h3_7_cell") or {}).get("median_mm_yr", d_desc))
    comb_sig = round(float(math.hypot(sig_asc, sig_desc)), 1)
    diff_typ = round(abs(d_asc - d_desc), 1)
    diff_peak = round(abs(p_asc - p_desc), 1)

    a_map = {c["h3_index"]: c for c in asc_track.get("h3_cells", []) if c.get("headline_eligible")}
    d_map = {c["h3_index"]: c for c in desc_track.get("h3_cells", []) if c.get("headline_eligible")}
    shared_ids = sorted(set(a_map) & set(d_map))
    va = np.array([float(a_map[cid]["median_mm_yr"]) for cid in shared_ids], dtype=np.float64)
    vd = np.array([float(d_map[cid]["median_mm_yr"]) for cid in shared_ids], dtype=np.float64)

    n_shared = len(shared_ids)
    if n_shared > 0:
        abs_diffs = np.abs(va - vd)
        med_abs_diff = round(float(np.median(abs_diffs)), 1)
        within_25_pct = round(100.0 * float(np.mean(abs_diffs <= 25.0)), 1)
        active_m = (np.abs(va) >= 15.0) | (np.abs(vd) >= 15.0)
        if np.any(active_m):
            same_sign_pct = round(100.0 * float(np.mean((va[active_m] * vd[active_m]) > 0)), 1)
        else:
            same_sign_pct = 100.0
        if n_shared >= 4 and float(np.std(va)) > 1e-6 and float(np.std(vd)) > 1e-6:
            corr_r = round(float(np.corrcoef(va, vd)[0, 1]), 3)
        else:
            corr_r = None
    else:
        med_abs_diff = diff_typ
        within_25_pct = 100.0 if diff_typ <= 25.0 else 0.0
        same_sign_pct = 100.0 if (d_asc * d_desc >= 0) else 0.0
        corr_r = None

    # Same-cell opposing-sign peak check (prevents false conflict when Asc peak is cell X and Desc peak is cell Y!)
    same_cell_opp_diff = 0.0
    if n_shared > 0:
        for i in range(n_shared):
            if va[i] * vd[i] < 0 and abs(va[i]) >= 1.8 * max(sig_asc, 1.0) and abs(vd[i]) >= 1.8 * max(sig_desc, 1.0):
                same_cell_opp_diff = max(same_cell_opp_diff, float(abs(va[i] - vd[i])))
    strong_cell_consensus = (n_shared >= 6 and same_sign_pct >= 70.0 and med_abs_diff <= 28.0)

    # Exact decision rules:
    # 1. CONFLICT: large opposing or diverging typical/same-cell-peak/cell rates (never when shared cells strongly agree!)
    is_conflict = (not strong_cell_consensus) and (
        (diff_typ > max(45.0, 1.25 * comb_sig) and (d_asc * d_desc < 0 or max(abs(d_asc), abs(d_desc)) > 40.0))
        or (same_cell_opp_diff > max(80.0, 1.8 * comb_sig))
        or (n_shared == 0 and p_asc * p_desc < 0 and diff_peak > max(80.0, 1.8 * comb_sig))
        or (n_shared >= 4 and med_abs_diff > 45.0 and same_sign_pct < 50.0)
    )
    # 2. AGREE: tight combined uncertainty (<= 45 mm/yr), close typical medians (<= 30 mm/yr), AND cell-level agreement
    quiet_both = max(abs(d_asc), abs(d_desc), abs(p_asc), abs(p_desc)) < 35.0
    is_agree = (
        (not is_conflict)
        and (comb_sig <= 45.0)
        and (diff_typ <= min(30.0, comb_sig))
        and (n_shared < 3 or (med_abs_diff <= 30.0 and (same_sign_pct >= 65.0 or quiet_both)))
    )

    if is_conflict:
        status = "conflict"
        note = (
            f"CONFLICT: Ascending (typical {d_asc:+.1f} ± {sig_asc}, peak {p_asc:+.1f} mm/yr) and "
            f"Descending (typical {d_desc:+.1f} ± {sig_desc}, peak {p_desc:+.1f} mm/yr) disagree "
            f"(cell-by-cell median |diff| {med_abs_diff:.1f} mm/yr across {n_shared} shared H3-7 cells; "
            f"{same_sign_pct:.0f}% same sign, {within_25_pct:.0f}% within 25 mm/yr)."
        )
    elif is_agree:
        status = "agree"
        note = (
            f"AGREE: Ascending ({d_asc:+.1f} ± {sig_asc} mm/yr) and Descending ({d_desc:+.1f} ± {sig_desc} mm/yr) "
            f"are consistent (combined ±{comb_sig} mm/yr; cell-by-cell median |diff| {med_abs_diff:.1f} mm/yr across "
            f"{n_shared} shared H3-7 cells, {same_sign_pct:.0f}% same sign, {within_25_pct:.0f}% within 25 mm/yr)."
        )
    else:
        status = "can_t_tell"
        why = []
        if comb_sig > 45.0:
            why.append(f"wide combined uncertainty (±{comb_sig} mm/yr > 45 mm/yr)")
        if diff_typ > 30.0:
            why.append(f"typical median difference {diff_typ:.1f} mm/yr > 30 mm/yr")
        if n_shared >= 3 and med_abs_diff > 30.0:
            why.append(f"cell-by-cell median |diff| {med_abs_diff:.1f} mm/yr > 30 mm/yr")
        if n_shared >= 3 and same_sign_pct < 65.0 and not quiet_both:
            why.append(f"only {same_sign_pct:.0f}% shared cells share sign")
        note = (
            f"CANNOT TELL: Ascending ({d_asc:+.1f} ± {sig_asc} mm/yr) and Descending ({d_desc:+.1f} ± {sig_desc} mm/yr) "
            f"cannot be confirmed to agree ({'; '.join(why) or 'partial cell divergence'}; "
            f"{n_shared} shared H3-7 cells, {same_sign_pct:.0f}% same sign, {within_25_pct:.0f}% within 25 mm/yr)."
        )

    return {
        "agreement_status": status,
        "tracks_disagree": status == "conflict",
        "shared_h3_cells": n_shared,
        "same_sign_share_pct": same_sign_pct,
        "within_25mm_share_pct": within_25_pct,
        "median_abs_diff_mm_yr": med_abs_diff,
        "cell_correlation_r": corr_r,
        "combined_sigma_mm_yr": comb_sig,
        "disagreement_note": note,
        "rules": {
            "agree": "combined_sigma <= 45 mm/yr AND |typical_diff| <= min(30, combined_sigma) AND (shared < 3 OR (cell_median_abs_diff <= 30 mm/yr AND (same_sign >= 65% OR all rates < 35 mm/yr)))",
            "conflict": "|typical_diff| > max(45, 1.25*combined_sigma) with opposite signs or >40 mm/yr OR opposing peaks > max(80, 1.8*combined_sigma) OR (shared >= 4 AND cell_median_abs_diff > 45 mm/yr AND same_sign < 50%)",
            "can_t_tell": "all intermediate cases (wide uncertainty or partial cell divergence)",
        },
    }


def select_dual_track_headline_cell(
    asc_track: Dict[str, Any],
    desc_track: Dict[str, Any],
    primary_direction: str,
) -> Optional[Dict[str, Any]]:
    """
    Owner Change #1 (A2): When BOTH Asc & Desc pass QC, REQUIRE BOTH to support the headline cell.
    A cell qualifies ONLY IF it is interior + >= 120 px on BOTH tracks, has the SAME SIGN on both,
    and BOTH directions support movement above noise (>= 2.0 sigma on primary and >= 1.5 sigma on secondary,
    with combined 2D vertical SNR >= 2.5). Returns None if no cell qualifies!
    """
    a_map = {c["h3_index"]: c for c in asc_track.get("h3_cells", []) if c.get("headline_eligible")}
    d_map = {c["h3_index"]: c for c in desc_track.get("h3_cells", []) if c.get("headline_eligible")}
    sig_a = max(float(asc_track["uncertainty_mm_yr"]), 1.0)
    sig_d = max(float(desc_track["uncertainty_mm_yr"]), 1.0)
    cos_t = math.cos(math.radians(38.0))
    sig_up = math.hypot(sig_a, sig_d) / (2.0 * cos_t)

    qualified = []
    wa = 1.0 / max(sig_a * sig_a, 1.0)
    wd = 1.0 / max(sig_d * sig_d, 1.0)
    for cid in set(a_map) & set(d_map):
        ca, cd = a_map[cid], d_map[cid]
        va, vd = float(ca["median_mm_yr"]), float(cd["median_mm_yr"])
        if va * vd <= 0.0:
            continue
        snr_a = abs(va) / sig_a
        snr_d = abs(vd) / sig_d
        prim_snr = snr_a if primary_direction == "A" else snr_d
        v_up = (va + vd) / (2.0 * cos_t)
        snr_up = abs(v_up) / max(sig_up, 1.0)
        # Docstring-aligned Gauss-Markov rule (v2.2.1): primary >= 2.0 sigma, secondary >= 1.5 sigma,
        # at least one >= 2.2 sigma, and combined 2D vertical SNR >= 2.5; rank by inverse-variance weighted vertical!
        if prim_snr >= 2.0 and min(snr_a, snr_d) >= 1.5 and max(snr_a, snr_d) >= 2.2 and snr_up >= 2.5:
            prim_c = ca if primary_direction == "A" else cd
            entry = {k: v for k, v in prim_c.items() if k != "polygon_wgs84"}
            v_up_ivw = ((wa * va + wd * vd) / (wa + wd)) / cos_t
            entry["dual_track_supported"] = True
            entry["asc_median_mm_yr"] = round(va, 1)
            entry["desc_median_mm_yr"] = round(vd, 1)
            entry["asc_valid_px"] = ca["valid_px"]
            entry["desc_valid_px"] = cd["valid_px"]
            entry["approx_vertical_mm_yr"] = round(v_up, 1)
            entry["consensus_score"] = abs(v_up_ivw)
            qualified.append(entry)

    if not qualified:
        return None
    qualified.sort(key=lambda x: -x["consensus_score"])
    best = qualified[0]
    best.pop("consensus_score", None)
    return best


def should_refuse_single_track_cropland(
    prim_track: Dict[str, Any],
    dual_geom: Optional[Dict[str, Any]],
) -> Tuple[bool, float]:
    """
    Universal rule (v2.1.2): a single-track LOS result over mostly cropland (>= 50% ESA WorldCover)
    cannot separate aquifer subsidence from L-band seasonal irrigation/crop-height phase bias
    without the opposite look direction -> must return "can't tell" with no headline value.
    """
    lc = prim_track.get("land_cover") or {}
    crop_pct = float(lc.get("cropland_pct") or 0.0) if lc.get("available") else 0.0
    if dual_geom is None and crop_pct >= SINGLE_TRACK_CROPLAND_REFUSAL_PCT:
        return True, round(crop_pct, 1)
    return False, round(crop_pct, 1)


def should_refuse_seasonal_orchard_cropland_bias(
    prim_track: Dict[str, Any],
    dual_geom: Optional[Dict[str, Any]],
) -> Tuple[bool, str]:
    """
    Universal sub-annual agricultural orchard+cropland wetting/recharge guard (v2.2.1):
    In flat irrigated valleys (box relief < 120 m, built < 10%) where ESA WorldCover cropland + orchard trees
    (WC_TREE) >= 65% (with cropland >= 25%), a sub-annual (< 240 d) window showing strong net positive
    typical LOS (> +30 mm/yr) with wide combined uncertainty (> 60 mm/yr) reflects L-band seasonal wetting /
    recharge bias rather than tectonic uplift -> return 'can't tell' with no headline.
    """
    lc = prim_track.get("land_cover") or {}
    if not lc.get("available"):
        return False, ""
    crop_pct = float(lc.get("cropland_pct") or 0.0)
    tree_pct = float(lc.get("tree_pct") or 0.0)
    built_pct = float(lc.get("built_pct") or 0.0)
    agri_pct = crop_pct + tree_pct
    tw = prim_track.get("terrain_weather") or {}
    box_rel = float(tw.get("bbox_relief_m") or 0.0)
    span_d = float(prim_track.get("span_days") or 0.0)
    typ_v = float(prim_track.get("typical_median_mm_yr") or 0.0)
    comb_sig = float((dual_geom or {}).get("combined_sigma_mm_yr") or prim_track.get("uncertainty_mm_yr") or 0.0)
    if (
        box_rel < 120.0
        and built_pct < 10.0
        and crop_pct >= 25.0
        and agri_pct >= 65.0
        and span_d < 240.0
        and typ_v > 30.0
        and comb_sig > 60.0
    ):
        return True, (
            f"flat irrigated agriculture/orchard mosaic ({crop_pct:.1f}% cropland + {tree_pct:.1f}% tree/orchard = "
            f"{agri_pct:.1f}%, built {built_pct:.1f}%) over sub-annual {span_d:.0f} d window with positive typical LOS "
            f"{typ_v:+.1f} mm/yr and wide ±{comb_sig:.1f} mm/yr uncertainty"
        )
    return False, ""


def verify_local_cluster_in_conflict(
    asc_track: Dict[str, Any],
    desc_track: Dict[str, Any],
    cand_cell: Dict[str, Any],
    comb_sig: float,
) -> Dict[str, Any]:
    """
    Unified local-cluster rule inside a CONFLICTING area (v2.1.2):
    A local headline cell inside a broadly conflicting Asc/Desc area is allowed ONLY IF:
      1. >= 2 immediate H3-7 ring-1 neighbours are headline_eligible in BOTH Asc & Desc,
         share the SAME sign as cand_cell, are individually >= 1.5 sigma on BOTH tracks,
         and agree with each other within max(40.0, comb_sig) mm/yr; AND
      2. ZERO immediate ring-1 neighbours have strong opposite-sign conflict
         (v_a * v_d < 0 and |v_a - v_d| > max(80.0, 1.8 * comb_sig)).
    """
    cid = cand_cell["h3_index"]
    cand_sign = 1.0 if float(cand_cell["median_mm_yr"]) > 0 else -1.0
    sig_a = max(float(asc_track["uncertainty_mm_yr"]), 1.0)
    sig_d = max(float(desc_track["uncertainty_mm_yr"]), 1.0)
    nbr_ids = sorted(set(h3.grid_disk(cid, 1)) - {cid})

    a_all = {c["h3_index"]: c for c in asc_track.get("h3_cells", [])}
    d_all = {c["h3_index"]: c for c in desc_track.get("h3_cells", [])}

    agreeing: List[str] = []
    conflicting: List[str] = []
    for nid in nbr_ids:
        ca, cd = a_all.get(nid), d_all.get(nid)
        if not ca or not cd:
            continue
        va, vd = float(ca["median_mm_yr"]), float(cd["median_mm_yr"])
        if va * vd < 0.0 and abs(va - vd) > max(80.0, 1.8 * comb_sig):
            conflicting.append(nid)
            continue
        if not (ca.get("headline_eligible") and cd.get("headline_eligible")):
            continue
        if (
            va * cand_sign > 0.0
            and vd * cand_sign > 0.0
            and (abs(va) / sig_a) >= 1.5
            and (abs(vd) / sig_d) >= 1.5
            and abs(va - vd) <= max(40.0, comb_sig)
        ):
            agreeing.append(nid)

    passed = (len(agreeing) >= 2) and (len(conflicting) == 0)
    return {
        "passed": passed,
        "candidate_h3_index": cid,
        "n_agreeing_neighbors": len(agreeing),
        "agreeing_neighbors": agreeing,
        "n_conflicting_neighbors": len(conflicting),
        "conflicting_neighbors": conflicting,
        "rule": ">= 2 immediate ring-1 H3-7 neighbours agreeing in sign (>= 1.5 sigma each, |Asc-Desc| <= max(40, comb_sig)) AND 0 conflicting ring-1 neighbours",
    }


def enforce_finding_headline_eligibility(
    h3_cells: List[Dict[str, Any]],
    peak_cell: Optional[Dict[str, Any]],
    has_confident_finding: bool,
) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """
    Ironclad invariant (v2.1.2): whenever there is NO confident finding (headline_value is None),
    headline_eligible MUST be False on every H3-7 cell and on peak_h3_7_cell.
    """
    if has_confident_finding:
        return h3_cells, peak_cell
    out_cells = [{**c, "headline_eligible": False} for c in h3_cells]
    out_peak = ({**peak_cell, "headline_eligible": False} if peak_cell is not None else None)
    return out_cells, out_peak


def evaluate_mountain_weather_guard(
    passed_tracks: List[Dict[str, Any]],
    candidate_cell: Optional[Dict[str, Any]],
    weather_model_applied: bool = False,
) -> Dict[str, Any]:
    """
    Universal steep-terrain / mountain-weather guard (v2.1.3).
    Agreement between Ascending & Descending is NOT proof in mountains because stratified
    atmospheric wet delay projects almost identically onto both look directions.
    When no weather model (e.g. ERA5 / GACOS) has been applied, checks:
      1. Elevation relief inside the requested box (p95 - p05 >= 600 m);
      2. Elevation relief inside the candidate headline H3-7 cell (>= 200 m) or
         vertical elevation offset from the reference area (>= 400 m) in hilly terrain (>= 350 m box relief);
      3. Whether displacement tracks elevation inside the box (|r_pix| >= 0.45 or |r_h3| >= 0.50
         when box relief >= 350 m).
    Never hard-codes places.
    """
    max_box_relief = 0.0
    max_cell_relief = 0.0
    max_abs_d_elev = 0.0
    max_abs_r_pix = 0.0
    max_abs_r_h3 = 0.0
    cand_id = candidate_cell.get("h3_index") if isinstance(candidate_cell, dict) else None

    for t in passed_tracks:
        tw = t.get("terrain_weather") or {}
        br = tw.get("bbox_relief_m")
        if br is not None and np.isfinite(br):
            max_box_relief = max(max_box_relief, float(br))
        rp = tw.get("in_bbox_elev_vel_r")
        if rp is not None and np.isfinite(rp):
            max_abs_r_pix = max(max_abs_r_pix, abs(float(rp)))
        rh = tw.get("in_bbox_h3_elev_vel_r")
        if rh is not None and np.isfinite(rh):
            max_abs_r_h3 = max(max_abs_r_h3, abs(float(rh)))

        # Check candidate headline cell (or track peak cell) relief & ref elevation offset
        t_cell = None
        if cand_id:
            for c in t.get("h3_cells") or []:
                if c.get("h3_index") == cand_id:
                    t_cell = c
                    break
        if t_cell is None:
            t_cell = t.get("peak_h3_7_cell")
        if isinstance(t_cell, dict):
            cr = t_cell.get("elev_relief_m")
            if cr is not None and np.isfinite(cr):
                max_cell_relief = max(max_cell_relief, float(cr))
            de = t_cell.get("elev_diff_from_ref_m")
            if de is not None and np.isfinite(de):
                max_abs_d_elev = max(max_abs_d_elev, abs(float(de)))

    max_abs_slp = 0.0
    for t in passed_tracks:
        tw = t.get("terrain_weather") or {}
        slp = tw.get("in_bbox_elev_vel_slope_mm_yr_km")
        if slp is not None and np.isfinite(slp):
            max_abs_slp = max(max_abs_slp, abs(float(slp)))

    reasons: List[str] = []
    if not weather_model_applied:
        if max_box_relief >= MOUNTAIN_BOX_RELIEF_M:
            reasons.append(f"steep_bbox_relief ({max_box_relief:.0f} m >= {MOUNTAIN_BOX_RELIEF_M:.0f} m without weather model)")
        if max_box_relief >= MOUNTAIN_ELEV_CORR_BOX_MIN_M and max_cell_relief >= MOUNTAIN_CELL_RELIEF_M:
            reasons.append(f"steep_headline_cell_relief ({max_cell_relief:.0f} m >= {MOUNTAIN_CELL_RELIEF_M:.0f} m)")
        if max_box_relief >= MOUNTAIN_ELEV_CORR_BOX_MIN_M and max_abs_d_elev >= MOUNTAIN_CELL_REF_ELEV_DIFF_M:
            reasons.append(f"large_cell_vs_ref_elevation_offset ({max_abs_d_elev:.0f} m >= {MOUNTAIN_CELL_REF_ELEV_DIFF_M:.0f} m)")
        if max_box_relief >= MOUNTAIN_ELEV_CORR_BOX_MIN_M and (
            max_abs_r_pix >= MOUNTAIN_ELEV_CORR_PIX_R or max_abs_r_h3 >= MOUNTAIN_ELEV_CORR_H3_R
        ):
            reasons.append(
                f"displacement_tracks_elevation (|r_pix|={max_abs_r_pix:.2f}, |r_h3|={max_abs_r_h3:.2f} across {max_box_relief:.0f} m relief)"
            )
    else:
        # Even after 25 km ECMWF IFS 3D troposphere removal, guard unresolved alpine relief, steep volcanic cones,
        # and residual elevation-correlated slopes!
        if max_box_relief >= 1200.0:
            reasons.append(f"extreme_alpine_relief_unresolved_by_25km_nwp ({max_box_relief:.0f} m >= 1200 m)")
        if max_box_relief >= MOUNTAIN_ELEV_CORR_BOX_MIN_M and max_cell_relief >= 500.0:
            reasons.append(f"steep_unresolved_cone_or_wall ({max_cell_relief:.0f} m >= 500 m)")
        if max_box_relief >= MOUNTAIN_ELEV_CORR_BOX_MIN_M and (
            max_abs_r_pix >= 0.40 or max_abs_r_h3 >= 0.45 or max_abs_slp >= 45.0
        ):
            reasons.append(
                f"residual_elevation_tracking_after_ecmwf_ifs (|r_pix|={max_abs_r_pix:.2f}, |r_h3|={max_abs_r_h3:.2f}, |slp|={max_abs_slp:.0f} mm/yr/km)"
            )

    return {
        "triggered": len(reasons) > 0,
        "weather_model_applied": bool(weather_model_applied),
        "max_bbox_relief_m": round(max_box_relief, 1),
        "max_headline_cell_relief_m": round(max_cell_relief, 1),
        "max_cell_vs_ref_elev_diff_m": round(max_abs_d_elev, 1),
        "max_abs_pixel_elev_vel_r": round(max_abs_r_pix, 3),
        "max_abs_h3_elev_vel_r": round(max_abs_r_h3, 3),
        "reasons": reasons,
    }


def evaluate_confidence(
    prim_track: Dict[str, Any],
    dual_geom: Optional[Dict[str, Any]],
) -> Tuple[str, List[str]]:
    """
    Non-sigma-only confidence rating: 'high' | 'medium' | 'low' (Owner Changes #2 & #4).
    Single-direction cropland (e.g. Konya even at SNR ~ 7), short records (< 90 d, e.g. Santorini),
    high reference spread, or non-agreeing dual tracks are explicitly downgraded to 'low'.
    """
    reasons: List[str] = []
    single_dir = dual_geom is None
    lc = prim_track.get("land_cover") or {}
    crop_pct = float(lc.get("cropland_pct") or 0.0) if lc.get("available") else 0.0
    max_alt = float((prim_track.get("uncertainty_breakdown") or {}).get("max_alt_ref_shift_mm_yr") or 0.0)
    span_d = float(prim_track.get("span_days") or 0.0)
    med_coh = float(prim_track.get("median_coherence") or 0.0)
    sigma = float(prim_track.get("uncertainty_mm_yr") or 0.0)

    if span_d < 90.0:
        reasons.append(f"short_observation_window_lt_90d ({span_d:.0f} d)")
    if single_dir and crop_pct >= 35.0:
        reasons.append(f"single_direction_high_cropland_bias_risk ({crop_pct:.1f}% ESA WorldCover cropland)")
    if single_dir and max_alt >= 50.0:
        reasons.append(f"single_direction_high_reference_spread (max alt ref shift {max_alt:.1f} mm/yr)")
    if single_dir and med_coh < 0.55:
        reasons.append(f"single_direction_moderate_coherence (median {med_coh:.2f} < 0.55)")
    if sigma > 40.0:
        reasons.append(f"elevated_uncertainty (±{sigma:.1f} mm/yr > 40 mm/yr)")
    if dual_geom is not None:
        ag = dual_geom.get("agreement_status")
        if ag in ("conflict", "can_t_tell"):
            reasons.append(f"dual_track_agreement_{ag}")

    if reasons:
        return "low", reasons
    if dual_geom is not None and dual_geom.get("agreement_status") == "agree" and sigma <= 30.0 and span_d >= 120.0:
        return "high", ["dual_track_asc_desc_agree_with_long_window_and_tight_sigma"]
    return "medium", ["single_track_or_moderate_uncertainty"]


def build_reviewed_comparison_note(
    reviewed_matches: List[Dict[str, Any]],
    span_days: float,
    headline_val: Optional[float],
    typical_val: Optional[float],
) -> Optional[str]:
    """Reconcile overlapping short-interval REVIEWED cards vs multi-month Any-Place runs (A7)."""
    if not reviewed_matches:
        return None
    notes = []
    for rm in reviewed_matches:
        m = rm.get("metric") or {}
        w = rm.get("window") or {}
        r_units = str(m.get("units") or "")
        r_val = m.get("value")
        r_stat = str(m.get("statistic") or "")
        ws, we = str(w.get("start") or ""), str(w.get("end") or "")
        r_span = None
        try:
            if ws and we:
                r_span = abs((datetime.strptime(we[:10], "%Y-%m-%d") - datetime.strptime(ws[:10], "%Y-%m-%d")).days)
        except Exception:
            pass
        if r_span is not None and (r_span < 0.4 * span_days or r_units == "mm"):
            notes.append(
                f"Overlaps curated REVIEWED record '{rm['aoi_id']}' ({r_val} {r_units} {r_stat}, {ws}→{we}, {r_span} d), "
                f"which measures a short-interval area median rather than this {span_days:.0f}-day multi-pass annualized velocity "
                f"(lead with this longer multi-month record for trend rates)."
            )
        elif r_span is not None and r_span >= 1.4 * span_days and r_units == "mm/yr":
            notes.append(
                f"Overlaps longer curated REVIEWED record '{rm['aoi_id']}' ({r_val} {r_units} {r_stat}, {ws}→{we}, {r_span} d). "
                f"Lead with the longer {r_span}-day reviewed record for full-year annualized rates; this shorter {span_days:.0f}-day "
                f"window captures only part of the annual seasonal/hydrological cycle."
            )
    return " ".join(notes) if notes else None


# ---------------------------------------------------------------------------
# Run One Single-Track Displacement Stack via Pure-Rust opennisar bbox-stack
# ---------------------------------------------------------------------------
def _analyze_one_displacement_track(
    job_dir: pathlib.Path,
    job_id: str,
    user_bbox: List[float],
    pad_bbox: List[float],
    track_info: Dict[str, Any],
    date_start: str,
    date_end: str,
    include_provisional: bool,
    include_beta: bool,
) -> Dict[str, Any]:
    tr = track_info["track"]
    fr = track_info["frame"]
    dr = track_info["direction"]
    prefix = job_dir / f"t{tr:03d}{dr}_f{fr:03d}"

    cmd = [
        OPENNISAR_BIN, "bbox-stack",
        "--site-id", f"{job_id}_t{tr}{dr}",
        "--name", f"AnyPlace T{tr:03d}{dr}-F{fr:03d}",
        "--bbox", f"{pad_bbox[0]},{pad_bbox[1]},{pad_bbox[2]},{pad_bbox[3]}",
        "--track", str(tr),
        "--frame", str(fr),
        "--start", date_start,
        "--end", date_end,
        "--min-coh", "0.30",
        "--min-mean-coh", str(HICO_COH_THRESHOLD),
        "--deramp-mode", "none",
        "--max-pair-rms-mm", "35.0",
        "--concurrency", "6",
        "--out-prefix", str(prefix),
    ]
    if include_provisional or include_beta:
        cmd.append("--include-provisional")

    t0 = time.monotonic()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=220)
    elapsed = round(time.monotonic() - t0, 2)
    meta_path = pathlib.Path(f"{prefix}_meta.json")
    if p.returncode != 0 or not meta_path.exists():
        return {
            "track": tr, "frame": fr, "direction": dr, "ok": False,
            "error": scrub_secrets((p.stderr or p.stdout)[-400:]),
            "elapsed_secs": elapsed,
        }

    meta = json.loads(meta_path.read_text())
    rows, cols = int(meta["rows"]), int(meta["cols"])
    vel_all = np.fromfile(f"{prefix}_vel.f32", dtype=np.float32).reshape(rows, cols)
    vel_hico = np.fromfile(f"{prefix}_vel_hico.f32", dtype=np.float32).reshape(rows, cols)
    coh = np.fromfile(f"{prefix}_coh.f32", dtype=np.float32).reshape(rows, cols)

    epsg = int(meta["epsg"])
    xs_1d = float(meta["x0"]) + np.arange(cols, dtype=np.float64) * float(meta["dx"])
    ys_1d = float(meta["y0"]) + np.arange(rows, dtype=np.float64) * float(meta["dy"])
    xx, yy = np.meshgrid(xs_1d, ys_1d)
    lons_flat, lats_flat = rio_transform(f"EPSG:{epsg}", "EPSG:4326", xx.ravel(), yy.ravel())
    lon_grid = np.asarray(lons_flat, dtype=np.float64).reshape(rows, cols)
    lat_grid = np.asarray(lats_flat, dtype=np.float64).reshape(rows, cols)

    uw, us, ue, un = user_bbox
    if uw > ue:
        in_user = ((lon_grid >= uw) | (lon_grid <= ue)) & (lat_grid >= us) & (lat_grid <= un)
    else:
        in_user = (lon_grid >= uw) & (lon_grid <= ue) & (lat_grid >= us) & (lat_grid <= un)
    n_user_tot = int(in_user.sum())
    if n_user_tot == 0:
        return {"track": tr, "frame": fr, "direction": dr, "ok": False, "error": "Requested bbox outside streamed grid.", "elapsed_secs": elapsed}

    user_valid = in_user & np.isfinite(vel_all)
    user_hico = in_user & np.isfinite(vel_hico)
    in_swath_valid_pct = round(float(user_valid.sum()) / max(n_user_tot, 1) * 100.0, 1)
    med_coh_user = float(np.nanmedian(coh[in_user & np.isfinite(coh)])) if np.any(in_user & np.isfinite(coh)) else 0.0
    n_hico_user = int(user_hico.sum())
    n_pairs = int(meta["n_pairs"])
    span_days = float(meta["span_days"])

    # Fetch ESA WorldCover 10m early so coastal/small-island boxes (e.g. Santorini ~80% sea)
    # evaluate valid coverage over LAND pixels instead of refusing islands because sea pixels are masked!
    lc_summary, lc_grid = layers_extra.fetch_worldcover_landcover(user_bbox, lon_grid, lat_grid)
    water_frac = float(lc_summary.get("water_pct_of_bbox") or 0.0) / 100.0 if lc_summary.get("available") else 0.0
    if 0.15 <= water_frac < 0.96 and n_hico_user >= 400:
        eff_land_valid_pct = round(min(100.0, in_swath_valid_pct / max(1.0 - water_frac, 0.05)), 1)
    else:
        eff_land_valid_pct = in_swath_valid_pct

    refusal_reason = None
    if n_pairs < MIN_VELOCITY_PAIRS or span_days < MIN_VELOCITY_SPAN_DAYS:
        refusal_reason = f"Too few sequential pairs ({n_pairs} pairs, {span_days:.0f} days; minimum {MIN_VELOCITY_PAIRS} pairs / {int(MIN_VELOCITY_SPAN_DAYS)} days)."
    elif eff_land_valid_pct < MIN_IN_SWATH_VALID_PCT:
        refusal_reason = f"Insufficient valid land radar coverage inside bbox ({eff_land_valid_pct}% of land / {in_swath_valid_pct}% of box valid; likely dense canopy decorrelation, water, or swath edge; minimum {int(MIN_IN_SWATH_VALID_PCT)}%)."
    elif med_coh_user < MIN_MEDIAN_COHERENCE or n_hico_user < MIN_HICO_PIXELS:
        refusal_reason = f"Poor interferometric coherence ({med_coh_user:.2f} median, {n_hico_user} coherent pixels; likely dense forest, snow, or water — try backscatter layer instead)."

    if refusal_reason:
        return {
            "track": tr, "frame": fr, "direction": dr, "ok": True,
            "qc_passed": False, "refusal_reason": refusal_reason,
            "n_pairs": n_pairs, "span_days": round(span_days, 1),
            "window_start": meta["window_start"], "window_end": meta["window_end"],
            "crids": meta.get("crids", []), "maturity": meta.get("maturity", "PROVISIONAL"),
            "in_swath_valid_pct": in_swath_valid_pct, "median_coherence": round(med_coh_user, 3),
            "valid_hico_px": n_hico_user, "elapsed_secs": elapsed,
            "granule_ids": [pp["granule_id"] for pp in meta.get("pairs", [])],
        }

    corrections = list(meta.get("corrections_applied", []))
    elev_grid = _fetch_terrarium_dem(lon_grid, lat_grid, zoom=10)
    vel_corr = vel_all.copy()
    vel_hico_corr = vel_hico.copy()
    c_lat_tr = 0.5 * (us + un)
    c_lon_tr = _wrap_lon(0.5 * (uw + ue + 360.0)) if uw > ue else 0.5 * (uw + ue)
    vel_corr, vel_hico_corr, weather_info = weather_era5.apply_ecmwf_ifs_troposphere(
        vel_corr, vel_hico_corr, elev_grid, in_user,
        [pp["granule_id"] for pp in meta.get("pairs", [])],
        c_lat_tr, c_lon_tr,
    )
    if weather_info.get("applied"):
        corrections.append("ecmwf_ifs_3d_pressure_level_troposphere_removal")
    topo_info = {"applied": False, "relief_m": 0.0, "r_elev": None, "slope_mm_yr_km": None}

    if elev_grid is not None:
        # Estimate stratified troposphere ONLY in outer context halo (~in_user) to avoid absorbing
        # sea-level calderas or low-elevation subsiding basins into a linear elevation fit.
        ok_el = np.isfinite(vel_hico_corr) & np.isfinite(elev_grid) & (~in_user)
        if int(ok_el.sum()) > 200:
            el_vals = elev_grid[ok_el]
            relief_m = float(np.percentile(el_vals, 95) - np.percentile(el_vals, 5))
            topo_info["relief_m"] = round(relief_m, 1)
            if relief_m >= TOPO_RELIEF_MIN_M:
                v_el = vel_hico_corr[ok_el]
                v_med = float(np.median(v_el))
                v_cut = float(np.percentile(np.abs(v_el - v_med), 85))
                fit_m = ok_el & (np.abs(vel_hico_corr - v_med) <= max(v_cut, 10.0))
                if int(fit_m.sum()) > 150:
                    r_el = float(np.corrcoef(elev_grid[fit_m], vel_hico_corr[fit_m])[0, 1])
                    topo_info["r_elev"] = round(r_el, 3)
                    if np.isfinite(r_el) and abs(r_el) >= TOPO_CORR_MIN_R:
                        slope, _ = np.polyfit(elev_grid[fit_m] * 0.001, vel_hico_corr[fit_m], 1)
                        topo_info["slope_mm_yr_km"] = round(float(slope), 2)
                        if abs(float(slope)) <= TOPO_MAX_SLOPE_MM_YR_KM:
                            med_el_km = float(np.median(elev_grid[fit_m]) * 0.001)
                            topo_term = (slope * (elev_grid * 0.001 - med_el_km)).astype(np.float32)
                            vel_corr = vel_corr - topo_term
                            vel_hico_corr = vel_hico_corr - topo_term
                            topo_info["applied"] = True
                            corrections.append("automatic_outer_halo_dem_stratified_troposphere_removal")

    vel_corr, vel_hico_corr, irls_info = _remove_outer_halo_irls_ramp(
        vel_corr, vel_hico_corr, coh, lon_grid, lat_grid, user_bbox
    )
    if irls_info.get("applied"):
        corrections.append("automatic_outer_halo_irls_planar_deramp")

    ref_ens = _select_reference_ensemble(vel_hico_corr, coh, lon_grid, lat_grid, elev_grid, user_bbox)
    if ref_ens is None:
        return {
            "track": tr, "frame": fr, "direction": dr, "ok": True,
            "qc_passed": False,
            "refusal_reason": "Could not identify coherent stable reference regions around this location.",
            "n_pairs": n_pairs, "span_days": round(span_days, 1),
            "window_start": meta["window_start"], "window_end": meta["window_end"],
            "crids": meta.get("crids", []), "maturity": meta.get("maturity", "PROVISIONAL"),
            "in_swath_valid_pct": in_swath_valid_pct, "median_coherence": round(med_coh_user, 3),
            "valid_hico_px": n_hico_user, "elapsed_secs": elapsed,
            "granule_ids": [pp["granule_id"] for pp in meta.get("pairs", [])],
        }

    prim, alts_list, reanchored_flag = reanchor_outlier_primary(ref_ens["primary"], ref_ens["alternatives"])
    anchor_shift = prim["raw_median_mm_yr"]
    vel_corr = vel_corr - anchor_shift
    vel_hico_corr = vel_hico_corr - anchor_shift
    corrections.append("automatic_primary_reference_anchor_plus_3_alternative_ensemble")
    if reanchored_flag:
        corrections.append("outlier_primary_reference_reanchored_to_ensemble_median")

    alt_reports = []
    alt_shifts = [0.0]
    for idx_a, alt in enumerate(alts_list, 1):
        delta_ref = round(alt["raw_median_mm_yr"] - anchor_shift, 1)
        alt_shifts.append(delta_ref)
        alt_reports.append({
            "name": f"Alternative Ref {idx_a}",
            "bbox": alt["bbox"],
            "center_lat": alt["center_lat"],
            "center_lon": alt["center_lon"],
            "median_coh": alt["median_coh"],
            "median_elev_m": alt["median_elev_m"],
            "n_px": alt["n_px"],
            "shift_vs_primary_mm_yr": delta_ref,
        })

    shifts_arr = np.array(alt_shifts, dtype=np.float64)
    med_sh = float(np.median(shifts_arr))
    mad_sh = float(1.4826 * np.median(np.abs(shifts_arr - med_sh)))
    max_alt_shift = float(np.max(np.abs(shifts_arr)))
    sigma_ref_rms = float(prim["local_rms_mm_yr"])
    sigma_stack = float(meta.get("vel_uncertainty_mm_yr") or sigma_ref_rms)
    base_rms = max(min(sigma_stack, sigma_ref_rms * 1.15), 6.0)
    sigma_total = round(float(math.sqrt(base_rms ** 2 + (0.75 * mad_sh) ** 2 + (ALT_REF_MAX_SHIFT_ALPHA * max_alt_shift) ** 2)), 1)

    # (ESA WorldCover 10m lc_summary & lc_grid already loaded above)

    u_rows, u_cols = np.where(user_hico)
    u_lons = lon_grid[u_rows, u_cols]
    u_lats = lat_grid[u_rows, u_cols]
    u_vals = vel_hico_corr[u_rows, u_cols]
    u_cohs = coh[u_rows, u_cols]
    u_elevs = elev_grid[u_rows, u_cols] if elev_grid is not None else None
    prim_elev_m = prim.get("median_elev_m")

    cell_buckets: Dict[str, List[int]] = defaultdict(list)
    for k in range(len(u_vals)):
        cid = h3.latlng_to_cell(float(u_lats[k]), float(u_lons[k]), 7)
        cell_buckets[cid].append(k)

    h3_cells = []
    for cid, idxs in cell_buckets.items():
        if len(idxs) < 20:
            continue
        cv = u_vals[idxs]
        cc = u_cohs[idxs]
        clat, clon = h3.cell_to_latlng(cid)
        center_in = _point_in_bbox(clat, clon, user_bbox)
        eligible = bool(center_in and len(idxs) >= MIN_HEADLINE_H3_PX)
        bnd = h3.cell_to_boundary(cid)
        poly = [[round(lo, 6), round(la, 6)] for la, lo in bnd] + [[round(bnd[0][1], 6), round(bnd[0][0], 6)]]
        c_elev_med = c_elev_rel = c_elev_diff = None
        if u_elevs is not None:
            ce = u_elevs[idxs]
            ce = ce[np.isfinite(ce)]
            if ce.size >= 10:
                c_elev_med = round(float(np.median(ce)), 1)
                c_elev_rel = round(float(np.percentile(ce, 95) - np.percentile(ce, 5)), 1)
                if prim_elev_m is not None:
                    c_elev_diff = round(c_elev_med - float(prim_elev_m), 1)
        h3_cells.append({
            "h3_index": cid,
            "resolution": 7,
            "center_lat": round(clat, 5),
            "center_lon": round(clon, 5),
            "median_mm_yr": round(float(np.median(cv)), 1),
            "p05_mm_yr": round(float(np.percentile(cv, 5)), 1),
            "p95_mm_yr": round(float(np.percentile(cv, 95)), 1),
            "mean_coh": round(float(np.mean(cc)), 3),
            "valid_px": len(idxs),
            "elev_median_m": c_elev_med,
            "elev_relief_m": c_elev_rel,
            "elev_diff_from_ref_m": c_elev_diff,
            "center_in_bbox": center_in,
            "headline_eligible": eligible,
            "polygon_wgs84": poly,
        })

    # In-box topography & velocity-vs-elevation tracking diagnostics (v2.1.3 mountain-weather guard)
    terrain_weather: Dict[str, Any] = {
        "weather_model_applied": bool(weather_info.get("applied")),
        "weather_model": weather_info,
        "bbox_relief_m": None,
        "bbox_median_elev_m": None,
        "in_bbox_elev_vel_r": None,
        "in_bbox_elev_vel_slope_mm_yr_km": None,
        "in_bbox_h3_elev_vel_r": None,
    }
    if elev_grid is not None:
        in_box_el_m = in_user & np.isfinite(elev_grid)
        if int(in_box_el_m.sum()) >= 50:
            be = elev_grid[in_box_el_m]
            terrain_weather["bbox_relief_m"] = round(float(np.percentile(be, 95) - np.percentile(be, 5)), 1)
            terrain_weather["bbox_median_elev_m"] = round(float(np.median(be)), 1)
        if u_elevs is not None:
            ok_ev = np.isfinite(u_elevs) & np.isfinite(u_vals)
            if int(ok_ev.sum()) >= 50 and float(np.std(u_elevs[ok_ev])) > 1.0 and float(np.std(u_vals[ok_ev])) > 1e-3:
                r_p = float(np.corrcoef(u_elevs[ok_ev], u_vals[ok_ev])[0, 1])
                if np.isfinite(r_p):
                    terrain_weather["in_bbox_elev_vel_r"] = round(r_p, 3)
                try:
                    slp_p = float(np.polyfit(u_elevs[ok_ev] * 0.001, u_vals[ok_ev], 1)[0])
                    if np.isfinite(slp_p):
                        terrain_weather["in_bbox_elev_vel_slope_mm_yr_km"] = round(slp_p, 1)
                except Exception:
                    pass
        h3_ev_pairs = [
            (c["elev_median_m"], c["median_mm_yr"])
            for c in h3_cells
            if c.get("center_in_bbox") and c.get("elev_median_m") is not None
        ]
        if len(h3_ev_pairs) >= 6:
            he_arr = np.array([x[0] for x in h3_ev_pairs], dtype=np.float64)
            hv_arr = np.array([x[1] for x in h3_ev_pairs], dtype=np.float64)
            if float(np.std(he_arr)) > 1.0 and float(np.std(hv_arr)) > 1e-3:
                r_h = float(np.corrcoef(he_arr, hv_arr)[0, 1])
                if np.isfinite(r_h):
                    terrain_weather["in_bbox_h3_elev_vel_r"] = round(r_h, 3)
    # Sort eligible interior (>=120 px) cells first, then by |median|
    h3_cells.sort(key=lambda x: (0 if x["headline_eligible"] else 1, -abs(x["median_mm_yr"])))
    eligible_cells = [c for c in h3_cells if c["headline_eligible"]]

    typical_med = round(float(np.median(u_vals)), 1)
    p05_val = round(float(np.percentile(u_vals, 5)), 1)
    p95_val = round(float(np.percentile(u_vals, 95)), 1)

    crop_bias_warning = None
    hard_target_med = None
    cropland_med = None
    cropland_pct = float(lc_summary.get("cropland_pct") or 0.0) if lc_summary.get("available") else 0.0
    if lc_grid is not None and lc_summary.get("available") and cropland_pct >= 35.0:
        crop_px = user_hico & (lc_grid == layers_extra.WC_CROPLAND)
        hard_px = user_hico & np.isin(lc_grid, [layers_extra.WC_BUILT, layers_extra.WC_BARE, layers_extra.WC_GRASS, layers_extra.WC_SHRUB])
        if int(crop_px.sum()) >= 100:
            cropland_med = round(float(np.median(vel_hico_corr[crop_px])), 1)
        if int(hard_px.sum()) >= 80:
            hard_target_med = round(float(np.median(vel_hico_corr[hard_px])), 1)
        diff_ht = f"; non-cropland hard-target median {hard_target_med:+.1f} mm/yr vs cropland {cropland_med:+.1f} mm/yr" if (hard_target_med is not None and cropland_med is not None) else ""
        crop_bias_warning = (
            f"ESA WorldCover 10m shows {cropland_pct:.1f}% cropland in this box — L-band interferometric phase over irrigated/tilled "
            f"farmland is vulnerable to soil-moisture and crop-height bias{diff_ht}."
        )
    else:
        low_coh_mask = user_valid & (~user_hico)
        if low_coh_mask.sum() > 0.30 * max(user_valid.sum(), 1):
            low_med = float(np.median(vel_corr[low_coh_mask]))
            if abs(low_med - typical_med) > 20.0:
                crop_bias_warning = (
                    f"Low-coherence pixels (0.30-0.50, likely cropped/vegetated land) show median {low_med:+.1f} mm/yr "
                    f"vs coherent hard-target median {typical_med:+.1f} mm/yr; headline uses coherent (>=0.50) pixels."
                )

    peak_cell = eligible_cells[0] if eligible_cells else None
    peak_val = peak_cell["median_mm_yr"] if peak_cell else typical_med

    for ar in alt_reports:
        ar["resulting_typical_mm_yr"] = round(typical_med - ar["shift_vs_primary_mm_yr"], 1)
        ar["resulting_peak_h3_mm_yr"] = round(peak_val - ar["shift_vs_primary_mm_yr"], 1)

    snr_typical = round(abs(typical_med) / max(sigma_total, 1.0), 2)
    snr_peak = round(abs(peak_val) / max(sigma_total, 1.0), 2) if peak_cell else 0.0

    return {
        "track": tr,
        "frame": fr,
        "direction": dr,
        "ok": True,
        "qc_passed": True,
        "n_pairs": n_pairs,
        "pairs_attempted": int(meta.get("pairs_attempted", n_pairs)),
        "pairs_used": int(meta.get("pairs_used", n_pairs)),
        "pairs_dropped_empty": int(meta.get("pairs_dropped_empty", 0)),
        "pairs_dropped_high_rms": int(meta.get("pairs_dropped_high_rms", 0)),
        "dropped_pairs": meta.get("dropped_pairs", []),
        "unwrap_masked_px": int(meta.get("unwrap_masked_px", 0)),
        "unwrap_masked_pct": float(meta.get("unwrap_masked_pct", 0.0)),
        "span_days": round(span_days, 1),
        "window_start": meta["window_start"],
        "window_end": meta["window_end"],
        "crids": meta.get("crids", []),
        "maturity": meta.get("maturity", "PROVISIONAL"),
        "in_swath_valid_pct": in_swath_valid_pct,
        "median_coherence": round(med_coh_user, 3),
        "valid_hico_px": n_hico_user,
        "typical_median_mm_yr": typical_med,
        "p05_mm_yr": p05_val,
        "p95_mm_yr": p95_val,
        "peak_h3_7_cell": {k: v for k, v in peak_cell.items() if k != "polygon_wgs84"} if peak_cell else None,
        "uncertainty_mm_yr": sigma_total,
        "uncertainty_breakdown": {
            "primary_ref_rms_mm_yr": round(base_rms, 1),
            "alt_ref_ensemble_mad_mm_yr": round(mad_sh, 1),
            "max_alt_ref_shift_mm_yr": round(max_alt_shift, 1),
            "alt_ref_max_shift_alpha": ALT_REF_MAX_SHIFT_ALPHA,
            "combined_sigma_mm_yr": sigma_total,
        },
        "snr_typical": snr_typical,
        "snr_peak_h3": snr_peak,
        "topo_troposphere": topo_info,
        "terrain_weather": terrain_weather,
        "outer_halo_irls_ramp": irls_info,
        "land_cover": lc_summary,
        "hard_target_median_mm_yr": hard_target_med,
        "cropland_median_mm_yr": cropland_med,
        "crop_bias_warning": crop_bias_warning,
        "reference_areas": {
            "primary": {
                "bbox": prim["bbox"],
                "center_lat": prim["center_lat"],
                "center_lon": prim["center_lon"],
                "median_coh": prim["median_coh"],
                "median_elev_m": prim["median_elev_m"],
                "n_px": prim["n_px"],
                "local_rms_mm_yr": prim["local_rms_mm_yr"],
                "reanchored_from_outlier_primary": reanchored_flag,
            },
            "alternatives_tested": alt_reports,
        },
        "corrections_applied": corrections,
        "granule_ids": [pp["granule_id"] for pp in meta.get("pairs", [])],
        "h3_cells": h3_cells,
        "elapsed_secs": elapsed,
        "_grid": {
            "vel_hico": vel_hico_corr,
            "coh": coh,
            "epsg": epsg,
            "x0": float(meta["x0"]),
            "y0": float(meta["y0"]),
            "dx": float(meta["dx"]),
            "dy": float(meta["dy"]),
            "lon_grid": lon_grid,
            "lat_grid": lat_grid,
            "in_user": in_user,
        },
    }


# ---------------------------------------------------------------------------
# Artifact Exporters: COG + H3-7 GeoJSON + STAC 1.0.0 + Trust-Stamped PNG
# ---------------------------------------------------------------------------
def _export_displacement_artifacts(
    art_dir: pathlib.Path,
    job_id: str,
    public_base: str,
    user_bbox: List[float],
    trust_label: str,
    primary_track: Dict[str, Any],
    headline_text: str,
    finding_status: str,
    confidence: Optional[str] = None,
    highlight_cell: Optional[Dict[str, Any]] = None,
) -> Dict[str, str]:
    art_dir.mkdir(parents=True, exist_ok=True)
    g = primary_track["_grid"]
    uw, us, ue, un = user_bbox

    vh = g["vel_hico"]
    H, W = vh.shape
    x0, y0, dx, dy = g["x0"], g["y0"], g["dx"], g["dy"]
    if dy < 0:
        src_arr = vh
        src_tfm = from_bounds(x0 - dx / 2.0, y0 + (H - 0.5) * dy, x0 + (W - 0.5) * dx, y0 - dy / 2.0, W, H)
    else:
        src_arr = np.flipud(vh)
        src_tfm = from_bounds(x0 - dx / 2.0, y0 - dy / 2.0, x0 + (W - 0.5) * dx, y0 + (H - 0.5) * dy, W, H)

    out_w, out_h = 640, 640
    if uw > ue:
        w1_deg = 180.0 - uw
        w2_deg = ue - (-180.0)
        tot_deg = max(w1_deg + w2_deg, 1e-6)
        w1_px = max(1, int(round(out_w * w1_deg / tot_deg)))
        w2_px = max(1, out_w - w1_px)
        left = np.full((out_h, w1_px), np.nan, dtype=np.float32)
        right = np.full((out_h, w2_px), np.nan, dtype=np.float32)
        reproject(src_arr.astype(np.float32), left, src_transform=src_tfm, src_crs=f"EPSG:{g['epsg']}", dst_transform=from_bounds(uw, us, 180.0, un, w1_px, out_h), dst_crs="EPSG:4326", resampling=Resampling.nearest, src_nodata=np.nan, dst_nodata=np.nan)
        reproject(src_arr.astype(np.float32), right, src_transform=src_tfm, src_crs=f"EPSG:{g['epsg']}", dst_transform=from_bounds(-180.0, us, ue, un, w2_px, out_h), dst_crs="EPSG:4326", resampling=Resampling.nearest, src_nodata=np.nan, dst_nodata=np.nan)
        wgs_vel = np.concatenate([left, right], axis=1)
        dst_tfm = from_bounds(uw, us, ue + 360.0, un, out_w, out_h)
        plot_ue = ue + 360.0
    else:
        dst_tfm = from_bounds(uw, us, ue, un, out_w, out_h)
        wgs_vel = np.full((out_h, out_w), np.nan, dtype=np.float32)
        reproject(
            source=src_arr.astype(np.float32),
            destination=wgs_vel,
            src_transform=src_tfm,
            src_crs=f"EPSG:{g['epsg']}",
            dst_transform=dst_tfm,
            dst_crs="EPSG:4326",
            resampling=Resampling.nearest,
            src_nodata=np.nan,
            dst_nodata=np.nan,
        )
        plot_ue = ue
    cog_path = art_dir / "layer.tif"
    with rasterio.open(
        cog_path, "w", driver="GTiff", height=out_h, width=out_w, count=1,
        dtype="float32", crs="EPSG:4326", transform=dst_tfm, nodata=np.nan,
        tiled=True, blockxsize=256, blockysize=256, compress="DEFLATE",
    ) as dst:
        dst.write(wgs_vel, 1)
        dst.update_tags(
            TRUST_LABEL=trust_label,
            UNITS="mm/yr",
            LOS_SIGN=LOS_SIGN_CONVENTION,
            TRACK=f"T{primary_track['track']:03d}{primary_track['direction']}-F{primary_track['frame']:03d}",
            WINDOW=f"{primary_track['window_start']}/{primary_track['window_end']}",
            UNCERTAINTY_MM_YR=str(primary_track["uncertainty_mm_yr"]),
            SCALE_POLICY=SCALE_POLICY,
        )

    gj = {
        "type": "FeatureCollection",
        "properties": {
            "job_id": job_id,
            "trust_label": trust_label,
            "finding_status": finding_status,
            "units": "mm/yr",
            "uncertainty_mm_yr": primary_track["uncertainty_mm_yr"],
            "track": f"T{primary_track['track']:03d}{primary_track['direction']}-F{primary_track['frame']:03d}",
            "window": f"{primary_track['window_start']}/{primary_track['window_end']}",
            "los_sign_convention": LOS_SIGN_CONVENTION,
            "scale_policy": SCALE_POLICY,
        },
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [c["polygon_wgs84"]]},
                "properties": {k: v for k, v in c.items() if k != "polygon_wgs84"},
            }
            for c in primary_track["h3_cells"]
        ],
    }
    (art_dir / "h3_7.geojson").write_text(json.dumps(gj, indent=2))

    fig = plt.figure(figsize=(10.5, 8.6), dpi=140, facecolor="#0B0F14")
    ax = fig.add_axes([0.07, 0.14, 0.78, 0.72], facecolor="#111827")
    vlim = max(50.0, min(300.0, round(float(np.nanpercentile(np.abs(wgs_vel[np.isfinite(wgs_vel)]), 97) / 25.0) * 25.0, 0))) if np.any(np.isfinite(wgs_vel)) else 100.0
    cmap = LinearSegmentedColormap.from_list("insar_los", ["#0EA5E9", "#1E3A8A", "#1E293B", "#7F1D1D", "#F97316", "#FACC15"])
    cmap.set_bad("#0F172A")
    im = ax.imshow(wgs_vel, extent=[uw, plot_ue, us, un], origin="upper", cmap=cmap, vmin=-vlim, vmax=vlim, interpolation="nearest")

    for c in primary_track["h3_cells"]:
        pts = c["polygon_wgs84"]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color="#94A3B8", lw=0.45, alpha=0.45)
    pk = highlight_cell if highlight_cell is not None else primary_track.get("peak_h3_7_cell")
    peak_in_tr = False
    if pk and finding_status in ("movement_detected", "local_movement_in_conflicting_area"):
        px, py = pk["center_lon"], pk["center_lat"]
        ax.scatter([px], [py], s=95, facecolors="none", edgecolors="#FACC15", linewidths=2.0, zorder=8)
        x_frac = (px - uw) / max(ue - uw, 1e-6)
        y_frac = (py - us) / max(un - us, 1e-6)
        peak_in_tr = (x_frac > 0.65 and y_frac > 0.65)
        dx_off = -0.025 * (ue - uw) if x_frac > 0.60 else 0.025 * (ue - uw)
        ha_lbl = "right" if x_frac > 0.60 else "left"
        lbl_tag = "Local H3-7" if finding_status == "local_movement_in_conflicting_area" else "Peak H3-7"
        ax.text(px + dx_off, py, f"{lbl_tag}\n{pk['median_mm_yr']:+.1f} mm/yr", color="#FEF08A", fontsize=8.5, fontweight="bold",
                ha=ha_lbl, va="center",
                bbox=dict(boxstyle="round,pad=0.25", fc="#0B0F14", ec="#FACC15", alpha=0.88), zorder=9)

    lat_m = 0.5 * (us + un)
    km5_deg = 5.0 / (111.32 * max(math.cos(math.radians(lat_m)), 0.1))
    sb_len = km5_deg if km5_deg < 0.35 * (ue - uw) else (2.0 / (111.32 * max(math.cos(math.radians(lat_m)), 0.1)))
    sb_lbl = "5 km" if sb_len == km5_deg else "2 km"
    sb_x = uw + 0.05 * (ue - uw)
    sb_y = us + 0.06 * (un - us)
    ax.plot([sb_x, sb_x + sb_len], [sb_y, sb_y], color="#FFFFFF", lw=2.8, zorder=10)
    ax.text(sb_x + sb_len / 2, sb_y + 0.02 * (un - us), sb_lbl, color="#FFFFFF", fontsize=8.5, fontweight="bold", ha="center",
            bbox=dict(boxstyle="round,pad=0.15", fc="#0B0F14", ec="none", alpha=0.75), zorder=10)
    nx_pos = (uw + 0.06 * (ue - uw)) if peak_in_tr else (ue - 0.06 * (ue - uw))
    ax.annotate("N", xy=(nx_pos, un - 0.05 * (un - us)), xytext=(nx_pos, un - 0.14 * (un - us)),
                ha="center", va="center", color="#FFFFFF", fontsize=10, fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color="#FFFFFF", lw=1.8), zorder=10)

    layers_extra.stamp_in_frame_watermark(
        ax, trust_label, confidence,
        f"{primary_track['window_start']}..{primary_track['window_end']}",
        f"±{primary_track['uncertainty_mm_yr']} mm/yr", job_id,
    )
    ax.set_xlim(uw, plot_ue)
    ax.set_ylim(us, un)
    ax.set_xlabel("Longitude (°E)", color="#CBD5E1", fontsize=9)
    ax.set_ylabel("Latitude (°N)", color="#CBD5E1", fontsize=9)
    ax.tick_params(colors="#94A3B8", labelsize=8)
    for sp in ax.spines.values():
        sp.set_edgecolor("#334155")

    cax = fig.add_axes([0.87, 0.14, 0.025, 0.72])
    cb = fig.colorbar(im, cax=cax)
    cb.ax.tick_params(colors="#E2E8F0", labelsize=8.5)
    cb.set_label("LOS Velocity (mm/yr)  [− away / + toward satellite]", color="#E2E8F0", fontsize=8.8)

    badge_colors = {
        "REVIEWED": ("#10B981", "#022C22"),
        "AUTOMATIC": ("#F59E0B", "#291802"),
        "INCONCLUSIVE": ("#EF4444", "#2B0808"),
    }
    fg_b, bg_b = badge_colors.get(trust_label, ("#94A3B8", "#0F172A"))
    conf_s = f" · {confidence.upper()} CONF" if confidence else ""
    fig.text(
        0.96, 0.945, f" TRUST: {trust_label}{conf_s} ",
        ha="right", va="center", color=fg_b, fontsize=10.5, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", fc=bg_b, ec=fg_b, lw=1.5),
    )
    fig.text(0.07, 0.948, f"OpenNISAR Any-Place · T{primary_track['track']:03d}{primary_track['direction']}-F{primary_track['frame']:03d} ({primary_track['n_pairs']} pairs, {primary_track['window_start']} → {primary_track['window_end']})", color="#F8FAFC", fontsize=11.0, fontweight="bold")
    fig.text(0.07, 0.916, textwrap.fill(headline_text, width=102), color="#CBD5E1", fontsize=8.6, va="top")
    fig.text(
        0.07, 0.028,
        f"Noise floor ±{primary_track['uncertainty_mm_yr']} mm/yr (incl. 3-alt ref sensitivity) · Maturity: {primary_track['maturity']} ({'+'.join(primary_track['crids'])}) · "
        f"H3-7 neighbourhood scale only (never building/field level) · Job {job_id}",
        color="#94A3B8", fontsize=7.6,
    )
    map_path = art_dir / "map.png"
    fig.savefig(map_path, dpi=140, facecolor="#0B0F14")
    plt.close(fig)

    base_art = f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}"
    stac = {
        "type": "Feature",
        "stac_version": "1.0.0",
        "stac_extensions": [
            "https://stac-extensions.github.io/sar/v1.0.0/schema.json",
            "https://stac-extensions.github.io/projection/v1.1.0/schema.json",
        ],
        "id": job_id,
        "geometry": {"type": "Polygon", "coordinates": [[[uw, us], [ue, us], [ue, un], [uw, un], [uw, us]]]},
        "bbox": user_bbox,
        "properties": {
            "datetime": f"{primary_track['window_end']}T00:00:00Z",
            "start_datetime": f"{primary_track['window_start']}T00:00:00Z",
            "end_datetime": f"{primary_track['window_end']}T23:59:59Z",
            "title": f"OpenNISAR Any-Place Displacement ({trust_label})",
            "description": headline_text,
            "platform": "NISAR",
            "instruments": ["L-SAR"],
            "sar:frequency_band": "L",
            "proj:epsg": 4326,
            "opennisar:trust_label": trust_label,
            "opennisar:finding_status": finding_status,
            "opennisar:maturity": primary_track["maturity"],
            "opennisar:crids": primary_track["crids"],
            "opennisar:track": primary_track["track"],
            "opennisar:frame": primary_track["frame"],
            "opennisar:direction": primary_track["direction"],
            "opennisar:n_pairs": primary_track["n_pairs"],
            "opennisar:uncertainty_mm_yr": primary_track["uncertainty_mm_yr"],
            "opennisar:los_sign_convention": LOS_SIGN_CONVENTION,
            "opennisar:scale_policy": SCALE_POLICY,
        },
        "assets": {
            "cog": {"href": f"{base_art}/layer.tif", "type": "image/tiff; application=geotiff; profile=cloud-optimized", "roles": ["data"]},
            "visual": {"href": f"{base_art}/map.png", "type": "image/png", "roles": ["overview", "visual"]},
            "h3_7_geojson": {"href": f"{base_art}/h3_7.geojson", "type": "application/geo+json", "roles": ["data"]},
        },
        "links": [
            {"rel": "self", "href": f"{base_art}/stac", "type": "application/geo+json"},
            {"rel": "alternate", "href": f"{public_base.rstrip('/')}/embed/{job_id}", "type": "text/html", "title": "Embeddable Newsroom Map"},
        ],
    }
    (art_dir / "stac.json").write_text(json.dumps(stac, indent=2))

    return {
        "map_png": f"{base_art}/map.png",
        "cog_tif": f"{base_art}/layer.tif",
        "geojson_h3_7": f"{base_art}/h3_7.geojson",
        "stac_item": f"{base_art}/stac",
        "embed_url": f"{public_base.rstrip('/')}/embed/{job_id}",
        "permalink": f"{public_base.rstrip('/')}/a/{job_id}",
        "api_url": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}",
    }


def _export_refusal_png(art_dir: pathlib.Path, job_id: str, user_bbox: List[float], layer: str, reason: str) -> str:
    art_dir.mkdir(parents=True, exist_ok=True)
    fig = plt.figure(figsize=(9, 5), dpi=130, facecolor="#0B0F14")
    fig.text(0.5, 0.78, " TRUST: INCONCLUSIVE ", ha="center", color="#EF4444", fontsize=13, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.4", fc="#2B0808", ec="#EF4444", lw=1.6))
    fig.text(0.5, 0.56, f"OpenNISAR Any-Place · Layer: {layer} · BBox: {user_bbox}", ha="center", color="#F8FAFC", fontsize=10.5, fontweight="bold")
    fig.text(0.5, 0.36, "No confident measurement returned:\n" + textwrap.fill(reason, width=82), ha="center", va="center", color="#CBD5E1", fontsize=9.5)
    fig.text(0.5, 0.12, f"Job {job_id} · OpenNISAR never forces a number when coverage, coherence, or SNR fails QC.", ha="center", color="#64748B", fontsize=8)
    p = art_dir / "map.png"
    fig.savefig(p, dpi=130, facecolor="#0B0F14")
    plt.close(fig)
    return str(p)


# ---------------------------------------------------------------------------
# Master Execution Entrypoint (Called by Worker Queue)
# ---------------------------------------------------------------------------
def execute_analysis_job(
    job_id: str,
    layer: str,
    user_bbox: List[float],
    date_start: Optional[str],
    date_end: Optional[str],
    include_provisional: bool = True,
    include_beta: bool = False,
    public_base: str = "http://127.0.0.1:8961",
    progress_cb: Optional[Callable[[int, str], None]] = None,
) -> Dict[str, Any]:
    t_job = time.monotonic()
    art_dir = ARTIFACTS_ROOT / job_id
    art_dir.mkdir(parents=True, exist_ok=True)

    def _prog(pct: int, msg: str):
        if progress_cb:
            progress_cb(pct, msg)

    d_start, d_end = validate_date_window(date_start, date_end)
    eff_beta = bool(include_beta or d_start < "2026-06-17")

    w, s, e, n = user_bbox
    if layer == "burnt_field":
        if w > e or not (w >= BURNT_BELT_BBOX[0] and e <= BURNT_BELT_BBOX[2] and s >= BURNT_BELT_BBOX[1] and n <= BURNT_BELT_BBOX[3]):
            reason = (
                "Burnt-field mapping is restricted to the validated Punjab & Haryana paddy belts "
                "(73.8–77.2 E, 29.0–32.2 N) until validated in other crop/climate regimes."
            )
            _export_refusal_png(art_dir, job_id, user_bbox, layer, reason)
            return {
                "schema_version": "opennisar.analysis.v2", "engine_version": ENGINE_VERSION,
                "job_id": job_id, "status": "refused", "trust_label": "INCONCLUSIVE", "confidence": "low",
                "finding_status": "refused_region_unvalidated", "layer": layer,
                "bbox": user_bbox, "window": {"start": d_start, "end": d_end},
                "error_code": "LAYER_OUT_OF_VALIDATED_REGION", "reason": reason,
                "metric": {"headline_value": None, "units": "% cropland"}, "scale_policy": SCALE_POLICY,
                "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
                "plain_text": f"[INCONCLUSIVE] {reason}",
                "compute_ms": int((time.monotonic() - t_job) * 1000),
            }
        return layers_extra.run_burnt_field_job(
            OPENNISAR_BIN, art_dir, job_id, user_bbox, d_start, d_end,
            public_base, SCALE_POLICY, ENGINE_VERSION, scrub_secrets, _export_refusal_png, t_job, _prog,
        )

    if layer == "backscatter":
        return layers_extra.run_backscatter_job(
            OPENNISAR_BIN, art_dir, job_id, user_bbox, d_start, d_end,
            public_base, SCALE_POLICY, ENGINE_VERSION, scrub_secrets, _export_refusal_png, t_job, _prog,
        )

    if layer == "offsets":
        return layers_extra.run_offsets_job(
            OPENNISAR_BIN, art_dir, job_id, user_bbox, d_start, d_end, include_provisional,
            public_base, SCALE_POLICY, ENGINE_VERSION, scrub_secrets, _export_refusal_png, t_job, _prog,
        )

    if layer == "coherence":
        return layers_extra.run_coherence_job(
            OPENNISAR_BIN, art_dir, job_id, user_bbox, d_start, d_end,
            public_base, SCALE_POLICY, ENGINE_VERSION, scrub_secrets, _export_refusal_png, t_job, _prog,
        )

    if layer != "displacement":
        raise ValueError(f"Unsupported layer '{layer}'. Valid layers: displacement, offsets, coherence, backscatter, burnt_field.")

    # --- DISPLACEMENT (MULTI-PAIR GUNW VELOCITY STACK) ---
    _prog(10, "Querying NASA CMR for NISAR L-band GUNW passes")
    gunw_recs = cmr_search_product(user_bbox, "GUNW", d_start, d_end, include_provisional, eff_beta)
    if not gunw_recs:
        reason = "No NASA-ISRO NISAR L-band GUNW interferograms cover this bounding box (open ocean or no land acquisitions in date window)."
        _export_refusal_png(art_dir, job_id, user_bbox, layer, reason)
        return {
            "schema_version": "opennisar.analysis.v2", "engine_version": ENGINE_VERSION,
            "job_id": job_id, "status": "completed", "trust_label": "INCONCLUSIVE", "confidence": "low",
            "finding_status": "no_data_coverage", "layer": layer, "bbox": user_bbox,
            "window": {"start": d_start, "end": d_end}, "error_code": "NO_DATA_COVERAGE",
            "reason": reason, "metric": {"headline_value": None, "units": "mm/yr"}, "scale_policy": SCALE_POLICY,
            "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
            "plain_text": f"[INCONCLUSIVE] {reason}",
            "compute_ms": int((time.monotonic() - t_job) * 1000),
        }

    by_tf: Dict[Tuple[int, int, str], List[Dict[str, Any]]] = defaultdict(list)
    for g in gunw_recs:
        by_tf[(g["track"], g["frame"], g["direction"])].append(g)

    qualifying = []
    best_all = []
    for (tr, fr, dr), lst in sorted(by_tf.items()):
        ch = _build_sequential_chain(lst)
        sp = sum(c["dt_days"] for c in ch)
        n_val = sum(1 for c in ch if c.get("maturity") == "VALIDATED")
        rec_t = {"track": tr, "frame": fr, "direction": dr, "pairs": len(ch), "val_pairs": n_val, "span_days": sp}
        best_all.append(rec_t)
        if len(ch) >= MIN_VELOCITY_PAIRS and sp >= MIN_VELOCITY_SPAN_DAYS:
            qualifying.append(rec_t)

    if not qualifying:
        best_all.sort(key=lambda x: (-x["pairs"], -x["span_days"]))
        b0 = best_all[0]
        reason = (
            f"Too few sequential GUNW interferogram pairs in {d_start} to {d_end} "
            f"(best track T{b0['track']:03d}{b0['direction']}-F{b0['frame']:03d} has {b0['pairs']} pairs / {b0['span_days']} days; "
            f"minimum required is {MIN_VELOCITY_PAIRS} pairs and {int(MIN_VELOCITY_SPAN_DAYS)} days)."
        )
        _export_refusal_png(art_dir, job_id, user_bbox, layer, reason)
        return {
            "schema_version": "opennisar.analysis.v2", "engine_version": ENGINE_VERSION,
            "job_id": job_id, "status": "completed", "trust_label": "INCONCLUSIVE", "confidence": "low",
            "finding_status": "insufficient_pairs", "layer": layer, "bbox": user_bbox,
            "window": {"start": d_start, "end": d_end}, "error_code": "INSUFFICIENT_PAIRS",
            "reason": reason, "metric": {"headline_value": None, "units": "mm/yr"}, "tracks_found": best_all[:4],
            "scale_policy": SCALE_POLICY,
            "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
            "plain_text": f"[INCONCLUSIVE] {reason}",
            "compute_ms": int((time.monotonic() - t_job) * 1000),
        }

    asc_cands = sorted([t for t in qualifying if t["direction"] == "A"], key=lambda x: (-x["val_pairs"], -x["pairs"], -x["span_days"]))
    desc_cands = sorted([t for t in qualifying if t["direction"] == "D"], key=lambda x: (-x["val_pairs"], -x["pairs"], -x["span_days"]))

    bw_deg, bh_deg = _lon_span_deg(w, e), (n - s)
    pad = min(0.35, max(0.22, 0.90 * max(bw_deg, bh_deg)))
    pad_bbox = [
        round(_wrap_lon(w - pad), 4),
        round(max(-81.5, s - pad), 4),
        round(_wrap_lon(e + pad), 4),
        round(min(81.5, n + pad), 4),
    ]

    # Try up to 3 candidate tracks per orbit direction until one passes QC (fixes Jakarta F91->F92, Konya T108->T7, Eloy T128!)
    _prog(25, "Streaming independent Ascending and Descending tracks with automatic fallback")
    track_results: List[Dict[str, Any]] = []
    for dir_idx, (dir_lbl, cands) in enumerate([("Descending", desc_cands), ("Ascending", asc_cands)]):
        for attempt, tinfo in enumerate(cands[:3]):
            _prog(
                28 + dir_idx * 28 + attempt * 6,
                f"Processing {dir_lbl} T{tinfo['track']:03d}{tinfo['direction']}-F{tinfo['frame']:03d} ({tinfo['pairs']} pairs, attempt {attempt+1})",
            )
            res_t = _analyze_one_displacement_track(
                art_dir, job_id, user_bbox, pad_bbox, tinfo, d_start, d_end, include_provisional, eff_beta
            )
            track_results.append(res_t)
            if res_t.get("ok") and res_t.get("qc_passed"):
                break

    passed_tracks = [t for t in track_results if t.get("ok") and t.get("qc_passed")]
    if not passed_tracks:
        all_crashed = all(not t.get("ok") for t in track_results)
        reasons = [t.get("refusal_reason") or t.get("error") or "QC gate failed" for t in track_results]
        reason = "; ".join(dict.fromkeys(reasons))
        _export_refusal_png(art_dir, job_id, user_bbox, layer, reason)
        return {
            "schema_version": "opennisar.analysis.v2", "engine_version": ENGINE_VERSION,
            "job_id": job_id,
            "status": "failed" if all_crashed else "completed",
            "trust_label": "INCONCLUSIVE", "confidence": "low",
            "finding_status": "processing_error" if all_crashed else "failed_quality_gates",
            "layer": layer, "bbox": user_bbox,
            "window": {"start": d_start, "end": d_end},
            "error_code": "PROCESSING_ERROR" if all_crashed else "QUALITY_GATE_REFUSAL",
            "reason": reason,
            "metric": {"headline_value": None, "units": "mm/yr"},
            "tracks": [{k: v for k, v in t.items() if k not in ("_grid", "h3_cells")} for t in track_results],
            "scale_policy": SCALE_POLICY,
            "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
            "plain_text": f"[INCONCLUSIVE · {'PROCESSING ERROR' if all_crashed else 'QUALITY GATE'}] {reason}",
            "compute_ms": int((time.monotonic() - t_job) * 1000),
        }

    passed_tracks.sort(key=lambda t: (t["uncertainty_mm_yr"], -t["n_pairs"]))
    prim_t = passed_tracks[0]
    asc_pass = next((t for t in passed_tracks if t["direction"] == "A"), None)
    desc_pass = next((t for t in passed_tracks if t["direction"] == "D"), None)

    dual_geom = None
    dual_headline_cell = None
    if asc_pass and desc_pass:
        ag = classify_dual_track_agreement(asc_pass, desc_pass)
        d_asc, d_desc = asc_pass["typical_median_mm_yr"], desc_pass["typical_median_mm_yr"]
        p_asc = (asc_pass.get("peak_h3_7_cell") or {}).get("median_mm_yr", d_asc)
        p_desc = (desc_pass.get("peak_h3_7_cell") or {}).get("median_mm_yr", d_desc)
        comb_sig = ag["combined_sigma_mm_yr"]
        cos_t, sin_t = math.cos(math.radians(38.0)), math.sin(math.radians(38.0))
        v_up = round((d_asc + d_desc) / (2.0 * cos_t), 1)
        v_east = round((d_desc - d_asc) / (2.0 * sin_t), 1)
        sig_up = round(comb_sig / (2.0 * cos_t), 1)
        sig_east = round(comb_sig / (2.0 * sin_t), 1)
        v_up_pk = round((p_asc + p_desc) / (2.0 * cos_t), 1)
        v_east_pk = round((p_desc - p_asc) / (2.0 * sin_t), 1)

        dual_headline_cell = select_dual_track_headline_cell(asc_pass, desc_pass, prim_t["direction"])
        dual_geom = {
            "ascending_track": f"T{asc_pass['track']:03d}A-F{asc_pass['frame']:03d}",
            "descending_track": f"T{desc_pass['track']:03d}D-F{desc_pass['frame']:03d}",
            "ascending_typical_mm_yr": d_asc,
            "descending_typical_mm_yr": d_desc,
            "ascending_peak_h3_mm_yr": p_asc,
            "descending_peak_h3_mm_yr": p_desc,
            **ag,
            "dual_supported_headline_cell": dual_headline_cell,
            "approx_2d_decomposition_typical": {
                "vertical_mm_yr": v_up, "vertical_sigma_mm_yr": sig_up,
                "east_west_mm_yr": v_east, "east_west_sigma_mm_yr": sig_east,
                "note": "Approximate 2D decomposition assuming nominal 38 deg NISAR incidence; positive vertical = uplift, positive east_west = eastward.",
            },
            "approx_2d_decomposition_peak": {
                "vertical_mm_yr": v_up_pk, "vertical_sigma_mm_yr": sig_up,
                "east_west_mm_yr": v_east_pk, "east_west_sigma_mm_yr": sig_east,
            },
        }

    sigma = prim_t["uncertainty_mm_yr"]
    typ_val = prim_t["typical_median_mm_yr"]
    confidence, conf_reasons = evaluate_confidence(prim_t, dual_geom)
    highlight_cell = None

    if sigma > MAX_ACCEPTABLE_SIGMA_MM_YR:
        trust_label = "INCONCLUSIVE"
        finding_status = "inconclusive_high_noise"
        headline_val = None
        headline_stat = "none_noise_too_high"
        headline_text = (
            f"Inconclusive: combined uncertainty (±{sigma} mm/yr) exceeds the ±{MAX_ACCEPTABLE_SIGMA_MM_YR:.0f} mm/yr "
            f"reliability ceiling (typical LOS {typ_val:+.1f} mm/yr)."
        )
    elif dual_geom is not None and dual_geom["agreement_status"] == "conflict":
        # Unified rule everywhere (v2.1.2): inside a CONFLICTING area, ONLY allow a clearly labelled LOCAL cluster
        # when >= 2 immediate ring-1 H3-7 neighbours also agree on both Asc & Desc with 0 conflicting neighbours!
        local_chk = None
        if dual_headline_cell is not None:
            local_chk = verify_local_cluster_in_conflict(
                asc_pass, desc_pass, dual_headline_cell, dual_geom["combined_sigma_mm_yr"]
            )
            dual_geom["local_cluster_verification"] = local_chk
        if local_chk and local_chk["passed"]:
            trust_label = "AUTOMATIC"
            confidence = "low"
            finding_status = "local_movement_in_conflicting_area"
            highlight_cell = {
                **dual_headline_cell,
                "is_local_cluster_in_conflicting_area": True,
                "agreeing_ring1_neighbors": local_chk["agreeing_neighbors"],
            }
            headline_val = highlight_cell["median_mm_yr"]
            headline_stat = "local_dual_track_cluster_peak_h3_7_median"
            dir_word = "local vertical uplift (Asc+Desc cluster)" if headline_val > 0 else "local vertical subsidence (Asc+Desc cluster)"
            headline_text = (
                f"Local dual-track cluster only (broader area Asc/Desc CONFLICT): H3-7 cell {headline_val:+.1f} ± {sigma} mm/yr "
                f"({dir_word}; Asc {highlight_cell['asc_median_mm_yr']:+.1f}, Desc {highlight_cell['desc_median_mm_yr']:+.1f} mm/yr; "
                f"confirmed by {local_chk['n_agreeing_neighbors']} agreeing neighbouring H3-7 cells with 0 conflicting neighbours). "
                f"Do not extrapolate outside this local cluster; area typical LOS {typ_val:+.1f} mm/yr."
            )
        else:
            dual_headline_cell = None
            dual_geom["dual_supported_headline_cell"] = None
            max_relief = max(
                float((asc_pass.get("topo_troposphere") or {}).get("relief_m") or 0.0),
                float((desc_pass.get("topo_troposphere") or {}).get("relief_m") or 0.0),
            )
            v_e_pk = dual_geom["approx_2d_decomposition_peak"]["east_west_mm_yr"]
            sig_e = dual_geom["approx_2d_decomposition_peak"]["east_west_sigma_mm_yr"]
            if max_relief >= FLAT_PLAIN_RELIEF_MAX_M and abs(v_e_pk) >= 2.5 * max(sig_e, 1.0):
                trust_label = "AUTOMATIC"
                finding_status = "dual_track_horizontal_or_conflicting"
                headline_val = None
                headline_stat = "no_single_headline_opposing_asc_desc"
                headline_text = (
                    f"No single LOS headline: Ascending (peak {dual_geom['ascending_peak_h3_mm_yr']:+.1f} mm/yr) and "
                    f"Descending (peak {dual_geom['descending_peak_h3_mm_yr']:+.1f} mm/yr) disagree in sign/magnitude, "
                    f"consistent with horizontal/3D deformation (~{v_e_pk:+.0f} ± {sig_e:.0f} mm/yr E-W). Inspect both tracks separately."
                )
            else:
                trust_label = "INCONCLUSIVE"
                finding_status = "dual_track_discordant_atmosphere"
                headline_val = None
                headline_stat = "no_single_headline_discordant_tracks"
                headline_text = (
                    f"Inconclusive: Ascending (typical {dual_geom['ascending_typical_mm_yr']:+.1f}, peak {dual_geom['ascending_peak_h3_mm_yr']:+.1f} mm/yr) "
                    f"and Descending (typical {dual_geom['descending_typical_mm_yr']:+.1f}, peak {dual_geom['descending_peak_h3_mm_yr']:+.1f} mm/yr) "
                    f"conflict on terrain with {max_relief:.0f} m relief; no single headline emitted."
                )
    elif dual_geom is not None:
        # Owner Change #1 (A2): BOTH tracks passed QC -> REQUIRE BOTH to support headline cell!
        if dual_headline_cell is not None:
            trust_label = "AUTOMATIC"
            finding_status = "movement_detected"
            highlight_cell = dual_headline_cell
            headline_val = dual_headline_cell["median_mm_yr"]
            headline_stat = "dual_track_supported_peak_h3_7_median"
            if dual_geom["agreement_status"] == "agree":
                dir_word = "vertical uplift (confirmed Asc+Desc)" if headline_val > 0 else "vertical subsidence (confirmed Asc+Desc)"
            else:
                dir_word = "moving toward satellite (LOS)" if headline_val > 0 else "moving away from satellite (LOS)"
            headline_text = (
                f"Dual-track supported peak H3-7 cell {headline_val:+.1f} ± {sigma} mm/yr ({dir_word}; "
                f"Asc {dual_headline_cell['asc_median_mm_yr']:+.1f}, Desc {dual_headline_cell['desc_median_mm_yr']:+.1f} mm/yr, "
                f"approx vertical {dual_headline_cell['approx_vertical_mm_yr']:+.1f} mm/yr); "
                f"area typical LOS {typ_val:+.1f} mm/yr."
            )
        else:
            # No H3-7 cell qualified on both tracks -> give NO headline!
            trust_label = "AUTOMATIC"
            finding_status = "no_confident_movement"
            headline_val = None
            headline_stat = "no_dual_track_supported_movement"
            headline_text = (
                f"No confident movement supported by both Ascending and Descending tracks "
                f"(Asc typical {dual_geom['ascending_typical_mm_yr']:+.1f} ± {asc_pass['uncertainty_mm_yr']}, "
                f"Desc typical {dual_geom['descending_typical_mm_yr']:+.1f} ± {desc_pass['uncertainty_mm_yr']} mm/yr; "
                f"agreement: {dual_geom['agreement_status']})."
            )
    else:
        # Single-direction track only (A8: NEVER say "subsidence" or "uplift" — always LOS!)
        pk_cell = prim_t.get("peak_h3_7_cell")
        pk_val = pk_cell["median_mm_yr"] if pk_cell else typ_val
        refuse_crop, crop_pct_prim = should_refuse_single_track_cropland(prim_t, dual_geom)
        if refuse_crop:
            trust_label = "INCONCLUSIVE"
            confidence = "low"
            crop_reason = f"single_direction_mostly_cropland_cant_tell ({crop_pct_prim:.1f}% >= {SINGLE_TRACK_CROPLAND_REFUSAL_PCT:.0f}%)"
            if crop_reason not in conf_reasons:
                conf_reasons = list(conf_reasons) + [crop_reason]
            finding_status = "cant_tell_single_track_cropland"
            headline_val = None
            headline_stat = "cant_tell_single_track_mostly_cropland"
            headline_text = (
                f"Cannot tell: single-track LOS over mostly cropland ({crop_pct_prim:.1f}% ESA WorldCover cropland; "
                f"unvalidated area typical {typ_val:+.1f} ± {sigma} mm/yr, peak H3-7 {pk_val:+.1f} mm/yr). "
                f"Without the opposite orbit direction, L-band seasonal soil-moisture and crop-height phase bias "
                f"cannot be separated from aquifer compaction; no headline emitted."
            )
        elif (pk_cell is not None and prim_t["snr_peak_h3"] >= MOVEMENT_SNR_PEAK_THRESHOLD) or prim_t["snr_typical"] >= MOVEMENT_SNR_THRESHOLD:
            trust_label = "AUTOMATIC"
            finding_status = "movement_detected"
            use_peak = pk_cell is not None and abs(pk_val) >= abs(typ_val)
            highlight_cell = pk_cell if use_peak else None
            headline_val = pk_val if use_peak else typ_val
            headline_stat = "single_track_peak_h3_7_los_median" if use_peak else "single_track_bbox_los_median"
            dir_word = "moving toward satellite (LOS, single track)" if headline_val > 0 else "moving away from satellite (LOS, single track)"
            headline_text = (
                f"Single-track LOS {headline_val:+.1f} ± {sigma} mm/yr ({dir_word}; confidence: {confidence}); "
                f"cannot separate vertical from horizontal motion without the opposite look direction. "
                f"Area typical LOS {typ_val:+.1f} mm/yr (p05 {prim_t['p05_mm_yr']:+.1f}, p95 {prim_t['p95_mm_yr']:+.1f})."
            )
        else:
            trust_label = "AUTOMATIC"
            finding_status = "no_confident_movement"
            headline_val = None
            headline_stat = "no_confident_movement_within_noise"
            headline_text = (
                f"No confident LOS motion detected: signal lies within ±{sigma} mm/yr uncertainty "
                f"(typical LOS {typ_val:+.1f} mm/yr, SNR {prim_t['snr_typical']:.2f}; "
                f"peak H3-7 {pk_val:+.1f} mm/yr, SNR {prim_t['snr_peak_h3']:.2f})."
            )

    # Weather model counts as applied only if ALL passed tracks (or primary + secondary) empirically improved under ECMWF IFS 3D!
    all_weather_applied = all(bool((t.get("terrain_weather") or {}).get("weather_model_applied")) for t in passed_tracks)
    mtn_guard = evaluate_mountain_weather_guard(
        passed_tracks,
        highlight_cell if highlight_cell is not None else prim_t.get("peak_h3_7_cell"),
        weather_model_applied=all_weather_applied,
    )
    if mtn_guard["triggered"]:
        trust_label = "INCONCLUSIVE"
        confidence = "low"
        for mr in mtn_guard["reasons"]:
            tag_r = f"mountain_weather_guard:{mr}"
            if tag_r not in conf_reasons:
                conf_reasons = list(conf_reasons) + [tag_r]
        finding_status = "cant_tell_mountain_weather"
        headline_val = None
        headline_stat = "cant_tell_mountain_weather"
        highlight_cell = None
        if dual_geom is not None:
            dual_geom["dual_supported_headline_cell"] = None
        headline_text = (
            f"Can't tell: mountain weather — steep terrain without weather-model correction "
            f"(box relief {mtn_guard['max_bbox_relief_m']:.0f} m, peak-cell relief {mtn_guard['max_headline_cell_relief_m']:.0f} m, "
            f"|cell-ref Δelev| {mtn_guard['max_cell_vs_ref_elev_diff_m']:.0f} m, |r_elev| {max(mtn_guard['max_abs_pixel_elev_vel_r'], mtn_guard['max_abs_h3_elev_vel_r']):.2f}). "
            f"Stratified mountain atmosphere affects Ascending and Descending looks similarly, so dual-track agreement is not proof of ground motion; "
            f"no displacement headline emitted until ERA5 weather correction is applied."
        )

    if headline_val is not None:
        refuse_orch, orch_msg = should_refuse_seasonal_orchard_cropland_bias(prim_t, dual_geom)
        if refuse_orch:
            trust_label = "INCONCLUSIVE"
            confidence = "low"
            conf_reasons = list(conf_reasons) + [f"seasonal_orchard_cropland_bias:{orch_msg}"]
            finding_status = "cant_tell_seasonal_agriculture_bias"
            headline_val = None
            headline_stat = "cant_tell_seasonal_agriculture_bias"
            highlight_cell = None
            if dual_geom is not None:
                dual_geom["dual_supported_headline_cell"] = None
            headline_text = (
                f"Can't tell: seasonal agricultural wetting/recharge bias — {orch_msg}. "
                f"Sub-annual L-band positive LOS over flat irrigated cropland/orchards cannot be separated from "
                f"soil-moisture phase bias and elastic rebound; no headline emitted."
            )

    has_confident_finding = headline_val is not None
    if not has_confident_finding:
        for tr_r in track_results:
            if "h3_cells" in tr_r:
                tr_r["h3_cells"], tr_r["peak_h3_7_cell"] = enforce_finding_headline_eligibility(
                    tr_r["h3_cells"], tr_r.get("peak_h3_7_cell"), has_confident_finding=False
                )
        highlight_cell = None

    _prog(85, "Rendering COG, H3-7 GeoJSON, STAC 1.0.0 item, and Trust-Stamped PNG map")
    assets = _export_displacement_artifacts(
        art_dir, job_id, public_base, user_bbox, trust_label, prim_t, headline_text, finding_status,
        confidence=confidence, highlight_cell=highlight_cell,
    )
    for tmp_f in list(art_dir.glob("*.f32")) + list(art_dir.glob("*.u16")):
        try:
            tmp_f.unlink()
        except OSError:
            pass

    clean_tracks = []
    for t in track_results:
        ct = {k: v for k, v in t.items() if k not in ("_grid", "h3_cells")}
        if "h3_cells" in t:
            ct["n_h3_7_cells"] = len(t["h3_cells"])
            ct["n_headline_eligible_h3_cells"] = sum(1 for c in t["h3_cells"] if c.get("headline_eligible"))
            ct["top_h3_7_cells"] = [{k: v for k, v in c.items() if k != "polygon_wgs84"} for c in t["h3_cells"][:5]]
        clean_tracks.append(ct)

    reviewed_nearby = _find_reviewed_matches(user_bbox)
    reviewed_comp_note = build_reviewed_comparison_note(reviewed_nearby, prim_t["span_days"], headline_val, typ_val)
    s1_crosscheck = None
    if prim_t["span_days"] < 90.0 or sigma > 25.0 or trust_label == "INCONCLUSIVE":
        s1_raw = check_sentinel1_history(user_bbox)
        s1_crosscheck = {
            **s1_raw,
            "triggered_reason": (
                f"NISAR span {prim_t['span_days']:.0f}d < 90d" if prim_t["span_days"] < 90.0
                else (f"uncertainty ±{sigma} mm/yr > 25 mm/yr" if sigma > 25.0 else "inconclusive NISAR result")
            ),
        }

    plain_text = (
        f"[{trust_label} · {confidence.upper()} CONF] OpenNISAR Any-Place Displacement ({user_bbox}, "
        f"{prim_t['window_start']} to {prim_t['window_end']}, T{prim_t['track']:03d}{prim_t['direction']}-F{prim_t['frame']:03d}, "
        f"{prim_t['pairs_used']}/{prim_t['pairs_attempted']} pairs used, maturity {prim_t['maturity']}): "
        f"{headline_text} "
        f"Reference area: primary ({prim_t['reference_areas']['primary']['center_lat']:.3f}N, {prim_t['reference_areas']['primary']['center_lon']:.3f}E) "
        f"tested against {len(prim_t['reference_areas']['alternatives_tested'])} alternatives (MAD ±{prim_t['uncertainty_breakdown']['alt_ref_ensemble_mad_mm_yr']}, "
        f"max shift {prim_t['uncertainty_breakdown']['max_alt_ref_shift_mm_yr']} mm/yr). "
        f"LOS sign: + = toward satellite, - = away. Scale: H3-7 neighbourhood only."
    )
    if prim_t.get("crop_bias_warning"):
        plain_text += f" Land-cover note: {prim_t['crop_bias_warning']}"
    if dual_geom:
        plain_text += f" Dual-geometry: {dual_geom['disagreement_note']}"
    if reviewed_comp_note:
        plain_text += f" Curated comparison: {reviewed_comp_note}"

    _prog(100, "Completed")
    pk_out = highlight_cell if highlight_cell is not None else prim_t.get("peak_h3_7_cell")
    return {
        "schema_version": "opennisar.analysis.v2",
        "engine_version": ENGINE_VERSION,
        "job_id": job_id,
        "status": "completed",
        "trust_label": trust_label,
        "confidence": confidence,
        "confidence_reasons": conf_reasons,
        "finding_status": finding_status,
        "layer": layer,
        "bbox": user_bbox,
        "context_halo_bbox": pad_bbox,
        "area_km2": round(bbox_area_km2(user_bbox), 1),
        "window": {
            "start": prim_t["window_start"],
            "end": prim_t["window_end"],
            "span_days": prim_t["span_days"],
        },
        "metric": {
            "headline_value": headline_val,
            "units": "mm/yr",
            "statistic": headline_stat,
            "uncertainty": sigma,
            "typical_median_mm_yr": typ_val,
            "p05_mm_yr": prim_t["p05_mm_yr"],
            "p95_mm_yr": prim_t["p95_mm_yr"],
            "peak_h3_7_cell": pk_out,
            "snr_peak_h3": prim_t["snr_peak_h3"],
            "snr_typical": prim_t["snr_typical"],
        },
        "land_cover": prim_t.get("land_cover"),
        "crop_bias_warning": prim_t.get("crop_bias_warning"),
        "mountain_weather_guard": mtn_guard,
        "los_sign_convention": LOS_SIGN_CONVENTION,
        "primary_track": f"T{prim_t['track']:03d}{prim_t['direction']}-F{prim_t['frame']:03d}",
        "tracks": clean_tracks,
        "dual_geometry_asc_desc": dual_geom,
        "reference_areas": prim_t["reference_areas"],
        "provenance": {
            "band": "L",
            "product": "GUNW",
            "crids": prim_t["crids"],
            "maturity": prim_t["maturity"],
            "n_pairs": prim_t["n_pairs"],
            "pairs_attempted": prim_t["pairs_attempted"],
            "pairs_used": prim_t["pairs_used"],
            "pairs_dropped_empty": prim_t["pairs_dropped_empty"],
            "pairs_dropped_high_rms": prim_t["pairs_dropped_high_rms"],
            "dropped_pairs": prim_t["dropped_pairs"],
            "unwrap_masked_px": prim_t["unwrap_masked_px"],
            "unwrap_masked_pct": prim_t["unwrap_masked_pct"],
            "granule_ids": prim_t["granule_ids"],
            "corrections_applied": prim_t["corrections_applied"],
            "scale_policy": SCALE_POLICY,
        },
        "reviewed_matches": reviewed_nearby,
        "reviewed_comparison_note": reviewed_comp_note,
        "sentinel1_crosscheck": s1_crosscheck,
        "assets": assets,
        "plain_text": plain_text,
        "compute_ms": int((time.monotonic() - t_job) * 1000),
    }
