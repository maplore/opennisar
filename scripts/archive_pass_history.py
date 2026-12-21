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


def render_obsidian_silver(db: np.ndarray) -> Image.Image:
    valid = np.isfinite(db) & (db > -40.0) & (db < 20.0)
    if valid.sum() < 200:
        return Image.fromarray(np.full((db.shape[0], db.shape[1], 3), 8, dtype=np.uint8), mode="RGB")
    vals = db[valid]
    lo = max(float(np.percentile(vals, 8.0)), -20.0)
    hi = min(float(np.percentile(vals, 99.75)), 6.0)
    if hi <= lo + 1.0:
        hi = lo + 12.0
    norm = np.clip((db - lo) / (hi - lo), 0.0, 1.0)
    norm = np.where(valid, norm, 0.0)
    tone = np.power(norm, 1.58)
    luma = 3.0 + tone * 252.0
    glint = np.clip((tone - 0.80) / 0.20, 0.0, 1.0)
    r = np.clip(luma * 0.99 + glint * 8.0, 0, 255).astype(np.uint8)
    g = np.clip(luma * 0.995 + glint * 6.0, 0, 255).astype(np.uint8)
    b = np.clip(luma * 1.01 + glint * 3.0, 0, 255).astype(np.uint8)
    img = Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB")
    return img.filter(ImageFilter.UnsharpMask(radius=1.1, percent=95, threshold=2))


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
