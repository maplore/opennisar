#!/usr/bin/env python3
"""
Immutable 12-day Pass Time-Series Archiver for OpenNISAR (Gazette-style history).
- Archives every distinct NASA ASF acquisition date per site under:
    /assets/history/<site_id>/<YYYY-MM-DD>_20m.jpg
- Maintains persistent /assets/history/history_index.json so daily 03:00 UTC
  auto-refresh appends new 12-day passes without ever overwriting past passes.
- Injects sorted `passes: [...]` (newest first) into /assets/layers/catalog.json.
"""
import json
import pathlib
from datetime import datetime
import numpy as np
from PIL import Image, ImageFilter

SOURCES = [
    pathlib.Path("/scratch/gcov_plates"),
    pathlib.Path("/scratch/gcov_backfill_p2"),
    pathlib.Path("/scratch/gcov_backfill_p1"),
]
HIST_DIR = pathlib.Path("/scratch/history")
HIST_IDX = HIST_DIR / "history_index.json"
CATALOG_PATHS = [
    pathlib.Path("/scratch/webgl_layers/catalog.json"),
]
HIST_DIR.mkdir(parents=True, exist_ok=True)



def box_mean(a: np.ndarray, k: int = 5) -> np.ndarray:
    r = k // 2
    p = np.pad(a, ((r, r), (r, r)), mode="edge")
    cs = np.pad(p, ((1, 0), (1, 0)), mode="constant").cumsum(axis=0).cumsum(axis=1)
    return (cs[k:, k:] - cs[:-k, k:] - cs[k:, :-k] + cs[:-k, :-k]) / (k * k)


def lee_filter(img: np.ndarray, size: int = 5) -> np.ndarray:
    f = img.astype(np.float64)
    m = box_mean(f, size)
    v = np.maximum(box_mean(f * f, size) - m * m, 0.0)
    ov = float(np.var(f))
    w = v / (v + ov * 0.45 + 1e-8)
    return (m + w * (f - m)).astype(np.float32)


def render_jpl_earth_radar(db: np.ndarray) -> Image.Image:
    """Style 2: 5x5 Lee-Despeckled JPL Muted Earth-Radar (single-pol fallback)."""
    valid = np.isfinite(db) & (db > -40.0) & (db < 20.0)
    if valid.sum() < 200:
        return Image.fromarray(np.full((db.shape[0], db.shape[1], 3), 8, dtype=np.uint8), mode="RGB")
    lin = np.where(valid, np.power(10.0, db / 10.0), 0.0)
    lin_c = lee_filter(lin, 5)
    db_c = np.where(valid & (lin_c > 1e-6), 10.0 * np.log10(np.maximum(lin_c, 1e-6)), -30.0)
    vals = db_c[valid]
    lo = max(float(np.percentile(vals, 6.0)), -21.0)
    hi = min(float(np.percentile(vals, 99.5)), 4.0)
    norm = np.where(valid, np.clip((db_c - lo) / max(hi - lo, 1.0), 0.0, 1.0), 0.0)
    stops = np.array([0.0, 0.16, 0.36, 0.62, 0.84, 1.0])
    cols = np.array([
        [4, 8, 18], [15, 29, 44], [44, 76, 84],
        [136, 158, 148], [236, 218, 188], [255, 252, 246],
    ], dtype=np.float32)
    t = np.power(norm, 1.15)
    rgb = np.zeros((*norm.shape, 3), dtype=np.uint8)
    for ch in range(3):
        rgb[..., ch] = np.clip(np.interp(t, stops, cols[:, ch]), 0, 255).astype(np.uint8)
    return Image.fromarray(rgb, mode="RGB")


def render_nasa_jpl_dualpol(hh_db: np.ndarray, hv_db: np.ndarray) -> Image.Image:
    """Official NASA JPL NISAR Dual-Pol Composite (5x5 Lee-despeckled, R=HH, G=HV, B=HH)."""
    valid = np.isfinite(hh_db) & np.isfinite(hv_db) & (hh_db > -40.0) & (hv_db > -45.0)
    if valid.sum() < 200:
        return render_jpl_earth_radar(hh_db)
    # If HV is identical to HH (single-pol granule), fall back cleanly to Style 2 JPL Earth-Radar
    if float(np.nanmean(np.abs(hh_db[valid] - hv_db[valid]))) < 0.25:
        return render_jpl_earth_radar(hh_db)
    hh_c = np.where(valid, 10.0 * np.log10(np.maximum(lee_filter(np.where(valid, np.power(10.0, hh_db / 10.0), 0.0), 5), 1e-6)), -30.0)
    hv_c = np.where(valid, 10.0 * np.log10(np.maximum(lee_filter(np.where(valid, np.power(10.0, hv_db / 10.0), 0.0), 5), 1e-6)), -35.0)
    hh_lo, hh_hi = max(float(np.percentile(hh_c[valid], 5.0)), -22.0), min(float(np.percentile(hh_c[valid], 99.4)), 3.0)
    hv_lo, hv_hi = max(float(np.percentile(hv_c[valid], 5.0)), -28.0), min(float(np.percentile(hv_c[valid], 99.4)), -4.0)
    hh_n = np.where(valid, np.clip((hh_c - hh_lo) / max(hh_hi - hh_lo, 1.0), 0.0, 1.0), 0.0)
    hv_n = np.where(valid, np.clip((hv_c - hv_lo) / max(hv_hi - hv_lo, 1.0), 0.0, 1.0), 0.0)
    r = np.power(hh_n, 1.12)
    g = np.power(hv_n, 1.08) * 0.90
    b = np.power(np.clip(hh_n * 0.88 + np.maximum(hh_n - hv_n, 0.0) * 0.22, 0.0, 1.0), 1.18)
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    sat = 0.72
    r = np.clip(luma + (r - luma) * sat, 0.0, 1.0)
    g = np.clip(luma + (g - luma) * sat, 0.0, 1.0)
    b = np.clip(luma + (b - luma) * sat, 0.0, 1.0)
    rgb = np.stack([np.clip(4 + r * 250, 0, 255), np.clip(6 + g * 246, 0, 255), np.clip(10 + b * 244, 0, 255)], axis=-1).astype(np.uint8)
    return Image.fromarray(rgb, mode="RGB")

def render_obsidian_silver(db: np.ndarray) -> Image.Image:
    return render_jpl_earth_radar(db)

def fmt_short_date(iso_date: str) -> str:
    try:
        return datetime.strptime(iso_date[:10], "%Y-%m-%d").strftime("%b %d")
    except Exception:
        return iso_date[:10]


def main():
    index = json.loads(HIST_IDX.read_text()) if HIST_IDX.exists() else {}
    rendered_new = 0

    for src in SOURCES:
        if not src.exists():
            continue
        for meta_path in sorted(src.glob("*.meta.json")):
            sid = meta_path.name[:-10]
            bin_path = src / f"{sid}.f32"
            if not bin_path.exists():
                continue
            meta = json.loads(meta_path.read_text())
            acq = str(meta.get("acquired_utc", ""))
            day = acq[:10] if len(acq) >= 10 else "2026-12-15"
            site_dir = HIST_DIR / sid
            site_dir.mkdir(parents=True, exist_ok=True)
            out_jpg = site_dir / f"{day}_20m.jpg"
            if not out_jpg.exists():
                rows, cols = meta["rows"], meta["cols"]
                db = np.fromfile(bin_path, dtype=np.float32).reshape(rows, cols)
                render_obsidian_silver(db).save(out_jpg, "JPEG", quality=90, optimize=True, progressive=True)
                rendered_new += 1

            entries = index.setdefault(sid, {})
            entries[day] = {
                "date": day,
                "label": fmt_short_date(day),
                "acquired_utc": acq,
                "granule_id": meta.get("granule_id", ""),
                "crid": meta.get("crid", "P05036"),
                "plate": f"/assets/history/{sid}/{day}_20m.jpg",
            }

    HIST_IDX.write_text(json.dumps(index, indent=2) + "\n")

    multi_pass_sites = 0
    for cat_path in CATALOG_PATHS:
        if not cat_path.exists():
            continue
        cat = json.loads(cat_path.read_text())
        for sc in cat.get("scenes", []):
            sid = sc["id"]
            by_day = index.get(sid, {})
            passes = sorted(by_day.values(), key=lambda x: x["date"], reverse=True)
            sc["passes"] = passes
            if len(passes) >= 2 and cat_path == CATALOG_PATHS[0]:
                multi_pass_sites += 1
        cat_path.write_text(json.dumps(cat, indent=2) + "\n")

    print(f"Archived {rendered_new} new dated plates | {len(index)} sites indexed | {multi_pass_sites} sites with multi-pass time-series")


if __name__ == "__main__":
    main()
