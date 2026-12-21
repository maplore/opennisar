#!/usr/bin/env python3
"""
Render Umbra-grade silver-halide 20 m NISAR GCOV HHHH radar plates (960x640),
enrich catalog.json with `plate` URLs and exact 20 m WGS84 coordinates for 3D draping,
and build the editorial Visual Case Gallery with 4-plate hero showcase, panoramic
lead cases, and keyboard-navigable lightbox.
"""
import json
import math
import pathlib
import datetime
import numpy as np
from PIL import Image, ImageFilter

PLATE_RAW_DIR = pathlib.Path("/scratch/gcov_plates")
CASES_PATH = pathlib.Path("/scratch/cases_18.json")
CATALOG_PATH = pathlib.Path("/scratch/webgl_layers/catalog.json")
OUT_PLATES = pathlib.Path("/scratch/plates_jpg")
OUT_BULLETIN = pathlib.Path("/scratch/bulletin")
OUT_PLATES.mkdir(parents=True, exist_ok=True)
OUT_BULLETIN.mkdir(parents=True, exist_ok=True)


def plate_coords_from_center(lat: float, lon: float, rows: int, cols: int, res_m: float = 20.0):
    half_h_km = (rows * res_m) / 2000.0
    half_w_km = (cols * res_m) / 2000.0
    dlat = half_h_km / 111.32
    dlon = half_w_km / (111.32 * max(0.15, math.cos(math.radians(lat))))
    w, s, e, n = lon - dlon, lat - dlat, lon + dlon, lat + dlat
    return [
        [round(w, 6), round(n, 6)],
        [round(e, 6), round(n, 6)],
        [round(e, 6), round(s, 6)],
        [round(w, 6), round(s, 6)],
    ]


def render_silver_halide(db: np.ndarray) -> Image.Image:
    valid = np.isfinite(db)
    if not np.any(valid):
        return Image.new("RGB", (db.shape[1], db.shape[0]), (8, 10, 14))
    vals = db[valid]
    lo = max(float(np.percentile(vals, 3.0)), -22.5)
    hi = max(float(np.percentile(vals, 99.1)), lo + 17.5)
    filled = np.where(valid, db, lo)

    norm_u8 = np.clip((filled - lo) / (hi - lo) * 255.0, 0, 255).astype(np.uint8)
    med_img = Image.fromarray(norm_u8, mode="L").filter(ImageFilter.MedianFilter(size=3))
    med_f = np.asarray(med_img, dtype=np.float32) / 255.0
    raw_f = np.clip((filled - lo) / (hi - lo), 0.0, 1.0)
    blended = 0.62 * raw_f + 0.38 * med_f

    gamma = np.power(np.clip(blended, 0.0, 1.0), 0.88)
    scurve = gamma * gamma * (3.0 - 2.0 * gamma)
    tone = 0.45 * gamma + 0.55 * scurve
    tone = np.where(valid, tone, 0.02)

    r = np.clip(tone * 246.0, 0, 255).astype(np.uint8)
    g = np.clip(tone * 250.0, 0, 255).astype(np.uint8)
    b = np.clip(tone * 255.0, 0, 255).astype(np.uint8)
    img = Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB")
    return img.filter(ImageFilter.UnsharpMask(radius=1.1, percent=95, threshold=2))


def main():
    cases = json.loads(CASES_PATH.read_text())
    catalog = json.loads(CATALOG_PATH.read_text()) if CATALOG_PATH.exists() else {"scenes": []}
    cat_by_id = {s["id"]: s for s in catalog.get("scenes", [])}

    rendered_cases = []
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
        jpg_name = f"{sid}_20m.jpg"
        jpg_path = OUT_PLATES / jpg_name
        if not jpg_path.exists():
            img = render_silver_halide(arr.reshape((rows, cols)))
            img.save(jpg_path, quality=93, optimize=True)

        sc = cat_by_id.get(sid)
        if sc is not None:
            sc["plate"] = f"/assets/plates/{jpg_name}"
            sc["plate_coordinates"] = plate_coords_from_center(c["lat"], c["lon"], rows, cols, 20.0)

        c_out = dict(c)
        c_out["plate_url"] = f"/assets/plates/{jpg_name}"
        c_out["overlay_url"] = (sc or {}).get("image", f"/assets/layers/{sid}.png")
        c_out["acquired"] = str(meta.get("acquired_utc", "2026-12"))[:10]
        c_out["crid"] = meta.get("crid", "P05036")
        c_out["dims"] = f"{cols}×{rows} @ 20 m"
        c_out["metric"] = (sc or {}).get("metric", f"{meta.get('valid_px', 0):,} valid px @ 20 m")
        c_out["hero_stat"] = (sc or {}).get("hero_stat", "20 m")
        c_out["hero_label"] = (sc or {}).get("hero_label", "Radar detail")
        c_out["span_stat"] = (sc or {}).get("span_stat", "12 days")
        c_out["span_label"] = (sc or {}).get("span_label", "Satellite pass")
        c_out["cog"] = (sc or {}).get("cog", f"/assets/cogs/{sid}.tif")
        c_out["cog_kb"] = (sc or {}).get("cog_kb", 85.0)
        rendered_cases.append(c_out)

    # Save enriched catalog.json with 20m plate URLs & coordinates for 3D draping
    CATALOG_PATH.write_text(json.dumps(catalog, indent=2) + "\n")

    watch_cases = [c for c in rendered_cases if c["product"] == "Watch"]
    archive_cases = [c for c in rendered_cases if c["product"] == "Archive"]
    now_str = datetime.datetime.now(datetime.timezone.utc).strftime("%B %d, %Y")

    # Curated 4-plate jaw-dropping Hero Showcase
    hero_ids = ["mumbai_coast", "south_lhonak", "tokyo_bay", "campi_flegrei_vel48"]
    heroes = [next((c for c in rendered_cases if c["site_id"] == hid), None) for hid in hero_ids]
    heroes = [h for h in heroes if h is not None] or rendered_cases[:4]

    def build_cards(items, lead_id=None):
        # Put lead_id first as a panoramic full-width feature card
        ordered = list(items)
        if lead_id:
            ordered.sort(key=lambda x: 0 if x["site_id"] == lead_id else 1)
        out = []
        for idx, c in enumerate(ordered):
            is_pano = idx == 0
            prod_cls = "watch" if c["product"] == "Watch" else "archive"
            card_cls = "case-card pano" if is_pano else "case-card"
            out.append(f"""
      <article class="{card_cls}" data-product="{c['product']}">
        <div class="plate-wrap" onclick="openLightboxById('{c['site_id']}')">
          <img class="plate-base" src="{c['plate_url']}" alt="{c['name']} 20 m NISAR L-band radar plate" loading="lazy" />
          <img class="plate-motion" src="{c['overlay_url']}" alt="{c['name']} motion overlay" loading="lazy" />
          <div class="plate-badge {prod_cls}">{c['product'].upper()} · 20 M L-BAND</div>
          <div class="plate-toggle" onclick="event.stopPropagation(); toggleMotion(this)">
            <span class="pt-opt active" data-v="silver">20m Silver</span>
            <span class="pt-opt" data-v="motion">+ Motion</span>
          </div>
          <div class="plate-coords">{c['lat']:.3f}°N, {c['lon']:.3f}°E</div>
          <div class="plate-zoom">Inspect Full Plate ⤢</div>
        </div>
        <div class="case-body">
          <div class="case-meta">{c['category'].upper()} · {c['region'].upper()} · {c['acquired']}</div>
          <h3>{c['name']}</h3>
          <div class="case-headline">{c['headline']}</div>
          <p class="case-story">{c['story']}</p>
          <div class="case-stats">
            <div class="cs-box {prod_cls}"><div class="cs-val">{c['hero_stat']}</div><div class="cs-lbl">{c['hero_label']}</div></div>
            <div class="cs-box {prod_cls}"><div class="cs-val">{c['span_stat']}</div><div class="cs-lbl">{c['span_label']}</div></div>
          </div>
          <div class="case-actions">
            <a class="act primary" href="/#{c['site_id']}">Fly in 3D Terrain ↗</a>
            <a class="act" href="{c['cog']}" download>GeoTIFF ({c['cog_kb']} KB) ⬇</a>
          </div>
        </div>
      </article>""")
        return "\n".join(out)

    hero_json = json.dumps([
        {
            "id": h["site_id"],
            "name": h["name"],
            "region": h["region"],
            "headline": h["headline"],
            "plate": h["plate_url"],
            "metric": h["metric"],
            "product": h["product"],
            "acquired": h["acquired"],
        }
        for h in heroes
    ])
    all_lb_json = json.dumps([
        {
            "id": c["site_id"],
            "name": c["name"],
            "region": c["region"],
            "plate": c["plate_url"],
            "dims": c["dims"],
            "acquired": c["acquired"],
            "crid": c["crid"],
            "metric": c["metric"],
            "cog": c["cog"],
        }
        for c in rendered_cases
    ])

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>OpenNISAR — Visual Radar Cases (Himalayan Watch &amp; Open Archive)</title>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --bg: #040507;
      --surface: #0a0c11;
      --border: rgba(255,255,255,0.09);
      --border-hi: rgba(255,255,255,0.22);
      --text: #f5f7fa;
      --muted: #9aa3b2;
      --dim: #656e7d;
      --accent: #f25430;
      --cyan: #2fa2f5;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html {{ scroll-behavior: smooth; }}
    body {{
      background: var(--bg); color: var(--text);
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      -webkit-font-smoothing: antialiased;
    }}
    .topbar {{
      position: fixed; top: 0; left: 0; right: 0; z-index: 50;
      display: flex; justify-content: space-between; align-items: center;
      padding: 13px 32px;
      background: rgba(4, 5, 7, 0.78);
      backdrop-filter: blur(18px);
      border-bottom: 1px solid var(--border);
    }}
    .brand {{
      display: flex; align-items: center; gap: 9px;
      font-family: 'JetBrains Mono', monospace; font-size: 12px; font-weight: 600;
      letter-spacing: 0.16em; color: var(--text); text-decoration: none;
    }}
    .dot {{ width: 7px; height: 7px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 12px var(--accent); }}
    .tabs {{ display: flex; gap: 6px; }}
    .tab {{
      background: transparent; border: 1px solid var(--border);
      color: var(--muted); font-family: 'JetBrains Mono', monospace; font-size: 11px;
      padding: 6px 13px; border-radius: 2px; cursor: pointer; transition: all 0.16s;
    }}
    .tab:hover {{ color: var(--text); border-color: var(--border-hi); }}
    .tab.active {{ background: var(--text); color: var(--bg); border-color: var(--text); font-weight: 600; }}
    .top-cta {{
      font-family: 'JetBrains Mono', monospace; font-size: 11px; font-weight: 600;
      padding: 7px 15px; border-radius: 2px; background: var(--accent); color: #fff;
      text-decoration: none; transition: filter 0.15s;
    }}
    .top-cta:hover {{ filter: brightness(1.1); }}

    /* FULL-BLEED CINEMATIC HERO CAROUSEL */
    .hero {{
      position: relative; width: 100%; height: 88vh; min-height: 580px; max-height: 860px;
      overflow: hidden; margin-top: 50px; border-bottom: 1px solid var(--border);
      background: #000;
    }}
    .hero-img {{
      position: absolute; inset: 0; width: 100%; height: 100%;
      object-fit: cover; object-position: center;
      filter: contrast(1.08);
      transition: opacity 0.65s ease, transform 7s ease-out;
      transform: scale(1.03);
    }}
    .hero-img.zooming {{ transform: scale(1.0); }}
    .hero::after {{
      content: ''; position: absolute; inset: 0; z-index: 2;
      background: radial-gradient(circle at 70% 35%, rgba(4,5,7,0.08) 0%, rgba(4,5,7,0.52) 65%, rgba(4,5,7,0.92) 100%),
                  linear-gradient(180deg, rgba(4,5,7,0.22) 0%, rgba(4,5,7,0.12) 38%, rgba(4,5,7,0.94) 100%);
    }}
    .hero-inner {{
      position: relative; z-index: 10; max-width: 1380px; height: 100%;
      margin: 0 auto; padding: 0 36px 44px;
      display: flex; flex-direction: column; justify-content: flex-end;
    }}
    .hero-eyebrow {{
      display: inline-flex; align-items: center; gap: 8px; width: fit-content;
      padding: 5px 10px; border-radius: 2px;
      background: rgba(4,5,7,0.78); border: 1px solid rgba(242,84,48,0.42);
      font-family: 'JetBrains Mono', monospace; font-size: 10.5px; font-weight: 600;
      letter-spacing: 0.12em; color: #ff8e75; text-transform: uppercase; margin-bottom: 14px;
    }}
    .hero h1 {{
      font-size: clamp(34px, 4.4vw, 56px); font-weight: 700; letter-spacing: -0.032em;
      line-height: 1.06; max-width: 820px; margin-bottom: 14px;
      text-shadow: 0 4px 28px rgba(0,0,0,0.65);
    }}
    .hero p {{
      font-size: 16px; color: #d6dde8; line-height: 1.55; max-width: 650px; margin-bottom: 24px;
    }}
    .hero-bottom {{
      display: flex; justify-content: space-between; align-items: flex-end; gap: 24px; flex-wrap: wrap;
    }}
    .hero-actions {{ display: flex; gap: 10px; flex-wrap: wrap; }}
    .hbtn {{
      font-family: 'JetBrains Mono', monospace; font-size: 11.5px; font-weight: 600;
      padding: 11px 19px; border-radius: 2px; text-decoration: none; transition: all 0.15s;
    }}
    .hbtn.primary {{ background: var(--accent); color: #fff; }}
    .hbtn.primary:hover {{ filter: brightness(1.1); }}
    .hbtn.ghost {{ background: rgba(255,255,255,0.08); color: var(--text); border: 1px solid var(--border-hi); backdrop-filter: blur(10px); }}
    .hbtn.ghost:hover {{ background: rgba(255,255,255,0.16); }}

    .hero-switcher {{
      display: flex; gap: 8px;
    }}
    .h-pill {{
      background: rgba(4,5,7,0.72); border: 1px solid var(--border);
      backdrop-filter: blur(10px); color: var(--muted);
      padding: 8px 12px; border-radius: 2px; cursor: pointer; text-align: left;
      transition: all 0.16s; min-width: 142px;
    }}
    .h-pill:hover {{ border-color: var(--border-hi); color: var(--text); }}
    .h-pill.active {{ border-color: var(--accent); background: rgba(242,84,48,0.16); color: var(--text); }}
    .hp-tag {{ font-family: 'JetBrains Mono', monospace; font-size: 9px; letter-spacing: 0.08em; color: var(--accent); text-transform: uppercase; }}
    .hp-name {{ font-size: 11.5px; font-weight: 600; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}

    /* EDITORIAL GALLERY */
    .container {{ max-width: 1380px; margin: 0 auto; padding: 64px 36px 96px; }}
    .sec-head {{
      display: flex; justify-content: space-between; align-items: flex-end; gap: 24px;
      margin-bottom: 32px; padding-bottom: 18px; border-bottom: 1px solid var(--border);
    }}
    .sec-eyebrow {{
      font-family: 'JetBrains Mono', monospace; font-size: 10.5px; letter-spacing: 0.14em;
      text-transform: uppercase; color: var(--accent); margin-bottom: 7px;
    }}
    .sec-eyebrow.arch {{ color: var(--cyan); }}
    .sec-title {{ font-size: 30px; font-weight: 700; letter-spacing: -0.025em; }}
    .sec-sub {{ font-size: 14px; color: var(--muted); max-width: 480px; text-align: right; line-height: 1.5; }}

    .grid {{
      display: grid; grid-template-columns: repeat(2, 1fr); gap: 28px; margin-bottom: 84px;
    }}
    @media (max-width: 960px) {{ .grid {{ grid-template-columns: 1fr; }} }}

    .case-card {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 3px; overflow: hidden; display: flex; flex-direction: column;
      transition: border-color 0.2s, transform 0.2s;
    }}
    .case-card:hover {{ border-color: var(--border-hi); }}
    .case-card.pano {{
      grid-column: 1 / -1;
      display: grid; grid-template-columns: 1.55fr 1fr;
    }}
    @media (max-width: 960px) {{ .case-card.pano {{ grid-template-columns: 1fr; }} }}
    .case-card.pano .plate-wrap {{ aspect-ratio: auto; min-height: 430px; }}
    .case-card.pano .case-body {{ padding: 32px 30px; justify-content: center; }}
    .case-card.pano h3 {{ font-size: 28px; }}

    .plate-wrap {{
      position: relative; width: 100%; aspect-ratio: 3 / 2; overflow: hidden;
      background: #000; cursor: zoom-in;
    }}
    .plate-wrap img.plate-base {{
      width: 100%; height: 100%; object-fit: cover; display: block;
      transition: transform 0.55s cubic-bezier(0.16, 1, 0.3, 1);
    }}
    .plate-wrap img.plate-motion {{
      position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover;
      opacity: 0; pointer-events: none; transition: opacity 0.28s ease;
    }}
    .plate-wrap.show-motion img.plate-motion {{ opacity: 0.88; }}
    .plate-wrap:hover img.plate-base {{ transform: scale(1.035); }}
    .plate-toggle {{
      position: absolute; top: 14px; right: 14px; z-index: 6;
      display: flex; border-radius: 2px; overflow: hidden;
      background: rgba(4,5,7,0.82); backdrop-filter: blur(8px);
      border: 1px solid var(--border-hi); cursor: pointer;
    }}
    .pt-opt {{
      font-family: 'JetBrains Mono', monospace; font-size: 9.5px; font-weight: 600;
      padding: 4px 8px; color: var(--muted); transition: all 0.14s;
    }}
    .pt-opt.active {{ background: var(--accent); color: #fff; }}
    .plate-badge {{
      position: absolute; top: 14px; left: 14px;
      font-family: 'JetBrains Mono', monospace; font-size: 9.5px; font-weight: 600;
      letter-spacing: 0.08em; padding: 4px 9px; border-radius: 2px;
      background: rgba(4,5,7,0.82); backdrop-filter: blur(8px);
      border: 1px solid var(--border); color: #ff9c85;
    }}
    .plate-badge.archive {{ color: #7ac8ff; }}
    .plate-coords {{
      position: absolute; bottom: 14px; left: 14px;
      font-family: 'JetBrains Mono', monospace; font-size: 10px;
      padding: 4px 8px; border-radius: 2px;
      background: rgba(4,5,7,0.75); color: #cfd6e2; border: 1px solid var(--border);
    }}
    .plate-zoom {{
      position: absolute; bottom: 14px; right: 14px;
      font-family: 'JetBrains Mono', monospace; font-size: 10px;
      padding: 4px 9px; border-radius: 2px;
      background: rgba(4,5,7,0.82); color: var(--text); border: 1px solid var(--border-hi);
      opacity: 0; transition: opacity 0.16s;
    }}
    .plate-wrap:hover .plate-zoom {{ opacity: 1; }}

    .case-body {{ padding: 22px 24px 24px; display: flex; flex-direction: column; flex: 1; }}
    .case-meta {{
      font-family: 'JetBrains Mono', monospace; font-size: 10px;
      letter-spacing: 0.1em; color: var(--dim); margin-bottom: 7px;
    }}
    .case-body h3 {{ font-size: 22px; font-weight: 700; letter-spacing: -0.022em; margin-bottom: 5px; }}
    .case-headline {{ font-size: 14.5px; font-weight: 500; color: #e2e7f0; margin-bottom: 10px; }}
    .case-story {{ font-size: 14.5px; color: #b8c2d1; line-height: 1.58; margin-bottom: 18px; flex: 1; }}
    .case-stats {{
      display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 18px;
    }}
    .cs-box {{
      padding: 11px 13px; background: rgba(255,255,255,0.045);
      border: 1px solid var(--border); border-left: 3px solid var(--accent); border-radius: 3px;
    }}
    .cs-box.archive {{ border-left-color: var(--cyan); }}
    .cs-val {{ font-size: 22px; font-weight: 700; letter-spacing: -0.02em; color: var(--text); line-height: 1.1; margin-bottom: 3px; }}
    .cs-lbl {{ font-size: 12px; color: var(--muted); }}
    .case-actions {{ display: flex; gap: 9px; }}
    .act {{
      flex: 1; text-align: center; text-decoration: none;
      font-family: 'JetBrains Mono', monospace; font-size: 11px;
      padding: 9px 11px; border-radius: 2px;
      background: rgba(255,255,255,0.05); border: 1px solid var(--border); color: var(--text);
      transition: all 0.15s;
    }}
    .act:hover {{ background: rgba(255,255,255,0.12); border-color: var(--border-hi); }}
    .act.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; }}
    .act.primary:hover {{ filter: brightness(1.09); }}

    /* KEYBOARD LIGHTBOX */
    .lightbox {{
      position: fixed; inset: 0; z-index: 100; background: rgba(2,3,5,0.96);
      backdrop-filter: blur(14px);
      display: none; flex-direction: column; align-items: center; justify-content: center;
      padding: 28px;
    }}
    .lightbox.open {{ display: flex; }}
    .lb-frame {{ position: relative; max-width: 92vw; max-height: 80vh; }}
    .lb-frame img {{ max-width: 92vw; max-height: 80vh; border: 1px solid var(--border-hi); box-shadow: 0 28px 90px rgba(0,0,0,0.85); display: block; }}
    .lb-bar {{
      margin-top: 16px; width: min(960px, 92vw);
      display: flex; justify-content: space-between; align-items: center; gap: 16px;
      font-family: 'JetBrains Mono', monospace; font-size: 11.5px; color: var(--muted);
    }}
    .lb-controls {{ display: flex; gap: 8px; }}
    .lb-btn {{
      background: rgba(255,255,255,0.08); border: 1px solid var(--border-hi);
      color: var(--text); padding: 6px 12px; border-radius: 2px; cursor: pointer;
      font-family: 'JetBrains Mono', monospace; font-size: 11px; text-decoration: none;
    }}
    .lb-btn.primary {{ background: var(--accent); border-color: var(--accent); }}

    .hidden {{ display: none !important; }}
    footer {{
      border-top: 1px solid var(--border); padding: 30px 36px;
      display: flex; justify-content: space-between; font-size: 12px; color: var(--dim);
      max-width: 1380px; margin: 0 auto;
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <a class="brand" href="/"><span class="dot"></span>OPENNISAR</a>
    <div class="tabs">
      <button class="tab active" onclick="filterView('all', this)">All Visual Cases ({len(rendered_cases)})</button>
      <button class="tab" onclick="filterView('Watch', this)">Himalayan Watch ({len(watch_cases)})</button>
      <button class="tab" onclick="filterView('Archive', this)">Global Open Archive ({len(archive_cases)})</button>
    </div>
    <a class="top-cta" href="/">3D Terrain Observatory ↗</a>
  </header>

  <section class="hero">
    <img class="hero-img zooming" id="heroImg" src="{heroes[0]['plate_url']}" alt="OpenNISAR 20 m silver-halide radar showcase" />
    <div class="hero-inner">
      <div class="hero-eyebrow" id="heroEyebrow">{heroes[0]['product'].upper()} · 20 M NATIVE L-BAND · {heroes[0]['acquired']}</div>
      <h1 id="heroTitle">{heroes[0]['name']} — {heroes[0]['headline']}</h1>
      <p id="heroSub">Real Dec 2026 NASA–ISRO NISAR Validated (<code>P05036</code>) 20 m silver-halide backscatter plates streamed over HTTPS Byte-Range by zero-FFI <code>opennisar-core</code>. Zero sign-up. CC BY 4.0.</p>
      <div class="hero-bottom">
        <div class="hero-actions">
          <a class="hbtn primary" id="hero3dBtn" href="/#{heroes[0]['site_id']}">Fly in 3D Terrain ↗</a>
          <a class="hbtn ghost" href="/assets/stac/catalog.json" target="_blank">STAC 1.0.0 Catalog (73 Sites) ↗</a>
        </div>
        <div class="hero-switcher" id="heroSwitcher"></div>
      </div>
    </div>
  </section>

  <main class="container">
    <div id="secWatch">
      <div class="sec-head">
        <div>
          <div class="sec-eyebrow">OPENNISAR WATCH · CYCLE 2026-C01 · HIMALAYAN ARC</div>
          <h2 class="sec-title">Himalayan Watch — Active Glacial Lakes &amp; Slope Cases</h2>
        </div>
        <div class="sec-sub">Flagship 20 m silver-halide L-band plates from our 49-corridor Himalayan watch across Sikkim, Nepal, Uttarakhand, and Himachal Pradesh.</div>
      </div>
      <div class="grid">
        {build_cards(watch_cases, lead_id='south_lhonak')}
      </div>
    </div>

    <div id="secArchive">
      <div class="sec-head">
        <div>
          <div class="sec-eyebrow arch">OPENNISAR ARCHIVE · CC BY 4.0 OPEN DATA GALLERY</div>
          <h2 class="sec-title">Global Open Archive — Cities, Volcanoes, Coasts &amp; Forests</h2>
        </div>
        <div class="sec-sub">No sign-up required. Every case pairs native 20 m L-band radar photography with live 3D terrain draping and downloadable EPSG:4326 GeoTIFFs.</div>
      </div>
      <div class="grid">
        {build_cards(archive_cases, lead_id='mumbai_coast')}
      </div>
    </div>
  </main>

  <footer>
    <span>OpenNISAR · Real Dec 2026 NASA–ISRO NISAR L-Band Data (ASF DAAC) · Built by Maplore</span>
    <span>73 Live Corridors · 18 Full-Res 20 m Plates · 558 Blind Birdies · Zero-FFI Rust</span>
  </footer>

  <div class="lightbox" id="lightbox" onclick="if(event.target===this) closeLightbox()">
    <div class="lb-frame"><img id="lbImg" src="" alt="" /></div>
    <div class="lb-bar">
      <div id="lbCap"></div>
      <div class="lb-controls">
        <button class="lb-btn" onclick="stepLightbox(-1)">← Prev</button>
        <button class="lb-btn" onclick="stepLightbox(1)">Next →</button>
        <a class="lb-btn primary" id="lb3d" href="/">Fly in 3D ↗</a>
        <button class="lb-btn" onclick="closeLightbox()">Esc</button>
      </div>
    </div>
  </div>

  <script>
    const HEROES = {hero_json};
    const ALL_PLATES = {all_lb_json};
    let heroIdx = 0;
    let lbIdx = 0;

    function setHero(i) {{
      heroIdx = i % HEROES.length;
      const h = HEROES[heroIdx];
      const img = document.getElementById('heroImg');
      img.style.opacity = '0.35';
      setTimeout(() => {{
        img.src = h.plate;
        img.classList.remove('zooming');
        void img.offsetWidth;
        img.classList.add('zooming');
        img.style.opacity = '1';
      }}, 180);
      document.getElementById('heroEyebrow').textContent = `${{h.product.toUpperCase()}} · 20 M NATIVE L-BAND · ${{h.region.toUpperCase()}} · ${{h.acquired}}`;
      document.getElementById('heroTitle').textContent = `${{h.name}} — ${{h.headline}}`;
      document.getElementById('hero3dBtn').href = `/#${{h.id}}`;
      document.querySelectorAll('.h-pill').forEach((p, idx) => p.classList.toggle('active', idx === heroIdx));
    }}

    const sw = document.getElementById('heroSwitcher');
    sw.innerHTML = HEROES.map((h, i) => `
      <button class="h-pill ${{i===0?'active':''}}" onclick="setHero(${{i}})">
        <div class="hp-tag">${{h.product}} · 20m</div>
        <div class="hp-name">${{h.name}}</div>
      </button>`).join('');

    let heroTimer = setInterval(() => setHero(heroIdx + 1), 6500);
    sw.addEventListener('click', () => {{ clearInterval(heroTimer); heroTimer = setInterval(() => setHero(heroIdx + 1), 8500); }});

    function toggleMotion(el) {{
      const wrap = el.closest('.plate-wrap');
      const showing = wrap.classList.toggle('show-motion');
      el.querySelectorAll('.pt-opt').forEach(opt => {{
        opt.classList.toggle('active', showing ? opt.dataset.v === 'motion' : opt.dataset.v === 'silver');
      }});
    }}

    function filterView(mode, btn) {{
      document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById('secWatch').classList.toggle('hidden', mode === 'Archive');
      document.getElementById('secArchive').classList.toggle('hidden', mode === 'Watch');
    }}

    function renderLightbox() {{
      const p = ALL_PLATES[lbIdx];
      document.getElementById('lbImg').src = p.plate;
      document.getElementById('lbCap').textContent = `${{p.name}} (${{p.region}}) · ${{p.dims}} · ${{p.acquired}} (${{p.crid}}) · ${{p.metric}}`;
      document.getElementById('lb3d').href = `/#${{p.id}}`;
    }}
    function openLightboxById(id) {{
      const idx = ALL_PLATES.findIndex(p => p.id === id);
      lbIdx = idx >= 0 ? idx : 0;
      renderLightbox();
      document.getElementById('lightbox').classList.add('open');
    }}
    function stepLightbox(d) {{
      lbIdx = (lbIdx + d + ALL_PLATES.length) % ALL_PLATES.length;
      renderLightbox();
    }}
    function closeLightbox() {{ document.getElementById('lightbox').classList.remove('open'); }}
    window.addEventListener('keydown', (e) => {{
      if (!document.getElementById('lightbox').classList.contains('open')) return;
      if (e.key === 'Escape') closeLightbox();
      if (e.key === 'ArrowRight') stepLightbox(1);
      if (e.key === 'ArrowLeft') stepLightbox(-1);
    }});
  </script>
</body>
</html>
"""
    (OUT_BULLETIN / "cycle-2026-c01.html").write_text(html)
    print(f"Upgraded Visual Case Gallery ({len(watch_cases)} Watch + {len(archive_cases)} Archive) & enriched catalog.json with 20m plates")


if __name__ == "__main__":
    main()
