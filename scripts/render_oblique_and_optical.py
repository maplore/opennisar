#!/usr/bin/env python3
"""
Render two paired visual assets for each of the 12 flagship OpenNISAR Cases:
  1. <id>_optical.jpg   — Natural-color Esri satellite image covering the EXACT
                          same 1280x720 Web Mercator viewport as <id>_editorial.jpg
                          (for pixel-accurate Optical <-> NISAR split-slider comparison).
  2. <id>_oblique3d.jpg — Floating oblique 3D terrain relief slab on pure #05070c
                          using real AWS Terrarium elevation DEM + Phong hillshading +
                          dark beveled slab skirt + real measured NISAR Ground Shift
                          glowing directly on the 3D terrain.
"""
import io, json, math, os
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

CATALOG_PATH = "/srv/studio-nisar/assets/layers/catalog.json"
ASSETS_ROOT = "/srv/studio-nisar/assets"
OUT_DIR = "/srv/studio-nisar/assets/bulletin/briefs"
os.makedirs(OUT_DIR, exist_ok=True)

W, H = 1280, 720

LEAD_IDS = [
    "south_lhonak", "joshimath_badrinath", "bhote_koshi",
    "kinnaur_nigulsari", "chungthang_teesta", "imja_tsho",
    "chorabari_kedarnath", "campi_flegrei_vel48", "mexico_city_vel48",
    "delhi_20m_coh", "mumbai_coast", "jakarta_north",
]

def lonlat_to_world_px(lon, lat, z):
    n = 2.0 ** z
    x = (lon + 180.0) / 360.0 * n * 256.0
    lat_rad = math.radians(max(-85.05, min(85.05, lat)))
    y = (1.0 - math.log(math.tan(lat_rad) + 1.0 / math.cos(lat_rad)) / math.pi) / 2.0 * n * 256.0
    return x, y

def choose_zoom(bbox):
    west, south, east, north = bbox
    for z in range(13, 8, -1):
        x0, y0 = lonlat_to_world_px(west, north, z)
        x1, y1 = lonlat_to_world_px(east, south, z)
        if (x1 - x0) <= W * 0.72 and (y1 - y0) <= H * 0.76:
            return z
    return 10

def fetch_url_img(url, fallback_rgb=(14, 18, 26)):
    req = Request(url, headers={"User-Agent": "OpenNISAR-Relief/1.0"})
    try:
        with urlopen(req, timeout=14) as r:
            return Image.open(io.BytesIO(r.read())).convert("RGB")
    except Exception:
        return Image.new("RGB", (256, 256), fallback_rgb)

def stitch_tiles(url_tmpl, z, left, top, w, h, fallback_rgb=(14, 18, 26)):
    tx0, tx1 = int(math.floor(left / 256.0)), int(math.floor((left + w) / 256.0))
    ty0, ty1 = int(math.floor(top / 256.0)), int(math.floor((top + h) / 256.0))
    jobs = [(tx, ty) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)]
    canvas = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), fallback_rgb)
    def _get(job):
        tx, ty = job
        return tx, ty, fetch_url_img(url_tmpl.format(z=z, x=tx, y=ty), fallback_rgb)
    with ThreadPoolExecutor(max_workers=8) as ex:
        for tx, ty, im in ex.map(_get, jobs):
            canvas.paste(im, ((tx - tx0) * 256, (ty - ty0) * 256))
    cx = int(round(left - tx0 * 256))
    cy = int(round(top - ty0 * 256))
    return canvas.crop((cx, cy, cx + w, cy + h))

def decode_terrarium(im_rgb):
    arr = np.asarray(im_rgb, dtype=np.float32)
    return (arr[:, :, 0] * 256.0 + arr[:, :, 1] + arr[:, :, 2] / 256.0) - 32768.0

def render_oblique_slab(dem, sat_rgb, ov_rgba, is_watch=True):
    """Vectorized museum-grade floating oblique 3D terrain relief slab on pure #05070c."""
    N = 460
    dem_s = np.asarray(Image.fromarray(dem).resize((N, N), Image.Resampling.BILINEAR), dtype=np.float32)
    sat_s = np.asarray(sat_rgb.resize((N, N), Image.Resampling.LANCZOS), dtype=np.float32)
    ov_s = np.asarray(ov_rgba.resize((N, N), Image.Resampling.LANCZOS), dtype=np.float32)

    # Smooth micro-noise slightly so facets look crisp and sculptural
    dem_min, dem_max = float(np.percentile(dem_s, 1)), float(np.percentile(dem_s, 99))
    relief = max(12.0, dem_max - dem_min)
    z_norm = np.clip((dem_s - dem_min) / relief, 0.0, 1.0)

    # Directional hillshade (NW key light + subtle cool ambient fill)
    gy, gx = np.gradient(z_norm * 42.0)
    nx, ny, nz = -gx, -gy, np.ones_like(gx)
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nz = nx / nlen, ny / nlen, nz / nlen
    lx, ly, lz = -0.55, -0.48, 0.68
    diffuse = np.clip(nx * lx + ny * ly + nz * lz, 0.0, 1.0)
    # Subtle rim/ambient so slopes read with sculptural depth
    shade = 0.24 + 0.88 * np.power(diffuse, 0.92)

    # Desaturated slate-stone terrain albedo tinted gently by real optical tone
    lum = 0.299 * sat_s[:, :, 0] + 0.587 * sat_s[:, :, 1] + 0.114 * sat_s[:, :, 2]
    stone = np.stack([
        (lum * 0.68 + 26.0) * shade,
        (lum * 0.72 + 30.0) * shade,
        (lum * 0.78 + 38.0) * shade,
    ], axis=-1)

    # Composite real NISAR Ground Shift glow directly onto the 3D terrain surface
    ov_a = (ov_s[:, :, 3:4] / 255.0) * 0.92
    ov_col = ov_s[:, :, :3] * (0.48 + 0.62 * shade[:, :, None])
    tex = np.clip(stone * (1.0 - ov_a) + ov_col * ov_a, 0, 255).astype(np.uint8)

    # Project 3D heightfield onto 1280x720 canvas (painter's algorithm back-to-front)
    out = np.zeros((H, W, 3), dtype=np.uint8)
    out[:, :] = (5, 7, 12)  # #05070c

    # Isometric-oblique projection parameters tuned for dramatic centered floating slab
    yaw = math.radians(-32.0)
    tilt = math.radians(33.0)
    cos_y, sin_y = math.cos(yaw), math.sin(yaw)
    sin_t = math.sin(tilt)

    # Adaptive vertical exaggeration: smooth museum relief without steep cliff tearing
    exag_px = 112.0 if relief > 350.0 else (68.0 if relief > 80.0 else 36.0)
    scale_xy = 1.62

    # Grid coords centered at [-N/2, N/2]
    ii, jj = np.meshgrid(np.arange(N, dtype=np.float32) - N * 0.5,
                         np.arange(N, dtype=np.float32) - N * 0.5, indexing="ij")
    rx = jj * cos_y - ii * sin_y
    ry = jj * sin_y + ii * cos_y  # depth (larger = closer to viewer)

    px = (W * 0.5 + rx * scale_xy).astype(np.int32)
    py_base = (H * 0.56 + ry * scale_xy * sin_t).astype(np.int32)
    py = (py_base - z_norm * exag_px).astype(np.int32)

    # Sort all grid cells back-to-front by rotated depth ry
    order = np.argsort(ry.ravel())
    px_f = px.ravel()[order]
    py_f = py.ravel()[order]
    pyb_f = py_base.ravel()[order]
    tex_f = tex.reshape(-1, 3)[order]
    ii_f = (ii.ravel() + N * 0.5).astype(np.int32)[order]
    jj_f = (jj.ravel() + N * 0.5).astype(np.int32)[order]

    # Draw subtle dark beveled slab skirt on the two front-facing edges (bottom & left/right)
    skirt_depth = 20
    front_mask = (ii_f >= N - 2) | (jj_f <= 1) | (jj_f >= N - 2)
    for idx in np.where(front_mask)[0]:
        x = px_f[idx]
        y0 = py_f[idx]
        y1 = min(H - 1, pyb_f[idx] + skirt_depth)
        if 1 <= x < W - 1 and 0 <= y0 < y1:
            col = (24, 28, 38) if ii_f[idx] >= N - 2 else (16, 19, 27)
            out[y0:y1, x - 1:x + 2] = col

    # Paint terrain surface back-to-front with deep vertical fill so even sheer cliffs are 100% solid
    valid = (px_f >= 2) & (px_f < W - 2) & (py_f >= 2) & (py_f < H - 14)
    vx, vy, vc = px_f[valid], py_f[valid], tex_f[valid]
    for dy in range(0, 12):
        for dx in (-1, 0, 1):
            out[vy + dy, vx + dx] = vc

    im = Image.fromarray(out, mode="RGB")
    # Gentle polish pass to blend 1px splat edges into smooth museum relief
    im = im.filter(ImageFilter.SMOOTH_MORE)
    im = ImageEnhance.Contrast(im).enhance(1.06)
    return im

def process_one(scene):
    sid = scene["id"]
    lat, lon = scene["lat"], scene["lon"]
    bbox = scene.get("bbox")
    if not bbox and scene.get("coordinates"):
        c = scene["coordinates"]
        bbox = [c[0][0], c[2][1], c[1][0], c[0][1]]
    if not bbox:
        bbox = [lon - 0.08, lat - 0.06, lon + 0.08, lat + 0.06]

    z = choose_zoom(bbox)
    cx, cy = lonlat_to_world_px(lon, lat, z)
    left, top = cx - W / 2.0, cy - H / 2.0

    # 1. Pure Optical Compare Plate (pixel-aligned with <id>_editorial.jpg)
    esri_url = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
    opt_im = stitch_tiles(esri_url, z, left, top, W, H)
    opt_path = os.path.join(OUT_DIR, f"{sid}_optical.jpg")
    opt_im.save(opt_path, "JPEG", quality=91, optimize=True)

    # 2. Floating Oblique 3D Relief Slab on Pure Black (over exact bbox)
    ox0, oy0 = lonlat_to_world_px(bbox[0], bbox[3], z)
    ox1, oy1 = lonlat_to_world_px(bbox[2], bbox[1], z)
    ow = max(64, int(round(ox1 - ox0)))
    oh = max(64, int(round(oy1 - oy0)))
    # Crop satellite over bbox
    sat_crop = opt_im.crop((
        max(0, int(round(ox0 - left))),
        max(0, int(round(oy0 - top))),
        min(W, int(round(ox1 - left))),
        min(H, int(round(oy1 - top))),
    ))
    # Fetch Terrarium DEM tiles over bbox
    dem_z = min(12, z)
    dx0, dy0 = lonlat_to_world_px(bbox[0], bbox[3], dem_z)
    dx1, dy1 = lonlat_to_world_px(bbox[2], bbox[1], dem_z)
    dw = max(32, int(round(dx1 - dx0)))
    dh = max(32, int(round(dy1 - dy0)))
    terr_url = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
    dem_rgb = stitch_tiles(terr_url, dem_z, dx0, dy0, dw, dh, fallback_rgb=(128, 0, 0))
    dem = decode_terrarium(dem_rgb)

    img_rel = scene.get("image", "")
    ov_path = os.path.join(ASSETS_ROOT, img_rel[len("/assets/"):]) if img_rel.startswith("/assets/") else ""
    ov_rgba = Image.open(ov_path).convert("RGBA") if (ov_path and os.path.exists(ov_path)) else Image.new("RGBA", (256, 256), (0, 0, 0, 0))

    slab_im = render_oblique_slab(dem, sat_crop, ov_rgba, is_watch=(scene.get("product") == "Watch"))
    slab_path = os.path.join(OUT_DIR, f"{sid}_oblique3d.jpg")
    slab_im.save(slab_path, "JPEG", quality=92, optimize=True)
    return f"OK {sid}: opt={os.path.getsize(opt_path)//1024}KB, oblique3d={os.path.getsize(slab_path)//1024}KB"

def main():
    cat = json.load(open(CATALOG_PATH))
    scenes = {s["id"]: s for s in cat["scenes"]}
    targets = [scenes[sid] for sid in LEAD_IDS if sid in scenes]
    with ThreadPoolExecutor(max_workers=4) as ex:
        for r in ex.map(process_one, targets):
            print(r)

if __name__ == "__main__":
    main()
