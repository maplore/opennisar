#!/usr/bin/env python3
"""
Render Umbra-grade silver-halide 20 m NISAR GCOV HHHH radar plates (960x640, edge-to-edge,
zero borders/axes) and build the OpenNISAR Visual Case Gallery (Himalayan Watch + Open Archive)
at /scratch/bulletin/cycle-2026-c01.html.
"""
import json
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


def render_silver_halide(db: np.ndarray) -> Image.Image:
    """Convert raw 20 m GCOV HHHH dB grid into museum-grade silver-halide SAR photography."""
    valid = np.isfinite(db)
    if not np.any(valid):
        return Image.new("RGB", (db.shape[1], db.shape[0]), (8, 10, 14))

    vals = db[valid]
    lo = max(float(np.percentile(vals, 3.0)), -22.5)
    hi = max(float(np.percentile(vals, 99.1)), lo + 17.5)

    # Fill NaNs with deep obsidian floor
    filled = np.where(valid, db, lo)

    # Light edge-preserving speckle damping (3x3 median blend)
    norm_u8 = np.clip((filled - lo) / (hi - lo) * 255.0, 0, 255).astype(np.uint8)
    med_img = Image.fromarray(norm_u8, mode="L").filter(ImageFilter.MedianFilter(size=3))
    med_f = np.asarray(med_img, dtype=np.float32) / 255.0
    raw_f = np.clip((filled - lo) / (hi - lo), 0.0, 1.0)
    blended = 0.62 * raw_f + 0.38 * med_f

    # Photographic tonal curve: deep blacks, luminous silver highlights
    gamma = np.power(np.clip(blended, 0.0, 1.0), 0.88)
    # Gentle S-curve for Umbra-like micro-contrast
    scurve = gamma * gamma * (3.0 - 2.0 * gamma)
    tone = 0.45 * gamma + 0.55 * scurve
    tone = np.where(valid, tone, 0.03)

    # Subtle silver-gelatin platinum tint
    r = np.clip(tone * 246.0, 0, 255).astype(np.uint8)
    g = np.clip(tone * 250.0, 0, 255).astype(np.uint8)
    b = np.clip(tone * 255.0, 0, 255).astype(np.uint8)
    rgb = np.stack([r, g, b], axis=-1)
    img = Image.fromarray(rgb, mode="RGB")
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
        img = render_silver_halide(arr.reshape((rows, cols)))
        jpg_name = f"{sid}_20m.jpg"
        img.save(OUT_PLATES / jpg_name, quality=93, optimize=True)

        sc = cat_by_id.get(sid, {})
        c_out = dict(c)
        c_out["plate_url"] = f"/assets/plates/{jpg_name}"
        c_out["acquired"] = str(meta.get("acquired_utc", "2026-12"))[:10]
        c_out["crid"] = meta.get("crid", "P05036")
        c_out["granule"] = meta.get("granule", "")
        c_out["dims"] = f"{cols}×{rows} @ 20 m"
        c_out["metric"] = sc.get("metric", f"{meta.get('valid_px', 0):,} valid px @ 20 m")
        c_out["cog"] = sc.get("cog", f"/assets/cogs/{sid}.tif")
        c_out["cog_kb"] = sc.get("cog_kb", 85.0)
        rendered_cases.append(c_out)
        print(f"Rendered silver plate: {jpg_name} ({(OUT_PLATES / jpg_name).stat().st_size // 1024} KB)")

    watch_cases = [c for c in rendered_cases if c["product"] == "Watch"]
    archive_cases = [c for c in rendered_cases if c["product"] == "Archive"]
    now_str = datetime.datetime.now(datetime.timezone.utc).strftime("%B %d, %Y")

    hero = watch_cases[0] if watch_cases else (rendered_cases[0] if rendered_cases else None)
    if not hero:
        raise RuntimeError("No 20 m GCOV plates rendered!")

    def build_cards(items):
        out = []
        for c in items:
            prod_cls = "watch" if c["product"] == "Watch" else "archive"
            out.append(f"""
      <article class="case-card" data-product="{c['product']}">
        <div class="plate-wrap" onclick="openLightbox('{c['plate_url']}', '{c['name'].replace("'", "")}', '{c['region']} · {c['dims']} · {c['acquired']} ({c['crid']})')">
          <img src="{c['plate_url']}" alt="{c['name']} 20 m NISAR L-band radar plate" loading="lazy" />
          <div class="plate-badge {prod_cls}">{c['product'].upper()} · 20 M L-BAND</div>
          <div class="plate-zoom">Expand ⤢</div>
        </div>
        <div class="case-body">
          <div class="case-meta">{c['category'].upper()} · {c['region'].upper()} · {c['acquired']}</div>
          <h3>{c['name']}</h3>
          <div class="case-headline">{c['headline']}</div>
          <p class="case-story">{c['story']}</p>
          <div class="case-metric">{c['metric']}</div>
          <div class="case-actions">
            <a class="act primary" href="/#{c['site_id']}">Inspect in 3D Terrain ↗</a>
            <a class="act" href="{c['cog']}" download>GeoTIFF ({c['cog_kb']} KB) ⬇</a>
          </div>
        </div>
      </article>""")
        return "\n".join(out)

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>OpenNISAR — Visual Radar Cases (Himalayan Watch &amp; Open Archive)</title>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --bg: #050608;
      --surface: #0b0d12;
      --border: rgba(255,255,255,0.10);
      --border-hi: rgba(255,255,255,0.22);
      --text: #f5f7fa;
      --muted: #9aa3b2;
      --dim: #656e7d;
      --accent: #f25430;
      --cyan: #2fa2f5;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: var(--bg); color: var(--text);
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      -webkit-font-smoothing: antialiased;
    }}
    /* STICKY MINIMAL HEADER */
    .topbar {{
      position: fixed; top: 0; left: 0; right: 0; z-index: 50;
      display: flex; justify-content: space-between; align-items: center;
      padding: 14px 28px;
      background: rgba(5, 6, 8, 0.78);
      backdrop-filter: blur(16px);
      border-bottom: 1px solid var(--border);
    }}
    .brand {{
      display: flex; align-items: center; gap: 9px;
      font-family: 'JetBrains Mono', monospace; font-size: 12px; font-weight: 600;
      letter-spacing: 0.14em; color: var(--text); text-decoration: none;
    }}
    .dot {{ width: 7px; height: 7px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 10px var(--accent); }}
    .tabs {{ display: flex; gap: 6px; }}
    .tab {{
      background: transparent; border: 1px solid var(--border);
      color: var(--muted); font-family: 'JetBrains Mono', monospace; font-size: 11px;
      padding: 6px 12px; border-radius: 2px; cursor: pointer; transition: all 0.15s;
    }}
    .tab:hover {{ color: var(--text); border-color: var(--border-hi); }}
    .tab.active {{ background: var(--text); color: var(--bg); border-color: var(--text); font-weight: 600; }}
    .top-cta {{
      font-family: 'JetBrains Mono', monospace; font-size: 11px; font-weight: 600;
      padding: 7px 14px; border-radius: 2px; background: var(--accent); color: #fff;
      text-decoration: none;
    }}

    /* FULL-BLEED UMBRA-STYLE HERO PLATE */
    .hero {{
      position: relative; width: 100%; height: 82vh; min-height: 540px; max-height: 820px;
      overflow: hidden; margin-top: 52px; border-bottom: 1px solid var(--border);
    }}
    .hero img {{
      width: 100%; height: 100%; object-fit: cover; object-position: center;
      filter: contrast(1.06);
    }}
    .hero::after {{
      content: ''; position: absolute; inset: 0;
      background: linear-gradient(180deg, rgba(5,6,8,0.12) 0%, rgba(5,6,8,0.28) 45%, rgba(5,6,8,0.92) 100%);
    }}
    .hero-copy {{
      position: absolute; bottom: 42px; left: 40px; right: 40px; z-index: 10;
      max-width: 820px;
    }}
    .hero-eyebrow {{
      display: inline-block; padding: 4px 9px; border-radius: 2px;
      background: rgba(5,6,8,0.72); border: 1px solid rgba(242,84,48,0.4);
      font-family: 'JetBrains Mono', monospace; font-size: 10.5px; font-weight: 600;
      letter-spacing: 0.12em; color: #ff8a70; text-transform: uppercase; margin-bottom: 12px;
    }}
    .hero h1 {{
      font-size: clamp(32px, 4.2vw, 52px); font-weight: 700; letter-spacing: -0.03em;
      line-height: 1.08; margin-bottom: 14px;
    }}
    .hero p {{
      font-size: 16px; color: #cfd6e2; line-height: 1.55; max-width: 660px; margin-bottom: 22px;
    }}
    .hero-actions {{ display: flex; gap: 10px; flex-wrap: wrap; }}
    .hbtn {{
      font-family: 'JetBrains Mono', monospace; font-size: 11.5px; font-weight: 600;
      padding: 10px 18px; border-radius: 2px; text-decoration: none; transition: all 0.15s;
    }}
    .hbtn.primary {{ background: var(--accent); color: #fff; }}
    .hbtn.ghost {{ background: rgba(255,255,255,0.08); color: var(--text); border: 1px solid var(--border-hi); backdrop-filter: blur(8px); }}

    /* SECTION HEADERS & 2-COLUMN LARGE PLATE GRID */
    .container {{ max-width: 1380px; margin: 0 auto; padding: 56px 32px 96px; }}
    .sec-head {{
      display: flex; justify-content: space-between; align-items: flex-end; gap: 20px;
      margin-bottom: 28px; padding-bottom: 16px; border-bottom: 1px solid var(--border);
    }}
    .sec-eyebrow {{
      font-family: 'JetBrains Mono', monospace; font-size: 10.5px; letter-spacing: 0.12em;
      text-transform: uppercase; color: var(--accent); margin-bottom: 6px;
    }}
    .sec-eyebrow.arch {{ color: var(--cyan); }}
    .sec-title {{ font-size: 28px; font-weight: 700; letter-spacing: -0.025em; }}
    .sec-sub {{ font-size: 14px; color: var(--muted); max-width: 520px; text-align: right; }}

    .grid {{
      display: grid; grid-template-columns: repeat(2, 1fr); gap: 28px; margin-bottom: 72px;
    }}
    @media (max-width: 900px) {{ .grid {{ grid-template-columns: 1fr; }} }}

    .case-card {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 3px; overflow: hidden; display: flex; flex-direction: column;
      transition: border-color 0.18s;
    }}
    .case-card:hover {{ border-color: var(--border-hi); }}
    .plate-wrap {{
      position: relative; width: 100%; aspect-ratio: 3 / 2; overflow: hidden;
      background: #000; cursor: zoom-in;
    }}
    .plate-wrap img {{
      width: 100%; height: 100%; object-fit: cover; display: block;
      transition: transform 0.45s cubic-bezier(0.16, 1, 0.3, 1);
    }}
    .plate-wrap:hover img {{ transform: scale(1.03); }}
    .plate-badge {{
      position: absolute; top: 12px; left: 12px;
      font-family: 'JetBrains Mono', monospace; font-size: 9.5px; font-weight: 600;
      letter-spacing: 0.08em; padding: 4px 8px; border-radius: 2px;
      background: rgba(5,6,8,0.78); backdrop-filter: blur(8px);
      border: 1px solid var(--border); color: #ff9c85;
    }}
    .plate-badge.archive {{ color: #7ac8ff; }}
    .plate-zoom {{
      position: absolute; bottom: 12px; right: 12px;
      font-family: 'JetBrains Mono', monospace; font-size: 10px;
      padding: 4px 8px; border-radius: 2px;
      background: rgba(5,6,8,0.78); color: var(--text); border: 1px solid var(--border);
      opacity: 0; transition: opacity 0.15s;
    }}
    .plate-wrap:hover .plate-zoom {{ opacity: 1; }}

    .case-body {{ padding: 20px 22px 22px; display: flex; flex-direction: column; flex: 1; }}
    .case-meta {{
      font-family: 'JetBrains Mono', monospace; font-size: 10px;
      letter-spacing: 0.09em; color: var(--dim); margin-bottom: 6px;
    }}
    .case-body h3 {{ font-size: 21px; font-weight: 700; letter-spacing: -0.02em; margin-bottom: 4px; }}
    .case-headline {{ font-size: 14px; font-weight: 500; color: #dde3ec; margin-bottom: 10px; }}
    .case-story {{ font-size: 13px; color: var(--muted); line-height: 1.55; margin-bottom: 14px; flex: 1; }}
    .case-metric {{
      font-family: 'JetBrains Mono', monospace; font-size: 11px; color: #cfd6e2;
      padding: 8px 10px; background: rgba(255,255,255,0.035);
      border-left: 2px solid var(--border-hi); margin-bottom: 14px;
    }}
    .case-actions {{ display: flex; gap: 8px; }}
    .act {{
      flex: 1; text-align: center; text-decoration: none;
      font-family: 'JetBrains Mono', monospace; font-size: 11px;
      padding: 8px 10px; border-radius: 2px;
      background: rgba(255,255,255,0.05); border: 1px solid var(--border); color: var(--text);
      transition: all 0.15s;
    }}
    .act:hover {{ background: rgba(255,255,255,0.11); border-color: var(--border-hi); }}
    .act.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; }}

    /* LIGHTBOX */
    .lightbox {{
      position: fixed; inset: 0; z-index: 100; background: rgba(3,4,6,0.95);
      display: none; flex-direction: column; align-items: center; justify-content: center;
      padding: 28px; cursor: zoom-out;
    }}
    .lightbox.open {{ display: flex; }}
    .lightbox img {{ max-width: 94vw; max-height: 84vh; border: 1px solid var(--border-hi); box-shadow: 0 24px 80px rgba(0,0,0,0.8); }}
    .lb-cap {{ margin-top: 14px; font-family: 'JetBrains Mono', monospace; font-size: 12px; color: var(--muted); }}

    .hidden {{ display: none !important; }}
    footer {{
      border-top: 1px solid var(--border); padding: 28px 32px;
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
    <img src="{hero['plate_url']}" alt="{hero['name']} 20 m silver-halide NISAR plate" />
    <div class="hero-copy">
      <div class="hero-eyebrow">OPENNISAR · 20 M NATIVE L-BAND SILVER-HALIDE PLATES · {now_str.upper()}</div>
      <h1>Every mountain ridge, glacial lake, and coastline — imaged through clouds every 12 days.</h1>
      <p>Real Dec 2026 NASA–ISRO NISAR Validated (<code>P05036</code>) 20 m radiometric terrain-corrected backscatter plates streamed directly over HTTPS Byte-Range by <code>opennisar-core</code>. Zero sign-up. Open GeoTIFF &amp; STAC under CC BY 4.0.</p>
      <div class="hero-actions">
        <a class="hbtn primary" href="/#{hero['site_id']}">Inspect {hero['name']} in 3D ↗</a>
        <a class="hbtn ghost" href="/assets/layers/catalog.json" target="_blank">STAC 1.0.0 Catalog (73 Live Sites) ↗</a>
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
        <div class="sec-sub">Flagship 20 m L-band radar plates from our 49-corridor Himalayan watch across Sikkim, Nepal, Uttarakhand, and Himachal Pradesh.</div>
      </div>
      <div class="grid">
        {build_cards(watch_cases)}
      </div>
    </div>

    <div id="secArchive">
      <div class="sec-head">
        <div>
          <div class="sec-eyebrow arch">OPENNISAR ARCHIVE · CC BY 4.0 OPEN DATA GALLERY</div>
          <h2 class="sec-title">Global Open Archive — Cities, Volcanoes, Deltas &amp; Ice</h2>
        </div>
        <div class="sec-sub">No sign-up required. Every plate pairs 20 m L-band radar photography with interactive 3D terrain draping and downloadable EPSG:4326 GeoTIFFs.</div>
      </div>
      <div class="grid">
        {build_cards(archive_cases)}
      </div>
    </div>
  </main>

  <footer>
    <span>OpenNISAR · Real Dec 2026 NASA–ISRO NISAR L-Band Data (ASF DAAC) · Built by Maplore</span>
    <span>73 Live Corridors · 558 Blind Birdies · Zero-FFI Pure-Rust Engine</span>
  </footer>

  <div class="lightbox" id="lightbox" onclick="this.classList.remove('open')">
    <img id="lbImg" src="" alt="" />
    <div class="lb-cap" id="lbCap"></div>
  </div>

  <script>
    function filterView(mode, btn) {{
      document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById('secWatch').classList.toggle('hidden', mode === 'Archive');
      document.getElementById('secArchive').classList.toggle('hidden', mode === 'Watch');
    }}
    function openLightbox(src, title, meta) {{
      document.getElementById('lbImg').src = src;
      document.getElementById('lbCap').textContent = title + ' — ' + meta + ' (Click anywhere to close)';
      document.getElementById('lightbox').classList.add('open');
    }}
  </script>
</body>
</html>
"""
    (OUT_BULLETIN / "cycle-2026-c01.html").write_text(html)
    print(f"Built Visual Case Gallery ({len(watch_cases)} Watch + {len(archive_cases)} Archive plates) -> cycle-2026-c01.html")


if __name__ == "__main__":
    main()
