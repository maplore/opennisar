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

# ---------------------------------------------------------------------------
# Constants & Scientifically Grounded Thresholds (Documented, Not Site-Tuned)
# ---------------------------------------------------------------------------
MAX_AREA_KM2 = 2500.0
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
def bbox_area_km2(bbox: List[float]) -> float:
    w, s, e, n = bbox
    lat_mid = math.radians(0.5 * (s + n))
    width_km = abs(e - w) * 111.32 * max(math.cos(lat_mid), 0.05)
    height_km = abs(n - s) * 110.57
    return width_km * height_km


def normalize_place(
    bbox: Optional[List[float]] = None,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    radius_km: float = DEFAULT_RADIUS_KM,
) -> Tuple[List[float], List[str]]:
    """Validate and normalize bbox or (lat, lon, radius_km) enforcing neighbourhood scale & area cap."""
    notes: List[str] = []
    if bbox is not None:
        if len(bbox) != 4:
            raise ValueError("bbox must have exactly 4 numbers: [west, south, east, north] in WGS84 degrees.")
        w, s, e, n = [float(x) for x in bbox]
    elif lat is not None and lon is not None:
        lat_f, lon_f = float(lat), float(lon)
        r_km = max(1.5, min(float(radius_km or DEFAULT_RADIUS_KM), 25.0))
        dlat = r_km / 110.57
        dlon = r_km / (111.32 * max(math.cos(math.radians(lat_f)), 0.1))
        w, s, e, n = lon_f - dlon, lat_f - dlat, lon_f + dlon, lat_f + dlat
    else:
        raise ValueError("Provide either 'bbox' ([west, south, east, north]) or both 'lat' and 'lon'.")

    if not (-180.0 <= w < e <= 180.0) or not (-82.0 <= s < n <= 82.0):
        raise ValueError("Invalid coordinates: require -180 <= west < east <= 180 and -82 <= south < north <= 82.")

    # Enforce neighbourhood minimum size (Fixed Rule #6)
    lat_mid = 0.5 * (s + n)
    cos_lat = max(math.cos(math.radians(lat_mid)), 0.1)
    w_km = (e - w) * 111.32 * cos_lat
    h_km = (n - s) * 110.57
    if w_km < MIN_SIDE_KM or h_km < MIN_SIDE_KM:
        cx, cy = 0.5 * (w + e), 0.5 * (s + n)
        min_dlat = max(h_km, 3.0) / 2.0 / 110.57
        min_dlon = max(w_km, 3.0) / 2.0 / (111.32 * cos_lat)
        w, e = cx - min_dlon, cx + min_dlon
        s, n = cy - min_dlat, cy + min_dlat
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
) -> str:
    """Spatial-quantized (0.01 deg ~1 km) deterministic cache key so identical/nearby requests coalesce."""
    qb = [round(round(v / 0.01) * 0.01, 2) for v in bbox]
    raw = json.dumps(
        {
            "v": 2,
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

    bb_str = f"{bbox[0]},{bbox[1]},{bbox[2]},{bbox[3]}"
    temporal = None
    if date_start or date_end:
        t0 = f"{date_start}T00:00:00Z" if date_start else "2025-09-01T00:00:00Z"
        t1 = f"{date_end}T23:59:59Z" if date_end else "2027-01-01T00:00:00Z"
        temporal = f"{t0},{t1}"

    def _fetch_one(sn: str, mat: str) -> List[Dict[str, Any]]:
        params = {"short_name": sn, "bounding_box": bb_str, "page_size": 200}
        if temporal:
            params["temporal"] = temporal
        u = CMR_URL + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(u, headers={"User-Agent": "OpenNISAR-AnyPlace/2.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            ents = json.loads(r.read().decode("utf-8")).get("feed", {}).get("entry", [])
        out = []
        for e in ents:
            rec = _parse_nisar_granule_meta(e, product, mat)
            if rec:
                out.append(rec)
        return out

    all_recs: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=len(colls)) as pool:
        futs = [pool.submit(_fetch_one, sn, mat) for sn, mat in colls]
        for fut in as_completed(futs):
            try:
                all_recs.extend(fut.result())
            except Exception:
                pass
    return all_recs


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
    area_km2 = round(bbox_area_km2(norm_bbox), 1)
    eff_beta = bool(include_beta or (date_start is not None and date_start < "2026-06-17"))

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
            "estimated_runtime_secs": 18 if len(vel_tracks_ok) == 1 else (34 if len(vel_tracks_ok) >= 2 else 0),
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
            "estimated_runtime_secs": 10 if gunw_recs else 0,
            "reason": f"{len(gunw_recs)} GUNW interferogram(s) available." if gunw_recs else "No GUNW land coverage at this location.",
        },
        "backscatter": {
            "available": gcov_max_passes >= 2,
            "granule_count": len(gcov_recs),
            "max_same_track_passes": gcov_max_passes,
            "estimated_runtime_secs": 12 if gcov_max_passes >= 2 else 0,
            "reason": f"Up to {gcov_max_passes} same-track GCOV passes available for like-for-like backscatter change." if gcov_max_passes >= 2 else "Fewer than 2 same-track GCOV passes available here.",
        },
        "offsets": {
            "available": len(goff_recs) >= 1,
            "granule_count": len(goff_recs),
            "estimated_runtime_secs": 12 if goff_recs else 0,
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
    cx, cy = 0.5 * (uw + ue), 0.5 * (us + un)
    in_user = (lon_grid >= uw) & (lon_grid <= ue) & (lat_grid >= us) & (lat_grid <= un)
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

    refusal_reason = None
    if n_pairs < MIN_VELOCITY_PAIRS or span_days < MIN_VELOCITY_SPAN_DAYS:
        refusal_reason = f"Too few clean sequential pairs after QC ({n_pairs} pairs, {span_days:.0f} days; minimum {MIN_VELOCITY_PAIRS} pairs / {int(MIN_VELOCITY_SPAN_DAYS)} days)."
    elif in_swath_valid_pct < MIN_IN_SWATH_VALID_PCT:
        refusal_reason = f"Insufficient valid radar coverage inside bbox ({in_swath_valid_pct:.1f}% valid; likely dense canopy decorrelation, water, or swath edge; minimum {MIN_IN_SWATH_VALID_PCT:.0f}%)."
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

    prim = ref_ens["primary"]
    anchor_shift = prim["raw_median_mm_yr"]
    vel_corr = vel_corr - anchor_shift
    vel_hico_corr = vel_hico_corr - anchor_shift
    corrections.append("automatic_primary_reference_anchor_plus_3_alternative_ensemble")

    alt_reports = []
    alt_shifts = [0.0]
    for idx_a, alt in enumerate(ref_ens["alternatives"], 1):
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
    sigma_ref_rms = float(prim["local_rms_mm_yr"])
    sigma_stack = float(meta.get("vel_uncertainty_mm_yr") or sigma_ref_rms)
    base_rms = max(min(sigma_stack, sigma_ref_rms * 1.15), 6.0)
    sigma_total = round(float(math.hypot(base_rms, 0.75 * mad_sh)), 1)

    u_rows, u_cols = np.where(user_hico)
    u_lons = lon_grid[u_rows, u_cols]
    u_lats = lat_grid[u_rows, u_cols]
    u_vals = vel_hico_corr[u_rows, u_cols]
    u_cohs = coh[u_rows, u_cols]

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
        bnd = h3.cell_to_boundary(cid)
        poly = [[round(lo, 6), round(la, 6)] for la, lo in bnd] + [[round(bnd[0][1], 6), round(bnd[0][0], 6)]]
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
            "polygon_wgs84": poly,
        })
    h3_cells.sort(key=lambda x: -abs(x["median_mm_yr"]))

    typical_med = round(float(np.median(u_vals)), 1)
    p05_val = round(float(np.percentile(u_vals, 5)), 1)
    p95_val = round(float(np.percentile(u_vals, 95)), 1)

    low_coh_mask = user_valid & (~user_hico)
    crop_bias_warning = None
    if low_coh_mask.sum() > 0.30 * max(user_valid.sum(), 1):
        low_med = float(np.median(vel_corr[low_coh_mask]))
        if abs(low_med - typical_med) > 20.0:
            crop_bias_warning = (
                f"Low-coherence pixels (0.30-0.50, likely cropped/vegetated land) show median {low_med:+.1f} mm/yr "
                f"vs coherent hard-target median {typical_med:+.1f} mm/yr; headline uses coherent (>=0.50) pixels to avoid soil-moisture phase bias."
            )

    peak_cell = h3_cells[0] if h3_cells else None
    peak_val = peak_cell["median_mm_yr"] if peak_cell else typical_med

    for ar in alt_reports:
        ar["resulting_typical_mm_yr"] = round(typical_med - ar["shift_vs_primary_mm_yr"], 1)
        ar["resulting_peak_h3_mm_yr"] = round(peak_val - ar["shift_vs_primary_mm_yr"], 1)

    snr_typical = round(abs(typical_med) / max(sigma_total, 1.0), 2)
    snr_peak = round(abs(peak_val) / max(sigma_total, 1.0), 2)

    return {
        "track": tr,
        "frame": fr,
        "direction": dr,
        "ok": True,
        "qc_passed": True,
        "n_pairs": n_pairs,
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
            "combined_sigma_mm_yr": sigma_total,
        },
        "snr_typical": snr_typical,
        "snr_peak_h3": snr_peak,
        "topo_troposphere": topo_info,
        "outer_halo_irls_ramp": irls_info,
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
    im = ax.imshow(wgs_vel, extent=[uw, ue, us, un], origin="upper", cmap=cmap, vmin=-vlim, vmax=vlim, interpolation="nearest")

    for c in primary_track["h3_cells"]:
        pts = c["polygon_wgs84"]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color="#94A3B8", lw=0.45, alpha=0.45)
    pk = primary_track.get("peak_h3_7_cell")
    peak_in_tr = False
    if pk and finding_status == "movement_detected":
        px, py = pk["center_lon"], pk["center_lat"]
        ax.scatter([px], [py], s=95, facecolors="none", edgecolors="#FACC15", linewidths=2.0, zorder=8)
        x_frac = (px - uw) / max(ue - uw, 1e-6)
        y_frac = (py - us) / max(un - us, 1e-6)
        peak_in_tr = (x_frac > 0.65 and y_frac > 0.65)
        dx_off = -0.025 * (ue - uw) if x_frac > 0.60 else 0.025 * (ue - uw)
        ha_lbl = "right" if x_frac > 0.60 else "left"
        ax.text(px + dx_off, py, f"Peak H3-7\n{pk['median_mm_yr']:+.1f} mm/yr", color="#FEF08A", fontsize=8.5, fontweight="bold",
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
    fig.text(
        0.96, 0.945, f" TRUST: {trust_label} ",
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

    d_start = date_start or "2026-06-17"
    d_end = date_end or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    eff_beta = bool(include_beta or d_start < "2026-06-17")

    w, s, e, n = user_bbox
    if layer == "burnt_field":
        if not (w >= BURNT_BELT_BBOX[0] and e <= BURNT_BELT_BBOX[2] and s >= BURNT_BELT_BBOX[1] and n <= BURNT_BELT_BBOX[3]):
            reason = (
                "Burnt-field mapping is restricted to the validated Punjab & Haryana paddy belts "
                "(73.8–77.2 E, 29.0–32.2 N) until validated in other crop/climate regimes."
            )
            _export_refusal_png(art_dir, job_id, user_bbox, layer, reason)
            return {
                "job_id": job_id, "status": "refused", "trust_label": "INCONCLUSIVE",
                "finding_status": "refused_region_unvalidated", "layer": layer,
                "bbox": user_bbox, "window": {"start": d_start, "end": d_end},
                "error_code": "LAYER_OUT_OF_VALIDATED_REGION", "reason": reason,
                "headline_value": None, "scale_policy": SCALE_POLICY,
                "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
                "plain_text": f"[INCONCLUSIVE] {reason}",
                "compute_ms": int((time.monotonic() - t_job) * 1000),
            }

    if layer == "backscatter":
        _prog(15, "Streaming NASA ASF GCOV backscatter passes over HTTPS Byte-Range")
        cx, cy = 0.5 * (w + e), 0.5 * (s + n)
        p = subprocess.run(
            [OPENNISAR_BIN, "gcov-diff", "--site-id", job_id, "--name", f"AnyPlace GCOV {job_id}",
             "--lat", f"{cy:.4f}", "--lon", f"{cx:.4f}", "--start", d_start, "--end", d_end],
            capture_output=True, text=True, timeout=120,
        )
        if p.returncode != 0:
            reason = "Insufficient same-track NISAR GCOV coverage for backscatter change at this location."
            _export_refusal_png(art_dir, job_id, user_bbox, layer, reason)
            return {
                "job_id": job_id, "status": "completed", "trust_label": "INCONCLUSIVE",
                "finding_status": "no_data_coverage", "layer": layer, "bbox": user_bbox,
                "window": {"start": d_start, "end": d_end}, "reason": reason,
                "headline_value": None, "scale_policy": SCALE_POLICY,
                "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
                "plain_text": f"[INCONCLUSIVE] {reason}",
                "compute_ms": int((time.monotonic() - t_job) * 1000),
            }
        txt = p.stdout
        j0 = txt.find("{")
        gcov_rep = json.loads(txt[j0:]) if j0 >= 0 else {}
        med_db = round(float(gcov_rep.get("median_delta_hh_db", 0.0)), 2)
        dark_pct = round(float(gcov_rep.get("darkening_pct", 0.0)), 2)
        bright_pct = round(float(gcov_rep.get("brightening_pct", 0.0)), 2)
        sig_change = abs(med_db) >= 1.0 or dark_pct >= 8.0 or bright_pct >= 12.0
        trust = "AUTOMATIC"
        fstatus = "backscatter_change_detected" if sig_change else "no_confident_change"
        plain = (
            f"[{trust}] L-band GCOV backscatter change ({gcov_rep.get('early_utc','')[:10]} -> {gcov_rep.get('late_utc','')[:10]}): "
            f"median delta HH = {med_db:+.2f} ± 0.40 dB ({dark_pct:.1f}% darkening <= -3 dB, {bright_pct:.1f}% brightening >= +3 dB; "
            f"note: seasonal moisture shifts often cause 1-2 dB changes)."
        )
        return {
            "job_id": job_id, "status": "completed", "trust_label": trust,
            "finding_status": fstatus, "layer": layer, "bbox": user_bbox,
            "window": {"start": gcov_rep.get("early_utc", d_start)[:10], "end": gcov_rep.get("late_utc", d_end)[:10]},
            "metric": {"value": med_db, "units": "dB", "statistic": "median_delta_hh", "uncertainty": 0.40,
                       "darkening_pct": dark_pct, "brightening_pct": bright_pct},
            "provenance": {
                "product": "GCOV", "band": "L",
                "granule_ids": [gcov_rep.get("early_granule", ""), gcov_rep.get("late_granule", "")],
                "valid_pixels": gcov_rep.get("valid_pixels", 0),
                "scale_policy": SCALE_POLICY,
            },
            "plain_text": plain,
            "compute_ms": int((time.monotonic() - t_job) * 1000),
        }

    if layer == "offsets":
        _prog(10, "Checking NASA ASF GOFF cryosphere coverage")
        goff_recs = cmr_search_product(user_bbox, "GOFF", d_start, d_end, include_provisional, eff_beta)
        if not goff_recs:
            reason = (
                "No NISAR GOFF pixel-offset granules exist here. NASA-ISRO GOFF is produced over cryosphere regions only "
                "(glaciers, ice sheets, high-mountain cryosphere). Use 'displacement', 'coherence', or 'backscatter' instead."
            )
            _export_refusal_png(art_dir, job_id, user_bbox, layer, reason)
            return {
                "job_id": job_id, "status": "refused", "trust_label": "INCONCLUSIVE",
                "finding_status": "goff_outside_cryosphere", "layer": layer, "bbox": user_bbox,
                "window": {"start": d_start, "end": d_end}, "error_code": "GOFF_CRYOSPHERE_ONLY",
                "reason": reason, "headline_value": None, "scale_policy": SCALE_POLICY,
                "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
                "plain_text": f"[INCONCLUSIVE] {reason}",
                "compute_ms": int((time.monotonic() - t_job) * 1000),
            }

    if layer == "coherence":
        _prog(15, "Streaming native 20 m GUNW wrapped coherence over HTTPS Byte-Range")
        cx, cy = 0.5 * (w + e), 0.5 * (s + n)
        p = subprocess.run(
            [OPENNISAR_BIN, "wrapped20m", "--site-id", job_id, "--name", f"AnyPlace Coh {job_id}",
             "--lat", f"{cy:.4f}", "--lon", f"{cx:.4f}", "--start", d_start, "--end", d_end],
            capture_output=True, text=True, timeout=120,
        )
        txt = p.stdout
        j0 = txt.find("{")
        if p.returncode != 0 or j0 < 0:
            reason = "No valid 20 m GUNW wrapped interferogram coverage available at this location."
            _export_refusal_png(art_dir, job_id, user_bbox, layer, reason)
            return {
                "job_id": job_id, "status": "completed", "trust_label": "INCONCLUSIVE",
                "finding_status": "no_data_coverage", "layer": layer, "bbox": user_bbox,
                "window": {"start": d_start, "end": d_end}, "reason": reason,
                "headline_value": None, "scale_policy": SCALE_POLICY,
                "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
                "plain_text": f"[INCONCLUSIVE] {reason}",
                "compute_ms": int((time.monotonic() - t_job) * 1000),
            }
        crep = json.loads(txt[j0:])
        return {
            "job_id": job_id, "status": "completed", "trust_label": "AUTOMATIC",
            "finding_status": "coherence_measured", "layer": layer, "bbox": user_bbox,
            "window": {"start": d_start, "end": d_end},
            "metric": {"value": round(float(crep.get("median_coherence", 0.0)), 3), "units": "coherence [0-1]", "statistic": "median_20m_wrapped_coherence", "uncertainty": 0.05},
            "raw_report": crep, "scale_policy": SCALE_POLICY,
            "plain_text": f"[AUTOMATIC] 20 m GUNW coherence measured over ({user_bbox}): median = {crep.get('median_coherence', 'n/a')}.",
            "compute_ms": int((time.monotonic() - t_job) * 1000),
        }

    # --- DISPLACEMENT (MULTI-PAIR GUNW VELOCITY STACK) ---
    _prog(10, "Querying NASA CMR for NISAR L-band GUNW passes")
    gunw_recs = cmr_search_product(user_bbox, "GUNW", d_start, d_end, include_provisional, eff_beta)
    if not gunw_recs:
        reason = "No NASA-ISRO NISAR L-band GUNW interferograms cover this bounding box (open ocean or no land acquisitions in date window)."
        _export_refusal_png(art_dir, job_id, user_bbox, layer, reason)
        return {
            "job_id": job_id, "status": "completed", "trust_label": "INCONCLUSIVE",
            "finding_status": "no_data_coverage", "layer": layer, "bbox": user_bbox,
            "window": {"start": d_start, "end": d_end}, "error_code": "NO_DATA_COVERAGE",
            "reason": reason, "headline_value": None, "scale_policy": SCALE_POLICY,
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
        rec_t = {"track": tr, "frame": fr, "direction": dr, "pairs": len(ch), "span_days": sp}
        best_all.append(rec_t)
        if len(ch) >= MIN_VELOCITY_PAIRS and sp >= MIN_VELOCITY_SPAN_DAYS:
            qualifying.append(rec_t)

    if not qualifying:
        best_all.sort(key=lambda x: (-x["pairs"], -x["span_days"]))
        b0 = best_all[0]
        reason = (
            f"Too few sequential GUNW interferogram pairs in {d_start} to {d_end} "
            f"(best track T{b0['track']:03d}{b0['direction']}-F{b0['frame']:03d} has {b0['pairs']} pairs / {b0['span_days']} days; "
            f"minimum required is {MIN_VELOCITY_PAIRS} pairs and {int(MIN_VELOCITY_SPAN_DAYS)} days to avoid severe seasonal/ionospheric annualisation noise)."
        )
        _export_refusal_png(art_dir, job_id, user_bbox, layer, reason)
        return {
            "job_id": job_id, "status": "completed", "trust_label": "INCONCLUSIVE",
            "finding_status": "insufficient_pairs", "layer": layer, "bbox": user_bbox,
            "window": {"start": d_start, "end": d_end}, "error_code": "INSUFFICIENT_PAIRS",
            "reason": reason, "headline_value": None, "tracks_found": best_all[:4],
            "scale_policy": SCALE_POLICY,
            "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
            "plain_text": f"[INCONCLUSIVE] {reason}",
            "compute_ms": int((time.monotonic() - t_job) * 1000),
        }

    asc_cands = sorted([t for t in qualifying if t["direction"] == "A"], key=lambda x: (-x["pairs"], -x["span_days"]))
    desc_cands = sorted([t for t in qualifying if t["direction"] == "D"], key=lambda x: (-x["pairs"], -x["span_days"]))
    chosen_tracks = []
    if desc_cands:
        chosen_tracks.append(desc_cands[0])
    if asc_cands:
        chosen_tracks.append(asc_cands[0])
    chosen_tracks.sort(key=lambda x: (-x["pairs"], -x["span_days"]))

    bw_deg, bh_deg = (e - w), (n - s)
    pad = min(0.35, max(0.22, 0.90 * max(bw_deg, bh_deg)))
    pad_bbox = [
        round(max(-179.9, w - pad), 4),
        round(max(-81.5, s - pad), 4),
        round(min(179.9, e + pad), 4),
        round(min(81.5, n + pad), 4),
    ]

    _prog(25, f"Streaming {len(chosen_tracks)} independent track(s) via Pure-Rust HTTPS Byte-Range")
    track_results = []
    for idx_t, tinfo in enumerate(chosen_tracks):
        _prog(30 + idx_t * 30, f"Processing track T{tinfo['track']:03d}{tinfo['direction']}-F{tinfo['frame']:03d} ({tinfo['pairs']} pairs)")
        res_t = _analyze_one_displacement_track(
            art_dir, job_id, user_bbox, pad_bbox, tinfo, d_start, d_end, include_provisional, eff_beta
        )
        track_results.append(res_t)

    passed_tracks = [t for t in track_results if t.get("ok") and t.get("qc_passed")]
    if not passed_tracks:
        reasons = [t.get("refusal_reason") or t.get("error") or "QC gate failed" for t in track_results]
        reason = "; ".join(reasons)
        _export_refusal_png(art_dir, job_id, user_bbox, layer, reason)
        return {
            "job_id": job_id, "status": "completed", "trust_label": "INCONCLUSIVE",
            "finding_status": "failed_quality_gates", "layer": layer, "bbox": user_bbox,
            "window": {"start": d_start, "end": d_end}, "error_code": "QUALITY_GATE_REFUSAL",
            "reason": reason, "headline_value": None,
            "tracks": [{k: v for k, v in t.items() if k != "_grid"} for t in track_results],
            "scale_policy": SCALE_POLICY,
            "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
            "plain_text": f"[INCONCLUSIVE] {reason}",
            "compute_ms": int((time.monotonic() - t_job) * 1000),
        }

    passed_tracks.sort(key=lambda t: (t["uncertainty_mm_yr"], -t["n_pairs"]))
    prim_t = passed_tracks[0]
    sigma = prim_t["uncertainty_mm_yr"]
    pk_cell = prim_t.get("peak_h3_7_cell")
    pk_val = pk_cell["median_mm_yr"] if pk_cell else prim_t["typical_median_mm_yr"]
    typ_val = prim_t["typical_median_mm_yr"]

    if sigma > MAX_ACCEPTABLE_SIGMA_MM_YR:
        trust_label = "INCONCLUSIVE"
        finding_status = "inconclusive_high_noise"
        headline_val = None
        headline_stat = "none_noise_too_high"
        headline_text = (
            f"Inconclusive: combined uncertainty (±{sigma} mm/yr) exceeds the ±{MAX_ACCEPTABLE_SIGMA_MM_YR:.0f} mm/yr "
            f"reliability ceiling (typical {typ_val:+.1f} mm/yr; peak H3-7 {pk_val:+.1f} mm/yr)."
        )
    elif prim_t["snr_peak_h3"] >= MOVEMENT_SNR_PEAK_THRESHOLD or prim_t["snr_typical"] >= MOVEMENT_SNR_THRESHOLD:
        trust_label = "AUTOMATIC"
        finding_status = "movement_detected"
        use_peak = pk_cell is not None and abs(pk_val) >= abs(typ_val)
        headline_val = pk_val if use_peak else typ_val
        headline_stat = "peak_h3_7_neighbourhood_median" if use_peak else "bbox_coherent_median"
        direction_word = "toward satellite (uplift)" if headline_val > 0 else "away from satellite (subsidence)"
        headline_text = (
            f"Peak H3-7 neighbourhood {headline_val:+.1f} ± {sigma} mm/yr ({direction_word}); "
            f"area typical median {typ_val:+.1f} mm/yr (p05 {prim_t['p05_mm_yr']:+.1f}, p95 {prim_t['p95_mm_yr']:+.1f})."
        )
    else:
        trust_label = "AUTOMATIC"
        finding_status = "no_confident_movement"
        headline_val = None
        headline_stat = "no_confident_movement_within_noise"
        headline_text = (
            f"No confident ground movement detected: signal lies within ±{sigma} mm/yr uncertainty "
            f"(typical median {typ_val:+.1f} mm/yr, SNR {prim_t['snr_typical']:.2f} < {MOVEMENT_SNR_THRESHOLD:.1f}; "
            f"peak H3-7 {pk_val:+.1f} mm/yr, SNR {prim_t['snr_peak_h3']:.2f} < {MOVEMENT_SNR_PEAK_THRESHOLD:.1f})."
        )

    dual_geom = None
    asc_pass = next((t for t in passed_tracks if t["direction"] == "A"), None)
    desc_pass = next((t for t in passed_tracks if t["direction"] == "D"), None)
    if asc_pass and desc_pass:
        d_asc = asc_pass["typical_median_mm_yr"]
        d_desc = desc_pass["typical_median_mm_yr"]
        p_asc = (asc_pass.get("peak_h3_7_cell") or {}).get("median_mm_yr", d_asc)
        p_desc = (desc_pass.get("peak_h3_7_cell") or {}).get("median_mm_yr", d_desc)
        comb_sig = math.hypot(asc_pass["uncertainty_mm_yr"], desc_pass["uncertainty_mm_yr"])
        diff_ad = abs(d_asc - d_desc)
        diff_peak_ad = abs(p_asc - p_desc)
        disagree = (diff_ad > 2.0 * comb_sig) or (p_asc * p_desc < 0 and diff_peak_ad > 2.5 * comb_sig)
        cos_t, sin_t = math.cos(math.radians(38.0)), math.sin(math.radians(38.0))
        v_up = round((d_asc + d_desc) / (2.0 * cos_t), 1)
        v_east = round((d_desc - d_asc) / (2.0 * sin_t), 1)
        sig_up = round(comb_sig / (2.0 * cos_t), 1)
        sig_east = round(comb_sig / (2.0 * sin_t), 1)
        v_up_pk = round((p_asc + p_desc) / (2.0 * cos_t), 1)
        v_east_pk = round((p_desc - p_asc) / (2.0 * sin_t), 1)

        max_relief = max(
            float((asc_pass.get("topo_troposphere") or {}).get("relief_m") or 0.0),
            float((desc_pass.get("topo_troposphere") or {}).get("relief_m") or 0.0),
        )
        if (
            finding_status == "movement_detected"
            and max_relief < FLAT_PLAIN_RELIEF_MAX_M
            and (p_asc * p_desc < 0)
            and (diff_peak_ad > 2.5 * comb_sig)
            and (abs(v_up) < 2.0 * sig_up)
            and (abs(v_up_pk) < 2.0 * sig_up)
        ):
            trust_label = "INCONCLUSIVE"
            finding_status = "dual_track_discordant_atmosphere"
            headline_val = None
            headline_stat = "none_asc_desc_discordant_on_flat_terrain"
            headline_text = (
                f"Inconclusive: Ascending (peak {p_asc:+.1f} mm/yr) and Descending (peak {p_desc:+.1f} mm/yr) "
                f"disagree in sign on flat terrain (relief {max_relief:.0f} m) while 2D vertical ({v_up:+.1f} ± {sig_up} mm/yr) "
                f"lies inside noise, indicating residual opposing atmospheric ramps."
            )

        dual_geom = {
            "ascending_track": f"T{asc_pass['track']:03d}A-F{asc_pass['frame']:03d}",
            "descending_track": f"T{desc_pass['track']:03d}D-F{desc_pass['frame']:03d}",
            "ascending_typical_mm_yr": d_asc,
            "descending_typical_mm_yr": d_desc,
            "ascending_peak_h3_mm_yr": p_asc,
            "descending_peak_h3_mm_yr": p_desc,
            "tracks_disagree": disagree,
            "disagreement_note": (
                f"Ascending (typical {d_asc:+.1f}, peak {p_asc:+.1f} mm/yr) and Descending (typical {d_desc:+.1f}, peak {p_desc:+.1f} mm/yr) "
                f"disagree significantly, indicating horizontal east-west motion (on steep terrain) or residual atmospheric ramps (on flat plains); both tracks are shown separately."
                if disagree
                else f"Ascending ({d_asc:+.1f} mm/yr) and Descending ({d_desc:+.1f} mm/yr) agree within uncertainty."
            ),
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

    _prog(85, "Rendering COG, H3-7 GeoJSON, STAC 1.0.0 item, and Trust-Stamped PNG map")
    assets = _export_displacement_artifacts(
        art_dir, job_id, public_base, user_bbox, trust_label, prim_t, headline_text, finding_status
    )
    # Remove intermediate raw binary rasters after exporting compact COG/PNG/GeoJSON/STAC (~0.5 MB total)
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
            ct["top_h3_7_cells"] = [{k: v for k, v in c.items() if k != "polygon_wgs84"} for c in t["h3_cells"][:5]]
        clean_tracks.append(ct)

    reviewed_nearby = _find_reviewed_matches(user_bbox)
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
        f"[{trust_label}] OpenNISAR Any-Place Displacement ({user_bbox}, {prim_t['window_start']} to {prim_t['window_end']}, "
        f"T{prim_t['track']:03d}{prim_t['direction']}-F{prim_t['frame']:03d}, {prim_t['n_pairs']} pairs, maturity {prim_t['maturity']}): "
        f"{headline_text} "
        f"Reference area: primary ({prim_t['reference_areas']['primary']['center_lat']:.3f}N, {prim_t['reference_areas']['primary']['center_lon']:.3f}E) "
        f"tested against {len(prim_t['reference_areas']['alternatives_tested'])} alternatives (MAD ±{prim_t['uncertainty_breakdown']['alt_ref_ensemble_mad_mm_yr']} mm/yr). "
        f"LOS sign: + = toward satellite, - = away. Scale: H3-7 neighbourhood only."
    )
    if dual_geom:
        plain_text += f" Dual-geometry: {dual_geom['disagreement_note']}"

    _prog(100, "Completed")
    return {
        "schema_version": "opennisar.analysis.v2",
        "job_id": job_id,
        "status": "completed",
        "trust_label": trust_label,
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
            "peak_h3_7_cell": pk_cell,
            "snr_peak_h3": prim_t["snr_peak_h3"],
            "snr_typical": prim_t["snr_typical"],
        },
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
            "granule_ids": prim_t["granule_ids"],
            "corrections_applied": prim_t["corrections_applied"],
            "scale_policy": SCALE_POLICY,
        },
        "reviewed_matches": reviewed_nearby,
        "sentinel1_crosscheck": s1_crosscheck,
        "assets": assets,
        "plain_text": plain_text,
        "compute_ms": int((time.monotonic() - t_job) * 1000),
    }
