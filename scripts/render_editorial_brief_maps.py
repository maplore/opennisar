#!/usr/bin/env python3
"""
Render newsroom-grade editorial Context + NISAR Radar maps (1280x720) for all 58
curated OpenNISAR Cases (7 Himalayan Watch + 25 India + 26 Global).

- Transparent RGBA Ground Shift PNGs (/assets/layers/*.png): composited directly
  onto desaturated slate-charcoal Esri satellite basemap.
- Full-frame 20 m NISAR Dual-Pol plates (/assets/plates/*_20m.jpg): real L-band
  backscatter intensity is alpha-keyed (dark water/noise -> transparent, strong
  structural/surface scatterers -> luminous editorial cyan/amber overlay) onto
  the desaturated satellite basemap inside a 1px cartographic analysis window.
"""
import json, math, os, io, sys
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

CATALOG_PATH = "/srv/studio-nisar/assets/layers/catalog.json"
ASSETS_ROOT = "/srv/studio-nisar/assets"
OUT_DIR = "/srv/studio-nisar/assets/bulletin/briefs"
os.makedirs(OUT_DIR, exist_ok=True)

W, H = 1280, 720
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

# Curated landmark callouts for flagship sites; remaining sites get an automatic crisp primary callout
LANDMARKS = {
    "south_lhonak": [
        (88.198, 27.911, "Moraine Dam Breach", "Oct 2023 GLOF"),
        (88.184, 27.916, "Glacial Lake Basin", "5,200 m"),
        (88.192, 27.926, "North Lateral Ridge", "Creep Zone"),
    ],
    "joshimath_badrinath": [
        (79.566, 30.556, "Marwari & Singhdhar", "Subsidence"),
        (79.553, 30.546, "NH-7 Corridor", "Helang–Badrinath"),
        (79.575, 30.566, "Alaknanda Toe Gorge", "Erosion"),
    ],
    "bhote_koshi": [
        (85.377, 28.271, "Rasuwa–Syabrubesi", "Active Slide"),
        (85.383, 28.282, "Trade Highway", "Nepal–Tibet"),
        (85.368, 28.258, "Bhote Koshi Gorge", "Hydro"),
    ],
    "kinnaur_nigulsari": [
        (78.268, 31.529, "Nigulsari Scarp", "NH-5 Rockfall"),
        (78.277, 31.536, "Sutlej Valley Floor", "1,650 m"),
    ],
    "chungthang_teesta": [
        (88.646, 27.604, "Teesta-III Dam Site", "Oct 2023 Breach"),
        (88.638, 27.612, "Lachen–Lachung Confluence", "Town"),
    ],
    "imja_tsho": [
        (86.927, 27.899, "Imja Terminal Moraine", "5,010 m"),
        (86.941, 27.901, "Calving Glacier Front", "Khumbu"),
    ],
    "chorabari_kedarnath": [
        (79.061, 30.748, "Chorabari Headwall", "3,960 m"),
        (79.067, 30.735, "Kedarnath Valley", "Mandakini"),
    ],
    "campi_flegrei_vel48": [
        (14.139, 40.827, "Pozzuoli Uplift Center", "+12.9 cm/yr"),
        (14.122, 40.841, "Solfatara Crater", "Caldera"),
    ],
    "mexico_city_vel48": [
        (-99.133, 19.433, "Historic Lakebed Core", "-16.2 cm/yr"),
        (-99.072, 19.436, "AICM Runway Apron", "Aquifer"),
    ],
    "delhi_20m_coh": [
        (77.248, 28.656, "Yamuna Bridges", "Floodplain"),
        (77.120, 28.556, "Dwarka / IGI Aquifer", "Urban"),
    ],
    "mumbai_coast": [
        (72.877, 19.076, "Thane Creek & Mithi", "Coastal"),
        (72.825, 18.995, "Western Reclamation", "Arabian Sea"),
    ],
    "jakarta_north": [
        (106.845, -6.120, "Penjaringan Sea Wall", "Subsidence"),
        (106.883, -6.105, "Tanjung Priok Port", "Java Sea"),
    ],
    "venice_lagoon": [
        (12.335, 45.437, "Historic Canal Core", "Lagoon"),
        (12.426, 45.426, "MOSE Flood Barriers", "Lido Inlet"),
    ],
    "sriharikota_shar": [
        (80.230, 13.720, "Satish Dhawan Space Centre", "ISRO Launch Pads"),
        (80.175, 13.695, "Pulicat Lagoon Barrier", "Bay of Bengal"),
    ],
    "lonar_crater_mh": [
        (76.507, 19.976, "Lonar Impact Rim", "1.8 km Basalt"),
    ],
    "rann_of_kutch_gj": [
        (69.720, 23.810, "Salt Pan Geometries", "Great Rann"),
    ],
    "dhanushkodi_pamban_tn": [
        (79.350, 9.210, "Pamban Rail Corridor", "Rameswaram Spit"),
    ],
    "chandigarh_grid_in": [
        (76.779, 30.733, "Sector Grid & Capitol", "Le Corbusier"),
        (76.818, 30.742, "Sukhna Lake", "Shivalik Foothills"),
    ],
    "palm_jumeirah_dubai": [
        (55.134, 25.118, "Palm Fronds & Crescent", "Reclaimed Coast"),
    ],
    "suez_canal_egypt": [
        (32.350, 30.340, "Great Bitter Lake", "Shipping Lanes"),
    ],
    "bingham_canyon_mine": [
        (-112.146, 40.522, "Kennecott Open-Pit Terraces", "1.2 km Deep"),
    ],
    "golden_gate_sf": [
        (-122.478, 37.819, "Golden Gate Strait", "San Francisco Bay"),
    ],
    "manhattan_ny": [
        (-74.006, 40.713, "Lower Manhattan & Hudson", "Urban Backscatter"),
    ],
    "kilauea_hawaii": [
        (-155.283, 19.407, "Halemaʻumaʻu Crater", "Caldera"),
        (-155.242, 19.376, "East Rift Zone", "Deformation"),
    ],
    "san_andreas_parkfield": [
        (-120.432, 35.899, "San Andreas Fault Trace", "Parkfield"),
    ],
    "mount_etna": [
        (14.993, 37.751, "Etna Summit Craters", "3,357 m"),
    ],
}

WATCH_LEAD_IDS = [
    "south_lhonak", "joshimath_badrinath", "bhote_koshi",
    "kinnaur_nigulsari", "chungthang_teesta", "imja_tsho", "chorabari_kedarnath"
]

def lonlat_to_world_px(lon, lat, z):
    n = 2.0 ** z
    x = (lon + 180.0) / 360.0 * n * 256.0
    lat_rad = math.radians(max(-85.05, min(85.05, lat)))
    y = (1.0 - math.log(math.tan(lat_rad) + 1.0 / math.cos(lat_rad)) / math.pi) / 2.0 * n * 256.0
    return x, y

def fetch_tile(args):
    z, tx, ty = args
    url = f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{ty}/{tx}"
    req = Request(url, headers={"User-Agent": "OpenNISAR-Cartographer/1.0"})
    try:
        with urlopen(req, timeout=12) as r:
            im = Image.open(io.BytesIO(r.read())).convert("RGB")
            return (tx, ty, im)
    except Exception:
        return (tx, ty, Image.new("RGB", (256, 256), (14, 18, 26)))

def choose_zoom(bbox, is_plate_only=False):
    west, south, east, north = bbox
    target_w = W * (0.64 if is_plate_only else 0.72)
    target_h = H * (0.68 if is_plate_only else 0.76)
    for z in range(13, 7, -1):
        x0, y0 = lonlat_to_world_px(west, north, z)
        x1, y1 = lonlat_to_world_px(east, south, z)
        if (x1 - x0) <= target_w and (y1 - y0) <= target_h:
            return z
    return 9

def key_radar_plate_to_rgba(im_rgb, is_watch=False):
    """Turn an opaque 20 m NISAR Dual-Pol JPEG into a crisp translucent editorial radar overlay:
    dark water/low backscatter -> transparent; strong structural/surface backscatter -> luminous cyan-teal/warm highlights."""
    arr = np.asarray(im_rgb.convert("RGB"), dtype=np.float32)
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    p35 = float(np.percentile(lum, 35))
    p94 = float(np.percentile(lum, 94))
    span = max(12.0, p94 - p35)
    norm = np.clip((lum - p35) / span, 0.0, 1.0)
    # Power curve isolates crisp structural scatterers without washing out underlying satellite detail
    sig = np.power(norm, 1.25)
    alpha = np.clip(sig * 218.0, 0.0, 218.0)

    # Editorial radar palette: cool cyan-blue mid-scatterers -> crisp ice/amber peak scatterers
    # Keeps a hint of real Dual-Pol color differentiation while looking unified with WSJ/NYT graphics
    r_c = np.clip(35.0 + 215.0 * np.power(sig, 1.55) + 0.22 * (arr[:, :, 0] - lum), 0, 255)
    g_c = np.clip(145.0 + 95.0 * np.power(sig, 0.95) + 0.20 * (arr[:, :, 1] - lum), 0, 255)
    b_c = np.clip(215.0 + 40.0 * (1.0 - sig) + 0.15 * (arr[:, :, 2] - lum), 0, 255)
    if is_watch:
        r_c = np.clip(235.0 * np.power(sig, 0.85) + 20.0, 0, 255)
        g_c = np.clip(95.0 + 135.0 * np.power(sig, 1.35), 0, 255)
        b_c = np.clip(55.0 + 90.0 * np.power(sig, 1.8), 0, 255)

    rgba = np.stack([r_c, g_c, b_c, alpha], axis=-1).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA")

def render_one(scene, fig_code):
    sid = scene["id"]
    lat, lon = scene["lat"], scene["lon"]
    img_rel = scene.get("image") or ""
    is_plate_only = img_rel.endswith(".jpg") or "/plates/" in img_rel

    bbox = scene.get("bbox")
    if not bbox and scene.get("coordinates"):
        c = scene["coordinates"]
        bbox = [c[0][0], c[2][1], c[1][0], c[0][1]]
    if not bbox and scene.get("plate_coordinates"):
        c = scene["plate_coordinates"]
        bbox = [c[0][0], c[2][1], c[1][0], c[0][1]]
    if not bbox:
        bbox = [lon - 0.12, lat - 0.08, lon + 0.12, lat + 0.08]

    # Clamp overly wide bboxes for iconic plates so the editorial frame stays crisp and focused
    if is_plate_only:
        half_lon = min(0.20, max(0.06, (bbox[2] - bbox[0]) * 0.5))
        half_lat = min(0.14, max(0.045, (bbox[3] - bbox[1]) * 0.5))
        bbox = [lon - half_lon, lat - half_lat, lon + half_lon, lat + half_lat]

    z = choose_zoom(bbox, is_plate_only=is_plate_only)
    cx, cy = lonlat_to_world_px(lon, lat, z)
    left, top = cx - W / 2.0, cy - H / 2.0
    right, bottom = cx + W / 2.0, cy + H / 2.0

    tx0, tx1 = int(math.floor(left / 256.0)), int(math.floor(right / 256.0))
    ty0, ty1 = int(math.floor(top / 256.0)), int(math.floor(bottom / 256.0))

    tile_jobs = [(z, tx, ty) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)]
    canvas = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), (12, 16, 22))
    with ThreadPoolExecutor(max_workers=8) as ex:
        for tx, ty, im in ex.map(fetch_tile, tile_jobs):
            canvas.paste(im, ((tx - tx0) * 256, (ty - ty0) * 256))

    crop_x = int(round(left - tx0 * 256))
    crop_y = int(round(top - ty0 * 256))
    base = canvas.crop((crop_x, crop_y, crop_x + W, crop_y + H))

    # WSJ/WaPo desaturated slate-charcoal basemap
    base = ImageEnhance.Color(base).enhance(0.18)
    base = ImageEnhance.Brightness(base).enhance(0.76)
    base = ImageEnhance.Contrast(base).enhance(1.14)
    base = base.convert("RGBA")

    is_watch = scene.get("product") == "Watch"
    if img_rel.startswith("/assets/"):
        ov_path = os.path.join(ASSETS_ROOT, img_rel[len("/assets/"):])
        if os.path.exists(ov_path):
            raw_ov = Image.open(ov_path)
            if is_plate_only or raw_ov.mode != "RGBA":
                ov = key_radar_plate_to_rgba(raw_ov, is_watch=is_watch)
            else:
                ov = raw_ov.convert("RGBA")
                r, g, b, a = ov.split()
                a = a.point(lambda v: int(v * 0.88))
                ov = Image.merge("RGBA", (r, g, b, a))

            ox0, oy0 = lonlat_to_world_px(bbox[0], bbox[3], z)
            ox1, oy1 = lonlat_to_world_px(bbox[2], bbox[1], z)
            ow = max(4, int(round(ox1 - ox0)))
            oh = max(4, int(round(oy1 - oy0)))
            ov_r = ov.resize((ow, oh), Image.Resampling.LANCZOS)
            px_x = int(round(ox0 - left))
            px_y = int(round(oy0 - top))
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            layer.paste(ov_r, (px_x, px_y))
            base = Image.alpha_composite(base, layer)

            frame_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            fd = ImageDraw.Draw(frame_ov)
            fd.rectangle([px_x, px_y, px_x + ow, px_y + oh], outline=(255, 255, 255, 56), width=1)
            base = Image.alpha_composite(base, frame_ov)

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    f_mono_sm = ImageFont.truetype(FONT_MONO, 13)
    f_lbl = ImageFont.truetype(FONT_BOLD, 14)
    f_tag = ImageFont.truetype(FONT_MONO, 12)
    accent = (240, 82, 50, 255) if is_watch else (56, 168, 248, 255)

    mode_lbl = "CONTEXT + 20M RADAR" if is_plate_only else "CONTEXT + 12-DAY SHIFT"
    stamp = f"{fig_code} · {mode_lbl} · {(scene.get('span_stat') or 'DEC 2026').upper()}"
    tw = draw.textlength(stamp, font=f_mono_sm)
    draw.rounded_rectangle([24, 22, 68 + tw, 52], radius=5, fill=(7, 10, 16, 218), outline=(255, 255, 255, 42), width=1)
    draw.ellipse([36, 33, 44, 41], fill=accent)
    draw.text((52, 30), stamp, font=f_mono_sm, fill=(230, 236, 245, 255))

    landmarks = LANDMARKS.get(sid) or [(lon, lat, scene["title"][:28], scene.get("hero_stat") or "20 m L-Band")]
    used_y = []
    for lm_lon, lm_lat, label, tag in landmarks:
        lx, ly = lonlat_to_world_px(lm_lon, lm_lat, z)
        px, py = int(round(lx - left)), int(round(ly - top))
        px = max(60, min(W - 300, px))
        py = max(84, min(H - 80, py))
        pill_y = py
        for uy in used_y:
            if abs(pill_y - uy) < 34:
                pill_y = uy + 36
        used_y.append(pill_y)
        draw.ellipse([px - 7, py - 7, px + 7, py + 7], fill=(accent[0], accent[1], accent[2], 75))
        draw.ellipse([px - 4, py - 4, px + 4, py + 4], fill=accent, outline=(255, 255, 255, 255), width=2)
        draw.line([(px + 5, py), (px + 26, pill_y)], fill=(255, 255, 255, 180), width=1)
        w_lbl = draw.textlength(label, font=f_lbl)
        w_tag = draw.textlength(tag, font=f_tag) if tag else 0
        pw = int(w_lbl + (w_tag + 12 if tag else 0) + 20)
        x0, y0 = px + 26, pill_y - 14
        draw.rounded_rectangle([x0, y0, x0 + pw, y0 + 28], radius=4, fill=(6, 9, 15, 224), outline=(255, 255, 255, 52), width=1)
        draw.text((x0 + 10, y0 + 6), label, font=f_lbl, fill=(248, 250, 253, 255))
        if tag:
            draw.text((x0 + 10 + w_lbl + 10, y0 + 7), tag, font=f_tag, fill=(158, 168, 184, 255))

    m_per_px = 156543.03392 * math.cos(math.radians(lat)) / (2.0 ** z)
    target_km = 5 if (5000.0 / m_per_px) <= 220 else (2 if (2000.0 / m_per_px) <= 220 else (10 if (10000.0 / m_per_px) <= 220 else 20))
    bar_px = max(60, min(220, int(round((target_km * 1000.0) / m_per_px))))
    bx1, by = W - 28, H - 28
    bx0 = bx1 - bar_px
    draw.rounded_rectangle([bx0 - 14, by - 26, bx1 + 12, by + 10], radius=4, fill=(6, 9, 15, 200), outline=(255, 255, 255, 34), width=1)
    draw.line([(bx0, by), (bx1, by)], fill=(240, 244, 250, 230), width=2)
    draw.line([(bx0, by - 5), (bx0, by + 1)], fill=(240, 244, 250, 230), width=2)
    draw.line([(bx1, by - 5), (bx1, by + 1)], fill=(240, 244, 250, 230), width=2)
    draw.text((bx0, by - 20), f"{target_km} km   ·   N ↑", font=f_tag, fill=(205, 214, 226, 255))

    out = Image.alpha_composite(base, overlay).convert("RGB")
    out_path = os.path.join(OUT_DIR, f"{sid}_editorial.jpg")
    out.save(out_path, "JPEG", quality=91, optimize=True)
    return f"OK {sid}: z={z} ({os.path.getsize(out_path)//1024} KB)"

def main():
    cat = json.load(open(CATALOG_PATH))
    scenes = {s["id"]: s for s in cat["scenes"]}
    targets = []
    idx = 1
    for sid in WATCH_LEAD_IDS:
        if sid in scenes:
            targets.append((scenes[sid], f"FIG. {idx:02d}"))
            idx += 1
    for s in cat["scenes"]:
        if s["product"] == "Archive":
            targets.append((s, f"FIG. {idx:02d}"))
            idx += 1

    # Optional CLI filter for fast preview
    only = set(sys.argv[1:])
    if only:
        targets = [t for t in targets if t[0]["id"] in only]

    with ThreadPoolExecutor(max_workers=6) as ex:
        for res in ex.map(lambda t: render_one(t[0], t[1]), targets):
            print(res)
    print(f"TOTAL RENDERED: {len(targets)}")

if __name__ == "__main__":
    main()
