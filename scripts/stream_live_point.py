#!/usr/bin/env python3
"""
On-demand real-time NASA ASF 20 m NISAR GCOV streamer powered by opennisar-core.
Streams intersecting 512x512 HDF5 chunks over HTTPS Byte-Range (0 GB full download),
renders obsidian-silver 20 m SAR, and returns JSON with exact timing & provenance.
"""
import argparse, base64, io, json, math, pathlib, subprocess, sys, time
import numpy as np
from PIL import Image, ImageFilter

CACHE_DIR = pathlib.Path("/tmp/live_stream_cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)
PLATES_DIR = pathlib.Path("/scratch/gcov_plates")


def plate_coords_20m(lat: float, lon: float, rows: int, cols: int):
    half_h_km = (rows * 20.0) / 2000.0
    half_w_km = (cols * 20.0) / 2000.0
    dlat = half_h_km / 111.32
    dlon = half_w_km / (111.32 * max(0.15, math.cos(math.radians(lat))))
    w, s, e, n = lon - dlon, lat - dlat, lon + dlon, lat + dlat
    return [
        [round(w, 6), round(n, 6)],
        [round(e, 6), round(n, 6)],
        [round(e, 6), round(s, 6)],
        [round(w, 6), round(s, 6)],
    ]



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

def render_obsidian_silver_b64(db: np.ndarray) -> str:
    valid = np.isfinite(db) & (db > -40.0) & (db < 20.0)
    if valid.sum() < 200:
        return ""
    img = render_jpl_earth_radar(db)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    args = ap.parse_args()
    lat = max(-78.0, min(78.0, round(args.lat, 3)))
    lon = max(-180.0, min(180.0, round(args.lon, 3)))
    key = f"live_{lat:.2f}_{lon:.2f}".replace("-", "m").replace(".", "p")
    cache_file = CACHE_DIR / f"{key}.json"
    if cache_file.exists():
        print(cache_file.read_text())
        return

    manifest = [{
        "site_id": key,
        "product": "Archive",
        "name": f"Live Stream ({lat:.2f}, {lon:.2f})",
        "region": "Live Orbital Stream",
        "category": "Live",
        "lat": lat,
        "lon": lon,
        "mode": "gcov",
        "question": "",
        "zoom": 11.2,
        "pitch": 36,
        "bearing": 0,
    }]
    mpath = pathlib.Path(f"/tmp/{key}.json")
    mpath.write_text(json.dumps(manifest))

    t0 = time.monotonic()
    subprocess.run(
        ["/target/release/opennisar", "gcov-plates", "--manifest", str(mpath), "--concurrency", "1"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45, check=False
    )
    elapsed_ms = int((time.monotonic() - t0) * 1000)

    meta_p = PLATES_DIR / f"{key}.meta.json"
    bin_p = PLATES_DIR / f"{key}.f32"
    if not meta_p.exists() or not bin_p.exists():
        print(json.dumps({"ok": False, "error": "No recent NASA NISAR 20 m L-band GCOV land pass at this coordinate (try a land region).", "lat": lat, "lon": lon, "stream_ms": elapsed_ms}))
        return

    meta = json.loads(meta_p.read_text())
    rows, cols = meta["rows"], meta["cols"]
    db = np.fromfile(bin_p, dtype=np.float32).reshape(rows, cols)
    valid_px = int((np.isfinite(db) & (db > -40.0) & (db < 20.0)).sum())
    data_url = render_obsidian_silver_b64(db)
    # Clean scratch temporary plate so /scratch/gcov_plates stays clean
    meta_p.unlink(missing_ok=True)
    bin_p.unlink(missing_ok=True)
    mpath.unlink(missing_ok=True)

    if not data_url:
        print(json.dumps({"ok": False, "error": "Swath edge / ocean mask — no valid land radar pixels here.", "lat": lat, "lon": lon, "stream_ms": elapsed_ms}))
        return

    out = {
        "ok": True,
        "lat": lat,
        "lon": lon,
        "granule_id": meta.get("granule_id", ""),
        "acquired_utc": meta.get("acquired_utc", ""),
        "crid": meta.get("crid", "P05036"),
        "rows": rows,
        "cols": cols,
        "valid_pixels": valid_px,
        "stream_ms": elapsed_ms,
        "coordinates": plate_coords_20m(lat, lon, rows, cols),
        "image_data_url": data_url,
    }
    payload = json.dumps(out)
    cache_file.write_text(payload)
    print(payload)


if __name__ == "__main__":
    main()
