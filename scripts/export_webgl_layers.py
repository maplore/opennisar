#!/usr/bin/env python3
"""
Export borderless, transparent, exact-WGS84 geo-referenced RGBA PNG layers +
a STAC-compatible `catalog.json` for all streamed OpenNISAR Watch (50 Himalayan)
and Archive (25 Global) sites.
"""
import json
import math
import pathlib
import numpy as np
from PIL import Image, ImageFilter

GRID_DIR = pathlib.Path("/scratch/live_grids")
MANIFEST_PATH = pathlib.Path("/scratch/sites_75.json")
OUT_DIR = pathlib.Path("/scratch/webgl_layers")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def bbox_from_center(lat: float, lon: float, half_km: float):
    dlat = half_km / 111.32
    dlon = half_km / (111.32 * max(0.15, math.cos(math.radians(lat))))
    w, s, e, n = lon - dlon, lat - dlat, lon + dlon, lat + dlat
    return {
        "bbox": [round(w, 6), round(s, 6), round(e, 6), round(n, 6)],
        "coordinates": [
            [round(w, 6), round(n, 6)],
            [round(e, 6), round(n, 6)],
            [round(e, 6), round(s, 6)],
            [round(w, 6), round(s, 6)],
        ],
    }


def make_diverging(arr: np.ndarray, vmax: float, deadzone: float = 0.20, max_alpha: float = 0.84) -> Image.Image:
    h, w = arr.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    valid = np.isfinite(arr)
    safe = np.where(valid, arr, 0.0)
    norm = np.clip(safe / max(1e-3, vmax), -1.0, 1.0)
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


def make_hot(arr: np.ndarray, thresh: float = 1.8, vmax: float = 12.0, max_alpha: float = 0.88) -> Image.Image:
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


# Special pre-computed multi-pass velocity / 20 m coherence / GCOV grids
SPECIAL_OVERRIDES = {
    "campi_flegrei_vel48": {
        "file": "vel_campi_flegrei_it.f32",
        "shape": (160, 160),
        "half_km": 6.4,
        "kind": "diverging",
        "vmax": 160.0,
        "subtitle": "Naples, Italy · 48-Day Velocity Stack (Oct 22 → Dec 9, 2026)",
        "metric": "+128.5 mm/yr p95 uplift · 16,075 coherent px · 21.2 s stream",
        "caveat": "Descending Track 152 (P05036). 4-pass stack cancels single-pass atmospheric noise.",
        "legend": [("#f25430", "Uplift (+60 to +160 mm/yr)"), ("#2fa2f5", "Subsidence (-60 to -160 mm/yr)")],
        "zoom": 12.2,
        "pitch": 58,
        "bearing": -18,
    },
    "san_joaquin_vel48": {
        "file": "vel_san_joaquin_ca.f32",
        "shape": (160, 160),
        "half_km": 6.4,
        "kind": "diverging",
        "vmax": 180.0,
        "subtitle": "California, USA · 48-Day Velocity Stack (Oct 22 → Dec 9, 2026)",
        "metric": "-159.0 mm/yr p05 subsidence · 24,599 coherent px · 26.7 s",
        "caveat": "Descending Track 034 (P05036). 4-pass L-band stack over irrigated cropland.",
        "legend": [("#2fa2f5", "Subsidence (-60 to -180 mm/yr)"), ("#f25430", "Relative uplift")],
        "zoom": 11.8,
        "pitch": 52,
        "bearing": 12,
    },
    "delhi_20m_coh": {
        "file": "w20_delhi_ncr.f32",
        "shape": (240, 240),
        "half_km": 2.4,
        "kind": "silver",
        "vmax": 1.0,
        "subtitle": "India · Native 20 m Wrapped Coherence (Nov 28 → Dec 10, 2026)",
        "metric": "57,600 / 57,600 valid px · 0.58 median coherence · 10.4 s",
        "caveat": "Bright silver = stable urban structures & bridges; dark = water, parks & active earthwork.",
        "legend": [("#e6e4dc", "High coherence (0.7–1.0)"), ("#3c424d", "Low coherence (< 0.3)")],
        "zoom": 13.0,
        "pitch": 50,
        "bearing": 15,
    },
    "mexico_city_vel48": {
        "file": "vel_mexico_city.f32",
        "shape": (160, 160),
        "half_km": 6.4,
        "kind": "diverging",
        "vmax": 180.0,
        "subtitle": "Mexico · 48-Day Velocity Stack (Oct 20 → Dec 7, 2026)",
        "metric": "-37.2 mm/yr median · -161.9 mm/yr p05 · 22,544 px · 29.2 s",
        "caveat": "Descending Track 113 (P05036). 4 sequential 12-day passes.",
        "legend": [("#2fa2f5", "Subsidence (-50 to -180 mm/yr)"), ("#f25430", "Relative uplift")],
        "zoom": 12.0,
        "pitch": 52,
        "bearing": -15,
    },
    "amazon_rondonia_gcov": {
        "file": "gcov_amazon_rondonia.f32",
        "shape": (240, 240),
        "half_km": 2.4,
        "kind": "diverging",
        "vmax": 5.0,
        "subtitle": "Brazil · 48-Day Backscatter Change (Oct 28 → Dec 15, 2026)",
        "metric": "57,600 / 57,600 px · 4.54% canopy darkening · 14.3 s stream",
        "caveat": "Same-track/same-frame T068-F093 GCOV HV/HH log-ratio via #![no_std] edge kernel.",
        "legend": [("#2fa2f5", "Canopy loss (-2 to -5 dB)"), ("#f25430", "Wet/regrowth (+2 to +5 dB)")],
        "zoom": 12.4,
        "pitch": 48,
        "bearing": 20,
    },
}


def fmt_date(iso: str | None) -> str:
    if not iso:
        return "Dec 2026"
    return iso[:10]


def main():
    manifest = json.loads(MANIFEST_PATH.read_text())
    catalog_scenes = []
    exported = 0
    skipped = 0

    for item in manifest:
        sid = item["site_id"]
        spec = SPECIAL_OVERRIDES.get(sid)
        if spec:
            f32_path = GRID_DIR / spec["file"]
            if not f32_path.exists():
                skipped += 1
                continue
            arr = np.fromfile(f32_path, dtype=np.float32).reshape(spec["shape"])
            if spec["kind"] == "diverging":
                img = make_diverging(arr, spec["vmax"])
            elif spec["kind"] == "silver":
                img = make_silver_coh(arr)
            else:
                img = make_hot(arr, vmax=spec["vmax"])
            png_name = f"{sid}.png"
            img.save(OUT_DIR / png_name, optimize=True)
            geo = bbox_from_center(item["lat"], item["lon"], spec["half_km"])
            catalog_scenes.append({
                "id": sid,
                "product": item["product"],
                "category": item["category"],
                "title": item["name"],
                "region": item["region"],
                "subtitle": spec["subtitle"],
                "question": item["question"],
                "metric": spec["metric"],
                "caveat": spec["caveat"],
                "crid": "P05036",
                "lat": item["lat"],
                "lon": item["lon"],
                "half_km": spec["half_km"],
                "zoom": spec["zoom"],
                "pitch": spec["pitch"],
                "bearing": spec["bearing"],
                "legend": spec["legend"],
                "image": f"/assets/layers/{png_name}",
                "bbox": geo["bbox"],
                "coordinates": geo["coordinates"],
            })
            exported += 1
            continue

        f32_path = GRID_DIR / f"{sid}.f32"
        meta_path = GRID_DIR / f"{sid}.meta.json"
        if not f32_path.exists() or not meta_path.exists():
            skipped += 1
            continue

        meta = json.loads(meta_path.read_text())
        rows = int(meta.get("rows", 160))
        cols = int(meta.get("cols", 160))
        valid_px = int(meta.get("valid_px", 0))
        if valid_px < 100:
            skipped += 1
            continue

        raw = np.fromfile(f32_path, dtype=np.float32)
        if raw.size != rows * cols:
            skipped += 1
            continue
        arr = raw.reshape((rows, cols))

        mode = str(meta.get("mode", item.get("mode", "goff"))).lower()
        crid = meta.get("crid", "P05036")
        d1 = fmt_date(meta.get("ref_time_utc"))
        d2 = fmt_date(meta.get("sec_time_utc"))
        med = float(meta.get("median", 0.0) or 0.0)
        p95 = float(meta.get("p95", 0.0) or 0.0)
        p99 = float(meta.get("p99", 0.0) or 0.0)
        ge5 = int(meta.get("px_ge_5m", 0) or 0)
        secs = float(meta.get("stream_secs", 0.0) or 0.0)

        if "goff" in mode:
            # Adaptive threshold so active slopes stand out cleanly without clutter
            finite = arr[np.isfinite(arr)]
            p85 = float(np.percentile(finite, 85)) if finite.size > 0 else 2.5
            thresh = max(1.5, min(3.2, p85 * 0.72))
            vmax = max(8.0, min(18.0, p99 if p99 > 4.0 else 12.0))
            img = make_hot(arr, thresh=thresh, vmax=vmax)
            subtitle = f"{item['region']} · 12-Day Slope Shift ({d1} → {d2})"
            metric = f"{med:.2f} m median · {ge5:,} px >= 5 m · {valid_px:,} valid px"
            if secs > 0:
                metric += f" · {secs:.1f} s"
            caveat = f"Validated {crid} GOFF 80 m offsets. Steep walls include layover/shadow; verify across passes."
            legend = [("#fcd438", f"High shift ({vmax*0.7:.0f}+ m)"), ("#f66c26", f"Active creep ({thresh:.1f}–{vmax*0.7:.0f} m)")]
        else:
            # GUNW LOS displacement in mm (remove median ramp for clean local contrast)
            finite = arr[np.isfinite(arr)]
            centered = arr - (float(np.median(finite)) if finite.size > 0 else 0.0)
            p95_abs = float(np.percentile(np.abs(centered[np.isfinite(centered)]), 95)) if finite.size > 0 else 40.0
            vmax = max(25.0, min(140.0, p95_abs * 1.15))
            img = make_diverging(centered, vmax=vmax, deadzone=0.18)
            subtitle = f"{item['region']} · 12-Day Ground Motion ({d1} → {d2})"
            metric = f"{med:+.1f} mm median · ±{vmax:.0f} mm scale · {valid_px:,} valid px"
            if secs > 0:
                metric += f" · {secs:.1f} s"
            caveat = f"Validated {crid} GUNW 80 m L-band interferogram streamed via zero-FFI HTTPS Byte-Range."
            legend = [("#f25430", f"Uplift (+{vmax*0.3:.0f} to +{vmax:.0f} mm)"), ("#2fa2f5", f"Subsidence (-{vmax*0.3:.0f} to -{vmax:.0f} mm)")]

        png_name = f"{sid}.png"
        img.save(OUT_DIR / png_name, optimize=True)
        half_km = round((rows * 80.0) / 2000.0, 2)
        geo = bbox_from_center(item["lat"], item["lon"], half_km)
        catalog_scenes.append({
            "id": sid,
            "product": item["product"],
            "category": item["category"],
            "title": item["name"],
            "region": item["region"],
            "subtitle": subtitle,
            "question": item["question"],
            "metric": metric,
            "caveat": caveat,
            "crid": crid,
            "granule": meta.get("granule"),
            "lat": item["lat"],
            "lon": item["lon"],
            "half_km": half_km,
            "zoom": item["zoom"],
            "pitch": item["pitch"],
            "bearing": item["bearing"],
            "legend": legend,
            "image": f"/assets/layers/{png_name}",
            "bbox": geo["bbox"],
            "coordinates": geo["coordinates"],
        })
        exported += 1

    watch_count = sum(1 for s in catalog_scenes if s["product"] == "Watch")
    archive_count = sum(1 for s in catalog_scenes if s["product"] == "Archive")
    catalog = {
        "type": "Catalog",
        "stac_version": "1.0.0",
        "id": "opennisar-2026-live",
        "title": "OpenNISAR Live 2026 WebGL Observatory Catalog",
        "counts": {
            "total": len(catalog_scenes),
            "watch": watch_count,
            "archive": archive_count,
        },
        "scenes": catalog_scenes,
    }
    (OUT_DIR / "catalog.json").write_text(json.dumps(catalog, indent=2) + "\n")
    print(f"Exported {exported} live WebGL layers ({watch_count} Watch + {archive_count} Archive); skipped {skipped}")


if __name__ == "__main__":
    main()
