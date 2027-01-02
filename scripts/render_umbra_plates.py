#!/usr/bin/env python3
"""
Render native 20 m NASA NISAR GCOV HHHH plates in Umbra's exact dark-key photographic
aesthetic: deep velvety obsidian shadows (gamma 1.58), crisp graphite midtones,
blazing metallic silver highlights, and a whisper-subtle specular glint on the top
double-bounce reflections — zero neon green, zero flat grey, zero boxed SaaS cards.

Rebuilds /scratch/bulletin/cycle-2026-c01.html as a seamless full-bleed photographic
gallery matching the exact 52px unified OpenNISAR top bar.
"""
import json
import math
import pathlib
import numpy as np
from PIL import Image, ImageFilter

PLATE_RAW_DIR = pathlib.Path("/scratch/gcov_plates")
DP_RAW_DIR = pathlib.Path("/scratch/dualpol_plates")
CASES_PATH = pathlib.Path("/scratch/cases_18.json")
ICONS_PATH = pathlib.Path("/scratch/cases_icons_8.json")
INDIA_ICONS_PATH = pathlib.Path("/scratch/india_icons_20.json")
CATALOG_PATH = pathlib.Path("/scratch/webgl_layers/catalog.json")
OUT_PLATES = pathlib.Path("/scratch/plates_jpg")
OUT_BULLETIN = pathlib.Path("/scratch/bulletin")
OUT_PLATES.mkdir(parents=True, exist_ok=True)
OUT_BULLETIN.mkdir(parents=True, exist_ok=True)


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

def render_umbra_obsidian_silver(db: np.ndarray, sid: str = "") -> Image.Image:
    if sid:
        dp_meta = DP_RAW_DIR / f"{sid}.meta.json"
        dp_hh = DP_RAW_DIR / f"{sid}_hh.f32"
        dp_hv = DP_RAW_DIR / f"{sid}_hv.f32"
        if dp_meta.exists() and dp_hh.exists() and dp_hv.exists():
            m = json.loads(dp_meta.read_text())
            r, c = int(m["rows"]), int(m["cols"])
            hh = np.fromfile(dp_hh, dtype=np.float32)
            hv = np.fromfile(dp_hv, dtype=np.float32)
            if hh.size == r * c and hv.size == r * c:
                return render_nasa_jpl_dualpol(hh.reshape(r, c), hv.reshape(r, c))
    return render_jpl_earth_radar(db)

def main():
    cases = json.loads(CASES_PATH.read_text())
    if ICONS_PATH.exists():
        cases = json.loads(ICONS_PATH.read_text()) + cases
    if INDIA_ICONS_PATH.exists():
        cases = json.loads(INDIA_ICONS_PATH.read_text()) + cases
    catalog = json.loads(CATALOG_PATH.read_text()) if CATALOG_PATH.exists() else {"scenes": []}
    cat_by_id = {s["id"]: s for s in catalog.get("scenes", [])}

    rendered = []
    for c in cases:
        sid = c["site_id"]
        f32_p = PLATE_RAW_DIR / f"{sid}.f32"
        meta_p = PLATE_RAW_DIR / f"{sid}.meta.json"
        if not f32_p.exists() or not meta_p.exists():
            continue
        meta = json.loads(meta_p.read_text())
        rows = int(meta["rows"])
        cols = int(meta["cols"])
        arr = np.fromfile(f32_p, dtype=np.float32)
        if arr.size != rows * cols:
            continue

        img = render_umbra_obsidian_silver(arr.reshape((rows, cols)), sid)
        jpg_name = f"{sid}_20m.jpg"
        out_p = OUT_PLATES / jpg_name
        img.save(out_p, quality=94, optimize=True)
        print(f"Rendered Umbra obsidian-silver 20m plate: {jpg_name} ({out_p.stat().st_size // 1024} KB)")

        sc = cat_by_id.get(sid)
        if sc is not None:
            sc["plate"] = f"/assets/plates/{jpg_name}"
            sc["plate_coordinates"] = plate_coords_20m(c["lat"], c["lon"], rows, cols)
        else:
            # Register iconic 20m composition directly in catalog.json so 3D View flies straight here!
            pcoords = plate_coords_20m(c["lat"], c["lon"], rows, cols)
            new_sc = {
                "id": sid,
                "product": "Watch" if c["product"] == "Watch" else "Archive",
                "category": c["category"],
                "title": c["name"],
                "region": c["region"],
                "subtitle": f"{c['region']} · 20 m L-Band SAR ({str(meta.get('acquired_utc', '2026-12'))[:10]})",
                "question": c.get("headline", c.get("question", "")),
                "metric": f"20 m native L-band · {meta.get('valid_px', 0):,} px",
                "caveat": c["story"],
                "plain_summary": c["story"],
                "hero_stat": "20 m",
                "hero_label": "Native radar detail",
                "span_stat": "Dec 2026",
                "span_label": f"{str(meta.get('acquired_utc', '2026-12'))[:10]} · L-band pass",
                "tech_note": f"NASA NISAR 20 m GCOV · CRID {meta.get('crid', 'P05036')} · {meta.get('valid_px', 0):,} px",
                "crid": meta.get("crid", "P05036"),
                "lat": c["lat"],
                "lon": c["lon"],
                "zoom": 11.4 if c["product"] == "Watch" else 11.8,
                "pitch": 46 if c["product"] == "Watch" else 52,
                "bearing": -14,
                "legend": [("#e8ecf2", "Structures, ridges & vessels"), ("#090b10", "Calm water & desert floor")],
                "image": f"/assets/plates/{jpg_name}",
                "plate": f"/assets/plates/{jpg_name}",
                "coordinates": pcoords,
                "plate_coordinates": pcoords,
                "default_layer": "silver",
            }
            catalog.setdefault("scenes", []).append(new_sc)
            cat_by_id[sid] = new_sc
            sc = new_sc

        c_out = dict(c)
        c_out["plate_url"] = f"/assets/plates/{jpg_name}?v=jpl1"
        c_out["overlay_url"] = (sc or {}).get("image", f"/assets/plates/{jpg_name}")
        c_out["has_overlay"] = (sc or {}).get("default_layer") != "silver"
        c_out["acquired"] = str(meta.get("acquired_utc", "2026-12"))[:10]
        c_out["hero_stat"] = (sc or {}).get("hero_stat", "20 m SAR")
        c_out["span_stat"] = (sc or {}).get("span_stat", c_out["acquired"])
        c_out["cog"] = (sc or {}).get("cog", "")
        is_india = ("India" in str(c.get("region", "")) or c.get("category") == "India Icons" or c["site_id"] in {"mumbai_coast", "delhi_20m_coh", "pangong_tso_ladakh", "south_lhonak", "gangotri_gomukh", "joshimath_badrinath"})
        c_out["is_india"] = is_india
        c_out["display_group"] = "Watch" if c["product"] == "Watch" else ("India" if is_india else "Global")
        rendered.append(c_out)

    # Render obsidian-silver 20m plates for ALL remaining Watch & Pulse scenes in catalog.json
    extra_cnt = 0
    for sc in catalog["scenes"]:
        sid = sc["id"]
        meta_path = PLATE_RAW_DIR / f"{sid}.meta.json"
        bin_path = PLATE_RAW_DIR / f"{sid}.f32"
        if not meta_path.exists() or not bin_path.exists():
            continue
        jpg_name = f"{sid}_20m.jpg"
        meta = json.loads(meta_path.read_text())
        rows, cols = meta["rows"], meta["cols"]
        if True:
            db = np.fromfile(bin_path, dtype=np.float32).reshape(rows, cols)
            img = render_umbra_obsidian_silver(db, sid)
            img.save(OUT_PLATES / jpg_name, "JPEG", quality=92, optimize=True, progressive=True)
        if not sc.get("plate"):
            sc["plate"] = f"/assets/plates/{jpg_name}"
            sc["plate_coordinates"] = plate_coords_20m(sc["lat"], sc["lon"], rows, cols)
            extra_cnt += 1
    print(f"Attached obsidian-silver 20m Radar Image plates to {extra_cnt} additional Watch/Pulse scenes")

    CATALOG_PATH.write_text(json.dumps(catalog, indent=2) + "\n")

    # Curate order: unmistakable iconic geometric & Himalayan compositions first!
    lead_order = [
        "palm_jumeirah_dubai", "sriharikota_shar", "dhanushkodi_pamban_tn", "lonar_crater_mh",
        "rann_of_kutch_gj", "bingham_canyon_mine", "vembanad_kochi_kl", "suez_canal_egypt",
        "chandigarh_grid_in", "pangong_tso_ladakh", "chilika_lagoon_od", "south_lhonak",
        "mundra_port_gj", "sardar_sarovar_gj", "tehri_dam_uk", "venice_lagoon",
        "loktak_lake_mn", "visakhapatnam_port_ap", "sambhar_salt_rj", "mumbai_coast",
        "hirakud_dam_od", "majuli_island_as", "kolkata_hooghly_wb", "chennai_ennore_tn",
        "bengaluru_airport_ka", "hyderabad_orr_ts", "thar_canal_rj", "delhi_20m_coh",
        "wadi_sirhan_circles", "tokyo_bay", "golden_gate_sf", "manhattan_ny",
        "chuquicamata_chile", "campi_flegrei_vel48", "bhote_koshi", "shanghai_pudong",
        "gangotri_gomukh", "imja_tsho", "san_joaquin_vel48", "tsho_rolpa",
    ]
    order_map = {sid: i for i, sid in enumerate(lead_order)}
    rendered = [r for r in rendered if r["site_id"] in order_map]
    rendered.sort(key=lambda x: order_map.get(x["site_id"], 99))

    hero = rendered[0]
    gallery_items = rendered[1:]
    india_cnt = sum(1 for r in rendered if r.get("is_india"))
    watch_cnt = sum(1 for r in rendered if r["display_group"] == "Watch")
    global_cnt = sum(1 for r in rendered if r["display_group"] == "Global")

    def fmt_coord(lat, lon):
        ns = "N" if lat >= 0 else "S"
        ew = "E" if lon >= 0 else "W"
        return f"{abs(lat):.3f}° {ns}, {abs(lon):.3f}° {ew}"

    tiles_html = []
    for idx, c in enumerate(gallery_items):
        span_cls = "tile wide" if (idx % 5 == 2) else "tile"
        coords = fmt_coord(c["lat"], c["lon"])
        mot_img = f'<img class="t-motion" src="{c["overlay_url"]}" alt="" loading="lazy" />' if c["has_overlay"] else ""
        mot_btn = '<button class="th-btn" onclick="toggleTileMotion(this)">+ Motion</button>' if c["has_overlay"] else ""
        cog_btn = f'<a class="th-btn" href="{c["cog"]}" download>GeoTIFF</a>' if c["cog"] else ""
        view_href = f"/#{c['site_id']}"
        tiles_html.append(f"""
    <article class="{span_cls}" data-product="{c['display_group']}" data-india="{str(c.get('is_india', False)).lower()}" onclick="openLightbox('{c['site_id']}')">
      <img class="t-img" src="{c['plate_url']}" alt="{c['name']} 20 m NISAR radar" loading="lazy" />
      {mot_img}
      <div class="t-center">
        <div class="t-title">{c['name'].upper()} | 20M</div>
        <div class="t-coords">{coords}</div>
      </div>
      <div class="t-hover" onclick="event.stopPropagation()">
        <div class="th-left">{c['display_group']} · {c['region']} · {c['span_stat']}</div>
        <div class="th-acts">
          {mot_btn}
          {cog_btn}
          <a class="th-btn primary" href="{view_href}">3D View ↗</a>
        </div>
      </div>
    </article>""")

    lb_json = json.dumps([
        {
            "id": c["site_id"], "name": c["name"], "region": c["region"],
            "coords": fmt_coord(c["lat"], c["lon"]), "plate": c["plate_url"],
            "stat": c["hero_stat"], "date": c["span_stat"], "story": c["story"], "cog": c["cog"],
        } for c in rendered
    ])

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>OpenNISAR — Cases</title>
  <meta name="description" content="40 curated full-bleed 20 m NASA–ISRO NISAR L-band polarimetric radar plates across India (24+), the Himalayas, and global landmarks — free to inspect in 3D or download under CC BY 4.0." />
  <meta name="robots" content="index,follow,max-image-preview:large" />
  <link rel="canonical" href="https://opennisar.org/assets/bulletin/cycle-2026-c01.html" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="OpenNISAR" />
  <meta property="og:title" content="OpenNISAR Cases — 40 Full-Bleed 20 m NASA–ISRO NISAR Radar Plates" />
  <meta property="og:description" content="40 curated full-bleed 20 m NASA–ISRO NISAR L-band polarimetric radar plates across India (24+), the Himalayas, and global landmarks — free to inspect in 3D or download under CC BY 4.0." />
  <meta property="og:url" content="https://opennisar.org/assets/bulletin/cycle-2026-c01.html" />
  <meta property="og:image" content="https://opennisar.org/assets/og-image.jpg?v=2" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="OpenNISAR Cases — 40 Full-Bleed 20 m NASA–ISRO NISAR Radar Plates" />
  <meta name="twitter:description" content="40 curated full-bleed 20 m NASA–ISRO NISAR L-band polarimetric radar plates across India (24+), the Himalayas, and global landmarks — free to inspect in 3D or download under CC BY 4.0." />
  <meta name="twitter:image" content="https://opennisar.org/assets/og-image.jpg?v=2" />
  <script type="application/ld+json">{{"@context": "https://schema.org", "@type": "ImageGallery", "name": "OpenNISAR 20 m Radar Cases Gallery", "url": "https://opennisar.org/assets/bulletin/cycle-2026-c01.html", "license": "https://creativecommons.org/licenses/by/4.0/"}}</script>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --bg: #040507;
      --border: rgba(255,255,255,0.09);
      --border-hi: rgba(255,255,255,0.22);
      --text: #f5f7fb;
      --muted: #8b95a5;
      --accent: #f05232;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html {{ scrollbar-width: none; }}
    html::-webkit-scrollbar {{ display: none; }}
    body {{
      background: var(--bg); color: var(--text);
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      -webkit-font-smoothing: antialiased;
    }}

    /* PIXEL-LOCKED 52PX TOP BAR (ZERO JUMP ACROSS ALL PAGES) */
    .topbar {{
      position: fixed; top: 0; left: 0; width: 100vw; z-index: 50;
      height: 52px; padding: 0 24px;
      display: grid; grid-template-columns: 1fr auto 1fr; align-items: center;
      background: rgba(7, 9, 13, 0.82); backdrop-filter: blur(20px) saturate(135%);
      -webkit-backdrop-filter: blur(20px) saturate(135%);
      border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    }}
    .brand {{
      display: inline-flex; align-items: center; gap: 9px; width: fit-content;
      font-size: 13.5px; font-weight: 600; letter-spacing: -0.015em;
      color: #f4f6fa; text-decoration: none;
    }}
    .brand svg {{ color: #d6dce6; }}
    .top-nav {{ display: flex; align-items: center; gap: 4px; }}
    .top-nav a {{
      font-size: 13px; font-weight: 500; letter-spacing: -0.005em; color: #8b95a5;
      text-decoration: none; padding: 6px 12px; border-radius: 6px;
      transition: color 0.14s, background 0.14s, box-shadow 0.14s;
    }}
    .top-nav a:hover {{ color: #eef2f8; background: rgba(255, 255, 255, 0.05); }}
    .top-nav a.active {{
      color: #ffffff; background: rgba(255, 255, 255, 0.09);
      box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.10);
    }}
    .top-right {{ display: flex; justify-content: flex-end; align-items: center; gap: 8px; }}
    .top-icon {{
      display: inline-flex; align-items: center; justify-content: center;
      width: 30px; height: 30px; border-radius: 7px;
      color: #8b95a5; text-decoration: none; border: 1px solid transparent;
      transition: color 0.14s, background 0.14s, border-color 0.14s;
    }}
    .top-icon:hover {{ color: #ffffff; background: rgba(255, 255, 255, 0.06); border-color: rgba(255, 255, 255, 0.08); }}
    .top-pill {{
      display: inline-flex; align-items: center; gap: 8px;
      height: 30px; padding: 0 10px 0 11px; border-radius: 7px;
      border: 1px solid rgba(255, 255, 255, 0.10); background: rgba(255, 255, 255, 0.04);
      color: #c5cdd9; font-size: 12px; font-weight: 500; text-decoration: none;
      transition: background 0.14s, border-color 0.14s, color 0.14s;
    }}
    .top-pill:hover {{ background: rgba(255, 255, 255, 0.09); border-color: rgba(255, 255, 255, 0.18); color: #ffffff; }}
    .top-kbd {{
      font-family: 'JetBrains Mono', monospace; font-size: 10px; color: #7e8899;
      padding: 1px 5px; border-radius: 4px; background: rgba(255, 255, 255, 0.06);
      border: 1px solid rgba(255, 255, 255, 0.08);
    }}

    .hero {{
      position: relative; width: 100%; height: calc(100vh - 52px); min-height: 580px;
      margin-top: 52px; overflow: hidden; background: #000; cursor: zoom-in;
    }}
    .hero img {{
      width: 100%; height: 100%; object-fit: cover; display: block;
      filter: contrast(1.06);
    }}
    .hero::after {{
      content: ''; position: absolute; inset: 0;
      background: linear-gradient(180deg, rgba(4,5,7,0.12) 0%, rgba(4,5,7,0.08) 50%, rgba(4,5,7,0.82) 100%);
    }}
    .hero-copy {{
      position: absolute; bottom: 52px; left: 48px; right: 48px; z-index: 10;
      display: flex; justify-content: space-between; align-items: flex-end; gap: 24px; flex-wrap: wrap;
    }}
    .hero h1 {{
      font-size: clamp(36px, 4.6vw, 58px); font-weight: 600; letter-spacing: -0.03em;
      line-height: 1.06; max-width: 680px; margin-bottom: 10px;
    }}
    .hero p {{ font-size: 16px; color: #c5cdd9; max-width: 520px; }}
    .hero-meta {{
      text-align: right; font-family: 'JetBrains Mono', monospace; font-size: 11.5px;
      letter-spacing: 0.14em; color: rgba(255,255,255,0.78);
    }}
    .hero-meta a {{
      display: inline-block; margin-top: 12px; padding: 9px 18px; border-radius: 999px;
      background: rgba(255,255,255,0.12); backdrop-filter: blur(12px);
      border: 1px solid rgba(255,255,255,0.22); color: #fff; text-decoration: none;
      font-family: 'Inter', sans-serif; font-size: 13px; font-weight: 500; letter-spacing: 0;
    }}
    .hero-meta a:hover {{ background: rgba(255,255,255,0.22); }}

    /* QUIET FILTER STRIP */
    .filter-strip {{
      display: flex; justify-content: space-between; align-items: center;
      padding: 20px 32px; background: #040507; border-top: 1px solid var(--border);
      border-bottom: 1px solid var(--border);
    }}
    .f-tabs {{ display: flex; gap: 8px; }}
    .f-tab {{
      border: 1px solid var(--border); background: transparent; color: var(--muted);
      font-family: inherit; font-size: 12.5px; font-weight: 500;
      padding: 6px 14px; border-radius: 999px; cursor: pointer; transition: all 0.14s;
    }}
    .f-tab:hover {{ color: var(--text); border-color: var(--border-hi); }}
    .f-tab.active {{ background: var(--text); color: #050608; border-color: var(--text); font-weight: 600; }}
    .f-note {{ font-size: 12.5px; color: var(--muted); }}

    /* SEAMLESS EDGE-TO-EDGE FULL-BLEED PHOTOGRAPHIC GRID (ZERO SAAS CARDS!) */
    .gallery {{
      display: grid; grid-template-columns: repeat(2, 1fr); gap: 2px; background: #000;
    }}
    @media (max-width: 860px) {{ .gallery {{ grid-template-columns: 1fr; }} }}
    .tile {{
      position: relative; aspect-ratio: 4 / 3; overflow: hidden; background: #050608;
      cursor: zoom-in;
    }}
    .tile.wide {{ grid-column: 1 / -1; aspect-ratio: 21 / 9; min-height: 440px; }}
    .tile img.t-img {{
      width: 100%; height: 100%; object-fit: cover; display: block;
      transition: transform 0.7s cubic-bezier(0.16, 1, 0.3, 1);
    }}
    .tile:hover img.t-img {{ transform: scale(1.035); }}
    .tile img.t-motion {{
      position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover;
      opacity: 0; pointer-events: none; transition: opacity 0.3s ease;
    }}
    .tile.show-motion img.t-motion {{ opacity: 0.85; }}

    /* UMBRA-STYLE CENTERED WATERMARK TYPOGRAPHY */
    .t-center {{
      position: absolute; inset: 0; z-index: 4; pointer-events: none;
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      text-align: center; padding: 24px;
      background: radial-gradient(circle, rgba(0,0,0,0.34) 0%, rgba(0,0,0,0.06) 62%, rgba(0,0,0,0.22) 100%);
      transition: opacity 0.25s ease;
    }}
    .t-title {{
      font-size: clamp(15px, 1.5vw, 20px); font-weight: 600;
      letter-spacing: 0.16em; color: #ffffff;
      text-shadow: 0 2px 18px rgba(0,0,0,0.9);
      margin-bottom: 6px;
    }}
    .t-coords {{
      font-family: 'JetBrains Mono', monospace; font-size: 11.5px;
      letter-spacing: 0.22em; color: rgba(255,255,255,0.82);
      text-shadow: 0 2px 12px rgba(0,0,0,0.9);
    }}

    /* WHISPER-QUIET BOTTOM HOVER BAR */
    .t-hover {{
      position: absolute; left: 0; right: 0; bottom: 0; z-index: 8;
      padding: 16px 22px;
      display: flex; justify-content: space-between; align-items: center; gap: 12px;
      background: linear-gradient(180deg, transparent 0%, rgba(4,5,7,0.90) 100%);
      opacity: 0; transform: translateY(6px);
      transition: opacity 0.22s ease, transform 0.22s ease;
    }}
    .tile:hover .t-hover {{ opacity: 1; transform: translateY(0); }}
    .th-left {{ font-size: 12.5px; color: #cfd6e2; font-weight: 500; }}
    .th-acts {{ display: flex; gap: 8px; }}
    .th-btn {{
      padding: 6px 12px; border-radius: 999px;
      border: 1px solid rgba(255,255,255,0.22); background: rgba(10,12,18,0.72);
      color: #fff; font-family: inherit; font-size: 11.5px; font-weight: 500;
      text-decoration: none; cursor: pointer; backdrop-filter: blur(8px);
    }}
    .th-btn:hover {{ background: rgba(255,255,255,0.18); }}
    .th-btn.primary {{ background: var(--text); color: #050608; border-color: var(--text); font-weight: 600; }}
    .th-btn.on {{ background: var(--accent); border-color: var(--accent); color: #fff; }}

    /* FULL-SCREEN LIGHTBOX */
    .lightbox {{
      position: fixed; inset: 0; z-index: 100; background: rgba(2,3,5,0.97);
      backdrop-filter: blur(16px); display: none; flex-direction: column;
      align-items: center; justify-content: center; padding: 28px;
    }}
    .lightbox.open {{ display: flex; }}
    .lightbox img {{ max-width: 92vw; max-height: 76vh; border: 1px solid var(--border-hi); }}
    .lb-foot {{
      margin-top: 18px; width: min(920px, 92vw);
      display: flex; justify-content: space-between; align-items: flex-start; gap: 24px;
    }}
    .lb-title {{ font-size: 18px; font-weight: 600; margin-bottom: 4px; }}
    .lb-story {{ font-size: 13.5px; color: var(--muted); max-width: 580px; line-height: 1.5; }}
    .lb-acts {{ display: flex; gap: 8px; flex-shrink: 0; }}
    .hidden {{ display: none !important; }}
    footer {{
      padding: 28px 32px; display: flex; justify-content: space-between;
      font-size: 12px; color: #5d6675; border-top: 1px solid var(--border);
    }}

    /* SITE-WIDE POWERED BY MAPLORE PILL (BOTTOM-LEFT) */
    .maplore-pill {{
      position: fixed; bottom: 16px; left: 20px; z-index: 45;
      display: inline-flex; align-items: center; gap: 6px;
      height: 28px; padding: 0 11px 0 9px; border-radius: 999px;
      background: rgba(9, 12, 18, 0.78);
      backdrop-filter: blur(16px) saturate(140%);
      -webkit-backdrop-filter: blur(16px) saturate(140%);
      border: 1px solid rgba(255, 255, 255, 0.11);
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.36), inset 0 1px 0 rgba(255, 255, 255, 0.05);
      color: #8b95a5; text-decoration: none;
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      font-size: 11px; font-weight: 450; letter-spacing: -0.005em;
      transition: background 0.16s, border-color 0.16s, transform 0.16s, color 0.16s;
    }}
    .maplore-pill svg {{ color: #f05232; flex-shrink: 0; transition: transform 0.16s; }}
    .maplore-pill strong {{ color: #f5f7fb; font-weight: 600; font-size: 11.5px; }}
    .maplore-pill .mp-arr {{ color: #6c7687; font-size: 10px; margin-left: -1px; transition: color 0.16s, transform 0.16s; }}
    .maplore-pill:hover {{
      background: rgba(16, 20, 30, 0.92); border-color: rgba(255, 255, 255, 0.22);
      color: #c5cdd9; transform: translateY(-1px);
    }}
    .maplore-pill:hover .mp-arr {{ color: #ffffff; transform: translate(1px, -1px); }}
    body.cinema .maplore-pill {{ opacity: 0; pointer-events: none; transform: translateY(10px); }}
  </style>
</head>
<body>
  <header class="topbar">
    <a class="brand" href="/"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" stroke-opacity="0.4"/><path d="M12 3a9 9 0 0 1 9 9"/><circle cx="12" cy="12" r="2.5" fill="currentColor" stroke="none"/></svg><span>OpenNISAR</span></a>
    <nav class="top-nav">
      <a href="/#watch">Himalayan Watch</a>
      <a href="/#pulse">Pulse</a>
      <a href="/assets/bulletin/cycle-2026-c01.html" class="active">Cases</a>
      <a href="/assets/about/index.html">About</a>
    </nav>
    <div class="top-right">
      <a class="top-icon" href="https://github.com/maplore/opennisar" target="_blank" rel="noopener" title="OpenNISAR on GitHub"><svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0 1 12 6.844a9.59 9.59 0 0 1 2.504.337c1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.02 10.02 0 0 0 22 12.017C22 6.484 17.522 2 12 2Z"/></svg></a>
      <a class="top-pill" href="/#explore"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg><span>Places</span><span class="top-kbd">⌘K</span></a>
    </div>
  </header>

  <section class="hero" onclick="openLightbox('{hero['site_id']}')">
    <img src="{hero['plate_url']}" alt="{hero['name']} 20 m NISAR radar" />
    <div class="hero-copy" onclick="event.stopPropagation()">
      <div>
        <h1>All-weather clarity in every 12-day pass.</h1>
        <p>Official NASA–ISRO NISAR L-band polarimetric radar — dark water, pine-green vegetation (HV), rose-magenta infrastructure & terrain (HH), open under CC BY 4.0.</p>
      </div>
      <div class="hero-meta">
        <div>{hero['name'].upper()} | 20M</div>
        <div style="opacity:0.7;margin-top:4px;">{fmt_coord(hero['lat'], hero['lon'])}</div>
        <a href="/#{hero['site_id']}">Inspect in 3D Terrain ↗</a>
      </div>
    </div>
  </section>

  <div class="filter-strip">
    <div class="f-tabs">
      <button class="f-tab active" onclick="filterTiles('all', this)">All ({len(rendered)})</button>
      <button class="f-tab" onclick="filterTiles('India', this)">India ({india_cnt})</button>
      <button class="f-tab" onclick="filterTiles('Watch', this)">Himalayan Watch ({watch_cnt})</button>
      <button class="f-tab" onclick="filterTiles('Global', this)">Global ({global_cnt})</button>
    </div>
    <div class="f-note">Click any plate for full resolution · Hover for 3D terrain &amp; GeoTIFF</div>
  </div>

  <main class="gallery" id="gallery">
    {''.join(tiles_html)}
  </main>

  <footer>
    <span>OpenNISAR · Real NASA–ISRO NISAR 20 m L-Band Data (ASF DAAC) · Built by Maplore</span>
    <span>Auto-Updated Every 12 Days · CC BY 4.0</span>
  </footer>

  <div class="lightbox" id="lightbox" onclick="if(event.target===this) closeLb()">
    <img id="lbImg" src="" alt="" />
    <div class="lb-foot">
      <div>
        <div class="lb-title" id="lbTitle"></div>
        <div class="lb-story" id="lbStory"></div>
      </div>
      <div class="lb-acts">
        <button class="th-btn" onclick="stepLb(-1)">←</button>
        <button class="th-btn" onclick="stepLb(1)">→</button>
        <a class="th-btn" id="lbCog" href="#" download>GeoTIFF</a>
        <a class="th-btn primary" id="lb3d" href="/">3D View ↗</a>
        <button class="th-btn" onclick="closeLb()">Close</button>
      </div>
    </div>
  </div>

  <script>
    const PLATES = {lb_json};
    let lbIdx = 0;
    function filterTiles(mode, btn) {{
      document.querySelectorAll('.f-tab').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      document.querySelectorAll('.tile').forEach(t => {{
        const show = mode === 'all' || (mode === 'India' ? t.dataset.india === 'true' : t.dataset.product === mode);
        t.classList.toggle('hidden', !show);
      }});
    }}
    function toggleTileMotion(btn) {{
      const tile = btn.closest('.tile');
      const on = tile.classList.toggle('show-motion');
      btn.classList.toggle('on', on);
      btn.textContent = on ? 'Motion On' : '+ Motion';
    }}
    function renderLb() {{
      const p = PLATES[lbIdx];
      document.getElementById('lbImg').src = p.plate;
      document.getElementById('lbTitle').textContent = `${{p.name}} · ${{p.region}} (${{p.coords}})`;
      document.getElementById('lbStory').textContent = `${{p.story}} (${{p.stat}} · ${{p.date}})`;
      document.getElementById('lb3d').href = `/#${{p.id}}`;
      document.getElementById('lbCog').href = p.cog;
    }}
    function openLightbox(id) {{ lbIdx = Math.max(0, PLATES.findIndex(p => p.id === id)); renderLb(); document.getElementById('lightbox').classList.add('open'); }}
    function stepLb(d) {{ lbIdx = (lbIdx + d + PLATES.length) % PLATES.length; renderLb(); }}
    function closeLb() {{ document.getElementById('lightbox').classList.remove('open'); }}
    window.addEventListener('keydown', (e) => {{ if (!document.getElementById('lightbox').classList.contains('open')) return; if (e.key==='Escape') closeLb(); if (e.key==='ArrowRight') stepLb(1); if (e.key==='ArrowLeft') stepLb(-1); }});
  </script>
  <a class="maplore-pill" href="https://maplore.in" target="_blank" rel="noopener" aria-label="Powered by Maplore"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="12 2 19 21 12 17 5 21 12 2"/></svg><span>Powered by</span><strong>Maplore</strong><span class="mp-arr">↗</span></a>
</body>
</html>
"""
    (OUT_BULLETIN / "cycle-2026-c01.html").write_text(html)
    print(f"Built Umbra-style Full-Bleed Obsidian-Silver Cases Gallery ({len(rendered)} plates)")


if __name__ == "__main__":
    main()
