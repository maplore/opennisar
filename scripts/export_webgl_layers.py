#!/usr/bin/env python3
"""
Export calibrated WebGL RGBA PNG layers + WGS84 catalog.json from:
- Multi-month Pure-Rust GUNW velocity stacks (/scratch/stacks/*)
- Vector-dereferenced, cluster-filtered v2-deref-cc9 live GOFF/GUNW grids (/scratch/live_grids/*)
Uses nearest-neighbour resampling for crisp square radar pixels and honest maturity/noise-floor provenance.
"""
import json
import math
import pathlib
import numpy as np
from PIL import Image
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_bounds
from rasterio.crs import CRS

MANIFEST_PATH = pathlib.Path("/workspace/scripts/sites_75.json")
if not MANIFEST_PATH.exists():
    MANIFEST_PATH = pathlib.Path("/scratch/sites_75.json")
GRID_DIR = pathlib.Path("/scratch/live_grids")
STACK_DIR = pathlib.Path("/scratch/stacks")
OUT_DIR = pathlib.Path("/scratch/webgl_layers")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def bbox_from_center(lat: float, lon: float, half_km: float) -> dict:
    dlat = half_km / 111.32
    dlon = half_km / (111.32 * max(0.2, math.cos(math.radians(lat))))
    w, s, e, n = round(lon - dlon, 5), round(lat - dlat, 5), round(lon + dlon, 5), round(lat + dlat, 5)
    return {
        "bbox": [w, s, e, n],
        "coordinates": [[w, n], [e, n], [e, s], [w, s]],
    }


def warp_utm_to_wgs84(arr: np.ndarray, meta: dict, dst_bbox: list[float], out_w: int = 512, out_h: int = 512) -> np.ndarray:
    rows, cols = arr.shape
    src_crs = CRS.from_epsg(int(meta["epsg"]))
    x0, y0, dx, dy = float(meta["x0"]), float(meta["y0"]), float(meta["dx"]), float(meta["dy"])
    # Handle negative dy (north-up UTM)
    west = min(x0, x0 + cols * dx)
    east = max(x0, x0 + cols * dx)
    south = min(y0, y0 + rows * dy)
    north = max(y0, y0 + rows * dy)
    src_arr = arr if dy < 0 else np.flipud(arr)
    src_tf = from_bounds(west, south, east, north, cols, rows)
    dst_tf = from_bounds(dst_bbox[0], dst_bbox[1], dst_bbox[2], dst_bbox[3], out_w, out_h)
    dst = np.full((out_h, out_w), np.nan, dtype=np.float32)
    reproject(
        source=src_arr.astype(np.float32),
        destination=dst,
        src_transform=src_tf,
        src_crs=src_crs,
        dst_transform=dst_tf,
        dst_crs=CRS.from_epsg(4326),
        src_nodata=np.nan,
        dst_nodata=np.nan,
        resampling=Resampling.nearest,
    )
    return dst


def make_diverging(arr: np.ndarray, vmax: float, deadzone: float = 0.14, max_alpha: float = 0.90) -> Image.Image:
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
    return Image.fromarray(rgba, mode="RGBA").resize((512, 512), Image.Resampling.NEAREST)


def make_hot(arr: np.ndarray, thresh: float = 1.5, vmax: float = 10.0, max_alpha: float = 0.88) -> Image.Image:
    h, w = arr.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    valid = np.isfinite(arr) & (arr >= thresh)
    safe = np.where(valid, arr, thresh)
    t = np.clip((safe - thresh) / max(1e-3, vmax - thresh), 0.0, 1.0)
    alpha = np.where(valid, (0.45 + 0.55 * t) * max_alpha, 0.0)
    r = 246 + 9 * t
    g = 86 + 150 * t
    b = 28 + 38 * (t ** 2)
    rgba[..., 0] = np.clip(r, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(g, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(b, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA").resize((512, 512), Image.Resampling.NEAREST)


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
    return Image.fromarray(rgba, mode="RGBA").resize((512, 512), Image.Resampling.NEAREST)


# Upgraded multi-month calibrated overrides replacing legacy 48-day stacks
SPECIAL_STACKS = {
    "campi_flegrei_vel48": {
        "stack": "cf_t043a_6m",
        "bbox": [14.01, 40.76, 14.28, 40.94],
        "vmax": 150.0,
        "deadzone": 0.14,
        "crid": "P05023+P05036",
        "maturity": "PROVISIONAL",
        "subtitle": "Naples, Italy · 180-Day Velocity Stack (Jun 17 → Dec 14, 2026)",
        "metric": "+124.8 ± 16.8 mm/yr at Rione Terra · +87.4 mm/yr caldera mean · 13 pairs (T043A)",
        "caveat": "Provisional mixed P05023+P05036 Ascending Track 043 Frame 022 stack referenced to inland Naples (+3.3 mm/yr). INGV Osservatorio Vesuviano is the monitoring authority.",
        "legend": [("#f25430", "Uplift (+25 to +150 mm/yr)"), ("#2fa2f5", "Subsidence (-25 to -150 mm/yr)")],
        "zoom": 11.4,
        "pitch": 55,
        "bearing": -15,
    },
    "san_joaquin_vel48": {
        "stack": "sjv_1yr_broad",
        "bbox": [-119.72, 35.80, -118.88, 36.24],
        "vmax": 180.0,
        "deadzone": 0.14,
        "crid": "P05023+P05036",
        "maturity": "PROVISIONAL",
        "subtitle": "California, USA · 348-Day Velocity Stack (Nov 24, 2025 → Dec 13, 2026)",
        "metric": "-103.0 ± 19.1 mm/yr Friant-Kern Canal (Tule) · -23.9 mm/yr Corcoran urban · 27 pairs (T034A)",
        "caveat": "Provisional mixed P05023+P05036 Ascending Track 034 Frame 020 stack, broadly deramped & anchored to Sierra Foothills (+6.5 mm/yr), coherence-masked (coh >= 0.45) to suppress crop/soil-moisture phase bias.",
        "legend": [("#2fa2f5", "Subsidence (-25 to -180 mm/yr)"), ("#f25430", "Relative uplift")],
        "zoom": 9.8,
        "pitch": 48,
        "bearing": 10,
    },
    "mexico_city_vel48": {
        "stack": "mc_1yr",
        "bbox": [-99.28, 19.25, -98.88, 19.62],
        "vmax": 260.0,
        "deadzone": 0.12,
        "crid": "P05036+P05023",
        "maturity": "PROVISIONAL",
        "subtitle": "Mexico · 408-Day Velocity Stack (Nov 6, 2025 → Dec 19, 2026)",
        "metric": "-257.3 ± 24.4 mm/yr Neza/Airport lakebed · 32 pairs (T113D, 31/32 Validated P05036)",
        "caveat": "Descending Track 113 stack referenced to Sierra de las Cruces bedrock (+3.7 mm/yr); 31/32 pairs Validated P05036, 1 early pair Provisional P05023.",
        "legend": [("#2fa2f5", "Subsidence (-30 to -260 mm/yr)"), ("#f25430", "Stable / rising")],
        "zoom": 10.6,
        "pitch": 50,
        "bearing": -12,
    },
}

SPECIAL_LEGACY = {
    "delhi_20m_coh": {
        "file": "w20_delhi_ncr.f32",
        "shape": (240, 240),
        "half_km": 2.4,
        "kind": "silver",
        "vmax": 1.0,
        "crid": "P05036",
        "maturity": "VALIDATED",
        "subtitle": "India · Native 20 m Wrapped Coherence (Nov 28 → Dec 10, 2026)",
        "metric": "57,600 / 57,600 valid px · 0.58 median coherence · Validated P05036",
        "caveat": "Bright silver = stable urban structures & bridges; dark = water, parks & active earthwork. Full NCR 360-day subsidence stack available via STAC item delhi_ncr.",
        "legend": [("#e6e4dc", "High coherence (0.7–1.0)"), ("#3c424d", "Low coherence (< 0.3)")],
        "zoom": 13.0,
        "pitch": 50,
        "bearing": 15,
    },
    "amazon_rondonia_gcov": {
        "file": "gcov_amazon_rondonia.f32",
        "shape": (240, 240),
        "half_km": 2.4,
        "kind": "diverging",
        "vmax": 5.0,
        "crid": "P05036",
        "maturity": "VALIDATED",
        "subtitle": "Brazil · 48-Day Wet-Season Onset GCOV Change (Oct 28 → Dec 15, 2026)",
        "metric": "+1.31 dB median (moisture-driven wet-season onset) · 4.54% darkening (<= -3 dB)",
        "caveat": "Oct 28 → Dec 15 spans Amazon wet-season onset: moisture drives most brightening (+26.7%). Do not interpret raw seasonal brightening as forest gain; same-season 1-yr DHDH comparison is -0.51 dB median.",
        "legend": [("#2fa2f5", "Backscatter drop (-2 to -5 dB)"), ("#f25430", "Wet-season moisture brightening (+2 to +5 dB)")],
        "zoom": 12.4,
        "pitch": 48,
        "bearing": 20,
    },
}


def fmt_date(iso: str | None) -> str:
    if not iso:
        return "Dec 2026"
    return str(iso)[:10]


def main():
    manifest = json.loads(MANIFEST_PATH.read_text())
    catalog_scenes = []
    exported = 0
    skipped = 0

    for item in manifest:
        sid = item["site_id"]
        if sid in SPECIAL_STACKS:
            sp = SPECIAL_STACKS[sid]
            mp = STACK_DIR / f"{sp['stack']}_meta.json"
            vp = STACK_DIR / f"{sp['stack']}_vel_hico.f32"
            if mp.exists() and vp.exists():
                m = json.loads(mp.read_text())
                arr = np.fromfile(vp, dtype=np.float32).reshape(int(m["rows"]), int(m["cols"]))
                wgs = warp_utm_to_wgs84(arr, m, sp["bbox"], 512, 512)
                img = make_diverging(wgs, vmax=sp["vmax"], deadzone=sp["deadzone"], max_alpha=0.90)
                png_name = f"{sid}.png"
                img.save(OUT_DIR / png_name, optimize=True)
                w, s, e, n = sp["bbox"]
                catalog_scenes.append({
                    "id": sid,
                    "product": item["product"],
                    "category": item["category"],
                    "title": item["name"],
                    "region": item["region"],
                    "subtitle": sp["subtitle"],
                    "question": item["question"],
                    "metric": sp["metric"],
                    "caveat": sp["caveat"],
                    "crid": sp["crid"],
                    "maturity": sp["maturity"],
                    "granule": m["pairs"][-1]["granule_id"] if m.get("pairs") else None,
                    "lat": round((s + n) / 2, 5),
                    "lon": round((w + e) / 2, 5),
                    "half_km": round((n - s) * 111.32 / 2, 2),
                    "zoom": sp["zoom"],
                    "pitch": sp["pitch"],
                    "bearing": sp["bearing"],
                    "legend": sp["legend"],
                    "image": f"/assets/layers/{png_name}",
                    "bbox": sp["bbox"],
                    "coordinates": [[w, n], [e, n], [e, s], [w, s]],
                })
                exported += 1
                continue

        if sid in SPECIAL_LEGACY:
            spec = SPECIAL_LEGACY[sid]
            f32_path = GRID_DIR / spec["file"]
            if not f32_path.exists():
                skipped += 1
                continue
            arr = np.fromfile(f32_path, dtype=np.float32).reshape(spec["shape"])
            img = make_silver_coh(arr) if spec["kind"] == "silver" else make_diverging(arr, spec["vmax"])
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
                "crid": spec["crid"],
                "maturity": spec["maturity"],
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
        maturity = "VALIDATED" if crid == "P05036" else "PROVISIONAL"
        mat_label = "Validated" if maturity == "VALIDATED" else "Provisional"
        d1 = fmt_date(meta.get("ref_time_utc"))
        d2 = fmt_date(meta.get("sec_time_utc"))
        med = float(meta.get("median", 0.0) or 0.0)
        nf = float(meta.get("noise_floor_median_m", med) or med)
        nf_p95 = float(meta.get("noise_floor_p95_m", 0.0) or 0.0)
        p99 = float(meta.get("p99", 0.0) or 0.0)
        ge5 = int(meta.get("px_ge_5m", 0) or 0)
        secs = float(meta.get("stream_secs", 0.0) or 0.0)

        if "goff" in mode:
            thresh = max(1.5, nf_p95 * 1.5 if nf_p95 > 0 else 1.5)
            vmax = max(6.0, min(14.0, p99 if p99 > 4.0 else 10.0))
            img = make_hot(arr, thresh=thresh, vmax=vmax)
            subtitle = f"{item['region']} · 12-Day Vector-Dereferenced Slope Shift ({d1} → {d2})"
            metric = f"{ge5:,} clustered px >= 5 m · {nf:.2f} m bedrock noise floor · {valid_px:,} valid px"
            if secs > 0:
                metric += f" · {secs:.1f} s"
            caveat = f"{mat_label} {crid} GOFF 80 m offsets (v2-deref-cc9: vector bias removed, SNR>=6, cpeak>=0.15, 3x3 median, >=9-px cluster filter). Steep walls include layover/shadow."
            legend = [("#fcd438", f"Strong coherent shift ({vmax*0.7:.0f}+ m)"), ("#f66c26", f"Above noise floor ({thresh:.1f}–{vmax*0.7:.0f} m)")]
        else:
            finite = arr[np.isfinite(arr)]
            centered = arr - (float(np.median(finite)) if finite.size > 0 else 0.0)
            p95_abs = float(np.percentile(np.abs(centered[np.isfinite(centered)]), 95)) if finite.size > 0 else 40.0
            vmax = max(25.0, min(140.0, p95_abs * 1.15))
            img = make_diverging(centered, vmax=vmax, deadzone=0.18)
            subtitle = f"{item['region']} · 12-Day Deramped Ground Motion ({d1} → {d2})"
            metric = f"{med:+.1f} mm median · ±{vmax:.0f} mm scale · {valid_px:,} valid px"
            if secs > 0:
                metric += f" · {secs:.1f} s"
            caveat = f"{mat_label} {crid} GUNW 80 m L-band interferogram (ionosphere-corrected, 2D planar deramp)."
            legend = [("#f25430", f"Toward satellite (+{vmax*0.3:.0f} to +{vmax:.0f} mm)"), ("#2fa2f5", f"Away from satellite (-{vmax*0.3:.0f} to -{vmax:.0f} mm)")]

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
            "maturity": maturity,
            "granule": meta.get("granule"),
            "noise_floor_median_m": round(nf, 3) if "goff" in mode else None,
            "px_ge_5m": ge5 if "goff" in mode else None,
            "valid_px": valid_px,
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
    print(f"Exported {exported} calibrated v2 WebGL layers ({watch_count} Watch + {archive_count} Archive); skipped {skipped}")


if __name__ == "__main__":
    main()
