#!/usr/bin/env python3
"""
Render 12 newsroom-grade editorial Context + 12-Day Ground Shift maps (1280x720)
for OpenNISAR Investigative Briefs (/assets/bulletin/cycle-2026-c01.html).

Follows Robert Simmon's data-journalism cartography principles:
  1. Desaturated, calmed satellite basemap so foreground data pops (WaPo/WSJ style)
  2. Exact Web Mercator compositing of real NISAR Ground Shift raster overlays
  3. Crisp landmark callout pins + accurate metric scale bar
"""
import json, math, os, io
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

CATALOG_PATH = "/srv/studio-nisar/assets/layers/catalog.json"
ASSETS_ROOT = "/srv/studio-nisar/assets"
OUT_DIR = "/srv/studio-nisar/assets/bulletin/briefs"
os.makedirs(OUT_DIR, exist_ok=True)

W, H = 1280, 720
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

BRIEFS = [
    ("south_lhonak", "FIG. 01", [
        (88.198, 27.911, "Moraine Dam Breach", "Oct 2023 GLOF"),
        (88.184, 27.916, "Glacial Lake Basin", "5,200 m"),
        (88.192, 27.926, "North Lateral Ridge", "Creep Zone"),
    ]),
    ("joshimath_badrinath", "FIG. 02", [
        (79.566, 30.556, "Marwari & Singhdhar", "Subsidence"),
        (79.553, 30.546, "NH-7 Corridor", "Helang–Badrinath"),
        (79.575, 30.566, "Alaknanda Toe Gorge", "Erosion"),
    ]),
    ("bhote_koshi", "FIG. 03", [
        (85.377, 28.271, "Rasuwa–Syabrubesi", "Active Slide"),
        (85.383, 28.282, "Trade Highway", "Nepal–Tibet"),
        (85.368, 28.258, "Bhote Koshi Gorge", "Hydro"),
    ]),
    ("kinnaur_nigulsari", "FIG. 04", [
        (78.268, 31.529, "Nigulsari Scarp", "NH-5 Rockfall"),
        (78.277, 31.536, "Sutlej Valley Floor", "1,650 m"),
    ]),
    ("chungthang_teesta", "FIG. 05", [
        (88.646, 27.604, "Teesta-III Dam Site", "Oct 2023 Breach"),
        (88.638, 27.612, "Lachen–Lachung Confluence", "Town"),
    ]),
    ("imja_tsho", "FIG. 06", [
        (86.927, 27.899, "Imja Terminal Moraine", "5,010 m"),
        (86.941, 27.901, "Calving Glacier Front", "Khumbu"),
    ]),
    ("chorabari_kedarnath", "FIG. 07", [
        (79.061, 30.748, "Chorabari Headwall", "3,960 m"),
        (79.067, 30.735, "Kedarnath Valley", "Mandakini"),
    ]),
    ("campi_flegrei_vel48", "FIG. 08", [
        (14.139, 40.827, "Pozzuoli Uplift Center", "+12.9 cm/yr"),
        (14.122, 40.841, "Solfatara Crater", "Caldera"),
    ]),
    ("mexico_city_vel48", "FIG. 09", [
        (-99.133, 19.433, "Historic Lakebed Core", "-16.2 cm/yr"),
        (-99.072, 19.436, "AICM Runway Apron", "Aquifer"),
    ]),
    ("delhi_20m_coh", "FIG. 10", [
        (77.248, 28.656, "Yamuna Bridges", "Floodplain"),
        (77.120, 28.556, "Dwarka / IGI Aquifer", "Urban"),
    ]),
    ("mumbai_coast", "FIG. 11", [
        (72.877, 19.076, "Thane Creek & Mithi", "Coastal"),
        (72.825, 18.995, "Western Reclamation", "Arabian Sea"),
    ]),
    ("jakarta_north", "FIG. 12", [
        (106.845, -6.120, "Penjaringan Sea Wall", "Subsidence"),
        (106.883, -6.105, "Tanjung Priok Port", "Java Sea"),
    ]),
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

def choose_zoom(bbox, lat):
    west, south, east, north = bbox
    for z in range(13, 8, -1):
        x0, y0 = lonlat_to_world_px(west, north, z)
        x1, y1 = lonlat_to_world_px(east, south, z)
        # Want overlay to occupy roughly 48%-72% of frame height/width so context breathes
        if (x1 - x0) <= W * 0.72 and (y1 - y0) <= H * 0.76:
            return z
    return 10

def render_one(scene, fig_code, landmarks):
    sid = scene["id"]
    lat, lon = scene["lat"], scene["lon"]
    bbox = scene.get("bbox")
    if not bbox and scene.get("coordinates"):
        c = scene["coordinates"]
        bbox = [c[0][0], c[2][1], c[1][0], c[0][1]]
    if not bbox:
        bbox = [lon - 0.08, lat - 0.06, lon + 0.08, lat + 0.06]

    z = choose_zoom(bbox, lat)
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

    # WSJ/WaPo editorial basemap treatment: desaturated, calmed slate-charcoal
    base = ImageEnhance.Color(base).enhance(0.18)
    base = ImageEnhance.Brightness(base).enhance(0.76)
    base = ImageEnhance.Contrast(base).enhance(1.14)
    base = base.convert("RGBA")

    # Composite real NISAR Ground Shift overlay at exact Web Mercator coordinates
    img_rel = scene.get("image", "")
    if img_rel.startswith("/assets/"):
        ov_path = os.path.join(ASSETS_ROOT, img_rel[len("/assets/"):])
        if os.path.exists(ov_path):
            ov = Image.open(ov_path).convert("RGBA")
            ox0, oy0 = lonlat_to_world_px(bbox[0], bbox[3], z)
            ox1, oy1 = lonlat_to_world_px(bbox[2], bbox[1], z)
            ow = max(4, int(round(ox1 - ox0)))
            oh = max(4, int(round(oy1 - oy0)))
            ov_r = ov.resize((ow, oh), Image.Resampling.LANCZOS)
            # Scale alpha slightly so terrain valleys still read through
            r, g, b, a = ov_r.split()
            a = a.point(lambda v: int(v * 0.88))
            ov_r = Image.merge("RGBA", (r, g, b, a))
            px_x = int(round(ox0 - left))
            px_y = int(round(oy0 - top))
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            layer.paste(ov_r, (px_x, px_y))
            base = Image.alpha_composite(base, layer)
            # Subtle cartographic frame around the NISAR analysis window
            frame_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            fd = ImageDraw.Draw(frame_ov)
            fd.rectangle([px_x, px_y, px_x + ow, px_y + oh], outline=(255, 255, 255, 52), width=1)
            base = Image.alpha_composite(base, frame_ov)

    # Subtle edge vignette for figure polish
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    f_mono_sm = ImageFont.truetype(FONT_MONO, 13)
    f_lbl = ImageFont.truetype(FONT_BOLD, 14)
    f_tag = ImageFont.truetype(FONT_MONO, 12)

    is_watch = scene.get("product") == "Watch"
    accent = (240, 82, 50, 255) if is_watch else (56, 168, 248, 255)

    # Top-left figure stamp
    stamp = f"{fig_code} · CONTEXT + 12-DAY SHIFT · {(scene.get('span_stat') or 'DEC 2026').upper()}"
    tw = draw.textlength(stamp, font=f_mono_sm)
    draw.rounded_rectangle([24, 22, 68 + tw, 52], radius=5, fill=(7, 10, 16, 218), outline=(255, 255, 255, 42), width=1)
    draw.ellipse([36, 33, 44, 41], fill=accent)
    draw.text((52, 30), stamp, font=f_mono_sm, fill=(230, 236, 245, 255))

    # Crisp landmark callouts
    used_y = []
    for lm_lon, lm_lat, label, tag in landmarks:
        lx, ly = lonlat_to_world_px(lm_lon, lm_lat, z)
        px, py = int(round(lx - left)), int(round(ly - top))
        if not (40 <= px <= W - 260 and 70 <= py <= H - 60):
            continue
        # Avoid vertical collision between pills
        pill_y = py
        for uy in used_y:
            if abs(pill_y - uy) < 34:
                pill_y = uy + 36
        used_y.append(pill_y)
        # Anchor dot + halo
        draw.ellipse([px - 7, py - 7, px + 7, py + 7], fill=(accent[0], accent[1], accent[2], 75))
        draw.ellipse([px - 4, py - 4, px + 4, py + 4], fill=accent, outline=(255, 255, 255, 255), width=2)
        # Leader line
        draw.line([(px + 5, py), (px + 26, pill_y)], fill=(255, 255, 255, 180), width=1)
        # Pill
        w_lbl = draw.textlength(label, font=f_lbl)
        w_tag = draw.textlength(tag, font=f_tag) if tag else 0
        pw = int(w_lbl + (w_tag + 12 if tag else 0) + 20)
        x0, y0 = px + 26, pill_y - 14
        draw.rounded_rectangle([x0, y0, x0 + pw, y0 + 28], radius=4, fill=(6, 9, 15, 224), outline=(255, 255, 255, 52), width=1)
        draw.text((x0 + 10, y0 + 6), label, font=f_lbl, fill=(248, 250, 253, 255))
        if tag:
            draw.text((x0 + 10 + w_lbl + 10, y0 + 7), tag, font=f_tag, fill=(158, 168, 184, 255))

    # Accurate metric scale bar (bottom-right)
    m_per_px = 156543.03392 * math.cos(math.radians(lat)) / (2.0 ** z)
    target_km = 5 if (5000.0 / m_per_px) <= 220 else (2 if (2000.0 / m_per_px) <= 220 else 10)
    bar_px = int(round((target_km * 1000.0) / m_per_px))
    bar_px = max(60, min(220, bar_px))
    bx1, by = W - 28, H - 28
    bx0 = bx1 - bar_px
    draw.rounded_rectangle([bx0 - 14, by - 26, bx1 + 12, by + 10], radius=4, fill=(6, 9, 15, 200), outline=(255, 255, 255, 34), width=1)
    draw.line([(bx0, by), (bx1, by)], fill=(240, 244, 250, 230), width=2)
    draw.line([(bx0, by - 5), (bx0, by + 1)], fill=(240, 244, 250, 230), width=2)
    draw.line([(bx1, by - 5), (bx1, by + 1)], fill=(240, 244, 250, 230), width=2)
    draw.text((bx0, by - 20), f"{target_km} km   ·   N ↑", font=f_tag, fill=(205, 214, 226, 255))

    out = Image.alpha_composite(base, overlay).convert("RGB")
    out_path = os.path.join(OUT_DIR, f"{sid}_editorial.jpg")
    out.save(out_path, "JPEG", quality=92, optimize=True)
    print(f"OK {sid}: z={z}, {out_path} ({os.path.getsize(out_path)//1024} KB)")

def main():
    cat = json.load(open(CATALOG_PATH))
    scenes = {s["id"]: s for s in cat["scenes"]}
    for sid, fig, lms in BRIEFS:
        if sid in scenes:
            render_one(scenes[sid], fig, lms)
        else:
            print(f"SKIP {sid}: not in catalog")

if __name__ == "__main__":
    main()
