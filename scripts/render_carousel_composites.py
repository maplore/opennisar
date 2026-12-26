#!/usr/bin/env python3
"""
Render all 6 final 2160x1620 (4:3) Sentinel-2 L2A + NISAR radar carousel composites
strictly matching every bullet of the Addendum Render Spec:
- Commercial-safe AWS Open Data Sentinel-2 L2A true-colour (B04, B03, B02)
- 4:3 extent centered on AOI, >=1.2x AOI height, AOI ~62% width (conformal EPSG:3857 grid)
- 2160 x 1620 px PNG, ZERO title/legend/text baked in
- Backdrop grade: saturation ~0.8, brightness ~0.75, slight contrast lift
- Radar layer: nearest-neighbour resampling (crisp square pixels), 90% opacity with near-zero transparent (velocity)
  or post-filter thresholded clusters only (GOFF / Aravalli)
- AOI outline: 3.0 px at 2160 px width (= 1.5 px at 1080 px), colour #F6C445
- Target feature marked with small subtle ring/tick
- Full metadata manifest saved to /scratch/carousel/carousel_manifest.json
"""
import json
import math
import pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance
import rasterio
from rasterio.crs import CRS
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling, transform as warp_transform
from scipy.ndimage import label

OUT_DIR = pathlib.Path("/scratch/carousel")
OUT_DIR.mkdir(parents=True, exist_ok=True)
S2_META = json.loads(pathlib.Path("/scratch/s2_carousel_scenes.json").read_text())

W_OUT, H_OUT = 2160, 1620  # exact 4:3


def compute_43_mercator_extent(aoi_bbox: list[float]):
    """Compute exact 4:3 EPSG:3857 extent centered on AOI with >=1.2x AOI height & AOI ~62% width."""
    w, s, e, n = aoi_bbox
    xs, ys = warp_transform("EPSG:4326", "EPSG:3857", [w, e], [s, n])
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    aw, ah = x1 - x0, y1 - y0
    # Spec: 1.2x AOI height so AOI fills ~62% of width; also guarantee AOI fits inside with >=10% horizontal margin
    ch = max(1.2 * ah, (aw / 0.72) * (3.0 / 4.0))
    cw = ch * (4.0 / 3.0)
    # If AOI is narrower than 62%, keep 1.2*ah unless width ratio is far off
    if aw / cw > 0.76:
        cw = aw / 0.72
        ch = cw * (3.0 / 4.0)
    mx0, mx1 = cx - cw / 2.0, cx + cw / 2.0
    my0, my1 = cy - ch / 2.0, cy + ch / 2.0
    blon, blat = warp_transform("EPSG:3857", "EPSG:4326", [mx0, mx1], [my0, my1])
    backdrop_bbox = [round(blon[0], 5), round(blat[0], 5), round(blon[1], 5), round(blat[1], 5)]
    return (mx0, my0, mx1, my1), (x0, y0, x1, y1), backdrop_bbox


def fetch_s2_rgb(tiles: list[dict], merc_bounds: tuple[float, float, float, float]) -> Image.Image:
    mx0, my0, mx1, my1 = merc_bounds
    dst_tf = from_bounds(mx0, my0, mx1, my1, W_OUT, H_OUT)
    dst_crs = CRS.from_epsg(3857)
    rgb = np.zeros((3, H_OUT, W_OUT), dtype=np.float32)
    filled = np.zeros((H_OUT, W_OUT), dtype=bool)

    env = rasterio.Env(
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
        AWS_NO_SIGN_REQUEST="YES",
        GDAL_HTTP_MULTIRANGE="YES",
        GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES",
    )
    with env:
        for t in tiles:
            # Check if still missing pixels
            if np.all(filled):
                break
            tile_bands = []
            for bkey in ("red", "green", "blue"):
                url = t[bkey]
                buf = np.zeros((H_OUT, W_OUT), dtype=np.float32)
                with rasterio.open(f"/vsicurl/{url}") as src:
                    reproject(
                        source=rasterio.band(src, 1),
                        destination=buf,
                        src_transform=src.transform,
                        src_crs=src.crs,
                        dst_transform=dst_tf,
                        dst_crs=dst_crs,
                        src_nodata=0,
                        dst_nodata=0,
                        resampling=Resampling.bilinear,
                    )
                tile_bands.append(buf)
            valid = (tile_bands[0] > 0) & (tile_bands[1] > 0) & (tile_bands[2] > 0)
            take = valid & (~filled)
            for bi in range(3):
                rgb[bi, take] = tile_bands[bi][take]
            filled |= take

    # Detect Sentinel-2 PB 04.00+ (+1000 BOA offset) cleanly: PB 05.13 always adds 1000 DN
    fin_r = rgb[0][filled]
    p02 = float(np.percentile(fin_r, 2)) if fin_r.size > 100 else 1000.0
    offset = 1000.0 if p02 >= 950.0 else 0.0
    refl = np.clip((rgb - offset) / 10000.0, 0.0, 1.0)

    # Adaptive clean true-colour stretch (2%..99% per scene, preserving snow highlights without clipping terrain)
    all_v = refl[:, filled]
    hi = float(np.percentile(all_v, 99.0)) if all_v.size > 100 else 0.35
    lo = float(np.percentile(all_v, 1.0)) if all_v.size > 100 else 0.01
    hi = max(0.24, min(0.65, hi))
    norm = np.clip((refl - lo) / max(0.15, hi - lo), 0.0, 1.0)
    # Gamma lift (sRGB-like)
    srgb = np.power(norm, 1.0 / 2.0)
    img = Image.fromarray(np.clip(srgb.transpose(1, 2, 0) * 255.0, 0, 255).astype(np.uint8), mode="RGB")

    # Addendum spec backdrop grade: saturation ~0.8, brightness ~0.74, slight contrast lift
    img = ImageEnhance.Color(img).enhance(0.80)
    img = ImageEnhance.Contrast(img).enhance(1.12)
    img = ImageEnhance.Brightness(img).enhance(0.74)
    return img.convert("RGBA")


def warp_utm_to_merc(arr: np.ndarray, epsg: int, x0: float, y0: float, dx: float, dy: float, merc_bounds: tuple) -> np.ndarray:
    rows, cols = arr.shape
    west = min(x0, x0 + cols * dx); east = max(x0, x0 + cols * dx)
    south = min(y0, y0 + rows * dy); north = max(y0, y0 + rows * dy)
    src_arr = arr if dy < 0 else np.flipud(arr)
    src_tf = from_bounds(west, south, east, north, cols, rows)
    mx0, my0, mx1, my1 = merc_bounds
    dst_tf = from_bounds(mx0, my0, mx1, my1, W_OUT, H_OUT)
    dst = np.full((H_OUT, W_OUT), np.nan, dtype=np.float32)
    reproject(
        source=src_arr.astype(np.float32),
        destination=dst,
        src_transform=src_tf,
        src_crs=CRS.from_epsg(epsg),
        dst_transform=dst_tf,
        dst_crs=CRS.from_epsg(3857),
        src_nodata=np.nan,
        dst_nodata=np.nan,
        resampling=Resampling.nearest,  # Spec: nearest-neighbour so radar pixels stay square!
    )
    return dst


def colorize_velocity_rgba(arr: np.ndarray, vmax: float, deadzone_mm: float, max_alpha: float = 0.90, aoi_px_mask: np.ndarray | None = None) -> Image.Image:
    rgba = np.zeros((H_OUT, W_OUT, 4), dtype=np.uint8)
    valid = np.isfinite(arr)
    if aoi_px_mask is not None:
        valid &= aoi_px_mask
    abs_v = np.where(valid, np.abs(arr), 0.0)
    # Near-zero transparent (smooth ramp from deadzone_mm -> 1.8*deadzone_mm -> max_alpha=0.90)
    alpha = np.where(
        valid & (abs_v > deadzone_mm),
        np.clip((abs_v - deadzone_mm) / max(1.0, 0.9 * deadzone_mm), 0.28, 1.0) * max_alpha,
        0.0,
    )
    t = np.clip(abs_v / vmax, 0.0, 1.0)
    pos = arr >= 0
    # Crisp scientific diverging palette: warm vermilion-amber for uplift (+), cyan-cobalt for subsidence (-)
    r = np.where(pos, 232 + 23 * t, 20 + 48 * (1.0 - t))
    g = np.where(pos, 152 - 96 * t, 178 - 68 * t)
    b = np.where(pos, 70 - 34 * t, 245 + 10 * t)
    rgba[..., 0] = np.clip(r, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(g, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(b, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA")


def colorize_goff_rgba(arr: np.ndarray, thresh: float, vmax: float, aoi_px_mask: np.ndarray | None = None) -> Image.Image:
    rgba = np.zeros((H_OUT, W_OUT, 4), dtype=np.uint8)
    valid = np.isfinite(arr) & (arr >= thresh)
    if aoi_px_mask is not None:
        valid &= aoi_px_mask
    t = np.clip((np.where(valid, arr, thresh) - thresh) / max(0.5, vmax - thresh), 0.0, 1.0)
    rgba[..., 0] = np.clip(245 + 10 * t, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(78 + 158 * t, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(28 + 30 * (t ** 2), 0, 255).astype(np.uint8)
    rgba[..., 3] = np.where(valid, np.clip((0.72 + 0.22 * t) * 255.0, 0, 255), 0).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA")


def colorize_aravalli_rgba(c_mean: np.ndarray, thresh: float = 0.35, aoi_px_mask: np.ndarray | None = None) -> Image.Image:
    rgba = np.zeros((H_OUT, W_OUT, 4), dtype=np.uint8)
    valid = np.isfinite(c_mean) & (c_mean < thresh)
    if aoi_px_mask is not None:
        valid &= aoi_px_mask
    t = np.clip((thresh - np.where(valid, c_mean, thresh)) / 0.25, 0.0, 1.0)
    rgba[..., 0] = np.clip(244 + 11 * t, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(164 - 108 * t, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(40 - 20 * t, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.where(valid, np.clip((0.62 + 0.30 * t) * 255.0, 0, 255), 0).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA")


def ll_to_px(lon: float, lat: float, merc_bounds: tuple):
    mx0, my0, mx1, my1 = merc_bounds
    xs, ys = warp_transform("EPSG:4326", "EPSG:3857", [lon], [lat])
    px = (xs[0] - mx0) / (mx1 - mx0) * W_OUT
    py = (my1 - ys[0]) / (my1 - my0) * H_OUT
    return px, py


def draw_aoi_and_markers(base: Image.Image, aoi_merc: tuple, merc_bounds: tuple, markers: list[dict]):
    overlay = Image.new("RGBA", (W_OUT, H_OUT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    mx0, my0, mx1, my1 = merc_bounds
    ax0, ay0, ax1, ay1 = aoi_merc
    px0 = (ax0 - mx0) / (mx1 - mx0) * W_OUT
    px1 = (ax1 - mx0) / (mx1 - mx0) * W_OUT
    py0 = (my1 - ay1) / (my1 - my0) * H_OUT
    py1 = (my1 - ay0) / (my1 - my0) * H_OUT
    # Spec: AOI outline 1.5 px at 1080 px width = 3 px at 2160 px width, colour #F6C445
    draw.rectangle([px0, py0, px1, py1], outline=(246, 196, 69, 255), width=3)

    for mk in markers:
        if mk["kind"] == "ring":
            cx, cy = ll_to_px(mk["lon"], mk["lat"], merc_bounds)
            r = mk.get("radius_px", 24)
            # Subtle dark outer halo + crisp bright ring (NO text!)
            draw.ellipse([cx - r - 2, cy - r - 2, cx + r + 2, cy + r + 2], outline=(10, 14, 22, 190), width=5)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, 245), width=3)
            draw.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=(246, 196, 69, 255))
        elif mk["kind"] == "box":
            bx0, by1 = ll_to_px(mk["bbox"][0], mk["bbox"][1], merc_bounds)
            bx1, by0 = ll_to_px(mk["bbox"][2], mk["bbox"][3], merc_bounds)
            draw.rectangle([bx0 - 2, by0 - 2, bx1 + 2, by1 + 2], outline=(10, 14, 22, 180), width=5)
            draw.rectangle([bx0, by0, bx1, by1], outline=(255, 255, 255, 245), width=3)
        elif mk["kind"] == "line":
            pts = [ll_to_px(lo, la, merc_bounds) for lo, la in mk["coords"]]
            draw.line(pts, fill=(10, 14, 22, 180), width=7)
            draw.line(pts, fill=(255, 255, 255, 240), width=3)
    return Image.alpha_composite(base, overlay)


def make_aoi_pixel_mask(aoi_merc: tuple, merc_bounds: tuple) -> np.ndarray:
    mx0, my0, mx1, my1 = merc_bounds
    ax0, ay0, ax1, ay1 = aoi_merc
    px0 = max(0, int(round((ax0 - mx0) / (mx1 - mx0) * W_OUT)))
    px1 = min(W_OUT, int(round((ax1 - mx0) / (mx1 - mx0) * W_OUT)))
    py0 = max(0, int(round((my1 - ay1) / (my1 - my0) * H_OUT)))
    py1 = min(H_OUT, int(round((my1 - ay0) / (my1 - my0) * H_OUT)))
    m = np.zeros((H_OUT, W_OUT), dtype=bool)
    m[py0:py1, px0:px1] = True
    return m


manifest = {}

def run_slide(sid: str, aoi_bbox: list[float], radar_rgba_fn, markers: list[dict], meta_extra: dict):
    print(f"Rendering 2160x1620 carousel slide: {sid} ...")
    s2 = S2_META[sid]
    merc_bounds, aoi_merc, backdrop_bbox = compute_43_mercator_extent(aoi_bbox)
    base = fetch_s2_rgb(s2["tiles"], merc_bounds)
    aoi_mask = make_aoi_pixel_mask(aoi_merc, merc_bounds)
    radar_img = radar_rgba_fn(merc_bounds, aoi_mask)
    comp = Image.alpha_composite(base, radar_img)
    comp = draw_aoi_and_markers(comp, aoi_merc, merc_bounds, markers)
    out_path = OUT_DIR / f"slide_{sid}_2160x1620.png"
    comp.convert("RGB").save(out_path, optimize=True)
    aw_frac = (aoi_merc[2] - aoi_merc[0]) / (merc_bounds[2] - merc_bounds[0])
    ah_frac = (aoi_merc[3] - aoi_merc[1]) / (merc_bounds[3] - merc_bounds[1])
    rec = {
        "aoi_id": sid,
        "png_path": f"/assets/carousel/slide_{sid}_2160x1620.png",
        "png_url": f"https://opennisar.org/assets/carousel/slide_{sid}_2160x1620.png",
        "size_px": [W_OUT, H_OUT],
        "aoi_bbox": aoi_bbox,
        "backdrop_bbox": backdrop_bbox,
        "aoi_width_fraction": round(aw_frac, 3),
        "aoi_height_fraction": round(ah_frac, 3),
        "sentinel2_product_ids": [t["product_uri"] for t in s2["tiles"]],
        "sentinel2_dates": sorted(list(set(t["date"] for t in s2["tiles"]))),
        "sentinel2_credit": "Contains modified Copernicus Sentinel data 2026",
        **meta_extra,
    }
    manifest[sid] = rec
    print(f"  -> saved {out_path.name} ({out_path.stat().st_size//1024} KB) | AOI fills {aw_frac*100:.1f}% W x {ah_frac*100:.1f}% H")


import sys
ONLY = set(sys.argv[1:])
_orig_run = run_slide
def run_slide(sid, *a, **kw):
    if ONLY and sid not in ONLY: return
    _orig_run(sid, *a, **kw)
if ONLY and (OUT_DIR / "carousel_manifest.json").exists():
    manifest.update(json.loads((OUT_DIR / "carousel_manifest.json").read_text()))
# 1. CAMPI FLEGREI (180d T043A, Rione Terra ring)
def radar_cf(mb, am):
    m = json.loads(pathlib.Path("/scratch/stacks/cf_t043a_6m_meta.json").read_text())
    arr = np.fromfile("/scratch/stacks/cf_t043a_6m_vel_hico.f32", dtype=np.float32).reshape(m["rows"], m["cols"])
    w = warp_utm_to_merc(arr, m["epsg"], m["x0"], m["y0"], m["dx"], m["dy"], mb)
    return colorize_velocity_rgba(w, vmax=150.0, deadzone_mm=22.0, max_alpha=0.90, aoi_px_mask=am)

run_slide(
    "campi_flegrei_it", [14.01, 40.76, 14.28, 40.94], radar_cf,
    [{"kind": "ring", "lat": 40.821, "lon": 14.121, "radius_px": 26}],
    {
        "headline_number": "+124.8 ± 16.8 mm/yr",
        "plain_language_label": "Rione Terra ground uplift (180-day T043A stack, INGV authority)",
        "nisar_pair_dates": "2026-06-17 to 2026-12-14 (13 pairs, T043A-F022, P05023+P05036)",
        "color_scale_limits": "-150 to +150 mm/yr LOS (|v| < 22 mm/yr transparent)",
        "feature_marked": "Rione Terra (40.821 N, 14.121 E)",
    },
)

# 2. RASUWA / BHOTE KOSHI (Expanded Hindcast 01, NRSC source zone box + ring)
def radar_bk(mb, am):
    d = np.load("/scratch/bhote_koshi_deref_20260726_0819.npz")
    mag, xs, ys = d["mag"], d["xs"], d["ys"]
    lbl, nc = label(np.isfinite(mag) & (mag >= 3.0))
    k3 = np.zeros_like(mag, dtype=bool)
    for cid in range(1, nc + 1):
        cm = (lbl == cid)
        if np.sum(cm) >= 9: k3 |= cm
    clean = np.where(k3, mag, np.nan).astype(np.float32)
    w = warp_utm_to_merc(clean, 32645, float(xs[0]), float(ys[0]), float(xs[1]-xs[0]), float(ys[1]-ys[0]), mb)
    return colorize_goff_rgba(w, thresh=3.0, vmax=8.0, aoi_px_mask=am)

run_slide(
    "bhote_koshi_2026", [85.30, 28.20, 85.62, 28.38], radar_bk,
    [
        {"kind": "box", "bbox": [85.514, 28.275, 85.544, 28.303]},
        {"kind": "ring", "lat": 28.2887, "lon": 85.5282, "radius_px": 20},
    ],
    {
        "headline_number": "4.97 m median (0.57 km²)",
        "plain_language_label": "Post-event hindcast: pre-collapse hanging-glacier cluster north of Langtang Lirung (55.6× noise floor)",
        "nisar_pair_dates": "2026-07-26 to 2026-08-19 (24-day T098A-F016 GOFF, P05023; part of Jun 20–Aug 31 series)",
        "color_scale_limits": "3.0 to 8.0 m clustered offset only (4-connected >=9 px, bedrock noise floor 0.09 m)",
        "feature_marked": "NRSC collapse source polygon (28.275–28.303 N, 85.514–85.544 E; center 28.2887 N, 85.5282 E)",
    },
)

# 3. SAN JOAQUIN VALLEY (348d T034A, Friant-Kern Canal trace + Porterville S ring + Corcoran ring)
def radar_sjv(mb, am):
    m = json.loads(pathlib.Path("/scratch/stacks/sjv_1yr_broad_meta.json").read_text())
    arr = np.fromfile("/scratch/stacks/sjv_1yr_broad_vel_hico.f32", dtype=np.float32).reshape(m["rows"], m["cols"])
    w = warp_utm_to_merc(arr, m["epsg"], m["x0"], m["y0"], m["dx"], m["dy"], mb)
    return colorize_velocity_rgba(w, vmax=180.0, deadzone_mm=24.0, max_alpha=0.90, aoi_px_mask=am)

run_slide(
    "san_joaquin_ca", [-119.72, 35.80, -118.88, 36.24], radar_sjv,
    [
        {"kind": "line", "coords": [(-119.075, 36.16), (-119.040, 36.06), (-119.042, 35.99), (-119.038, 35.94), (-119.055, 35.87), (-119.070, 35.82)]},
        {"kind": "ring", "lat": 35.995, "lon": -119.042, "radius_px": 24},
    ],
    {
        "headline_number": "-103.0 ± 19.1 mm/yr",
        "plain_language_label": "Friant-Kern Canal subsidence in Tule Subbasin (348-day coherence-masked stack; Corcoran urban -23.9 mm/yr)",
        "nisar_pair_dates": "2025-11-24 to 2026-12-13 (27 pairs, T034A-F020, P05023+P05036)",
        "color_scale_limits": "-180 to +180 mm/yr LOS (coh >= 0.45; |v| < 24 mm/yr transparent)",
        "feature_marked": "Friant-Kern Canal Tule Subbasin stretch & Porterville S sag (35.995 N, -119.042 W)",
    },
)

# 4. ARAVALLI BELT (6-pair dry-season calibrated 20m coherence, Nuh/Tauru & Bhiwadi/Alwar quarry rings)
def radar_aravalli(mb, am):
    da = np.load("/scratch/aravalli_ridge_calibrated.npz")
    cm = np.where(da["ridge_mask"].astype(bool), da["c_mean"], np.nan).astype(np.float32)
    xs, ys = da["xs"], da["ys"]
    w = warp_utm_to_merc(cm, 32643, float(xs[0]), float(ys[0]), float(xs[1]-xs[0]), float(ys[1]-ys[0]), mb)
    return colorize_aravalli_rgba(w, thresh=0.35, aoi_px_mask=am)

run_slide(
    "aravalli_hr_rj", [76.72, 27.98, 77.28, 28.42], radar_aravalli,
    [
        {"kind": "ring", "lat": 28.18, "lon": 76.995, "radius_px": 26},
        {"kind": "ring", "lat": 28.10, "lon": 76.85, "radius_px": 26},
    ],
    {
        "headline_number": "32.3–39.0% disturbed",
        "plain_language_label": "Active Aravalli quarry belts vs 3.2–4.6% on intact Mangar Bani / Damdama ridges (20 m coherence)",
        "nisar_pair_dates": "2026-10-07 to 2026-12-18 (6 dry-season pairs, T106D-F074, Validated P05036)",
        "color_scale_limits": "Mean 20 m coherence < 0.35 on Aravalli hills (elev >= 255 m or slope >= 2.5 deg); >= 0.35 transparent",
        "feature_marked": "Nuh/Tauru (28.18 N, 77.00 E) & Bhiwadi/Alwar (28.10 N, 76.85 E) positive-control quarry zones",
    },
)

# 5. DELHI NCR (360d gap-free T156A, Kapashera ring)
def radar_delhi(mb, am):
    m = json.loads(pathlib.Path("/scratch/stacks/delhi_t156a_1yr_meta.json").read_text())
    arr = np.fromfile("/scratch/stacks/delhi_t156a_1yr_vel_hico.f32", dtype=np.float32).reshape(m["rows"], m["cols"])
    w = warp_utm_to_merc(arr, m["epsg"], m["x0"], m["y0"], m["dx"], m["dy"], mb)
    return colorize_velocity_rgba(w, vmax=120.0, deadzone_mm=22.0, max_alpha=0.90, aoi_px_mask=am)

run_slide(
    "delhi_ncr", [76.85, 28.35, 77.50, 28.88], radar_delhi,
    [
        {"kind": "ring", "lat": 28.525, "lon": 77.085, "radius_px": 26},
        {"kind": "ring", "lat": 28.400, "lon": 77.055, "radius_px": 22},
    ],
    {
        "headline_number": "-89.2 ± 28.8 mm/yr (p05)",
        "plain_language_label": "Kapashera / SW Delhi subsidence on 360-day gap-free NCR stack (T156A, anchored to Delhi Ridge)",
        "nisar_pair_dates": "2025-11-21 to 2026-12-10 (26 pairs, T156A-F016, P05023+P05036, 0.0% out-of-swath)",
        "color_scale_limits": "-120 to +120 mm/yr LOS (|v| < 22 mm/yr transparent)",
        "feature_marked": "Kapashera (28.525 N, 77.085 E) & Sohna Rd/Badshahpur (28.400 N, 77.055 E)",
    },
)

# 6. JOSHIMATH-BADRINATH (216d T005D 99.9% in-swath + DEM topo-tropo removed, Joshimath slope ring)
def radar_josh(mb, am):
    dj = np.load("/scratch/josh_t005d_topo_clean.npz")
    m = json.loads(pathlib.Path("/scratch/stacks/josh_t005d_clean_meta.json").read_text())
    w = warp_utm_to_merc(dj["vh_topo"], m["epsg"], m["x0"], m["y0"], m["dx"], m["dy"], mb)
    return colorize_velocity_rgba(w, vmax=160.0, deadzone_mm=35.0, max_alpha=0.90, aoi_px_mask=am)

run_slide(
    "joshimath_badrinath", [79.38, 30.45, 79.68, 30.80], radar_josh,
    [
        {"kind": "ring", "lat": 30.555, "lon": 79.565, "radius_px": 26},
    ],
    {
        "headline_number": "-40.0 ± 54.3 mm/yr",
        "plain_language_label": "Joshimath town slope (within steep-terrain uncertainty; 99.9% in-swath on opposite-look T005D)",
        "nisar_pair_dates": "2025-11-22 to 2026-11-29 (17 pairs, T005D-F073, P05023+P05036, DEM topo-tropo removed)",
        "color_scale_limits": "-160 to +160 mm/yr LOS (|v| < 35 mm/yr transparent)",
        "feature_marked": "Joshimath town slope (30.555 N, 79.565 E)",
    },
)

(OUT_DIR / "carousel_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
print("ALL 6 CAROUSEL 2160x1620 COMPOSITES + MANIFEST COMPLETE!")
