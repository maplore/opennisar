#!/usr/bin/env python3
"""
Export borderless, transparent, exact-WGS84 geo-referenced RGBA PNG layers +
a STAC-compatible `catalog.json` directly from our live Dec 2026 `opennisar-core`
streamed `.f32` grids for MapLibre GL JS 3D terrain draping.
"""
import json
import math
import pathlib
import numpy as np
from PIL import Image, ImageFilter

GRID_DIR = pathlib.Path("/scratch/live_grids")
OUT_DIR = pathlib.Path("/scratch/webgl_layers")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def bbox_from_center(lat: float, lon: float, half_km: float):
    dlat = half_km / 111.32
    dlon = half_km / (111.32 * math.cos(math.radians(lat)))
    w, s, e, n = lon - dlon, lat - dlat, lon + dlon, lat + dlat
    # MapLibre image source corners: [top-left, top-right, bottom-right, bottom-left]
    return {
        "bbox": [round(w, 6), round(s, 6), round(e, 6), round(n, 6)],
        "coordinates": [
            [round(w, 6), round(n, 6)],
            [round(e, 6), round(n, 6)],
            [round(e, 6), round(s, 6)],
            [round(w, 6), round(s, 6)],
        ],
    }


def make_diverging(arr: np.ndarray, vmax: float, deadzone: float = 0.22, max_alpha: float = 0.82) -> Image.Image:
    h, w = arr.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    valid = np.isfinite(arr)
    safe = np.where(valid, arr, 0.0)
    norm = np.clip(safe / vmax, -1.0, 1.0)
    mag = np.abs(norm)
    alpha = np.where(valid & (mag > deadzone), np.clip((mag - deadzone) / (1.0 - deadzone), 0.0, 1.0) * max_alpha, 0.0)
    pos = norm >= 0
    r = np.where(pos, 238 + 17 * mag, 26 + 38 * (1.0 - mag))
    g = np.where(pos, 72 + 120 * (1.0 - mag), 120 + 95 * mag)
    b = np.where(pos, 40 + 45 * (1.0 - mag), 238 + 17 * mag)
    rgba[..., 0] = np.clip(r, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(g, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(b, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    img = Image.fromarray(rgba, mode="RGBA").resize((512, 512), Image.Resampling.BILINEAR)
    return img.filter(ImageFilter.GaussianBlur(radius=0.7))


def make_hot(arr: np.ndarray, thresh: float = 2.0, vmax: float = 12.0, max_alpha: float = 0.88) -> Image.Image:
    h, w = arr.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    valid = np.isfinite(arr) & (arr >= thresh)
    safe = np.where(valid, arr, thresh)
    t = np.clip((safe - thresh) / max(1e-3, vmax - thresh), 0.0, 1.0)
    alpha = np.where(valid, (0.38 + 0.62 * t) * max_alpha, 0.0)
    r = 246 + 9 * t
    g = 86 + 150 * t
    b = 28 + 38 * (t ** 2)
    rgba[..., 0] = np.clip(r, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(g, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(b, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    img = Image.fromarray(rgba, mode="RGBA").resize((512, 512), Image.Resampling.BILINEAR)
    return img.filter(ImageFilter.GaussianBlur(radius=0.6))


def make_silver_coh(arr: np.ndarray) -> Image.Image:
    h, w = arr.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    valid = np.isfinite(arr)
    v = np.clip(np.where(valid, arr, 0.0), 0.0, 1.0)
    lum = np.power(v, 0.85) * 240.0
    rgba[..., 0] = np.clip(lum, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(lum * 0.99, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(lum * 0.96, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.where(valid, 210, 0).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA").resize((512, 512), Image.Resampling.BILINEAR)


SCENES = [
    {
        "id": "campi_flegrei_vel48",
        "product": "Archive",
        "title": "Campi Flegrei Caldera",
        "subtitle": "Naples, Italy · 48-Day Velocity Stack (Oct 22 → Dec 9, 2026)",
        "question": "Is the caldera still rising?",
        "metric": "+128.5 mm/yr p95 uplift · 16,075 coherent px · 21.2 s stream",
        "caveat": "Descending Track 152 (P05036). 4-pass stack cancels single-pass atmospheric noise.",
        "file": "vel_campi_flegrei_it.f32",
        "shape": (160, 160),
        "lat": 40.827,
        "lon": 14.139,
        "half_km": 6.4,
        "zoom": 12.2,
        "pitch": 58,
        "bearing": -18,
        "kind": "diverging",
        "vmax": 160.0,
        "legend": [("#f25430", "Uplift (+60 to +160 mm/yr)"), ("#2fa2f5", "Subsidence (-60 to -160 mm/yr)")],
    },
    {
        "id": "south_lhonak_dec26",
        "product": "Watch",
        "title": "South Lhonak Moraine Dam",
        "subtitle": "Sikkim Himalayas · 12-Day Slope Shift (Dec 3 → Dec 15, 2026)",
        "question": "Which ridges above the glacial lake moved?",
        "metric": "0.71 m valley median · 4,628 px >= 5 m · 10.3 s stream",
        "caveat": "Steep Himalayan walls include radar layover/shadow; verify across multiple passes.",
        "file": "south_lhonak.f32",
        "shape": (160, 160),
        "lat": 27.912,
        "lon": 88.193,
        "half_km": 6.4,
        "zoom": 11.2,
        "pitch": 42,
        "bearing": 18,
        "kind": "hot",
        "vmax": 15.0,
        "legend": [("#fcd438", "High shift (10+ m)"), ("#f66c26", "Active creep (3–10 m)")],
    },
    {
        "id": "bhote_koshi_dec26",
        "product": "Watch",
        "title": "Bhote Koshi / Rasuwa Valley",
        "subtitle": "Nepal Himalayas · 12-Day Slope Shift (Dec 2 → Dec 14, 2026)",
        "question": "Where are post-collapse valley walls still moving?",
        "metric": "1.24 m median · 1,812 px >= 5 m · 10.9 s stream",
        "caveat": "Follow-up Validated P05036 pass after the Aug 2026 Rasuwa avalanche.",
        "file": "bhote_koshi.f32",
        "shape": (160, 160),
        "lat": 28.271,
        "lon": 85.377,
        "half_km": 6.4,
        "zoom": 11.2,
        "pitch": 44,
        "bearing": -25,
        "kind": "hot",
        "vmax": 15.0,
        "legend": [("#fcd438", "High shift (10+ m)"), ("#f66c26", "Active creep (3–10 m)")],
    },
    {
        "id": "san_joaquin_vel48",
        "product": "Archive",
        "title": "San Joaquin Valley Aquifer",
        "subtitle": "California · 48-Day Velocity Stack (Oct 26 → Dec 13, 2026)",
        "question": "Where is groundwater pumping sinking the valley?",
        "metric": "-159.0 mm/yr p05 · 24,599 valid px · 26.7 s stream",
        "caveat": "Ascending Track 034 (P05036). 4 sequential 12-day passes streamed over HTTPS Range.",
        "file": "vel_san_joaquin_ca.f32",
        "shape": (160, 160),
        "lat": 36.112,
        "lon": -119.584,
        "half_km": 6.4,
        "zoom": 11.8,
        "pitch": 45,
        "bearing": 12,
        "kind": "diverging",
        "vmax": 200.0,
        "legend": [("#2fa2f5", "Subsidence (-60 to -200 mm/yr)"), ("#f25430", "Relative uplift")],
    },
    {
        "id": "delhi_20m_coh",
        "product": "Archive",
        "title": "Delhi NCR & Yamuna Bridges",
        "subtitle": "India · Native 20 m Wrapped Coherence (Nov 28 → Dec 10, 2026)",
        "question": "How sharply does 20 m NISAR resolve an Indian megacity?",
        "metric": "57,600 / 57,600 valid px · 0.58 median coherence · 10.4 s",
        "caveat": "Bright silver = stable urban structures & bridges; dark = water, parks & active earthwork.",
        "file": "w20_delhi_ncr.f32",
        "shape": (240, 240),
        "lat": 28.613,
        "lon": 77.277,
        "half_km": 2.4,
        "zoom": 13.4,
        "pitch": 50,
        "bearing": 15,
        "kind": "silver",
        "vmax": 1.0,
        "legend": [("#e6e4dc", "High coherence (0.7–1.0)"), ("#3c424d", "Low coherence (< 0.3)")],
    },
    {
        "id": "mexico_city_vel48",
        "product": "Archive",
        "title": "Mexico City Basin",
        "subtitle": "Mexico · 48-Day Velocity Stack (Oct 20 → Dec 7, 2026)",
        "question": "How fast is the ancient lakebed still sinking?",
        "metric": "-37.2 mm/yr median · -161.9 mm/yr p05 · 22,544 px · 29.2 s",
        "caveat": "Descending Track 113 (P05036). 4 sequential 12-day passes.",
        "file": "vel_mexico_city.f32",
        "shape": (160, 160),
        "lat": 19.391,
        "lon": -99.042,
        "half_km": 6.4,
        "zoom": 12.0,
        "pitch": 52,
        "bearing": -15,
        "kind": "diverging",
        "vmax": 180.0,
        "legend": [("#2fa2f5", "Subsidence (-50 to -180 mm/yr)"), ("#f25430", "Relative uplift")],
    },
    {
        "id": "kinnaur_dec26",
        "product": "Watch",
        "title": "Kinnaur–Nigulsari NH-5 Corridor",
        "subtitle": "Himachal Pradesh · 12-Day Slope Shift (Dec 3 → Dec 15, 2026)",
        "question": "Which steep valley slopes flank the highway?",
        "metric": "0.65 m valley median · 22,156 valid px · 9.8 s stream",
        "caveat": "Validated P05036 GOFF offsets draped over 3D Sutlej gorge elevation.",
        "file": "kinnaur_nigulsari.f32",
        "shape": (160, 160),
        "lat": 31.529,
        "lon": 78.268,
        "half_km": 6.4,
        "zoom": 11.2,
        "pitch": 44,
        "bearing": -24,
        "kind": "hot",
        "vmax": 15.0,
        "legend": [("#fcd438", "High shift (10+ m)"), ("#f66c26", "Active creep (3–10 m)")],
    },
    {
        "id": "amazon_rondonia_gcov",
        "product": "Archive",
        "title": "Rondônia Amazon Forest",
        "subtitle": "Brazil · 48-Day Backscatter Change (Oct 28 → Dec 15, 2026)",
        "question": "What changed under tropical clouds in 48 days?",
        "metric": "57,600 / 57,600 px · +1.31 dB median · 4.5% dark / 26.7% bright",
        "caveat": "Same-frame T068-F093 P05036 GCOV computed via #![no_std] fast_linear_to_db in 14.3 s.",
        "file": "gcov_amazon_rondonia.f32",
        "shape": (240, 240),
        "lat": -9.750,
        "lon": -63.050,
        "half_km": 4.8,
        "zoom": 12.2,
        "pitch": 42,
        "bearing": 0,
        "kind": "diverging",
        "vmax": 6.0,
        "legend": [("#f25430", "Brightening (+2 to +6 dB)"), ("#2fa2f5", "Darkening (-2 to -6 dB)")],
    },
]

catalog = {"type": "Catalog", "stac_version": "1.0.0", "id": "opennisar-archive-2026", "title": "OpenNISAR Live Dec 2026 WebGL Layers", "scenes": []}
for sc in SCENES:
    raw = GRID_DIR / sc["file"]
    if not raw.exists():
        print("MISSING:", raw)
        continue
    arr = np.fromfile(raw, dtype="<f4").reshape(sc["shape"])
    if sc["kind"] == "diverging":
        img = make_diverging(arr, sc["vmax"])
    elif sc["kind"] == "hot":
        img = make_hot(arr, 3.0, sc["vmax"])
    else:
        img = make_silver_coh(arr)
    out_png = OUT_DIR / f"{sc['id']}.png"
    img.save(out_png, optimize=True)
    geo = bbox_from_center(sc["lat"], sc["lon"], sc["half_km"])
    entry = dict(sc)
    entry.pop("file")
    entry.pop("shape")
    entry["image_url"] = f"/assets/layers/{sc['id']}.png"
    entry["bbox"] = geo["bbox"]
    entry["coordinates"] = geo["coordinates"]
    catalog["scenes"].append(entry)
    print(f"Exported {out_png.name} ({out_png.stat().st_size:,} bytes)")

(OUT_DIR / "catalog.json").write_text(json.dumps(catalog, indent=2) + "\n")
print(f"Wrote catalog.json ({len(catalog['scenes'])} scenes)")
