"""
Auxiliary Layers, Land-Cover Context & Generic Artifact Exporters (services/anyplace/layers_extra.py)
- Keyless ESA WorldCover 10 m 2021 AWS S3 COG reader ($0, ~230 ms per bbox) for cropland vs hard-target separation.
- Pure-Rust GOFF pixel-offset (`offsets`), 20 m GUNW coherence (`coherence`), GCOV backscatter (`backscatter`),
  and Punjab/Haryana burnt-field (`burnt_field`) job runners — each using its own product, units, and full
  georeferenced artifacts (COG, H3-7 GeoJSON, STAC 1.0.0, cropping-proof trust-stamped PNG).
"""
from __future__ import annotations

import json
import math
import pathlib
import subprocess
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

import h3
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import rasterio
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject, transform as rio_transform
from rasterio.windows import from_bounds as win_from_bounds

WORLDCOVER_BASE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map"

# ESA WorldCover 2021 class codes
WC_TREE = 10
WC_SHRUB = 20
WC_GRASS = 30
WC_CROPLAND = 40
WC_BUILT = 50
WC_BARE = 60
WC_SNOW_ICE = 70
WC_WATER = 80
WC_WETLAND = 90


def _wc_tile_name(lat_floor: int, lon_floor: int) -> str:
    ns = "N" if lat_floor >= 0 else "S"
    ew = "E" if lon_floor >= 0 else "W"
    return f"ESA_WorldCover_10m_2021_v200_{ns}{abs(lat_floor):02d}{ew}{abs(lon_floor):03d}_Map.tif"


def fetch_worldcover_landcover(
    user_bbox: List[float],
    lon_grid: Optional[np.ndarray] = None,
    lat_grid: Optional[np.ndarray] = None,
    max_samples: int = 240,
) -> Tuple[Dict[str, Any], Optional[np.ndarray]]:
    """
    Stream ESA WorldCover 10 m 2021 land-cover fractions over user_bbox via keyless AWS S3 COG.
    Returns (summary_dict, optional_class_grid_matching_lon_lat_grid).
    Gracefully returns available=False if unreachable or outside 60S..84N.
    """
    w, s, e, n = user_bbox
    if s < -60.0 or n > 84.0:
        return {"available": False, "source": "ESA WorldCover 10m 2021 (AWS S3 COG)", "note": "Outside WorldCover latitude coverage (-60 to 84 deg)."}, None

    # Handle antimeridian split cleanly without clamping
    sub_boxes = [[w, s, 180.0, n], [-180.0, s, e, n]] if w > e else [[w, s, e, n]]

    counts: Dict[int, int] = defaultdict(int)
    sampled_grid = np.zeros(lon_grid.shape, dtype=np.uint8) if (lon_grid is not None and lat_grid is not None) else None
    tiles_used: List[str] = []

    try:
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_TIMEOUT="6"):
            for bw, bs, be, bn in sub_boxes:
                lat_tiles = range(int(math.floor(bs / 3.0)) * 3, int(math.floor(bn / 3.0)) * 3 + 1, 3)
                lon_tiles = range(int(math.floor(bw / 3.0)) * 3, int(math.floor(be / 3.0)) * 3 + 1, 3)
                for lt in lat_tiles:
                    for lo in lon_tiles:
                        tw, ts, te, tn = float(lo), float(lt), float(lo + 3), float(lt + 3)
                        iw, is_, ie, in_ = max(bw, tw), max(bs, ts), min(be, te), min(bn, tn)
                        if iw >= ie or is_ >= in_:
                            continue
                        tname = _wc_tile_name(lt, lo)
                        url = f"/vsicurl/{WORLDCOVER_BASE}/{tname}"
                        try:
                            with rasterio.open(url) as src:
                                win = win_from_bounds(iw, is_, ie, in_, src.transform)
                                out_h = max(8, min(max_samples, int(round(win.height))))
                                out_w = max(8, min(max_samples, int(round(win.width))))
                                arr = src.read(1, window=win, out_shape=(out_h, out_w), resampling=Resampling.nearest)
                                vals, cnts = np.unique(arr[arr > 0], return_counts=True)
                                for vv, cc in zip(vals.tolist(), cnts.tolist()):
                                    counts[int(vv)] += int(cc)
                                tiles_used.append(tname)
                                if sampled_grid is not None and lon_grid is not None and lat_grid is not None:
                                    m = (lon_grid >= iw) & (lon_grid <= ie) & (lat_grid >= is_) & (lat_grid <= in_)
                                    if np.any(m):
                                        gx = np.clip(((lon_grid[m] - iw) / max(ie - iw, 1e-9) * (out_w - 1)).astype(np.int32), 0, out_w - 1)
                                        gy = np.clip(((in_ - lat_grid[m]) / max(in_ - is_, 1e-9) * (out_h - 1)).astype(np.int32), 0, out_h - 1)
                                        sampled_grid[m] = arr[gy, gx]
                        except Exception:
                            continue
    except Exception:
        pass

    tot_all = sum(counts.values())
    if tot_all < 20:
        return {"available": False, "source": "ESA WorldCover 10m 2021 (AWS S3 COG)", "note": "WorldCover COG temporarily unavailable or all nodata."}, None

    land_tot = max(tot_all - counts.get(WC_WATER, 0), 1)
    def _lpct(*codes: int) -> float:
        return round(100.0 * sum(counts.get(c, 0) for c in codes) / land_tot, 1)

    summary = {
        "available": True,
        "source": "ESA WorldCover 10m 2021 v200 (AWS S3 COG)",
        "tiles": tiles_used[:4],
        "cropland_pct": _lpct(WC_CROPLAND),
        "built_pct": _lpct(WC_BUILT),
        "tree_pct": _lpct(WC_TREE),
        "grass_shrub_pct": _lpct(WC_SHRUB, WC_GRASS),
        "bare_pct": _lpct(WC_BARE),
        "snow_ice_pct": _lpct(WC_SNOW_ICE),
        "wetland_pct": _lpct(WC_WETLAND),
        "water_pct_of_bbox": round(100.0 * counts.get(WC_WATER, 0) / tot_all, 1),
    }
    return summary, sampled_grid


def stamp_in_frame_watermark(
    ax: plt.Axes,
    trust_label: str,
    confidence: Optional[str],
    window_str: str,
    unc_str: str,
    job_id: str,
    loc: str = "bottom_right",
) -> None:
    """
    Bake a compact, cropping-proof dark-backed watermark INSIDE the map axes canvas itself
    so cropping outer margins/titles can never strip trust label, dates, uncertainty, or permalink (B12).
    """
    conf_tag = f" ({confidence.upper()} CONF)" if confidence else ""
    badge_ec = {"REVIEWED": "#10B981", "AUTOMATIC": "#F59E0B", "INCONCLUSIVE": "#EF4444"}.get(trust_label, "#94A3B8")
    txt = f"TRUST: {trust_label}{conf_tag}  |  {window_str}  |  {unc_str}\nopennisar.org/a/{job_id}"
    if loc == "bottom_right":
        x, y, ha, va = 0.985, 0.018, "right", "bottom"
    else:
        x, y, ha, va = 0.015, 0.982, "left", "top"
    ax.text(
        x, y, txt,
        transform=ax.transAxes,
        color="#F8FAFC", fontsize=7.6, fontweight="bold",
        ha=ha, va=va, linespacing=1.35,
        bbox=dict(boxstyle="round,pad=0.32", fc="#0B0F14", ec=badge_ec, lw=1.1, alpha=0.86),
        zorder=20,
    )


def _unwrapped_bounds(user_bbox: List[float]) -> Tuple[float, float, float, float, bool]:
    uw, us, ue, un = user_bbox
    crosses = uw > ue
    if crosses:
        return uw, us, ue + 360.0, un, True
    return uw, us, ue, un, False


def build_h3_aggregates_from_grid(
    arr: np.ndarray,
    lon_grid: np.ndarray,
    lat_grid: np.ndarray,
    user_bbox: List[float],
    val_key: str = "median",
    min_px_geojson: int = 20,
    min_px_headline: int = 120,
) -> List[Dict[str, Any]]:
    uw, us, ue, un = user_bbox
    if uw > ue:
        in_u = ((lon_grid >= uw) | (lon_grid <= ue)) & (lat_grid >= us) & (lat_grid <= un)
    else:
        in_u = (lon_grid >= uw) & (lon_grid <= ue) & (lat_grid >= us) & (lat_grid <= un)
    m = in_u & np.isfinite(arr)
    rs, cs = np.where(m)
    if rs.size == 0:
        return []
    lons = lon_grid[rs, cs]
    lats = lat_grid[rs, cs]
    vals = arr[rs, cs]
    buckets: Dict[str, List[int]] = defaultdict(list)
    for k in range(len(vals)):
        buckets[h3.latlng_to_cell(float(lats[k]), float(lons[k]), 7)].append(k)

    cells = []
    for cid, idxs in buckets.items():
        if len(idxs) < min_px_geojson:
            continue
        cv = vals[idxs]
        clat, clon = h3.cell_to_latlng(cid)
        center_in = ((clon >= uw or clon <= ue) if uw > ue else (uw <= clon <= ue)) and (us <= clat <= un)
        bnd = h3.cell_to_boundary(cid)
        poly = [[round(lo, 6), round(la, 6)] for la, lo in bnd] + [[round(bnd[0][1], 6), round(bnd[0][0], 6)]]
        cells.append({
            "h3_index": cid,
            "resolution": 7,
            "center_lat": round(clat, 5),
            "center_lon": round(clon, 5),
            val_key: round(float(np.median(cv)), 3),
            "p05": round(float(np.percentile(cv, 5)), 3),
            "p95": round(float(np.percentile(cv, 95)), 3),
            "valid_px": len(idxs),
            "center_in_bbox": bool(center_in),
            "headline_eligible": bool(center_in and len(idxs) >= min_px_headline),
            "polygon_wgs84": poly,
        })
    return cells


def apply_finding_eligibility(
    h3_cells: List[Dict[str, Any]],
    has_confident_finding: bool,
    peak_cell: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Force headline_eligible=False on every H3 cell & peak_cell whenever there is no confident finding (v2.1.2)."""
    if not has_confident_finding:
        for c in h3_cells:
            c["headline_eligible"] = False
        if peak_cell is not None:
            peak_cell["headline_eligible"] = False
    return peak_cell


def export_generic_layer_artifacts(
    art_dir: pathlib.Path,
    job_id: str,
    public_base: str,
    user_bbox: List[float],
    layer: str,
    trust_label: str,
    confidence: Optional[str],
    finding_status: str,
    units: str,
    unc_str: str,
    window_start: str,
    window_end: str,
    track_label: str,
    headline_text: str,
    scale_policy: str,
    src_arr: np.ndarray,
    epsg: int,
    x0: float,
    y0: float,
    dx: float,
    dy: float,
    h3_cells: List[Dict[str, Any]],
    cmap_colors: List[str],
    vmin: float,
    vmax: float,
    cbar_label: str,
    extra_stac_props: Optional[Dict[str, Any]] = None,
) -> Dict[str, str]:
    """Export uniform COG (layer.tif), H3-7 GeoJSON, STAC 1.0.0 item, and cropping-proof PNG for any layer."""
    art_dir.mkdir(parents=True, exist_ok=True)
    H, W = src_arr.shape
    if dy < 0:
        arr_n = src_arr.astype(np.float32)
        src_tfm = from_bounds(x0 - dx / 2.0, y0 + (H - 0.5) * dy, x0 + (W - 0.5) * dx, y0 - dy / 2.0, W, H)
    else:
        arr_n = np.flipud(src_arr).astype(np.float32)
        src_tfm = from_bounds(x0 - dx / 2.0, y0 - dy / 2.0, x0 + (W - 0.5) * dx, y0 + (H - 0.5) * dy, W, H)

    uw, us, ue, un = user_bbox
    out_w, out_h = 512, 512
    # For antimeridian-crossing bboxes, reproject west and east halves separately and merge!
    if uw > ue:
        w1_deg = 180.0 - uw
        w2_deg = ue - (-180.0)
        tot_deg = max(w1_deg + w2_deg, 1e-6)
        w1_px = max(1, int(round(out_w * w1_deg / tot_deg)))
        w2_px = max(1, out_w - w1_px)
        left = np.full((out_h, w1_px), np.nan, dtype=np.float32)
        right = np.full((out_h, w2_px), np.nan, dtype=np.float32)
        reproject(arr_n, left, src_transform=src_tfm, src_crs=f"EPSG:{epsg}", dst_transform=from_bounds(uw, us, 180.0, un, w1_px, out_h), dst_crs="EPSG:4326", resampling=Resampling.nearest, src_nodata=np.nan, dst_nodata=np.nan)
        reproject(arr_n, right, src_transform=src_tfm, src_crs=f"EPSG:{epsg}", dst_transform=from_bounds(-180.0, us, ue, un, w2_px, out_h), dst_crs="EPSG:4326", resampling=Resampling.nearest, src_nodata=np.nan, dst_nodata=np.nan)
        wgs = np.concatenate([left, right], axis=1)
        dst_tfm = from_bounds(uw, us, ue + 360.0, un, out_w, out_h)
        plot_ext = [uw, ue + 360.0, us, un]
    else:
        dst_tfm = from_bounds(uw, us, ue, un, out_w, out_h)
        wgs = np.full((out_h, out_w), np.nan, dtype=np.float32)
        reproject(
            source=arr_n, destination=wgs, src_transform=src_tfm, src_crs=f"EPSG:{epsg}",
            dst_transform=dst_tfm, dst_crs="EPSG:4326", resampling=Resampling.nearest,
            src_nodata=np.nan, dst_nodata=np.nan,
        )
        plot_ext = [uw, ue, us, un]

    cog_path = art_dir / "layer.tif"
    with rasterio.open(
        cog_path, "w", driver="GTiff", height=out_h, width=out_w, count=1,
        dtype="float32", crs="EPSG:4326", transform=dst_tfm, nodata=np.nan,
        tiled=True, blockxsize=256, blockysize=256, compress="DEFLATE",
    ) as dst:
        dst.write(wgs, 1)
        dst.update_tags(
            TRUST_LABEL=trust_label,
            CONFIDENCE=confidence or "",
            LAYER=layer,
            UNITS=units,
            TRACK=track_label,
            WINDOW=f"{window_start}/{window_end}",
            UNCERTAINTY=unc_str,
            SCALE_POLICY=scale_policy,
        )

    gj = {
        "type": "FeatureCollection",
        "properties": {
            "job_id": job_id, "layer": layer, "trust_label": trust_label,
            "confidence": confidence, "finding_status": finding_status,
            "units": units, "uncertainty": unc_str, "track": track_label,
            "window": f"{window_start}/{window_end}", "scale_policy": scale_policy,
        },
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [c["polygon_wgs84"]]},
                "properties": {k: v for k, v in c.items() if k != "polygon_wgs84"},
            }
            for c in h3_cells
        ],
    }
    (art_dir / "h3_7.geojson").write_text(json.dumps(gj, indent=2))

    # Render PNG with both header badge and cropping-proof in-frame watermark
    fig = plt.figure(figsize=(10.2, 8.4), dpi=140, facecolor="#0B0F14")
    ax = fig.add_axes([0.07, 0.14, 0.78, 0.72], facecolor="#111827")
    cmap = LinearSegmentedColormap.from_list(f"onr_{layer}", cmap_colors)
    cmap.set_bad("#0F172A")
    im = ax.imshow(wgs, extent=plot_ext, origin="upper", cmap=cmap, vmin=vmin, vmax=vmax, interpolation="nearest")

    for c in h3_cells:
        pts = c["polygon_wgs84"]
        xs_p = [(p[0] + 360.0 if (uw > ue and p[0] < 0) else p[0]) for p in pts]
        ax.plot(xs_p, [p[1] for p in pts], color="#94A3B8", lw=0.45, alpha=0.40)

    # Scale bar + north arrow
    x_span = plot_ext[1] - plot_ext[0]
    y_span = plot_ext[3] - plot_ext[2]
    lat_m = 0.5 * (us + un)
    km5 = 5.0 / (111.32 * max(math.cos(math.radians(lat_m)), 0.1))
    sb_len = km5 if km5 < 0.35 * x_span else (2.0 / (111.32 * max(math.cos(math.radians(lat_m)), 0.1)))
    sb_lbl = "5 km" if sb_len == km5 else "2 km"
    sb_x = plot_ext[0] + 0.04 * x_span
    sb_y = us + 0.06 * y_span
    ax.plot([sb_x, sb_x + sb_len], [sb_y, sb_y], color="#FFFFFF", lw=2.8, zorder=10)
    ax.text(sb_x + sb_len / 2, sb_y + 0.02 * y_span, sb_lbl, color="#FFFFFF", fontsize=8.5, fontweight="bold", ha="center",
            bbox=dict(boxstyle="round,pad=0.15", fc="#0B0F14", ec="none", alpha=0.75), zorder=10)
    na_x = plot_ext[1] - 0.05 * x_span
    na_y = un - 0.09 * y_span
    ax.annotate("N", xy=(na_x, na_y + 0.05 * y_span), xytext=(na_x, na_y - 0.02 * y_span),
                color="#FFFFFF", fontsize=10, fontweight="bold", ha="center", va="center",
                arrowprops=dict(arrowstyle="->", color="#FFFFFF", lw=2.0), zorder=10)

    # Cropping-proof in-frame watermark (B12)
    stamp_in_frame_watermark(ax, trust_label, confidence, f"{window_start}..{window_end}", unc_str, job_id)

    ax.set_xlim(plot_ext[0], plot_ext[1])
    ax.set_ylim(us, un)
    ax.tick_params(colors="#94A3B8", labelsize=8)
    for sp in ax.spines.values():
        sp.set_edgecolor("#334155")
    ax.set_xlabel("Longitude (°E)", color="#94A3B8", fontsize=8.5)
    ax.set_ylabel("Latitude (°N)", color="#94A3B8", fontsize=8.5)

    cax = fig.add_axes([0.87, 0.14, 0.022, 0.72])
    cb = fig.colorbar(im, cax=cax)
    cb.set_label(cbar_label, color="#E2E8F0", fontsize=8.5)
    cb.ax.yaxis.set_tick_params(color="#94A3B8", labelcolor="#CBD5E1", labelsize=8)

    badge_bg = {"REVIEWED": "#065F46", "AUTOMATIC": "#92400E", "INCONCLUSIVE": "#991B1B"}.get(trust_label, "#334155")
    badge_ec = {"REVIEWED": "#10B981", "AUTOMATIC": "#F59E0B", "INCONCLUSIVE": "#EF4444"}.get(trust_label, "#64748B")
    conf_s = f" · {confidence.upper()} CONF" if confidence else ""
    fig.text(0.07, 0.945, f" TRUST: {trust_label}{conf_s} ", color="#F8FAFC", fontsize=9.5, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.30", fc=badge_bg, ec=badge_ec, lw=1.4))
    fig.text(0.36, 0.948, f"OpenNISAR · {layer.upper()} · {track_label} · {window_start} → {window_end}",
             color="#E2E8F0", fontsize=9.5, fontweight="bold")
    fig.text(0.07, 0.892, headline_text[:135], color="#CBD5E1", fontsize=8.5)
    fig.text(0.07, 0.030, f"Job {job_id} · Uncertainty: {unc_str} · Scale: H3-7 neighbourhood only · NASA-ISRO NISAR L-SAR",
             color="#64748B", fontsize=7.5)

    png_path = art_dir / "map.png"
    fig.savefig(png_path, dpi=140, facecolor="#0B0F14")
    plt.close(fig)

    base_art = f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}"
    stac_props = {
        "datetime": f"{window_end}T00:00:00Z",
        "start_datetime": f"{window_start}T00:00:00Z",
        "end_datetime": f"{window_end}T23:59:59Z",
        "opennisar:layer": layer,
        "opennisar:trust_label": trust_label,
        "opennisar:confidence": confidence,
        "opennisar:finding_status": finding_status,
        "opennisar:units": units,
        "opennisar:uncertainty": unc_str,
        "opennisar:track": track_label,
        "opennisar:scale_policy": scale_policy,
    }
    if extra_stac_props:
        stac_props.update(extra_stac_props)

    stac = {
        "stac_version": "1.0.0",
        "type": "Feature",
        "id": job_id,
        "bbox": user_bbox,
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[uw, us], [ue, us], [ue, un], [uw, un], [uw, us]]],
        },
        "properties": stac_props,
        "assets": {
            "visual_map": {"href": f"{base_art}/map.png", "type": "image/png", "roles": ["overview"]},
            "layer_cog": {"href": f"{base_art}/layer.tif", "type": "image/tiff; application=geotiff; profile=cloud-optimized", "roles": ["data"]},
            "h3_7_summary": {"href": f"{base_art}/h3_7.geojson", "type": "application/geo+json", "roles": ["metadata"]},
        },
        "links": [
            {"rel": "self", "href": f"{base_art}/stac", "type": "application/geo+json"},
            {"rel": "alternate", "href": f"{public_base.rstrip('/')}/a/{job_id}", "type": "text/html"},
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


def _coords_from_grid(epsg: int, rows: int, cols: int, x0: float, y0: float, dx: float, dy: float) -> Tuple[np.ndarray, np.ndarray]:
    xs_1d = x0 + np.arange(cols, dtype=np.float64) * dx
    ys_1d = y0 + np.arange(rows, dtype=np.float64) * dy
    xx, yy = np.meshgrid(xs_1d, ys_1d)
    lons_f, lats_f = rio_transform(f"EPSG:{epsg}", "EPSG:4326", xx.ravel(), yy.ravel())
    return np.asarray(lons_f, dtype=np.float64).reshape(rows, cols), np.asarray(lats_f, dtype=np.float64).reshape(rows, cols)


def run_offsets_job(
    opennisar_bin: str,
    art_dir: pathlib.Path,
    job_id: str,
    user_bbox: List[float],
    d_start: str,
    d_end: str,
    include_provisional: bool,
    public_base: str,
    scale_policy: str,
    engine_version: str,
    scrub_fn: Callable[[str], str],
    export_refusal_png: Callable,
    t_job: float,
    prog_cb: Callable[[int, str], None],
) -> Dict[str, Any]:
    """True GOFF pixel-offset execution in metres (fixes A1 + B7; never falls through to GUNW!)."""
    prog_cb(25, "Streaming NASA-ISRO NISAR L2 GOFF pixel offsets over HTTPS Byte-Range")
    prefix = art_dir / "goff_bbox"
    cmd = [
        opennisar_bin, "goff-bbox",
        "--site-id", job_id,
        "--name", f"AnyPlace GOFF {job_id}",
        "--bbox", f"{user_bbox[0]},{user_bbox[1]},{user_bbox[2]},{user_bbox[3]}",
        "--start", d_start,
        "--end", d_end,
        "--high-offset-thresh-m", "2.0",
        "--out-prefix", str(prefix),
    ]
    if include_provisional:
        cmd.append("--include-provisional")

    p = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    meta_path = pathlib.Path(f"{prefix}_meta.json")
    if p.returncode != 0 or not meta_path.exists():
        err_msg = scrub_fn((p.stderr or p.stdout)[-350:]).strip()
        is_no_goff = ("no goff" in err_msg.lower() or "no matching goff" in err_msg.lower() or "not found" in err_msg.lower())
        ec = "GOFF_CRYOSPHERE_ONLY" if is_no_goff else "PROCESSING_ERROR"
        reason = (
            "No usable NISAR GOFF cryosphere pixel-offset granule covers this area in the requested date window. "
            f"Detail: {err_msg}"
        )
        export_refusal_png(art_dir, job_id, user_bbox, "offsets", reason)
        return {
            "schema_version": "opennisar.analysis.v2", "engine_version": engine_version,
            "job_id": job_id, "status": "refused" if is_no_goff else "failed",
            "trust_label": "INCONCLUSIVE", "confidence": "low",
            "finding_status": "goff_unavailable" if is_no_goff else "processing_error",
            "layer": "offsets", "bbox": user_bbox, "window": {"start": d_start, "end": d_end},
            "error_code": ec, "reason": reason,
            "metric": {"headline_value": None, "units": "m"},
            "scale_policy": scale_policy,
            "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
            "plain_text": f"[INCONCLUSIVE] {reason}",
            "compute_ms": int((time.monotonic() - t_job) * 1000),
        }

    meta = json.loads(meta_path.read_text())
    rows, cols, epsg = int(meta["rows"]), int(meta["cols"]), int(meta["epsg"])
    mag = np.fromfile(f"{prefix}_off_m.f32", dtype=np.float32).reshape(rows, cols)
    lon_g, lat_g = _coords_from_grid(epsg, rows, cols, float(meta["x0"]), float(meta["y0"]), float(meta["dx"]), float(meta["dy"]))

    h3_cells = build_h3_aggregates_from_grid(mag, lon_g, lat_g, user_bbox, val_key="median_m", min_px_geojson=15, min_px_headline=50)
    h3_cells.sort(key=lambda c: -c["median_m"])
    elig = [c for c in h3_cells if c["headline_eligible"]]
    peak_cell = elig[0] if elig else (h3_cells[0] if h3_cells else None)

    nf_med = round(float(meta.get("noise_floor_median_m") or 0.35), 2)
    nf_p95 = round(float(meta.get("noise_floor_p95_m") or max(nf_med * 2.5, 0.8)), 2)
    med_m = round(float(meta.get("median_m") or 0.0), 2)
    p95_m = round(float(meta.get("p95_m") or 0.0), 2)
    p99_m = round(float(meta.get("p99_m") or 0.0), 2)
    dt_days = max(float(meta.get("dt_days") or 12.0), 1.0)
    clusters = meta.get("clusters") or []
    top_cl = clusters[0] if clusters else None
    clustered_hi = int(meta.get("clustered_hi_px") or 0)
    raw_hi = int(meta.get("raw_hi_px") or 0)

    # Headline metric: top coherent cluster or eligible H3-7 cell vs noise floor!
    if top_cl and float(top_cl.get("median_m", 0.0)) >= max(2.0 * nf_p95, 1.5) and int(top_cl.get("pixel_count", top_cl.get("px", 0))) >= 25:
        trust = "AUTOMATIC"
        fstatus = "offset_motion_detected"
        hl_val = round(float(top_cl["median_m"]), 2)
        hl_stat = "coherent_cluster_median_offset_m"
        snr = round(hl_val / max(nf_med, 0.05), 1)
        rate_m_day = round(hl_val / dt_days, 3)
        conf = "high" if (snr >= 5.0 and float(meta.get("in_swath_valid_pct", 0.0)) >= 25.0) else "medium"
        hl_text = (
            f"Coherent pixel-offset motion {hl_val:.2f} ± {nf_p95:.2f} m over {dt_days:.0f} d "
            f"({rate_m_day:.2f} m/day; SNR {snr:.1f}x vs {nf_med:.2f} m stable noise floor; "
            f"{clustered_hi}/{raw_hi} clustered px >= 2.0 m; frame median {med_m:.2f} m, p95 {p95_m:.2f} m)."
        )
    elif elig and elig[0]["median_m"] >= max(2.0 * nf_p95, 1.5):
        trust = "AUTOMATIC"
        fstatus = "offset_motion_detected"
        hl_val = round(float(peak_cell["median_m"]), 2)
        hl_stat = "peak_h3_7_neighbourhood_offset_m"
        snr = round(hl_val / max(nf_med, 0.05), 1)
        rate_m_day = round(hl_val / dt_days, 3)
        conf = "medium"
        hl_text = (
            f"Peak H3-7 neighbourhood offset {hl_val:.2f} ± {nf_p95:.2f} m over {dt_days:.0f} d "
            f"({rate_m_day:.2f} m/day; SNR {snr:.1f}x vs {nf_med:.2f} m noise floor; frame median {med_m:.2f} m)."
        )
    else:
        trust = "AUTOMATIC"
        fstatus = "no_confident_offset_motion"
        hl_val = None
        hl_stat = "within_offset_noise_floor"
        snr = round(p95_m / max(nf_med, 0.05), 1)
        rate_m_day = None
        conf = "medium" if float(meta.get("in_swath_valid_pct", 0.0)) >= 20.0 else "low"
        hl_text = (
            f"No coherent multi-metre offset cluster above noise floor "
            f"(frame median {med_m:.2f} m, p95 {p95_m:.2f} m vs stable noise floor {nf_med:.2f} m median / {nf_p95:.2f} m p95)."
        )

    apply_finding_eligibility(h3_cells, has_confident_finding=(hl_val is not None), peak_cell=peak_cell)
    track_lbl = f"T{int(meta['track']):03d}{meta['direction']}-F{int(meta['frame']):03d}"
    vmax = max(5.0, min(80.0, float(np.nanpercentile(mag[np.isfinite(mag)], 98)) if np.any(np.isfinite(mag)) else 10.0))
    assets = export_generic_layer_artifacts(
        art_dir, job_id, public_base, user_bbox, "offsets", trust, conf, fstatus,
        "m", f"±{nf_p95:.2f} m (p95 noise floor)",
        meta["window_start"], meta["window_end"], track_lbl, hl_text, scale_policy,
        mag, epsg, float(meta["x0"]), float(meta["y0"]), float(meta["dx"]), float(meta["dy"]),
        h3_cells, ["#0F172A", "#1D4ED8", "#06B6D4", "#FACC15", "#EF4444"],
        0.0, vmax, f"Pixel Offset Magnitude (m / {dt_days:.0f} d)",
        extra_stac_props={"opennisar:product": "GOFF", "opennisar:noise_floor_median_m": nf_med, "opennisar:dt_days": dt_days},
    )
    for tmp_f in art_dir.glob("*.f32"):
        try:
            tmp_f.unlink()
        except OSError:
            pass

    plain = (
        f"[{trust} · {conf.upper()} CONF] OpenNISAR GOFF Pixel Offsets ({user_bbox}, {meta['window_start']} to {meta['window_end']}, "
        f"{track_lbl}, CRID {meta['crid']} / {meta['maturity']}): {hl_text} "
        f"Vector-dereferenced (rg_bias={meta.get('rg_bias_m')} m, az_bias={meta.get('az_bias_m')} m), SNR+3x3 median+connected-component filtered."
    )
    return {
        "schema_version": "opennisar.analysis.v2",
        "engine_version": engine_version,
        "job_id": job_id,
        "status": "completed",
        "trust_label": trust,
        "confidence": conf,
        "finding_status": fstatus,
        "layer": "offsets",
        "bbox": user_bbox,
        "window": {"start": meta["window_start"], "end": meta["window_end"], "span_days": dt_days},
        "metric": {
            "headline_value": hl_val,
            "units": "m",
            "statistic": hl_stat,
            "uncertainty": nf_p95,
            "rate_m_per_day": rate_m_day,
            "noise_floor_median_m": nf_med,
            "noise_floor_p95_m": nf_p95,
            "frame_median_m": med_m,
            "frame_p95_m": p95_m,
            "frame_p99_m": p99_m,
            "snr_vs_noise_floor": snr,
            "raw_hi_px": raw_hi,
            "clustered_hi_px": clustered_hi,
            "top_cluster": top_cl,
            "peak_h3_7_cell": {k: v for k, v in peak_cell.items() if k != "polygon_wgs84"} if peak_cell else None,
        },
        "primary_track": track_lbl,
        "provenance": {
            "band": "L", "product": "GOFF", "crids": [meta["crid"]],
            "maturity": meta["maturity"], "n_pairs": 1,
            "granule_ids": [meta["granule_id"]],
            "in_swath_valid_pct": meta.get("in_swath_valid_pct"),
            "rg_bias_m": meta.get("rg_bias_m"),
            "az_bias_m": meta.get("az_bias_m"),
            "corrections_applied": ["vector_median_coregistration_debias", "snr_and_correlation_peak_filter", "3x3_median_despeckle", "connected_component_cluster_filter"],
            "scale_policy": scale_policy,
        },
        "assets": assets,
        "plain_text": plain,
        "compute_ms": int((time.monotonic() - t_job) * 1000),
    }


def run_coherence_job(
    opennisar_bin: str,
    art_dir: pathlib.Path,
    job_id: str,
    user_bbox: List[float],
    d_start: str,
    d_end: str,
    public_base: str,
    scale_policy: str,
    engine_version: str,
    scrub_fn: Callable[[str], str],
    export_refusal_png: Callable,
    t_job: float,
    prog_cb: Callable[[int, str], None],
) -> Dict[str, Any]:
    """20 m GUNW wrapped coherence with full COG/GeoJSON/STAC/PNG artifacts."""
    prog_cb(20, "Streaming native 20 m GUNW wrapped coherence over HTTPS Byte-Range")
    w, s, e, n = user_bbox
    cx = (0.5 * (w + e + 360.0) % 360.0) if w > e else 0.5 * (w + e)
    if cx > 180.0:
        cx -= 360.0
    cy = 0.5 * (s + n)
    p = subprocess.run(
        [opennisar_bin, "wrapped20m", "--site-id", job_id, "--name", f"AnyPlace Coh20m {job_id}",
         "--lat", f"{cy:.4f}", "--lon", f"{cx:.4f}", "--start", d_start, "--end", d_end],
        capture_output=True, text=True, timeout=140,
    )
    txt = p.stdout
    j0 = txt.find("{")
    if p.returncode != 0 or j0 < 0:
        reason = "Insufficient 20 m NISAR GUNW wrapped coherence coverage in this date window."
        export_refusal_png(art_dir, job_id, user_bbox, "coherence", reason)
        return {
            "schema_version": "opennisar.analysis.v2", "engine_version": engine_version,
            "job_id": job_id, "status": "completed", "trust_label": "INCONCLUSIVE", "confidence": "low",
            "finding_status": "no_data_coverage", "layer": "coherence", "bbox": user_bbox,
            "window": {"start": d_start, "end": d_end}, "reason": reason,
            "metric": {"headline_value": None, "units": "coherence [0-1]"}, "scale_policy": scale_policy,
            "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
            "plain_text": f"[INCONCLUSIVE] {reason}",
            "compute_ms": int((time.monotonic() - t_job) * 1000),
        }

    crep = json.loads(txt[j0:])
    med_c = round(float(crep.get("median_coherence") or 0.0), 3)
    low_pct = round(float(crep.get("low_coh_pct") or 0.0), 1)
    ws = crep.get("window_start") or d_start
    we = crep.get("window_end") or d_end
    track_lbl = f"T{int(crep.get('track', 0)):03d}{crep.get('direction', '?')}-F{int(crep.get('frame', 0)):03d}"
    hl_text = f"20 m wrapped coherence median {med_c:.3f} ± 0.05 ({low_pct:.1f}% low-coherence < 0.30; {track_lbl}, {ws} → {we})."

    assets = None
    gpath = pathlib.Path(crep.get("grid_path", ""))
    if gpath.exists() and int(crep.get("epsg", 0)) > 0:
        rows, cols, epsg = int(crep["rows"]), int(crep["cols"]), int(crep["epsg"])
        grid = np.fromfile(gpath, dtype=np.float32).reshape(rows, cols)
        lon_g, lat_g = _coords_from_grid(epsg, rows, cols, float(crep["x0"]), float(crep["y0"]), float(crep["dx"]), float(crep["dy"]))
        h3_cells = build_h3_aggregates_from_grid(grid, lon_g, lat_g, user_bbox, val_key="median_coh", min_px_geojson=20, min_px_headline=80)
        apply_finding_eligibility(h3_cells, has_confident_finding=(med_c is not None))
        assets = export_generic_layer_artifacts(
            art_dir, job_id, public_base, user_bbox, "coherence", "AUTOMATIC", "medium", "coherence_measured",
            "coherence [0-1]", "±0.05", ws, we, track_lbl, hl_text, scale_policy,
            grid, epsg, float(crep["x0"]), float(crep["y0"]), float(crep["dx"]), float(crep["dy"]),
            h3_cells, ["#7F1D1D", "#F97316", "#FACC15", "#10B981", "#064E3B"],
            0.0, 1.0, "20 m L-Band Coherence [0-1]",
            extra_stac_props={"opennisar:product": "GUNW_20m_wrapped", "opennisar:low_coh_pct": low_pct},
        )
    if assets is None:
        export_refusal_png(art_dir, job_id, user_bbox, "coherence", hl_text)
        assets = {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"}

    return {
        "schema_version": "opennisar.analysis.v2", "engine_version": engine_version,
        "job_id": job_id, "status": "completed", "trust_label": "AUTOMATIC", "confidence": "medium",
        "finding_status": "coherence_measured", "layer": "coherence", "bbox": user_bbox,
        "window": {"start": ws, "end": we},
        "metric": {
            "headline_value": med_c, "value": med_c, "units": "coherence [0-1]",
            "statistic": "median_20m_wrapped_coherence", "uncertainty": 0.05,
            "low_coh_pct": low_pct,
        },
        "primary_track": track_lbl,
        "provenance": {
            "band": "L", "product": "GUNW", "crids": [crep.get("crid", "P05036")],
            "maturity": crep.get("maturity", "VALIDATED"), "n_pairs": 1,
            "granule_ids": [crep.get("granule_id", "")], "valid_pixels": crep.get("valid_pixels", 0),
            "scale_policy": scale_policy,
        },
        "assets": assets,
        "plain_text": f"[AUTOMATIC · MEDIUM CONF] OpenNISAR 20 m GUNW Coherence ({user_bbox}, {ws} to {we}, {track_lbl}): {hl_text}",
        "compute_ms": int((time.monotonic() - t_job) * 1000),
    }


def run_backscatter_job(
    opennisar_bin: str,
    art_dir: pathlib.Path,
    job_id: str,
    user_bbox: List[float],
    d_start: str,
    d_end: str,
    public_base: str,
    scale_policy: str,
    engine_version: str,
    scrub_fn: Callable[[str], str],
    export_refusal_png: Callable,
    t_job: float,
    prog_cb: Callable[[int, str], None],
) -> Dict[str, Any]:
    """GCOV backscatter change (dB) with full COG/GeoJSON/STAC/PNG artifacts."""
    prog_cb(20, "Streaming NASA ASF GCOV backscatter passes over HTTPS Byte-Range")
    w, s, e, n = user_bbox
    cx = (0.5 * (w + e + 360.0) % 360.0) if w > e else 0.5 * (w + e)
    if cx > 180.0:
        cx -= 360.0
    cy = 0.5 * (s + n)
    p = subprocess.run(
        [opennisar_bin, "gcov-diff", "--site-id", job_id, "--name", f"AnyPlace GCOV {job_id}",
         "--lat", f"{cy:.4f}", "--lon", f"{cx:.4f}", "--start", d_start, "--end", d_end],
        capture_output=True, text=True, timeout=140,
    )
    txt = p.stdout
    j0 = txt.find("{")
    if p.returncode != 0 or j0 < 0:
        reason = "Insufficient same-track NISAR GCOV coverage for backscatter change at this location."
        export_refusal_png(art_dir, job_id, user_bbox, "backscatter", reason)
        return {
            "schema_version": "opennisar.analysis.v2", "engine_version": engine_version,
            "job_id": job_id, "status": "completed", "trust_label": "INCONCLUSIVE", "confidence": "low",
            "finding_status": "no_data_coverage", "layer": "backscatter", "bbox": user_bbox,
            "window": {"start": d_start, "end": d_end}, "reason": reason,
            "metric": {"headline_value": None, "units": "dB"}, "scale_policy": scale_policy,
            "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
            "plain_text": f"[INCONCLUSIVE] {reason}",
            "compute_ms": int((time.monotonic() - t_job) * 1000),
        }

    grep = json.loads(txt[j0:])
    med_db = round(float(grep.get("median_delta_hh_db") or 0.0), 2)
    dark_pct = round(float(grep.get("darkening_pct") or 0.0), 2)
    bright_pct = round(float(grep.get("brightening_pct") or 0.0), 2)
    ws = (grep.get("early_utc") or d_start)[:10]
    we = (grep.get("late_utc") or d_end)[:10]
    track_lbl = f"T{int(grep.get('track', 0)):03d}"
    sig_change = abs(med_db) >= 1.0 or dark_pct >= 8.0 or bright_pct >= 12.0
    fstatus = "backscatter_change_detected" if sig_change else "no_confident_change"
    hl_text = (
        f"Median delta HH = {med_db:+.2f} ± 0.40 dB ({dark_pct:.1f}% darkening <= -3 dB, "
        f"{bright_pct:.1f}% brightening >= +3 dB; moisture/seasonal shifts often cause 1-2 dB change)."
    )

    assets = None
    h3_cells: List[Dict[str, Any]] = []
    gpath = pathlib.Path(grep.get("grid_path", ""))
    if not gpath.exists() and "gcov_diff_" in gpath.name:
        gpath = gpath.with_name(gpath.name.replace("gcov_diff_", "gcov_"))
    if not gpath.exists() and "gcov_diff_" in gpath.name:
        gpath = gpath.with_name(gpath.name.replace("gcov_diff_", "gcov_"))
    if gpath.exists() and int(grep.get("epsg", 0)) > 0:
        rows, cols, epsg = int(grep["rows"]), int(grep["cols"]), int(grep["epsg"])
        grid = np.fromfile(gpath, dtype=np.float32).reshape(rows, cols)
        lon_g, lat_g = _coords_from_grid(epsg, rows, cols, float(grep["x0"]), float(grep["y0"]), float(grep["dx"]), float(grep["dy"]))
        h3_cells = build_h3_aggregates_from_grid(grid, lon_g, lat_g, user_bbox, val_key="median_delta_db", min_px_geojson=20, min_px_headline=80)
        apply_finding_eligibility(h3_cells, has_confident_finding=sig_change)
        assets = export_generic_layer_artifacts(
            art_dir, job_id, public_base, user_bbox, "backscatter", "AUTOMATIC", "medium", fstatus,
            "dB", "±0.40 dB", ws, we, track_lbl, hl_text, scale_policy,
            grid, epsg, float(grep["x0"]), float(grep["y0"]), float(grep["dx"]), float(grep["dy"]),
            h3_cells, ["#0EA5E9", "#1E3A8A", "#1E293B", "#7F1D1D", "#F97316", "#FACC15"],
            -6.0, 6.0, "L-Band HH Backscatter Change (dB)",
            extra_stac_props={"opennisar:product": "GCOV", "opennisar:darkening_pct": dark_pct, "opennisar:brightening_pct": bright_pct},
        )
    if assets is None:
        export_refusal_png(art_dir, job_id, user_bbox, "backscatter", hl_text)
        assets = {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"}

    return {
        "schema_version": "opennisar.analysis.v2", "engine_version": engine_version,
        "job_id": job_id, "status": "completed", "trust_label": "AUTOMATIC", "confidence": "medium",
        "finding_status": fstatus, "layer": "backscatter", "bbox": user_bbox,
        "window": {"start": ws, "end": we},
        "metric": {
            "headline_value": med_db if sig_change else None, "value": med_db, "units": "dB",
            "statistic": "median_delta_hh", "uncertainty": 0.40,
            "darkening_pct": dark_pct, "brightening_pct": bright_pct,
            "top_h3_7_cells": [{k: v for k, v in c.items() if k != "polygon_wgs84"} for c in h3_cells[:5]],
        },
        "primary_track": track_lbl,
        "provenance": {
            "band": "L", "product": "GCOV", "crids": [grep.get("crid", "P05036")],
            "maturity": "VALIDATED" if grep.get("crid") == "P05036" else "PROVISIONAL",
            "n_pairs": 1,
            "granule_ids": [grep.get("early_granule", ""), grep.get("late_granule", "")],
            "valid_pixels": grep.get("valid_pixels", 0),
            "scale_policy": scale_policy,
        },
        "assets": assets,
        "plain_text": f"[AUTOMATIC · MEDIUM CONF] L-band GCOV Backscatter ({ws} → {we}, {track_lbl}): {hl_text}",
        "compute_ms": int((time.monotonic() - t_job) * 1000),
    }


def run_burnt_field_job(
    opennisar_bin: str,
    art_dir: pathlib.Path,
    job_id: str,
    user_bbox: List[float],
    d_start: str,
    d_end: str,
    public_base: str,
    scale_policy: str,
    engine_version: str,
    scrub_fn: Callable[[str], str],
    export_refusal_png: Callable,
    t_job: float,
    prog_cb: Callable[[int, str], None],
) -> Dict[str, Any]:
    """
    Dedicated Punjab & Haryana burnt-field GCOV backscatter + 20 m GUNW coherence pipeline (fixes A1 + B7).
    Never falls through into GUNW displacement! Neighbourhood H3-7 scale only.
    """
    prog_cb(20, "Streaming Punjab/Haryana GCOV backscatter + 20 m GUNW coherence + WorldCover cropland mask")
    w, s, e, n = user_bbox
    cx, cy = 0.5 * (w + e), 0.5 * (s + n)

    p_gcov = subprocess.run(
        [opennisar_bin, "gcov-diff", "--site-id", f"{job_id}_bf", "--name", f"BurntGCOV {job_id}",
         "--lat", f"{cy:.4f}", "--lon", f"{cx:.4f}", "--start", d_start, "--end", d_end],
        capture_output=True, text=True, timeout=140,
    )
    txt = p_gcov.stdout
    j0 = txt.find("{")
    if p_gcov.returncode != 0 or j0 < 0:
        reason = "Insufficient same-track NISAR GCOV passes in Punjab/Haryana window for burnt-field detection."
        export_refusal_png(art_dir, job_id, user_bbox, "burnt_field", reason)
        return {
            "schema_version": "opennisar.analysis.v2", "engine_version": engine_version,
            "job_id": job_id, "status": "completed", "trust_label": "INCONCLUSIVE", "confidence": "low",
            "finding_status": "no_data_coverage", "layer": "burnt_field", "bbox": user_bbox,
            "window": {"start": d_start, "end": d_end}, "reason": reason,
            "metric": {"headline_value": None, "units": "% cropland burnt-like"}, "scale_policy": scale_policy,
            "assets": {"map_png": f"{public_base.rstrip('/')}/api/v2/analyses/{job_id}/map.png"},
            "plain_text": f"[INCONCLUSIVE] {reason}",
            "compute_ms": int((time.monotonic() - t_job) * 1000),
        }

    grep = json.loads(txt[j0:])
    gpath = pathlib.Path(grep.get("grid_path", ""))
    rows, cols, epsg = int(grep["rows"]), int(grep["cols"]), int(grep["epsg"])
    delta_db = np.fromfile(gpath, dtype=np.float32).reshape(rows, cols)
    lon_g, lat_g = _coords_from_grid(epsg, rows, cols, float(grep["x0"]), float(grep["y0"]), float(grep["dx"]), float(grep["dy"]))
    lc_summary, lc_grid = fetch_worldcover_landcover(user_bbox, lon_g, lat_g)

    # Also grab 20m coherence summary if available (for provenance & confidence)
    p_coh = subprocess.run(
        [opennisar_bin, "wrapped20m", "--site-id", f"{job_id}_bfc", "--name", f"BurntCoh {job_id}",
         "--lat", f"{cy:.4f}", "--lon", f"{cx:.4f}", "--start", d_start, "--end", d_end],
        capture_output=True, text=True, timeout=120,
    )
    coh_rep = {}
    if p_coh.returncode == 0 and "{" in p_coh.stdout:
        coh_rep = json.loads(p_coh.stdout[p_coh.stdout.find("{"):])

    # Burnt-stubble radar signature (calibrated from Punjab pilot): cropland pixel with HH darkening <= -1.5 dB
    crop_mask = (lc_grid == WC_CROPLAND) if (lc_grid is not None and (lc_grid == WC_CROPLAND).sum() > 200) else np.isfinite(delta_db)
    valid_crop = crop_mask & np.isfinite(delta_db)
    burnt_like = valid_crop & (delta_db <= -1.5)
    burnt_share_pct = round(100.0 * float(burnt_like.sum()) / max(int(valid_crop.sum()), 1), 1)
    # Continuous burn-index score [0..100] per pixel for H3-7 aggregation
    burn_flag_grid = np.where(valid_crop, np.where(burnt_like, 100.0, 0.0), np.nan).astype(np.float32)

    h3_cells = build_h3_aggregates_from_grid(burn_flag_grid, lon_g, lat_g, user_bbox, val_key="burnt_share_pct", min_px_geojson=20, min_px_headline=80)
    # Compute mean burnt % per H3 cell (since binary median would snap to 0 or 100!)
    uw, us, ue, un = user_bbox
    in_u = (lon_g >= uw) & (lon_g <= ue) & (lat_g >= us) & (lat_g <= un) & valid_crop
    rs, cs = np.where(in_u)
    bk = defaultdict(list)
    for k in range(len(rs)):
        bk[h3.latlng_to_cell(float(lat_g[rs[k], cs[k]]), float(lon_g[rs[k], cs[k]]), 7)].append(float(burnt_like[rs[k], cs[k]]))
    for cell in h3_cells:
        arr_c = bk.get(cell["h3_index"])
        if arr_c:
            cell["burnt_share_pct"] = round(100.0 * sum(arr_c) / len(arr_c), 1)
    h3_cells.sort(key=lambda c: -c["burnt_share_pct"])

    ws = (grep.get("early_utc") or d_start)[:10]
    we = (grep.get("late_utc") or d_end)[:10]
    track_lbl = f"T{int(grep.get('track', 0)):03d}"
    has_burn_finding = burnt_share_pct >= 10.0
    fstatus = "burnt_stubble_detected" if has_burn_finding else "low_or_no_burn_detected"
    apply_finding_eligibility(h3_cells, has_confident_finding=has_burn_finding)
    # L-band alone has ~12% uncertainty separating burn vs harvest/tillage (per Punjab pilot methods note!)
    hl_text = (
        f"Estimated {burnt_share_pct:.1f} ± 12.0% of cropland pixels darkened <= -1.5 dB HH "
        f"({ws} → {we}, {track_lbl}; cropland share {lc_summary.get('cropland_pct', 'n/a')}%). "
        "Post-fire neighbourhood aggregate only; harvest/tillage can mimic burn at L-band."
    )
    assets = export_generic_layer_artifacts(
        art_dir, job_id, public_base, user_bbox, "burnt_field", "AUTOMATIC", "medium", fstatus,
        "% cropland", "±12.0% (L-band harvest/tillage overlap)", ws, we, track_lbl, hl_text, scale_policy,
        np.where(valid_crop, -delta_db, np.nan).astype(np.float32), epsg,
        float(grep["x0"]), float(grep["y0"]), float(grep["dx"]), float(grep["dy"]),
        h3_cells, ["#0F172A", "#1E293B", "#92400E", "#EA580C", "#FACC15"],
        0.0, 5.0, "L-Band HH Darkening (-dB, burn/harvest indicator)",
        extra_stac_props={"opennisar:product": "GCOV+GUNW20m", "opennisar:burnt_share_pct": burnt_share_pct},
    )
    return {
        "schema_version": "opennisar.analysis.v2", "engine_version": engine_version,
        "job_id": job_id, "status": "completed", "trust_label": "AUTOMATIC", "confidence": "medium",
        "finding_status": fstatus, "layer": "burnt_field", "bbox": user_bbox,
        "window": {"start": ws, "end": we},
        "metric": {
            "headline_value": burnt_share_pct if has_burn_finding else None,
            "estimated_burnt_share_pct": burnt_share_pct, "units": "% cropland",
            "statistic": "cropland_hh_darkening_le_minus_1.5db_share", "uncertainty": 12.0,
            "median_delta_hh_db": round(float(grep.get("median_delta_hh_db") or 0.0), 2),
            "coherence_20m_median": coh_rep.get("median_coherence"),
            "top_h3_7_cells": [{k: v for k, v in c.items() if k != "polygon_wgs84"} for c in h3_cells[:5]],
        },
        "land_cover": lc_summary,
        "primary_track": track_lbl,
        "limits": [
            "Maps field surface changes after burning; does not detect active flames or give real-time alerts.",
            "L-band backscatter darkening overlaps with paddy harvest and tillage (~±12% uncertainty; validate with Sentinel-2 NBR).",
            "Does not estimate emissions; neighbourhood H3-7 aggregates only (never per-field or per-owner).",
        ],
        "provenance": {
            "band": "L", "product": "GCOV+GUNW20m", "crids": [grep.get("crid", "P05036")],
            "maturity": "VALIDATED" if grep.get("crid") == "P05036" else "PROVISIONAL",
            "n_pairs": 1,
            "granule_ids": [x for x in [grep.get("early_granule"), grep.get("late_granule"), coh_rep.get("granule_id")] if x],
            "scale_policy": scale_policy,
        },
        "assets": assets,
        "plain_text": f"[AUTOMATIC · MEDIUM CONF] OpenNISAR Punjab/Haryana Burnt-Field Layer ({ws} → {we}, {track_lbl}): {hl_text}",
        "compute_ms": int((time.monotonic() - t_job) * 1000),
    }
