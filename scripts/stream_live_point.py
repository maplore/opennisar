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


def render_obsidian_silver_b64(db: np.ndarray) -> str:
    valid = np.isfinite(db) & (db > -40.0) & (db < 20.0)
    if valid.sum() < 200:
        return ""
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
    img = img.filter(ImageFilter.UnsharpMask(radius=1.1, percent=95, threshold=2))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88, optimize=True)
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
