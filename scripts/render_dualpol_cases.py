#!/usr/bin/env python3
"""
Render sweeping 65 km x 43 km NASA-JPL / Maplore Gazette Dual-Pol (HHHH + HVHV)
color-reflected & relief-sculpted NISAR radar plates (1080x720) and rebuild the
Visual Case Gallery + enriched catalog.json.
"""
import json
import math
import pathlib
import datetime
import numpy as np
from PIL import Image, ImageFilter

DUALPOL_DIR = pathlib.Path("/scratch/dualpol_plates")
CASES_PATH = pathlib.Path("/scratch/cases_18.json")
CATALOG_PATH = pathlib.Path("/scratch/webgl_layers/catalog.json")
OUT_PLATES = pathlib.Path("/scratch/plates_jpg")
OUT_BULLETIN = pathlib.Path("/scratch/bulletin")
OUT_PLATES.mkdir(parents=True, exist_ok=True)
OUT_BULLETIN.mkdir(parents=True, exist_ok=True)


def plate_coords_from_center(lat: float, lon: float, rows: int, cols: int, res_m: float = 60.0):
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


def norm_band(arr: np.ndarray, valid: np.ndarray, p_lo: float, p_hi: float, floor_min: float, span_min: float) -> np.ndarray:
    vals = arr[valid]
    lo = max(float(np.percentile(vals, p_lo)), floor_min)
    hi = max(float(np.percentile(vals, p_hi)), lo + span_min)
    filled = np.where(valid, arr, lo)
    raw = np.clip((filled - lo) / (hi - lo), 0.0, 1.0)
    # Edge-preserving 3x3 median blend to silence speckle while keeping bridges/ridges sharp
    u8 = (raw * 255.0).astype(np.uint8)
    med = np.asarray(Image.fromarray(u8, mode="L").filter(ImageFilter.MedianFilter(size=3)), dtype=np.float32) / 255.0
    return np.clip(0.65 * raw + 0.35 * med, 0.0, 1.0)


def render_dualpol_luminous(hh: np.ndarray, hv: np.ndarray, is_mountain: bool = False) -> Image.Image:
    """
    Physical NASA-JPL / Maplore Gazette Dual-Pol SAR RGB + Directional Relief Shading:
      - Warm gold/amber/copper: HHHH double-bounce (cities, bridges, ports, sunlit alpine rock)
      - Rich emerald/teal:      HVHV cross-pol volume scatter (rainforests, mangroves, valleys)
      - Luminous ice-blue/steel: HHHH - HVHV depolarization contrast (glaciers, calderas, bare soil)
      - Deep midnight obsidian:  Calm water, glacial lakes, ocean bays
    """
    valid = np.isfinite(hh) & np.isfinite(hv)
    if not np.any(valid):
        return Image.new("RGB", (hh.shape[1], hh.shape[0]), (6, 8, 12))

    n_hh = norm_band(hh, valid, 2.5, 99.0, -23.0, 17.0)
    n_hv = norm_band(hv, valid, 2.5, 99.0, -29.0, 16.0)
    diff = np.where(valid, hh - hv, 6.0)
    n_diff = norm_band(diff, valid, 5.0, 97.5, 1.0, 8.0)

    # Subtle NW-lit directional relief shading from backscatter gradient (gives sculpted light/shadow!)
    gy, gx = np.gradient(n_hh)
    # Light from Northwest (-gx - gy)
    shade = np.clip(1.0 + 0.42 * (-gx - gy), 0.72, 1.28)

    # Water mask: very low HHHH & very low HVHV -> deep midnight indigo-obsidian
    water = np.clip((0.18 - n_hh) / 0.14, 0.0, 1.0) * np.clip((0.20 - n_hv) / 0.16, 0.0, 1.0)

    if is_mountain:
        # Himalayan Alpine Palette: luminous golden-ivory crests, emerald lower valleys, icy cobalt glaciers, obsidian lakes
        r = np.power(n_hh, 0.85) * 0.92 + 0.14 * n_diff
        g = np.power(n_hv, 0.88) * 0.82 + 0.24 * n_hh
        b = np.power(n_diff, 0.90) * 0.62 + 0.34 * np.power(n_hh, 1.1) + 0.18 * n_hv
    else:
        # Coastal / Urban / Forest Palette (NASA-JPL NISAR Official Aesthetic):
        # Warm gold cities/bridges, lush emerald vegetation/forests, cool steel-cobalt soil/coasts, midnight water
        r = np.power(n_hh, 0.84) * 1.02 + 0.08 * n_diff
        g = np.power(n_hv, 0.82) * 0.92 + 0.20 * n_hh
        b = np.power(n_diff, 0.88) * 0.54 + 0.28 * n_hh + 0.16 * (1.0 - n_hv) * n_hh

    # Apply directional relief light and deepen water to rich midnight obsidian
    r = r * shade * (1.0 - 0.82 * water) + 0.02 * water
    g = g * shade * (1.0 - 0.78 * water) + 0.04 * water
    b = b * shade * (1.0 - 0.68 * water) + 0.08 * water

    # Gentle photographic S-curve for gallery richness
    def scurve(c):
        c = np.clip(c, 0.0, 1.0)
        return 0.48 * c + 0.52 * (c * c * (3.0 - 2.0 * c))

    r = np.where(valid, scurve(r), 0.02)
    g = np.where(valid, scurve(g), 0.025)
    b = np.where(valid, scurve(b), 0.035)

    rgb = np.stack([
        np.clip(r * 255.0, 0, 255).astype(np.uint8),
        np.clip(g * 255.0, 0, 255).astype(np.uint8),
        np.clip(b * 255.0, 0, 255).astype(np.uint8),
    ], axis=-1)
    img = Image.fromarray(rgb, mode="RGB")
    return img.filter(ImageFilter.UnsharpMask(radius=1.0, percent=85, threshold=2))


def main():
    cases = json.loads(CASES_PATH.read_text())
    catalog = json.loads(CATALOG_PATH.read_text()) if CATALOG_PATH.exists() else {"scenes": []}
    cat_by_id = {s["id"]: s for s in catalog.get("scenes", [])}

    rendered_cases = []
    for c in cases:
        sid = c["site_id"]
        hh_p = DUALPOL_DIR / f"{sid}_hh.f32"
        hv_p = DUALPOL_DIR / f"{sid}_hv.f32"
        meta_p = DUALPOL_DIR / f"{sid}.meta.json"
        if not hh_p.exists() or not hv_p.exists() or not meta_p.exists():
            continue
        meta = json.loads(meta_p.read_text())
        rows = int(meta["rows"])
        cols = int(meta["cols"])
        res_m = float(meta.get("res_m", 60.0))
        hh = np.fromfile(hh_p, dtype=np.float32)
        hv = np.fromfile(hv_p, dtype=np.float32)
        if hh.size != rows * cols or hv.size != rows * cols:
            continue

        is_mtn = c["product"] == "Watch"
        img = render_dualpol_luminous(hh.reshape((rows, cols)), hv.reshape((rows, cols)), is_mountain=is_mtn)
        jpg_name = f"{sid}_20m.jpg"
        jpg_path = OUT_PLATES / jpg_name
        img.save(jpg_path, quality=93, optimize=True)
        print(f"Rendered Dual-Pol 65km plate: {jpg_name} ({jpg_path.stat().st_size // 1024} KB)")

        sc = cat_by_id.get(sid)
        if sc is not None:
            sc["plate"] = f"/assets/plates/{jpg_name}"
            sc["plate_coordinates"] = plate_coords_from_center(c["lat"], c["lon"], rows, cols, res_m)

        c_out = dict(c)
        c_out["plate_url"] = f"/assets/plates/{jpg_name}"
        c_out["overlay_url"] = (sc or {}).get("image", f"/assets/layers/{sid}.png")
        c_out["acquired"] = str(meta.get("acquired_utc", "2026-12"))[:10]
        c_out["crid"] = meta.get("crid", "P05036")
        c_out["dims"] = f"65 km × 43 km · Dual-Pol (HH+HV)"
        c_out["hero_stat"] = (sc or {}).get("hero_stat", "65 km")
        c_out["hero_label"] = (sc or {}).get("hero_label", "Regional radar swath")
        c_out["span_stat"] = (sc or {}).get("span_stat", "Dec 2026")
        c_out["span_label"] = (sc or {}).get("span_label", "Latest pass")
        c_out["cog"] = (sc or {}).get("cog", f"/assets/cogs/{sid}.tif")
        c_out["cog_kb"] = (sc or {}).get("cog_kb", 85.0)
        rendered_cases.append(c_out)

    CATALOG_PATH.write_text(json.dumps(catalog, indent=2) + "\n")

    watch_cases = [c for c in rendered_cases if c["product"] == "Watch"]
    archive_cases = [c for c in rendered_cases if c["product"] == "Archive"]
    now_str = datetime.datetime.now(datetime.timezone.utc).strftime("%B %d, %Y")

    hero_ids = ["campi_flegrei_vel48", "mumbai_coast", "south_lhonak", "venice_lagoon"]
    heroes = [next((c for c in rendered_cases if c["site_id"] == hid), None) for hid in hero_ids]
    heroes = [h for h in heroes if h is not None] or rendered_cases[:4]

    def build_cards(items, lead_id=None):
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
          <img class="plate-base" src="{c['plate_url']}?v=dp1" alt="{c['name']} 65 km Dual-Pol NISAR radar plate" loading="lazy" />
          <img class="plate-motion" src="{c['overlay_url']}" alt="{c['name']} motion overlay" loading="lazy" />
          <div class="plate-badge {prod_cls}">{c['product'].upper()} · DUAL-POL L-BAND</div>
          <div class="plate-toggle" onclick="event.stopPropagation(); toggleMotion(this)">
            <span class="pt-opt active" data-v="silver">Dual-Pol</span>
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
            "id": h["site_id"], "name": h["name"], "region": h["region"],
            "headline": h["headline"], "plate": h["plate_url"] + "?v=dp1",
            "product": h["product"], "acquired": h["acquired"],
        } for h in heroes
    ])
    all_lb_json = json.dumps([
        {
            "id": c["site_id"], "name": c["name"], "region": c["region"],
            "plate": c["plate_url"] + "?v=dp1", "dims": c["dims"],
            "acquired": c["acquired"], "crid": c["crid"], "cog": c["cog"],
        } for c in rendered_cases
    ])

    # Reuse the clean editorial gallery HTML template
    tmpl_p = pathlib.Path("/scratch/render_silver_cases.py")
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>OpenNISAR — Dual-Pol Visual Radar Cases (Himalayan Watch &amp; Open Archive)</title>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet" />
  <style>
    :root {{ --bg: #040507; --surface: #0a0c11; --border: rgba(255,255,255,0.09); --border-hi: rgba(255,255,255,0.22); --text: #f5f7fa; --muted: #9aa3b2; --dim: #656e7d; --accent: #f05232; --cyan: #38a8f8; }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ background: var(--bg); color: var(--text); font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; -webkit-font-smoothing: antialiased; }}
    .topbar {{ position: fixed; top: 0; left: 0; right: 0; z-index: 50; height: 52px; padding: 0 24px; display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; background: rgba(8,10,15,0.86); backdrop-filter: blur(22px) saturate(140%); border-bottom: 1px solid var(--border); }}
    .brand {{ display: inline-flex; align-items: center; gap: 8px; width: fit-content; font-size: 13.5px; font-weight: 700; letter-spacing: 0.02em; color: var(--text); text-decoration: none; }}
    .dot {{ width: 7px; height: 7px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 10px var(--accent); }}
    .top-nav {{ display: flex; align-items: center; gap: 26px; }}
    .top-nav a {{ font-size: 13px; font-weight: 500; color: var(--muted); text-decoration: none; padding: 15px 0; border-bottom: 2px solid transparent; transition: color 0.14s, border-color 0.14s; }}
    .top-nav a:hover {{ color: var(--text); }}
    .top-nav a.active {{ color: var(--text); font-weight: 600; border-bottom-color: var(--accent); }}
    .top-right {{ display: flex; justify-content: flex-end; }}
    .top-pill {{ display: inline-flex; align-items: center; height: 30px; padding: 0 13px; border-radius: 999px; border: 1px solid var(--border); background: rgba(255,255,255,0.06); color: var(--text); font-size: 12px; font-weight: 500; text-decoration: none; }}
    .top-pill:hover {{ background: rgba(255,255,255,0.13); }}
    .filter-bar {{ max-width: 1380px; margin: 0 auto; padding: 36px 36px 0; display: flex; gap: 8px; }}
    .tab {{ background: transparent; border: 1px solid var(--border); color: var(--muted); font-family: inherit; font-size: 12.5px; font-weight: 500; padding: 7px 15px; border-radius: 999px; cursor: pointer; transition: all 0.16s; }}
    .tab:hover {{ color: var(--text); border-color: var(--border-hi); }}
    .tab.active {{ background: var(--text); color: var(--bg); border-color: var(--text); font-weight: 600; }}

    .hero {{ position: relative; width: 100%; height: 88vh; min-height: 580px; max-height: 860px; overflow: hidden; margin-top: 52px; border-bottom: 1px solid var(--border); background: #000; }}
    .hero-img {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; transition: opacity 0.65s ease, transform 7s ease-out; transform: scale(1.03); }}
    .hero-img.zooming {{ transform: scale(1.0); }}
    .hero::after {{ content: ''; position: absolute; inset: 0; z-index: 2; background: linear-gradient(180deg, rgba(4,5,7,0.18) 0%, rgba(4,5,7,0.12) 40%, rgba(4,5,7,0.92) 100%); }}
    .hero-inner {{ position: relative; z-index: 10; max-width: 1380px; height: 100%; margin: 0 auto; padding: 0 36px 44px; display: flex; flex-direction: column; justify-content: flex-end; }}
    .hero-eyebrow {{ display: inline-flex; width: fit-content; padding: 5px 11px; border-radius: 999px; background: rgba(4,5,7,0.72); border: 1px solid rgba(255,255,255,0.16); font-size: 11px; font-weight: 600; letter-spacing: 0.06em; color: #ff9c87; margin-bottom: 14px; }}
    .hero h1 {{ font-size: clamp(34px, 4.4vw, 54px); font-weight: 700; letter-spacing: -0.03em; line-height: 1.07; max-width: 820px; margin-bottom: 12px; text-shadow: 0 4px 28px rgba(0,0,0,0.65); }}
    .hero p {{ font-size: 16px; color: #d6dde8; line-height: 1.55; max-width: 650px; margin-bottom: 24px; }}
    .hero-bottom {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 24px; flex-wrap: wrap; }}
    .hero-actions {{ display: flex; gap: 10px; }}
    .hbtn {{ font-size: 13px; font-weight: 600; padding: 11px 20px; border-radius: 10px; text-decoration: none; }}
    .hbtn.primary {{ background: var(--accent); color: #fff; }}
    .hbtn.ghost {{ background: rgba(255,255,255,0.10); color: var(--text); border: 1px solid var(--border-hi); backdrop-filter: blur(10px); }}
    .hero-switcher {{ display: flex; gap: 8px; }}
    .h-pill {{ background: rgba(4,5,7,0.72); border: 1px solid var(--border); backdrop-filter: blur(10px); color: var(--muted); padding: 9px 13px; border-radius: 10px; cursor: pointer; text-align: left; min-width: 146px; }}
    .h-pill.active {{ border-color: var(--accent); background: rgba(240,82,50,0.18); color: var(--text); }}
    .hp-tag {{ font-size: 10px; font-weight: 600; color: var(--accent); }}
    .hp-name {{ font-size: 12.5px; font-weight: 600; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}

    .container {{ max-width: 1380px; margin: 0 auto; padding: 64px 36px 96px; }}
    .sec-head {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 24px; margin-bottom: 32px; padding-bottom: 18px; border-bottom: 1px solid var(--border); }}
    .sec-eyebrow {{ font-size: 11px; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; color: var(--accent); margin-bottom: 7px; }}
    .sec-eyebrow.arch {{ color: var(--cyan); }}
    .sec-title {{ font-size: 30px; font-weight: 700; letter-spacing: -0.025em; }}
    .sec-sub {{ font-size: 14px; color: var(--muted); max-width: 480px; text-align: right; line-height: 1.5; }}

    .grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 28px; margin-bottom: 84px; }}
    @media (max-width: 960px) {{ .grid {{ grid-template-columns: 1fr; }} }}
    .case-card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 14px; overflow: hidden; display: flex; flex-direction: column; }}
    .case-card.pano {{ grid-column: 1 / -1; display: grid; grid-template-columns: 1.55fr 1fr; }}
    @media (max-width: 960px) {{ .case-card.pano {{ grid-template-columns: 1fr; }} }}
    .case-card.pano .plate-wrap {{ aspect-ratio: auto; min-height: 440px; }}
    .case-card.pano .case-body {{ padding: 32px 30px; justify-content: center; }}
    .case-card.pano h3 {{ font-size: 28px; }}

    .plate-wrap {{ position: relative; width: 100%; aspect-ratio: 3 / 2; overflow: hidden; background: #000; cursor: zoom-in; }}
    .plate-wrap img.plate-base {{ width: 100%; height: 100%; object-fit: cover; display: block; transition: transform 0.55s cubic-bezier(0.16, 1, 0.3, 1); }}
    .plate-wrap img.plate-motion {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0; pointer-events: none; transition: opacity 0.28s ease; }}
    .plate-wrap.show-motion img.plate-motion {{ opacity: 0.88; }}
    .plate-wrap:hover img.plate-base {{ transform: scale(1.03); }}
    .plate-badge {{ position: absolute; top: 14px; left: 14px; font-size: 10px; font-weight: 600; letter-spacing: 0.06em; padding: 5px 10px; border-radius: 999px; background: rgba(4,5,7,0.78); backdrop-filter: blur(8px); border: 1px solid var(--border); color: #ff9c85; }}
    .plate-badge.archive {{ color: #7ac8ff; }}
    .plate-toggle {{ position: absolute; top: 14px; right: 14px; z-index: 6; display: flex; border-radius: 999px; overflow: hidden; background: rgba(4,5,7,0.78); backdrop-filter: blur(8px); border: 1px solid var(--border-hi); cursor: pointer; padding: 2px; }}
    .pt-opt {{ font-size: 10.5px; font-weight: 600; padding: 4px 9px; border-radius: 999px; color: var(--muted); }}
    .pt-opt.active {{ background: var(--text); color: #090b10; }}
    .plate-coords {{ position: absolute; bottom: 14px; left: 14px; font-family: 'JetBrains Mono', monospace; font-size: 10.5px; padding: 4px 9px; border-radius: 999px; background: rgba(4,5,7,0.72); color: #cfd6e2; }}
    .plate-zoom {{ position: absolute; bottom: 14px; right: 14px; font-size: 11px; font-weight: 500; padding: 5px 10px; border-radius: 999px; background: rgba(4,5,7,0.82); color: var(--text); opacity: 0; transition: opacity 0.16s; }}
    .plate-wrap:hover .plate-zoom {{ opacity: 1; }}

    .case-body {{ padding: 22px 24px 24px; display: flex; flex-direction: column; flex: 1; }}
    .case-meta {{ font-size: 11px; font-weight: 600; letter-spacing: 0.06em; color: var(--dim); margin-bottom: 6px; }}
    .case-body h3 {{ font-size: 22px; font-weight: 700; letter-spacing: -0.022em; margin-bottom: 5px; }}
    .case-headline {{ font-size: 15px; font-weight: 500; color: #e2e7f0; margin-bottom: 10px; }}
    .case-story {{ font-size: 14px; color: #b2bccb; line-height: 1.58; margin-bottom: 18px; flex: 1; }}
    .case-stats {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 18px; }}
    .cs-box {{ padding: 12px 14px; background: rgba(255,255,255,0.045); border: 1px solid var(--border); border-radius: 10px; }}
    .cs-val {{ font-size: 21px; font-weight: 700; letter-spacing: -0.02em; color: var(--text); line-height: 1.1; margin-bottom: 3px; }}
    .cs-lbl {{ font-size: 12px; color: var(--muted); }}
    .case-actions {{ display: flex; gap: 9px; }}
    .act {{ flex: 1; text-align: center; text-decoration: none; font-size: 12.5px; font-weight: 500; padding: 10px 12px; border-radius: 10px; background: rgba(255,255,255,0.06); border: 1px solid var(--border); color: var(--text); }}
    .act:hover {{ background: rgba(255,255,255,0.12); }}
    .act.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; }}

    .lightbox {{ position: fixed; inset: 0; z-index: 100; background: rgba(2,3,5,0.96); backdrop-filter: blur(14px); display: none; flex-direction: column; align-items: center; justify-content: center; padding: 28px; }}
    .lightbox.open {{ display: flex; }}
    .lb-frame img {{ max-width: 92vw; max-height: 80vh; border-radius: 10px; border: 1px solid var(--border-hi); }}
    .lb-bar {{ margin-top: 16px; width: min(960px, 92vw); display: flex; justify-content: space-between; align-items: center; gap: 16px; font-size: 13px; color: var(--muted); }}
    .lb-controls {{ display: flex; gap: 8px; }}
    .lb-btn {{ background: rgba(255,255,255,0.08); border: 1px solid var(--border-hi); color: var(--text); padding: 7px 14px; border-radius: 8px; cursor: pointer; font-size: 12px; text-decoration: none; }}
    .lb-btn.primary {{ background: var(--accent); border-color: var(--accent); }}
    .hidden {{ display: none !important; }}
    footer {{ border-top: 1px solid var(--border); padding: 30px 36px; display: flex; justify-content: space-between; font-size: 12.5px; color: var(--dim); max-width: 1380px; margin: 0 auto; }}
  </style>
</head>
<body>
  <header class="topbar">
    <a class="brand" href="/"><span class="dot"></span>OpenNISAR</a>
    <nav class="top-nav">
      <a href="/#watch">Watch</a>
      <a href="/#archive">Archive</a>
      <a href="/assets/bulletin/cycle-2026-c01.html" class="active">Cases</a>
      <a href="/assets/about/index.html">About</a>
    </nav>
    <div class="top-right">
      <a class="top-pill" href="/#explore">All 73 Places</a>
    </div>
  </header>

  <section class="hero">
    <img class="hero-img zooming" id="heroImg" src="{heroes[0]['plate_url']}?v=dp1" alt="OpenNISAR Dual-Pol radar showcase" />
    <div class="hero-inner">
      <div class="hero-eyebrow" id="heroEyebrow">{heroes[0]['product']} · 65 km Dual-Pol L-Band · {heroes[0]['region']}</div>
      <h1 id="heroTitle">{heroes[0]['name']} — {heroes[0]['headline']}</h1>
      <p>Sweeping 65 km × 43 km dual-polarization NASA–ISRO NISAR radar vistas — cities and ridges in warm gold, forests in deep emerald, glaciers in ice-blue, water in obsidian. Auto-updated every 12 days.</p>
      <div class="hero-bottom">
        <div class="hero-actions">
          <a class="hbtn primary" id="hero3dBtn" href="/#{heroes[0]['site_id']}">Fly in 3D Terrain ↗</a>
          <a class="hbtn ghost" href="/assets/stac/catalog.json" target="_blank">STAC 1.0.0 Catalog ↗</a>
        </div>
        <div class="hero-switcher" id="heroSwitcher"></div>
      </div>
    </div>
  </section>

  <div class="filter-bar">
    <button class="tab active" onclick="filterView('all', this)">All Cases ({len(rendered_cases)})</button>
    <button class="tab" onclick="filterView('Watch', this)">Himalayan Watch ({len(watch_cases)})</button>
    <button class="tab" onclick="filterView('Archive', this)">Global Archive ({len(archive_cases)})</button>
  </div>

  <main class="container" style="padding-top:36px;">
    <div id="secWatch">
      <div class="sec-head">
        <div>
          <div class="sec-eyebrow">OpenNISAR Watch · Himalayan Arc</div>
          <h2 class="sec-title">Himalayan Watch — Glacial Lakes &amp; Mountain Corridors</h2>
        </div>
        <div class="sec-sub">65 km dual-pol L-band vistas across Sikkim, Nepal, Uttarakhand, and Himachal Pradesh — click "+ Motion" on any plate to see active slope shift.</div>
      </div>
      <div class="grid">{build_cards(watch_cases, lead_id='south_lhonak')}</div>
    </div>

    <div id="secArchive">
      <div class="sec-head">
        <div>
          <div class="sec-eyebrow arch">OpenNISAR Archive · CC BY 4.0</div>
          <h2 class="sec-title">Global Open Archive — Coasts, Volcanoes, Megacities &amp; Forests</h2>
        </div>
        <div class="sec-sub">No sign-up required. Every sweeping regional plate pairs dual-pol radar physics with interactive 3D terrain and downloadable GeoTIFFs.</div>
      </div>
      <div class="grid">{build_cards(archive_cases, lead_id='campi_flegrei_vel48')}</div>
    </div>
  </main>

  <footer>
    <span>OpenNISAR · Real NASA–ISRO NISAR Dual-Pol L-Band Data (ASF DAAC) · Built by Maplore</span>
    <span>73 Live Corridors · Auto-Updated Every 12 Days</span>
  </footer>

  <div class="lightbox" id="lightbox" onclick="if(event.target===this) closeLightbox()">
    <div class="lb-frame"><img id="lbImg" src="" alt="" /></div>
    <div class="lb-bar">
      <div id="lbCap"></div>
      <div class="lb-controls">
        <button class="lb-btn" onclick="stepLightbox(-1)">← Prev</button>
        <button class="lb-btn" onclick="stepLightbox(1)">Next →</button>
        <a class="lb-btn primary" id="lb3d" href="/">Fly in 3D ↗</a>
        <button class="lb-btn" onclick="closeLightbox()">Close</button>
      </div>
    </div>
  </div>

  <script>
    const HEROES = {hero_json};
    const ALL_PLATES = {all_lb_json};
    let heroIdx = 0, lbIdx = 0;
    function setHero(i) {{
      heroIdx = i % HEROES.length;
      const h = HEROES[heroIdx];
      const img = document.getElementById('heroImg');
      img.style.opacity = '0.35';
      setTimeout(() => {{ img.src = h.plate; img.classList.remove('zooming'); void img.offsetWidth; img.classList.add('zooming'); img.style.opacity = '1'; }}, 180);
      document.getElementById('heroEyebrow').textContent = `${{h.product}} · 65 km Dual-Pol L-Band · ${{h.region}} · ${{h.acquired}}`;
      document.getElementById('heroTitle').textContent = `${{h.name}} — ${{h.headline}}`;
      document.getElementById('hero3dBtn').href = `/#${{h.id}}`;
      document.querySelectorAll('.h-pill').forEach((p, idx) => p.classList.toggle('active', idx === heroIdx));
    }}
    const sw = document.getElementById('heroSwitcher');
    sw.innerHTML = HEROES.map((h, i) => `<button class="h-pill ${{i===0?'active':''}}" onclick="setHero(${{i}})"><div class="hp-tag">${{h.product}} · Dual-Pol</div><div class="hp-name">${{h.name}}</div></button>`).join('');
    let heroTimer = setInterval(() => setHero(heroIdx + 1), 6500);
    sw.addEventListener('click', () => {{ clearInterval(heroTimer); heroTimer = setInterval(() => setHero(heroIdx + 1), 8500); }});
    function toggleMotion(el) {{
      const wrap = el.closest('.plate-wrap');
      const showing = wrap.classList.toggle('show-motion');
      el.querySelectorAll('.pt-opt').forEach(opt => opt.classList.toggle('active', showing ? opt.dataset.v === 'motion' : opt.dataset.v === 'silver'));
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
      document.getElementById('lbCap').textContent = `${{p.name}} (${{p.region}}) · ${{p.dims}} · ${{p.acquired}}`;
      document.getElementById('lb3d').href = `/#${{p.id}}`;
    }}
    function openLightboxById(id) {{ lbIdx = Math.max(0, ALL_PLATES.findIndex(p => p.id === id)); renderLightbox(); document.getElementById('lightbox').classList.add('open'); }}
    function stepLightbox(d) {{ lbIdx = (lbIdx + d + ALL_PLATES.length) % ALL_PLATES.length; renderLightbox(); }}
    function closeLightbox() {{ document.getElementById('lightbox').classList.remove('open'); }}
    window.addEventListener('keydown', (e) => {{ if (!document.getElementById('lightbox').classList.contains('open')) return; if (e.key === 'Escape') closeLightbox(); if (e.key === 'ArrowRight') stepLightbox(1); if (e.key === 'ArrowLeft') stepLightbox(-1); }});
  </script>
</body>
</html>
"""
    (OUT_BULLETIN / "cycle-2026-c01.html").write_text(html)
    print(f"Built Dual-Pol Visual Case Gallery ({len(watch_cases)} Watch + {len(archive_cases)} Archive) -> cycle-2026-c01.html")


if __name__ == "__main__":
    main()
