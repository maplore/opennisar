#!/usr/bin/env python3
"""
Generate 6 clean, full-frame, zero-empty-margin cartographic radar maps from
our real streamed NASA NISAR GeoTIFF subsets in /data/subsets/ (no recycled 3-panel grids!).
"""
import glob, os
import numpy as np
import rasterio
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT_DIR = "/workspace/docs/maps"
os.makedirs(OUT_DIR, exist_ok=True)

def crop_valid(arr, pad=4):
    valid = np.isfinite(arr) & (arr != 0)
    if not valid.any():
        return arr, (0, arr.shape[0], 0, arr.shape[1])
    rows = np.where(valid.any(axis=1))[0]
    cols = np.where(valid.any(axis=0))[0]
    r0 = max(0, int(rows[0]) - pad)
    r1 = min(arr.shape[0], int(rows[-1]) + pad + 1)
    c0 = max(0, int(cols[0]) - pad)
    c1 = min(arr.shape[1], int(cols[-1]) + pad + 1)
    return arr[r0:r1, c0:c1], (r0, r1, c0, c1)

def render_map(tif_path, out_name, title, subtitle, cmap, vmin, vmax, unit, scale=1.0, log_db=False, center_med=False):
    with rasterio.open(tif_path) as src:
        arr = src.read(1).astype(np.float32)
        if src.nodata is not None and np.isfinite(src.nodata):
            arr[arr == src.nodata] = np.nan
    arr = arr * scale
    if log_db:
        arr = np.where(arr > 1e-6, 10.0 * np.log10(np.clip(arr, 1e-6, None)), np.nan)
    if center_med and np.isfinite(arr).any():
        arr = arr - np.nanmedian(arr)

    cropped, _ = crop_valid(arr)
    v_col = np.isfinite(cropped).mean(axis=0)
    good_cols = np.where(v_col > 0.25)[0]
    if len(good_cols) > 40:
        cropped = cropped[:, good_cols[0]:good_cols[-1] + 1]
    v_row = np.isfinite(cropped).mean(axis=1)
    good_rows = np.where(v_row > 0.25)[0]
    if len(good_rows) > 40:
        cropped = cropped[good_rows[0]:good_rows[-1] + 1, :]

    valid_vals = cropped[np.isfinite(cropped)]
    if vmin is None or vmax is None:
        if center_med:
            lim = float(np.percentile(np.abs(valid_vals), 97))
            vmin, vmax = -max(lim, 1e-3), max(lim, 1e-3)
        else:
            vmin, vmax = float(np.percentile(valid_vals, 2)), float(np.percentile(valid_vals, 98))

    fig, ax = plt.subplots(figsize=(10.5, 6.2), facecolor="#07090e")
    ax.set_facecolor("#0b0e16")
    im = ax.imshow(cropped, cmap=cmap, vmin=vmin, vmax=vmax, interpolation="bilinear", aspect="auto")
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_edgecolor("#252a36")
        sp.set_linewidth(0.8)

    ax.set_title(title, color="#f4f5f7", fontsize=13.5, fontweight="medium", loc="left", pad=18)
    ax.text(0.0, 1.015, subtitle, transform=ax.transAxes, color="#8d96a6", fontsize=9, family="monospace")

    cb = fig.colorbar(im, ax=ax, fraction=0.028, pad=0.02)
    cb.outline.set_edgecolor("#252a36")
    cb.ax.yaxis.set_tick_params(color="#8d96a6", labelsize=8.5)
    plt.setp(cb.ax.get_yticklabels(), color="#c5cbd6", family="monospace")
    cb.set_label(unit, color="#8d96a6", fontsize=8.5, family="monospace", labelpad=8)

    fig.tight_layout()
    out_path = os.path.join(OUT_DIR, out_name)
    fig.savefig(out_path, dpi=150, facecolor="#07090e")
    plt.close(fig)
    print(f"SAVED {out_name} | shape={cropped.shape} | valid={100*np.isfinite(cropped).mean():.1f}%")

def find_first(pattern):
    matches = sorted(glob.glob(pattern, recursive=True))
    return matches[-1] if matches else None

RAD_TO_MM = -0.2384 / (4.0 * np.pi) * 1000.0  # -18.971 mm/rad (L-band 1.257 GHz)

jobs = [
    ("mexico_city", "*displacement.tif", "map_mexico_subsidence.png",
     "Mexico City Basin — L-Band Ground Motion",
     "NASA NISAR GUNW · 80 m Native UTM · Validated P05036 · 12-Day LOS Displacement",
     "RdBu_r", None, None, "LOS Displacement (mm)", RAD_TO_MM, False, True),
    ("delhi_ncr", "*displacement.tif", "map_delhi_yamuna_motion.png",
     "Delhi NCR — Yamuna Corridor Ground Motion",
     "NASA NISAR GUNW · 80 m Native UTM · Validated P05036 · 12-Day LOS Displacement",
     "RdBu_r", None, None, "LOS Displacement (mm)", RAD_TO_MM, False, True),
    ("venezuela_20260624", "*displacement.tif", "map_venezuela_rupture.png",
     "Northern Venezuela — June 2026 Coseismic Fault Rupture",
     "NASA NISAR GUNW · 80 m Native UTM · 2026-06-20 to 2026-07-02 · >26 cm Dipole",
     "RdBu_r", None, None, "Coseismic LOS Shift (mm)", RAD_TO_MM, False, True),
    ("aravalli_hr_rj", "*coherence.tif", "map_aravalli_ridge_20m.png",
     "Aravalli Belt — 20 m Wrapped Interferometric Coherence",
     "NASA NISAR GUNW · 20 m Native UTM · Validated P05036 · Ridge Disturbance Baseline",
     "magma", 0.12, 0.88, "Coherence (0–1)", 1.0, False, False),
    ("joshimath_badrinath", "*offsets.tif", "map_joshimath_offsets.png",
     "Joshimath–Badrinath — Steep Himalayan Corridor Pixel Offsets",
     "NASA NISAR GOFF · 80 m Native UTM · Validated P05036 · SNR-Filtered",
     "coolwarm", None, None, "Slant Range Offset (m)", 0.01, False, True),
    ("assam_flood_2026", "*soil_moisture.tif", "map_assam_soil_moisture.png",
     "Assam Brahmaputra — Monsoon Topsoil Moisture (PROVISIONAL)",
     "NASA NISAR SME2 · 200 m EASE-Grid 2.0 · Quality-Flag Filtered · PROVISIONAL",
     "YlGnBu", 0.12, 0.52, "Soil Moisture (m³/m³)", 1.0, False, False),
]

all_tifs = sorted(glob.glob("/data/subsets/**/*.tif", recursive=True))
print(f"Found {len(all_tifs)} native COG subsets in /data/subsets/:")
for t in all_tifs:
    print(" ", t)

for aoi, pat, out_name, title, sub, cmap, vmin, vmax, unit, sc, log_db, cmed in jobs:
    tif = find_first(f"/data/subsets/{aoi}/**/{pat}")
    if not tif:
        # fallback match by aoi name
        cands = [t for t in all_tifs if aoi.split("_")[0] in os.path.basename(t).lower() or aoi in t.lower()]
        tif = cands[-1] if cands else None
    if tif:
        render_map(tif, out_name, title, sub, cmap, vmin, vmax, unit, sc, log_db, cmed)
    else:
        print(f"MISSING subset for {aoi} ({pat})")
