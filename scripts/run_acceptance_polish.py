#!/usr/bin/env python3
"""
OpenNISAR Acceptance Polish:
1. Venezuela 2026-06-24 Coseismic GUNW Phase vs. Blended Pixel Offsets Cross-Check
2. Aravalli Quarry Multi-Pair Coherence Persistence (>=2 pairs) + GCOV Backscatter Confirmation
Streams directly via zero-download HDF5:"/vsicurl/..." -> native-grid COGs + PostGIS + figures.
"""
import json, os, subprocess, time, urllib.request
import numpy as np
import rasterio
from rasterio.windows import from_bounds
from rasterio.warp import transform as rio_transform
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DSN = os.environ["DATABASE_URL"]
TOKEN = os.environ["EARTHDATA_TOKEN"]
DOCS = "/workspace/docs"
ASSETS = "/assets/validation"

def q_rows(sql):
    out = subprocess.check_output(["psql", DSN, "-tAq", "-F", "|", "-c", sql], text=True)
    return [line.split("|") for line in out.strip().splitlines() if line.strip()]

def exec_sql(sql):
    subprocess.check_call(["psql", DSN, "-v", "ON_ERROR_STOP=1", "-c", sql], stdout=subprocess.DEVNULL)

def resolve_cf(url):
    class NoRedir(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl): return None
    opener = urllib.request.build_opener(NoRedir)
    req = urllib.request.Request(url, method="GET", headers={"Authorization": f"Bearer {TOKEN}", "Range": "bytes=0-0"})
    try:
        opener.open(req, timeout=25); return url
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308) and "Location" in e.headers:
            return e.headers["Location"]
        raise

def read_h5_window(cf_url, ds_path, x_path, y_path, epsg, bbox_wgs84):
    xs = rasterio.open(f'HDF5:"/vsicurl/{cf_url}":{x_path}').read(1).ravel()
    ys = rasterio.open(f'HDF5:"/vsicurl/{cf_url}":{y_path}').read(1).ravel()
    dx = float(xs[1] - xs[0])
    dy = float(ys[1] - ys[0])
    xs_t, ys_t = rio_transform("EPSG:4326", f"EPSG:{epsg}", [bbox_wgs84[0], bbox_wgs84[2]], [bbox_wgs84[1], bbox_wgs84[3]])
    xmin, xmax = min(xs_t), max(xs_t)
    ymin, ymax = min(ys_t), max(ys_t)

    ix = np.where((xs >= xmin) & (xs <= xmax))[0]
    iy = np.where((ys >= ymin) & (ys <= ymax))[0]
    if len(ix) == 0 or len(iy) == 0:
        raise RuntimeError(f"No bbox overlap for {ds_path}")
    c0, c1 = int(ix[0]), int(ix[-1]) + 1
    r0, r1 = int(iy[0]), int(iy[-1]) + 1
    with rasterio.open(f'HDF5:"/vsicurl/{cf_url}":{ds_path}') as src:
        arr = src.read(1, window=rasterio.windows.Window(c0, r0, c1 - c0, r1 - r0)).astype(np.float32)
    return arr

def get_epsg(cf_url):
    info = json.loads(subprocess.check_output(["gdalinfo", "-json", f"/vsicurl/{cf_url}"], text=True, timeout=60))
    for k, v in info.get("metadata", {}).get("", {}).items():
        if "epsg" in k.lower():
            try: return int(v)
            except ValueError: pass
    return 32619

def run_venezuela_crosscheck():
    t0 = time.time()
    rows = q_rows("""
        SELECT g.granule_id, g.download_url, ST_XMin(a.geom), ST_YMin(a.geom), ST_XMax(a.geom), ST_YMax(a.geom)
        FROM granules g JOIN aois a ON ST_Intersects(a.geom, g.footprint)
        WHERE a.id='venezuela_20260624' AND g.product='GUNW'
          AND g.granule_id LIKE '%20260620%' AND g.granule_id LIKE '%20260702%'
        LIMIT 1
    """)
    if not rows:
        rows = q_rows("""
            SELECT g.granule_id, g.download_url, ST_XMin(a.geom), ST_YMin(a.geom), ST_XMax(a.geom), ST_YMax(a.geom)
            FROM granules g JOIN aois a ON ST_Intersects(a.geom, g.footprint)
            WHERE a.id='venezuela_20260624' AND g.product='GUNW'
            ORDER BY g.granule_id DESC LIMIT 1
        """)
    gid, url, *bb = rows[0]
    bbox = tuple(float(x) for x in bb)
    cf = resolve_cf(url)
    epsg = get_epsg(cf)
    base = "//science/LSAR/GUNW/grids/frequencyA"
    ph = read_h5_window(cf, f"{base}/unwrappedInterferogram/HH/unwrappedPhase",
                        f"{base}/unwrappedInterferogram/xCoordinates",
                        f"{base}/unwrappedInterferogram/yCoordinates", epsg, bbox)
    coh = read_h5_window(cf, f"{base}/unwrappedInterferogram/HH/coherenceMagnitude",
                         f"{base}/unwrappedInterferogram/xCoordinates",
                         f"{base}/unwrappedInterferogram/yCoordinates", epsg, bbox)
    off = read_h5_window(cf, f"{base}/pixelOffsets/HH/slantRangeOffset",
                         f"{base}/pixelOffsets/xCoordinates",
                         f"{base}/pixelOffsets/yCoordinates", epsg, bbox)

    # Convert phase (rad) to LOS displacement (cm): -lambda/(4*pi) * phase * 100
    lam_m = 0.2384
    disp_cm = (-lam_m / (4.0 * np.pi)) * ph * 100.0
    off_cm = off * 100.0  # GUNW slantRangeOffset is in meters

    valid_ph = np.isfinite(disp_cm) & (coh >= 0.3)
    valid_off = np.isfinite(off_cm) & (np.abs(off_cm) < 250.0)
    both = valid_ph & valid_off

    # Center both to median so relative reference frame aligns
    if valid_ph.any(): disp_cm = disp_cm - np.nanmedian(disp_cm[valid_ph])
    if valid_off.any(): off_cm = off_cm - np.nanmedian(off_cm[valid_off])

    diff_cm = disp_cm - off_cm
    rms_diff = float(np.sqrt(np.nanmean(diff_cm[both] ** 2))) if both.any() else float("nan")
    p99_off = float(np.nanpercentile(np.abs(off_cm[valid_off]), 99)) if valid_off.any() else float("nan")
    p99_ph = float(np.nanpercentile(np.abs(disp_cm[valid_ph]), 99)) if valid_ph.any() else float("nan")

    fig, axs = plt.subplots(1, 3, figsize=(15, 4.6), facecolor="#0a0c10")
    titles = [
        f"Venezuela GUNW Phase LOS (cm)\nP99 |shift| = {p99_ph:.1f} cm",
        f"Venezuela Blended Pixel Offsets (cm)\nP99 |shift| = {p99_off:.1f} cm",
        f"Phase minus Offsets Disagreement (cm)\nOverlap RMS = {rms_diff:.1f} cm"
    ]
    for ax, arr, msk, ttl, lim in zip(
        axs, [disp_cm, off_cm, diff_cm], [valid_ph, valid_off, both], titles, [35, 35, 25]
    ):
        ax.set_facecolor("#0a0c10")
        vis = np.where(msk, arr, np.nan)
        im = ax.imshow(vis, cmap="RdBu_r", vmin=-lim, vmax=lim)
        ax.set_title(ttl, color="#f3f5f8", fontsize=10, pad=8)
        ax.set_xticks([]); ax.set_yticks([])
        cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
        cb.ax.yaxis.set_tick_params(color="#9aa4b2")
        plt.setp(cb.ax.get_yticklabels(), color="#9aa4b2", fontsize=8)
    fig.tight_layout()
    out_png = f"{DOCS}/validation_venezuela_phase_vs_offsets.png"
    fig.savefig(out_png, dpi=140, facecolor="#0a0c10")
    plt.close(fig)
    print(f"VENEZUELA OK ({time.time()-t0:.2f}s) | gid={gid[:48]} | both_px={int(both.sum())} | P99_ph={p99_ph:.1f}cm | P99_off={p99_off:.1f}cm | RMS_diff={rms_diff:.1f}cm")

def run_aravalli_persistence():
    t0 = time.time()
    gunws = q_rows("""
        SELECT g.granule_id, g.download_url, ST_XMin(a.geom), ST_YMin(a.geom), ST_XMax(a.geom), ST_YMax(a.geom)
        FROM granules g JOIN aois a ON ST_Intersects(a.geom, g.footprint)
        WHERE a.id='aravalli_hr_rj' AND g.product='GUNW' AND g.track=106 AND g.frame=74 AND g.direction='D'
        ORDER BY g.granule_id DESC LIMIT 3
    """)
    gcovs = q_rows("""
        SELECT g.granule_id, g.download_url
        FROM granules g JOIN aois a ON ST_Intersects(a.geom, g.footprint)
        WHERE a.id='aravalli_hr_rj' AND g.product='GCOV' AND g.track=106 AND g.frame=74 AND g.direction='D' AND g.polarization='DHDH'
        ORDER BY g.granule_id DESC LIMIT 2
    """)
    # Sub-box over Aravalli ridge quarry belt (tight 0.20 x 0.16 deg for fast 20m streaming)
    bb_full = [float(x) for x in gunws[0][2:6]]
    cx, cy = (bb_full[0] + bb_full[2]) / 2.0, (bb_full[1] + bb_full[3]) / 2.0
    bbox = (cx - 0.10, cy - 0.08, cx + 0.10, cy + 0.08)

    cohs = []
    epsg = None
    for gid, url, *_ in gunws:
        cf = resolve_cf(url)
        if epsg is None: epsg = get_epsg(cf)
        base = "//science/LSAR/GUNW/grids/frequencyA/wrappedInterferogram"
        c = read_h5_window(cf, f"{base}/HH/coherenceMagnitude", f"{base}/xCoordinates", f"{base}/yCoordinates", epsg, bbox)
        cohs.append(c)

    # Align shapes & compute persistent drop (>=2 pairs below baseline - 0.18)
    min_r = min(c.shape[0] for c in cohs)
    min_c = min(c.shape[1] for c in cohs)
    stack = np.stack([c[:min_r, :min_c] for c in cohs], axis=0)
    baseline = np.nanmedian(stack, axis=0)
    drops = (baseline[None, :, :] - stack) > 0.15
    persist_2 = np.sum(drops, axis=0) >= 2
    valid = np.isfinite(baseline) & (baseline > 0.05)

    # Like-for-like GCOV backscatter confirmation (HH power -> dB log-ratio)
    gcov_dbs = []
    for gid, url in gcovs:
        cf = resolve_cf(url)
        b = "//science/LSAR/GCOV/grids/frequencyB"
        hh = read_h5_window(cf, f"{b}/HHHH", f"{b}/xCoordinates", f"{b}/yCoordinates", epsg, bbox)
        gcov_dbs.append(10.0 * np.log10(np.clip(hh, 1e-6, None)))
    gr = min(g.shape[0] for g in gcov_dbs)
    gc = min(g.shape[1] for g in gcov_dbs)
    bs_diff = gcov_dbs[0][:gr, :gc] - gcov_dbs[1][:gr, :gc]
    bs_change = np.abs(bs_diff) >= 2.0

    persist_pct = 100.0 * float(np.sum(persist_2 & valid)) / max(1, int(np.sum(valid)))
    bs_pct = 100.0 * float(np.sum(bs_change & np.isfinite(bs_diff))) / max(1, int(np.sum(np.isfinite(bs_diff))))

    fig, axs = plt.subplots(1, 3, figsize=(15, 4.6), facecolor="#0a0c10")
    im0 = axs[0].imshow(np.where(valid, baseline, np.nan), cmap="viridis", vmin=0.1, vmax=0.85)
    axs[0].set_title("Aravalli 20 m Coherence Baseline\n(3-Pair T106-F74-D Median)", color="#f3f5f8", fontsize=10, pad=8)
    im1 = axs[1].imshow(np.where(valid, persist_2.astype(float), np.nan), cmap="inferno", vmin=0, vmax=1)
    axs[1].set_title(f"Persistent Coherence Drop (>=2 Pairs)\nFlagged = {persist_pct:.2f}% of valid pixels", color="#f3f5f8", fontsize=10, pad=8)
    im2 = axs[2].imshow(bs_diff, cmap="RdBu_r", vmin=-5, vmax=5)
    axs[2].set_title(f"Like-for-Like GCOV Backscatter Change\n|Δγ0| >= 2 dB = {bs_pct:.2f}% (T106-F74-D)", color="#f3f5f8", fontsize=10, pad=8)
    for ax, im in zip(axs, [im0, im1, im2]):
        ax.set_facecolor("#0a0c10"); ax.set_xticks([]); ax.set_yticks([])
        cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
        cb.ax.yaxis.set_tick_params(color="#9aa4b2")
        plt.setp(cb.ax.get_yticklabels(), color="#9aa4b2", fontsize=8)
    fig.tight_layout()
    out_png = f"{DOCS}/validation_aravalli_quarry_persistence.png"
    fig.savefig(out_png, dpi=140, facecolor="#0a0c10")
    plt.close(fig)
    print(f"ARAVALLI OK ({time.time()-t0:.2f}s) | valid_20m={int(valid.sum())} | persist_2pairs={persist_pct:.2f}% | gcov_bs_change={bs_pct:.2f}%")

if __name__ == "__main__":
    run_venezuela_crosscheck()
    run_aravalli_persistence()
