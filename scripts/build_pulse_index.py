#!/usr/bin/env python3
"""
Generate /srv/studio-nisar/assets/pulse/index.html (and repo/web/pulse/index.html):
Restrained, FT/Bloomberg-grade Parametric Infrastructure Risk Index:
  - Zero rainbow KPI strip, zero button walls, zero stacked toolbar inputs
  - One clear focal visual: interactive 101-corridor ORS-AR6 Risk Curve with
    Critical/Elevated attachment lines (hover or click any bar to audit)
  - Strict restrained palette: monochrome ink/slate + single coral accent for ORS >= 80
  - Clean single-row toolbar (tabs left, compact search + sort side-by-side right)
  - Sortable 101-row institutional ledger + slide-over IPCC AR6 / World Bank audit drawer
"""
import json, os

MANIFEST_PATH = "/srv/studio-nisar/assets/receipts/receipt_manifest.json"
FORECAST_PATH = "/srv/studio-nisar/assets/receipts/forecast-cycle-2026-c01.json"
CATALOG_PATH = "/srv/studio-nisar/assets/layers/catalog.json"

OUT_PATHS = [
    "/srv/studio-nisar/assets/pulse/index.html",
    "/srv/studio-nisar/repo/web/pulse/index.html",
]

def main():
    mf = json.load(open(MANIFEST_PATH))
    fc = json.load(open(FORECAST_PATH))
    cat = json.load(open(CATALOG_PATH))
    cog_map = {s["id"]: (s.get("cog") or "/assets/stac/catalog.json") for s in cat["scenes"]}

    preds = fc["predictions"]
    india_preds = [p for p in preds if "india" in p["region"].lower() or p["program"] == "Himalayan Watch"]
    india_avg = sum(p["ors_score"] for p in india_preds) / max(1, len(india_preds))
    crit_cnt = mf["tier_counts"]["CRITICAL WATCH"]
    json_f = mf["files"]["json"]
    csv_f = mf["files"]["csv"]
    bt_sum = mf["backtest_summary"]

    enriched = []
    for i, p in enumerate(preds, 1):
        row = dict(p)
        row["rank"] = i
        row["cog"] = cog_map.get(p["site_id"], "/assets/stac/catalog.json")
        row["stac"] = f"/assets/stac/items/{p['site_id']}.json"
        reg_l = p["region"].lower()
        row["is_india"] = ("india" in reg_l) or any(k in reg_l for k in (
            "sikkim", "uttarakhand", "himachal", "ladakh", "jammu", "assam", "bihar",
            "gujarat", "maharashtra", "tamil nadu", "odisha", "kerala", "karnataka",
            "telangana", "west bengal", "andhra", "rajasthan", "manipur", "chandigarh", "arunachal"
        ))
        enriched.append(row)

    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>Pulse — OpenNISAR Parametric Infrastructure Risk Index</title>
  <meta name="description" content="Live 101-corridor parametric catastrophe risk index powered by NASA–ISRO NISAR L-band radar, IPCC AR6 decomposition, World Bank stepped triggers, and locked SHA-256 pre-pass receipts." />
  <meta name="robots" content="index,follow,max-image-preview:large" />
  <link rel="canonical" href="https://opennisar.org/assets/pulse/index.html" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="OpenNISAR" />
  <meta property="og:title" content="Pulse — OpenNISAR Parametric Infrastructure Risk Index" />
  <meta property="og:description" content="Live 101-corridor parametric risk index with ORS-AR6 scores, stepped payout triggers, and locked SHA-256 pre-pass receipts." />
  <meta property="og:url" content="https://opennisar.org/assets/pulse/index.html" />
  <meta property="og:image" content="https://opennisar.org/assets/og-image.png" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="/assets/nav-gsap.css" />
  <script src="/assets/vendor/gsap.min.js" defer></script>
  <script src="/assets/nav-gsap.js" defer></script>
  <style>
    :root {{
      --bg: #05070c;
      --surface: #0a0e16;
      --border: rgba(255, 255, 255, 0.08);
      --border-hi: rgba(255, 255, 255, 0.18);
      --text: #f5f7fb;
      --secondary: #c5cdd9;
      --muted: #8b95a5;
      --dim: #5e6778;
      --accent: #f05232;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: var(--bg); color: var(--text);
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      font-variant-numeric: tabular-nums;
      -webkit-font-smoothing: antialiased;
      overflow-x: hidden;
      padding-bottom: 72px;
    }}

    /* PIXEL-LOCKED 52PX STUDIO TOP BAR */
    .topbar {{
      position: fixed; top: 0; left: 0; width: 100vw; z-index: 50;
      height: 52px; padding: 0 24px;
      display: grid; grid-template-columns: 1fr auto 1fr; align-items: center;
      background: rgba(7, 9, 13, 0.88); backdrop-filter: blur(20px) saturate(135%);
      -webkit-backdrop-filter: blur(20px) saturate(135%);
      border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    }}
    .brand {{
      display: inline-flex; align-items: center; gap: 9px; width: fit-content;
      font-size: 14px; font-weight: 600; letter-spacing: -0.015em;
      color: #f4f6fa; text-decoration: none;
    }}
    .brand svg {{ color: #d6dce6; }}
    .top-nav {{ display: flex; align-items: center; gap: 4px; }}
    .top-nav a {{
      font-size: 13px; font-weight: 500; color: #8b95a5; text-decoration: none;
      padding: 6px 12px; border-radius: 6px;
      transition: color 0.16s cubic-bezier(0.22, 1, 0.36, 1), background-color 0.16s cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .top-nav a:hover {{ color: #eef2f8; background: rgba(255, 255, 255, 0.05); }}
    .top-nav a.active {{
      color: #ffffff; background: rgba(255, 255, 255, 0.09);
      box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.10);
    }}
    .top-right {{ display: flex; justify-content: flex-end; align-items: center; gap: 8px; }}
    .top-icon {{
      display: inline-flex; align-items: center; justify-content: center;
      width: 30px; height: 30px; border-radius: 7px; color: #8b95a5; text-decoration: none;
    }}
    .top-icon:hover {{ color: #ffffff; background: rgba(255, 255, 255, 0.06); }}
    .top-pill {{
      display: inline-flex; align-items: center; gap: 8px;
      height: 30px; padding: 0 10px 0 11px; border-radius: 7px;
      border: 1px solid rgba(255, 255, 255, 0.10); background: rgba(255, 255, 255, 0.04);
      color: #c5cdd9; font-size: 12px; font-weight: 500; text-decoration: none;
    }}
    .top-pill:hover {{ background: rgba(255, 255, 255, 0.09); color: #ffffff; }}
    .top-kbd {{
      font-family: 'JetBrains Mono', monospace; font-size: 10px; color: #7e8899;
      padding: 1px 5px; border-radius: 4px; background: rgba(255, 255, 255, 0.06);
    }}

    .wrap {{ max-width: 1280px; margin: 0 auto; padding: 80px 28px 0; }}
    @media (max-width: 720px) {{ .wrap {{ padding: 68px 16px 0; }} }}

    /* SWISS-GRID STANDARDIZED MASTHEAD TABLE */
    .swiss-box {{
      display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(0, 1.05fr) 216px;
      border: 1px solid var(--border-hi); background: #070a11;
      margin-bottom: 24px;
    }}
    @media (max-width: 980px) {{ .swiss-box {{ grid-template-columns: 1fr; }} }}
    .sb-lead {{
      padding: 24px 26px; border-right: 1px solid var(--border);
      display: flex; flex-direction: column; justify-content: space-between; gap: 10px;
    }}
    @media (max-width: 980px) {{ .sb-lead {{ border-right: none; border-bottom: 1px solid var(--border); }} }}
    .sb-lead h1 {{
      font-size: clamp(28px, 3vw, 34px); font-weight: 600; letter-spacing: -0.03em;
      line-height: 1.08; color: #ffffff;
    }}
    .sb-lead p {{ font-size: 13.5px; line-height: 1.58; color: var(--secondary); max-width: 520px; }}

    .sb-specs {{
      display: grid; grid-template-columns: 1fr 1fr; border-right: 1px solid var(--border);
    }}
    @media (max-width: 980px) {{ .sb-specs {{ border-right: none; border-bottom: 1px solid var(--border); }} }}
    .sb-cell {{
      padding: 15px 18px; border-bottom: 1px solid var(--border); border-right: 1px solid var(--border);
      display: flex; flex-direction: column; justify-content: center;
    }}
    .sb-cell:nth-child(2n) {{ border-right: none; }}
    .sb-cell:nth-child(n+3) {{ border-bottom: none; }}
    .sb-k {{ font-size: 11.5px; color: var(--muted); margin-bottom: 4px; }}
    .sb-v {{ font-size: 16px; font-weight: 600; color: #ffffff; letter-spacing: -0.02em; }}
    .sb-v.crit {{ color: var(--accent); }}
    .sb-s {{ font-size: 11px; color: var(--dim); margin-top: 2px; }}

    .sb-acts {{ display: flex; flex-direction: column; }}
    .sb-act {{
      flex: 1; display: flex; align-items: center; justify-content: space-between; gap: 10px;
      padding: 0 18px; min-height: 40px; border: none; border-bottom: 1px solid var(--border);
      background: transparent; color: var(--secondary); font-family: inherit;
      font-size: 12.5px; font-weight: 500; text-decoration: none; cursor: pointer;
      transition: background-color 0.14s cubic-bezier(0.22, 1, 0.36, 1), color 0.14s cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .sb-act:last-child {{ border-bottom: none; }}
    .sb-act:hover {{ background: rgba(255, 255, 255, 0.05); color: #ffffff; }}
    .sb-act .sa-l {{ display: inline-flex; align-items: center; gap: 8px; }}
    .sb-act svg {{ color: var(--muted); flex-shrink: 0; }}
    .sb-act:hover svg {{ color: #ffffff; }}
    .sb-act.pri {{ color: #ffffff; font-weight: 600; background: rgba(255, 255, 255, 0.03); }}

    /* FOCAL VISUAL: 101-CORRIDOR RANKED RISK CURVE (FT / BLOOMBERG CLARITY) */
    .curve-band {{
      padding: 24px 0 22px; border-bottom: 1px solid var(--border);
    }}
    .curve-top {{
      display: flex; justify-content: space-between; align-items: baseline; gap: 16px; flex-wrap: wrap;
      margin-bottom: 14px;
    }}
    .curve-title {{ font-size: 13.5px; font-weight: 500; color: var(--secondary); }}
    .curve-title strong {{ color: #ffffff; font-weight: 600; }}
    .curve-hover {{ font-size: 13px; color: var(--muted); min-height: 18px; }}
    .curve-hover b {{ color: #ffffff; font-weight: 600; }}
    .curve-svg {{ width: 100%; height: 156px; display: block; }}

    /* SINGLE-ROW TOOLBAR (NEVER STACKS ON DESKTOP) */
    .toolbar {{
      display: flex; justify-content: space-between; align-items: center; gap: 16px;
      border-bottom: 1px solid var(--border); padding-top: 4px;
    }}
    @media (max-width: 960px) {{ .toolbar {{ flex-wrap: wrap; padding-bottom: 8px; }} }}
    .scope-tabs {{
      display: flex; align-items: center; gap: 20px; overflow-x: auto;
      scrollbar-width: none; min-width: 0;
    }}
    .scope-tabs::-webkit-scrollbar {{ display: none; }}
    .s-tab {{
      display: inline-flex; align-items: center; gap: 6px;
      padding: 13px 0 12px; margin-bottom: -1px; white-space: nowrap; flex-shrink: 0;
      border: none; border-bottom: 2px solid transparent; background: transparent;
      color: var(--muted); font-family: inherit; font-size: 13.5px; font-weight: 500; cursor: pointer;
      transition: color 0.16s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.16s cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .s-tab:hover {{ color: #e2e8f2; }}
    .s-tab.active {{ color: #ffffff; border-bottom-color: #ffffff; font-weight: 600; }}
    .s-cnt {{ font-size: 12px; color: var(--dim); }}

    .tb-controls {{ display: flex; align-items: center; gap: 8px; flex-shrink: 0; }}
    .search-box {{
      display: flex; align-items: center; gap: 7px; height: 32px; padding: 0 10px;
      border-radius: 6px; border: 1px solid var(--border); background: var(--surface);
      width: 210px;
    }}
    .search-box:focus-within {{ border-color: var(--border-hi); }}
    .search-box input {{
      flex: 1; min-width: 0; background: transparent; border: none; outline: none;
      color: #ffffff; font-family: inherit; font-size: 13px;
    }}
    .search-box input::placeholder {{ color: var(--dim); }}
    .sort-sel {{
      height: 32px; padding: 0 10px; border-radius: 6px;
      border: 1px solid var(--border); background: var(--surface);
      color: var(--secondary); font-family: inherit; font-size: 13px; cursor: pointer;
    }}
    @media (max-width: 640px) {{
      .topbar {{ padding: 0 14px; grid-template-columns: auto 1fr; }}
      .top-right {{ display: none; }}
      .top-nav {{ justify-content: flex-end; gap: 2px; }}
      .top-nav a {{ padding: 5px 8px; font-size: 12px; }}
      .tb-controls {{ width: 100%; }}
      .search-box {{ flex: 1; width: auto; }}
    }}

    /* CLEAN MONOCHROME-FIRST INSTITUTIONAL LEDGER */
    .tbl-wrap {{ width: 100%; overflow-x: auto; }}
    table.ledger {{ width: 100%; border-collapse: collapse; min-width: 880px; }}
    table.ledger th {{
      text-align: left; padding: 12px 12px 12px 0; border-bottom: 1px solid var(--border-hi);
      font-size: 12.5px; font-weight: 500; color: var(--muted); white-space: nowrap;
    }}
    table.ledger td {{
      padding: 13px 12px 13px 0; border-bottom: 1px solid rgba(255, 255, 255, 0.06);
      font-size: 13.5px; color: var(--secondary); vertical-align: middle;
    }}
    table.ledger tbody tr {{
      cursor: pointer; transition: background-color 0.14s cubic-bezier(0.22, 1, 0.36, 1);
    }}
    table.ledger tbody tr:hover {{ background: rgba(255, 255, 255, 0.03); }}
    .c-rank {{ color: var(--dim); width: 38px; font-size: 12.5px; }}
    .c-name {{ font-weight: 600; color: #ffffff; display: block; margin-bottom: 2px; }}
    .c-sub {{ font-size: 12.5px; color: var(--muted); }}

    .ors-cell {{ display: flex; align-items: center; gap: 10px; }}
    .ors-val {{ font-weight: 600; width: 26px; font-size: 14px; color: #ffffff; }}
    .ors-val.crit {{ color: var(--accent); }}
    .ors-bar {{ width: 68px; height: 4px; border-radius: 99px; background: rgba(255,255,255,0.08); overflow: hidden; }}
    .ors-fill {{ height: 100%; border-radius: 99px; background: rgba(255,255,255,0.48); }}
    .ors-fill.crit {{ background: var(--accent); }}

    .trig-cell {{ font-weight: 500; white-space: nowrap; color: var(--secondary); }}
    .trig-cell.t3 {{ color: var(--accent); }}
    .trig-cell.t0 {{ color: var(--dim); font-weight: 400; }}

    .row-acts {{ display: inline-flex; gap: 12px; white-space: nowrap; }}
    .row-acts a {{ color: var(--muted); text-decoration: none; font-size: 13px; font-weight: 500; }}
    .row-acts a:hover {{ color: #ffffff; }}

    .audit-foot {{
      margin-top: 24px; padding: 16px 0; border-top: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
      font-size: 13px; color: var(--muted);
    }}
    .audit-foot a {{ color: #ffffff; text-decoration: none; font-weight: 500; }}
    .audit-foot a:hover {{ text-decoration: underline; }}

    /* SLIDE-OVER INFOGRAPHIC AUDIT DRAWER */
    .drawer-bg {{
      position: fixed; inset: 0; z-index: 80; background: rgba(2, 4, 8, 0.68);
      backdrop-filter: blur(8px); opacity: 0; pointer-events: none;
      transition: opacity 0.2s cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .drawer-bg.open {{ opacity: 1; pointer-events: auto; }}
    .drawer {{
      position: fixed; top: 0; right: 0; bottom: 0; z-index: 85;
      width: min(490px, 95vw); background: #080c14; border-left: 1px solid var(--border-hi);
      padding: 22px 24px 32px; overflow-y: auto;
      transform: translateX(100%); transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .drawer.open {{ transform: translateX(0); }}
    .dr-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 14px; }}
    .dr-title {{ font-size: 20px; font-weight: 600; letter-spacing: -0.02em; color: #ffffff; margin-bottom: 3px; }}
    .dr-sub {{ font-size: 13px; color: var(--muted); }}
    .dr-close {{
      background: transparent; border: 1px solid var(--border); color: var(--muted);
      width: 30px; height: 30px; border-radius: 6px; cursor: pointer; font-size: 15px; flex-shrink: 0;
    }}
    .dr-close:hover {{ color: #ffffff; border-color: var(--border-hi); }}
    .dr-preview {{
      width: 100%; aspect-ratio: 16 / 9; border-radius: 7px; overflow: hidden;
      border: 1px solid var(--border); background: #05070c; margin-bottom: 16px;
    }}
    .dr-preview img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
    .dr-infogrid {{
      display: grid; grid-template-columns: 1fr 1fr; gap: 12px;
      padding: 14px 0; border-top: 1px solid var(--border); border-bottom: 1px solid var(--border);
      margin-bottom: 16px;
    }}
    .dr-viz-box {{ display: flex; flex-direction: column; align-items: center; }}
    .dr-viz-lbl {{ font-size: 11.5px; color: var(--muted); margin-top: 4px; text-align: center; }}
    .dr-sec {{ margin-bottom: 16px; }}
    .dr-sec h3 {{ font-size: 12.5px; font-weight: 600; color: #ffffff; margin-bottom: 8px; display: flex; justify-content: space-between; }}
    .dr-sec h3 span {{ font-weight: 400; color: var(--muted); }}
    .dr-note {{ font-size: 13px; line-height: 1.55; color: var(--muted); }}
    .dr-prov {{
      display: grid; grid-template-columns: 1fr 1fr; gap: 10px 14px;
      padding: 14px 0; border-top: 1px solid var(--border); border-bottom: 1px solid var(--border);
      margin-bottom: 16px;
    }}
    .dp-k {{ font-size: 11px; color: var(--dim); margin-bottom: 2px; }}
    .dp-v {{ font-family: 'JetBrains Mono', monospace; font-size: 11.5px; color: var(--secondary); }}
    .dr-acts {{ display: flex; gap: 14px; align-items: center; flex-wrap: wrap; }}
    .idx-dl {{
      display: inline-flex; align-items: center; gap: 7px; height: 34px; padding: 0 14px;
      border-radius: 6px; background: #ffffff; color: #05070c;
      font-size: 13px; font-weight: 600; text-decoration: none;
    }}
    .idx-dl:hover {{ background: #e3e9f2; }}
    .dr-acts a.sec {{ color: var(--secondary); text-decoration: none; font-size: 13px; font-weight: 500; }}
    .dr-acts a.sec:hover {{ color: #ffffff; }}

    .maplore-pill {{
      position: fixed; bottom: 18px; left: 20px; z-index: 45;
      display: inline-flex; align-items: center; gap: 6px;
      height: 28px; padding: 0 11px 0 9px; border-radius: 999px;
      background: rgba(9, 12, 18, 0.80); backdrop-filter: blur(16px);
      border: 1px solid rgba(255, 255, 255, 0.11); color: #8b95a5; text-decoration: none;
      font-size: 11px; font-weight: 450;
    }}
    .maplore-pill svg {{ color: #f05232; flex-shrink: 0; }}
    .maplore-pill strong {{ color: #f5f7fb; font-weight: 600; font-size: 11.5px; }}
    @media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; }} }}
  </style>
</head>
<body>
  <header class="topbar">
    <a class="tb-brand" href="/">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" stroke-opacity="0.4"/><path d="M12 3a9 9 0 0 1 9 9"/><circle cx="12" cy="12" r="2.5" fill="currentColor" stroke="none"/></svg>
      <span>OpenNISAR</span>
    </a>
    <nav class="tb-nav" aria-label="Primary">
      <a class="tb-lnk" href="/#watch">Himalayan Watch <span class="tb-cnt">50</span></a>
      <a class="tb-lnk active" href="/assets/pulse/index.html">Pulse <span class="tb-cnt">101</span></a>
      <a class="tb-lnk" href="/assets/bulletin/cycle-2026-c01.html">Cases <span class="tb-cnt">58</span></a>
      <a class="tb-lnk" href="/assets/about/index.html">About</a>
    </nav>
    <div class="tb-right">
      <a class="tb-icon" href="https://github.com/maplore/opennisar" target="_blank" rel="noopener" title="OpenNISAR on GitHub"><svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0 1 12 6.844a9.59 9.59 0 0 1 2.504.337c1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.02 10.02 0 0 0 22 12.017C22 6.484 17.522 2 12 2Z"/></svg></a>
      <a class="tb-pill" href="/#explore"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg><span>Places</span><span class="tb-kbd">⌘K</span></a>
    </div>
  </header>

  <main class="wrap">
    <section class="swiss-box" aria-label="Pulse index specification">
      <div class="sb-lead">
        <h1>Pulse</h1>
        <p>Pulse is OpenNISAR&apos;s 12-day parametric risk index for critical infrastructure. Every cycle, each monitored dam, highway, port, and basin is scored before the next satellite pass arrives and locked with a verifiable SHA-256 receipt.</p>
      </div>
      <div class="sb-specs">
        <div class="sb-cell">
          <div class="sb-k">Active cycle</div>
          <div class="sb-v">2026-C01</div>
          <div class="sb-s">101 corridors · 12-day repeat</div>
        </div>
        <div class="sb-cell">
          <div class="sb-k">India composite</div>
          <div class="sb-v">{india_avg:.1f} / 100</div>
          <div class="sb-s">56 Indian assets</div>
        </div>
        <div class="sb-cell">
          <div class="sb-k">Critical watch</div>
          <div class="sb-v crit">{crit_cnt}</div>
          <div class="sb-s">ORS ≥ 80 · Tier 3 active</div>
        </div>
        <div class="sb-cell">
          <div class="sb-k">Standards</div>
          <div class="sb-v" style="font-size:13.5px;">IPCC AR6 · ISO 19159-3</div>
          <div class="sb-s">World Bank stepped triggers</div>
        </div>
      </div>
      <div class="sb-acts">
        <a class="sb-act pri" href="{csv_f["url"]}" download>
          <span class="sa-l"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>Export CSV</span>
          <span>↓</span>
        </a>
        <a class="sb-act" href="{json_f["url"]}" download>
          <span class="sa-l"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>JSON Receipt</span>
          <span>↓</span>
        </a>
        <button class="sb-act" id="btnCopySha" title="Copy SHA-256 digest">
          <span class="sa-l"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg><span id="shaTxt">SHA-256 {json_f["sha256"][:8]}…</span></span>
          <span>Copy</span>
        </button>
        <a class="sb-act" href="/assets/about/index.html#scoring">
          <span class="sa-l"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>Methodology</span>
          <span>↗</span>
        </a>
      </div>
    </section>

    <!-- FOCAL VISUAL: INTERACTIVE 101-CORRIDOR RISK DISTRIBUTION CURVE -->
    <section class="curve-band" aria-label="101-corridor risk curve">
      <div class="curve-top">
        <span class="curve-title"><strong>ORS-AR6 distribution</strong> across active filter · click any bar to inspect trigger &amp; provenance</span>
        <span class="curve-hover" id="curveHover">Hover a bar to inspect corridor</span>
      </div>
      <svg class="curve-svg" id="curveSvg" viewBox="0 0 1200 156" preserveAspectRatio="none"></svg>
    </section>

    <section class="toolbar">
      <div class="scope-tabs" role="tablist">
        <button class="s-tab active" data-scope="all" role="tab">All <span class="s-cnt">101</span></button>
        <button class="s-tab" data-scope="india" role="tab">India <span class="s-cnt" id="cntIndia"></span></button>
        <button class="s-tab" data-scope="watch" role="tab">Himalayas <span class="s-cnt">50</span></button>
        <button class="s-tab" data-scope="global" role="tab">Global <span class="s-cnt" id="cntGlobal"></span></button>
        <button class="s-tab" data-scope="critical" role="tab">Critical <span class="s-cnt">{crit_cnt}</span></button>
      </div>
      <div class="tb-controls">
        <div class="search-box">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#626c7d" stroke-width="2"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          <input id="idxSearch" type="text" placeholder="Filter corridor or asset..." autocomplete="off" />
        </div>
        <select class="sort-sel" id="idxSort" aria-label="Sort index">
          <option value="ors">ORS score</option>
          <option value="el">Expected loss</option>
          <option value="tier">Trigger tier</option>
          <option value="pass">Target pass</option>
        </select>
      </div>
    </section>

    <div class="tbl-wrap">
      <table class="ledger">
        <thead>
          <tr>
            <th>#</th>
            <th>Corridor &amp; asset class</th>
            <th>ORS-AR6</th>
            <th>IPCC (H / E / V)</th>
            <th>Observed</th>
            <th>Trigger tier</th>
            <th>Expected loss</th>
            <th>Target pass</th>
            <th>Inspect</th>
          </tr>
        </thead>
        <tbody id="ledgerBody"></tbody>
      </table>
    </div>

    <div class="audit-foot">
      <span>Retrospective India back-test (2013–2025): {bt_sum["true_positives"]}/{bt_sum["true_positives"]+bt_sum["false_negatives"]} disasters caught ({bt_sum["hit_rate_recall"]*100:.1f}%), 0 false alarms.</span>
      <span><a href="/assets/about/index.html#backtest">Back-Test Ledger ↗</a> &nbsp;·&nbsp; <a href="/assets/about/index.html#receipt">SHA-256 Receipts ↗</a></span>
    </div>
  </main>

  <div class="drawer-bg" id="drawerBg"></div>
  <aside class="drawer" id="drawer" aria-label="Corridor risk audit">
    <div class="dr-top">
      <div>
        <div class="dr-title" id="drTitle"></div>
        <div class="dr-sub" id="drSub"></div>
      </div>
      <button class="dr-close" id="drClose" aria-label="Close">×</button>
    </div>

    <div class="dr-preview" id="drPreviewWrap">
      <img id="drPreviewImg" src="" alt="Corridor editorial context map" />
    </div>

    <!-- INFOGRAPHIC 1: ORS-AR6 RADIAL GAUGE + IPCC AR6 TRIANGLE RADAR -->
    <div class="dr-infogrid">
      <div class="dr-viz-box">
        <svg id="svgGauge" viewBox="0 0 180 126" width="180" height="126"></svg>
        <div class="dr-viz-lbl" id="drGaugeLbl">ORS-AR6 composite</div>
      </div>
      <div class="dr-viz-box">
        <svg id="svgTri" viewBox="0 0 180 126" width="180" height="126"></svg>
        <div class="dr-viz-lbl">IPCC AR6 (H × E × V)</div>
      </div>
    </div>

    <!-- INFOGRAPHIC 2: WORLD BANK STEPPED PAYOUT STAIRCASE -->
    <div class="dr-sec">
      <h3>Parametric trigger staircase <span id="drStairMeta"></span></h3>
      <svg id="svgStair" viewBox="0 0 430 96" style="width:100%;height:auto;display:block;"></svg>
    </div>

    <div class="dr-sec">
      <h3>Exposure &amp; precedent</h3>
      <p class="dr-note" id="drRat"></p>
    </div>

    <div class="dr-prov" id="drProv"></div>

    <div class="dr-acts">
      <a class="idx-dl" id="drObs" href="#">Open in 3D Observatory ↗</a>
      <a class="sec" id="drCog" href="#" download>GeoTIFF ↓</a>
      <a class="sec" id="drStac" href="#" target="_blank" rel="noopener">STAC 1.0.0 ↗</a>
    </div>
  </aside>

  <a class="maplore-pill" href="https://maplore.in" target="_blank" rel="noopener" aria-label="Powered by Maplore">
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="12 2 19 21 12 17 5 21 12 2"/></svg>
    <span>Powered by</span><strong>Maplore</strong>
  </a>

  <script>
    const DATA = {json.dumps(enriched, ensure_ascii=False)};
    const SHA = "{json_f["sha256"]}";
    let scope = 'all';
    let query = '';
    let sortBy = 'ors';

    document.getElementById('cntIndia').textContent = DATA.filter(d => d.is_india).length;
    document.getElementById('cntGlobal').textContent = DATA.filter(d => !d.is_india && d.program !== 'Himalayan Watch').length;

    function drawDrawerInfographics(item) {{
      const isCrit = item.ors_score >= 80;
      const col = isCrit ? '#f05232' : (item.ors_score >= 62 ? '#e2e8f0' : '#94a3b8');

      // 1. 210-degree ORS-AR6 Radial Gauge
      const r = 52, cx = 90, cy = 74;
      const polar = (deg, rad) => {{
        const a = (deg * Math.PI) / 180;
        return [cx + rad * Math.cos(a), cy + rad * Math.sin(a)];
      }};
      const arc = (a0, a1) => {{
        const [x0, y0] = polar(a0, r), [x1, y1] = polar(a1, r);
        const lg = (a1 - a0) > 180 ? 1 : 0;
        return `M ${{x0.toFixed(1)}} ${{y0.toFixed(1)}} A ${{r}} ${{r}} 0 ${{lg}} 1 ${{x1.toFixed(1)}} ${{y1.toFixed(1)}}`;
      }};
      const endDeg = 165 + (item.ors_score / 100) * 210;
      const [t80x, t80y] = polar(165 + 0.80 * 210, r + 6);
      const [t80ix, t80iy] = polar(165 + 0.80 * 210, r - 6);
      document.getElementById('svgGauge').innerHTML = `
        <path d="${{arc(165, 375)}}" fill="none" stroke="rgba(255,255,255,0.09)" stroke-width="8" stroke-linecap="round"/>
        <path d="${{arc(165, endDeg)}}" fill="none" stroke="${{col}}" stroke-width="8" stroke-linecap="round"/>
        <line x1="${{t80ix.toFixed(1)}}" y1="${{t80iy.toFixed(1)}}" x2="${{t80x.toFixed(1)}}" y2="${{t80y.toFixed(1)}}" stroke="#f05232" stroke-width="1.5"/>
        <text x="${{cx}}" y="${{cy + 4}}" text-anchor="middle" fill="#ffffff" font-family="Inter,sans-serif" font-size="24" font-weight="700">${{item.ors_score}}</text>
        <text x="${{cx}}" y="${{cy + 20}}" text-anchor="middle" fill="${{col}}" font-family="JetBrains Mono,monospace" font-size="9.5" font-weight="600">${{item.risk_tier}}</text>
        <text x="28" y="106" fill="#626c7d" font-family="JetBrains Mono,monospace" font-size="9">0</text>
        <text x="142" y="106" fill="#626c7d" font-family="JetBrains Mono,monospace" font-size="9">100</text>`;

      // 2. IPCC AR6 (H x E x V) Geometric Radar Triangle
      const tx = 90, ty = 70, R = 42;
      const pt = (deg, frac) => {{
        const a = (deg * Math.PI) / 180;
        return [tx + R * frac * Math.cos(a), ty + R * frac * Math.sin(a)];
      }};
      const poly = (f) => [-90, 30, 150].map(d => pt(d, f).map(n => n.toFixed(1)).join(',')).join(' ');
      const dataPoly = [
        pt(-90, item.ipcc_hazard),
        pt(30, item.ipcc_exposure),
        pt(150, item.ipcc_vulnerability),
      ];
      const dStr = dataPoly.map(p => p.map(n => n.toFixed(1)).join(',')).join(' ');
      const [hx, hy] = pt(-90, 1), [ex, ey] = pt(30, 1), [vx, vy] = pt(150, 1);
      document.getElementById('svgTri').innerHTML = `
        <polygon points="${{poly(1)}}" fill="none" stroke="rgba(255,255,255,0.14)" stroke-width="1"/>
        <polygon points="${{poly(0.6)}}" fill="none" stroke="rgba(255,255,255,0.07)" stroke-width="1"/>
        <line x1="${{tx}}" y1="${{ty}}" x2="${{hx.toFixed(1)}}" y2="${{hy.toFixed(1)}}" stroke="rgba(255,255,255,0.09)"/>
        <line x1="${{tx}}" y1="${{ty}}" x2="${{ex.toFixed(1)}}" y2="${{ey.toFixed(1)}}" stroke="rgba(255,255,255,0.09)"/>
        <line x1="${{tx}}" y1="${{ty}}" x2="${{vx.toFixed(1)}}" y2="${{vy.toFixed(1)}}" stroke="rgba(255,255,255,0.09)"/>
        <polygon points="${{dStr}}" fill="${{isCrit ? 'rgba(240,82,50,0.26)' : 'rgba(226,232,240,0.18)'}}" stroke="${{col}}" stroke-width="1.8"/>
        ${{dataPoly.map(p => `<circle cx="${{p[0].toFixed(1)}}" cy="${{p[1].toFixed(1)}}" r="3" fill="#ffffff" stroke="${{col}}" stroke-width="1.4"/>`).join('')}}
        <text x="${{tx}}" y="18" text-anchor="middle" fill="#c5cdd9" font-family="JetBrains Mono,monospace" font-size="9.5">H ${{item.ipcc_hazard.toFixed(2)}}</text>
        <text x="148" y="104" text-anchor="middle" fill="#c5cdd9" font-family="JetBrains Mono,monospace" font-size="9.5">E ${{item.ipcc_exposure.toFixed(2)}}</text>
        <text x="32" y="104" text-anchor="middle" fill="#c5cdd9" font-family="JetBrains Mono,monospace" font-size="9.5">V ${{item.ipcc_vulnerability.toFixed(2)}}</text>`;

      // 3. World Bank GFDRR Stepped Payout Staircase + Live Position Marker
      const t = item.parametric_tier;
      const steps = [
        {{ x: 6,   w: 96,  h: 12, lbl: 'Below',  pct: '0%',   active: t === 0 }},
        {{ x: 112, w: 96,  h: 26, lbl: 'Tier 1', pct: '30%',  active: t === 1 }},
        {{ x: 218, w: 96,  h: 42, lbl: 'Tier 2', pct: '65%',  active: t === 2 }},
        {{ x: 324, w: 100, h: 58, lbl: 'Tier 3', pct: '100%', active: t === 3 }},
      ];
      document.getElementById('drStairMeta').textContent = `EL ${{item.mc_expected_loss_pct.toFixed(1)}}% · Attach ${{(item.mc_attach_prob*100).toFixed(0)}}%`;
      document.getElementById('svgStair').innerHTML = steps.map(s => {{
        const y = 74 - s.h;
        const fill = s.active ? (t === 3 ? 'rgba(240,82,50,0.34)' : 'rgba(245,247,251,0.22)') : 'rgba(255,255,255,0.04)';
        const stroke = s.active ? (t === 3 ? '#f05232' : '#ffffff') : 'rgba(255,255,255,0.12)';
        const txtCol = s.active ? '#ffffff' : '#626c7d';
        return `
          <rect x="${{s.x}}" y="${{y}}" width="${{s.w}}" height="${{s.h}}" rx="4" fill="${{fill}}" stroke="${{stroke}}" stroke-width="${{s.active ? 1.5 : 1}}"/>
          <text x="${{s.x + s.w/2}}" y="${{y - 5}}" text-anchor="middle" fill="${{txtCol}}" font-family="JetBrains Mono,monospace" font-size="9.5" font-weight="${{s.active ? 600 : 400}}">${{s.pct}}</text>
          <text x="${{s.x + s.w/2}}" y="90" text-anchor="middle" fill="${{txtCol}}" font-family="Inter,sans-serif" font-size="10.5" font-weight="${{s.active ? 600 : 400}}">${{s.lbl}}</text>`;
      }}).join('');
    }}

    function openDrawer(item) {{
      document.getElementById('drTitle').textContent = item.title;
      document.getElementById('drSub').textContent = `${{item.asset_class}} · ${{item.region}} · ${{item.buffer_km}} km buffer`;
      const imgEl = document.getElementById('drPreviewImg');
      imgEl.onerror = () => {{ imgEl.onerror = null; imgEl.src = `/assets/plates/${{item.site_id}}_20m.jpg`; }};
      imgEl.src = `/assets/bulletin/briefs/${{item.site_id}}_editorial.jpg`;
      drawDrawerInfographics(item);
      document.getElementById('drRat').textContent = item.exposure_rationale;
      const ns = item.lat >= 0 ? 'N' : 'S', ew = item.lon >= 0 ? 'E' : 'W';
      document.getElementById('drProv').innerHTML = `
        <div><div class="dp-k">Observed signal</div><div class="dp-v">${{item.observed_signal}}</div></div>
        <div><div class="dp-k">Pass window</div><div class="dp-v">${{item.latest_pass}} → ${{item.forecast_target_pass}}</div></div>
        <div><div class="dp-k">Coordinates</div><div class="dp-v">${{Math.abs(item.lat).toFixed(3)}}° ${{ns}}, ${{Math.abs(item.lon).toFixed(3)}}° ${{ew}}</div></div>
        <div><div class="dp-k">ISO/TS 19159-3</div><div class="dp-v">${{item.iso_19159_flag.replace('ISO19159-3: ', '')}}</div></div>`;
      document.getElementById('drObs').href = `/?q=${{item.lat.toFixed(3)}},${{item.lon.toFixed(3)}}&n=${{encodeURIComponent(item.title)}}`;
      document.getElementById('drCog').href = item.cog;
      document.getElementById('drStac').href = item.stac;
      document.getElementById('drawerBg').classList.add('open');
      document.getElementById('drawer').classList.add('open');
    }}
    function closeDrawer() {{
      document.getElementById('drawerBg').classList.remove('open');
      document.getElementById('drawer').classList.remove('open');
    }}
    document.getElementById('drClose').addEventListener('click', closeDrawer);
    document.getElementById('drawerBg').addEventListener('click', closeDrawer);
    window.addEventListener('keydown', e => {{ if (e.key === 'Escape') closeDrawer(); }});

    function renderCurve(list) {{
      const svg = document.getElementById('curveSvg');
      const W = 1200, H = 156, padT = 16, padB = 18;
      const plotH = H - padT - padB;
      const yOf = (v) => padT + plotH * (1 - v / 100);
      const y80 = yOf(80).toFixed(1), y62 = yOf(62).toFixed(1);
      const n = Math.max(1, list.length);
      const step = W / n;
      const bw = Math.max(2.5, step - 3);

      const bars = list.map((d, i) => {{
        const x = (i * step + 1.5).toFixed(1);
        const y = yOf(d.ors_score).toFixed(1);
        const h = Math.max(2, H - padB - yOf(d.ors_score)).toFixed(1);
        const fill = d.ors_score >= 80 ? '#f05232' : (d.ors_score >= 62 ? 'rgba(245,247,251,0.58)' : 'rgba(139,149,165,0.28)');
        return `<rect data-id="${{d.site_id}}" x="${{x}}" y="${{y}}" width="${{bw.toFixed(1)}}" height="${{h}}" rx="1.5" fill="${{fill}}" style="cursor:pointer"/>`;
      }}).join('');

      svg.innerHTML = `
        <line x1="0" y1="${{y80}}" x2="${{W}}" y2="${{y80}}" stroke="rgba(240,82,50,0.45)" stroke-dasharray="4 4"/>
        <text x="${{W - 4}}" y="${{Number(y80) - 5}}" text-anchor="end" fill="#f05232" font-family="JetBrains Mono,monospace" font-size="10">Critical threshold · 80</text>
        <line x1="0" y1="${{y62}}" x2="${{W}}" y2="${{y62}}" stroke="rgba(255,255,255,0.14)" stroke-dasharray="3 4"/>
        <text x="${{W - 4}}" y="${{Number(y62) - 5}}" text-anchor="end" fill="#8b95a5" font-family="JetBrains Mono,monospace" font-size="10">Elevated · 62</text>
        <line x1="0" y1="${{H - padB}}" x2="${{W}}" y2="${{H - padB}}" stroke="rgba(255,255,255,0.10)"/>
        ${{bars}}`;

      const hov = document.getElementById('curveHover');
      svg.querySelectorAll('rect[data-id]').forEach(r => {{
        r.addEventListener('mouseenter', () => {{
          const item = DATA.find(x => x.site_id === r.dataset.id);
          if (item) hov.innerHTML = `<b>${{item.title}}</b> · ORS ${{item.ors_score}} · ${{item.parametric_tier > 0 ? 'Tier ' + item.parametric_tier + ' (' + item.parametric_payout + ')' : 'Below trigger'}}`;
        }});
        r.addEventListener('click', () => {{
          const item = DATA.find(x => x.site_id === r.dataset.id);
          if (item) openDrawer(item);
        }});
      }});
    }}

    function render() {{
      const q = query.toLowerCase();
      let list = DATA.filter(d => {{
        if (scope === 'india' && !d.is_india) return false;
        if (scope === 'watch' && d.program !== 'Himalayan Watch') return false;
        if (scope === 'global' && (d.is_india || d.program === 'Himalayan Watch')) return false;
        if (scope === 'critical' && d.ors_score < 80) return false;
        return !q || `${{d.title}} ${{d.region}} ${{d.asset_class}} ${{d.risk_tier}}`.toLowerCase().includes(q);
      }});

      list.sort((a, b) => {{
        if (sortBy === 'el') return b.mc_expected_loss_pct - a.mc_expected_loss_pct || b.ors_score - a.ors_score;
        if (sortBy === 'tier') return b.parametric_tier - a.parametric_tier || b.ors_score - a.ors_score;
        if (sortBy === 'pass') return a.forecast_target_pass.localeCompare(b.forecast_target_pass) || b.ors_score - a.ors_score;
        return b.ors_score - a.ors_score;
      }});

      renderCurve(list);

      const tbody = document.getElementById('ledgerBody');
      tbody.innerHTML = list.map((d, idx) => {{
        const isCrit = d.ors_score >= 80;
        const tCls = d.parametric_tier === 3 ? 't3' : (d.parametric_tier === 0 ? 't0' : '');
        const tLbl = d.parametric_tier > 0 ? `Tier ${{d.parametric_tier}} (${{d.parametric_payout}})` : 'Below trigger';
        const obsHref = `/?q=${{d.lat.toFixed(3)}},${{d.lon.toFixed(3)}}&n=${{encodeURIComponent(d.title)}}`;
        return `<tr data-id="${{d.site_id}}">
          <td class="c-rank">${{idx + 1}}</td>
          <td><span class="c-name">${{d.title}}</span><span class="c-sub">${{d.asset_class}} · ${{d.region}}</span></td>
          <td><div class="ors-cell"><span class="ors-val ${{isCrit ? 'crit' : ''}}">${{d.ors_score}}</span><div class="ors-bar"><div class="ors-fill ${{isCrit ? 'crit' : ''}}" style="width:${{d.ors_score}}%"></div></div></div></td>
          <td style="color:var(--muted);font-size:12.5px;white-space:nowrap;">${{d.ipcc_hazard.toFixed(2)}} / ${{d.ipcc_exposure.toFixed(2)}} / ${{d.ipcc_vulnerability.toFixed(2)}}</td>
          <td>${{d.observed_signal}}</td>
          <td class="trig-cell ${{tCls}}">${{tLbl}}</td>
          <td>${{d.mc_expected_loss_pct.toFixed(1)}}%</td>
          <td style="color:var(--muted)">${{d.forecast_target_pass}}</td>
          <td onclick="event.stopPropagation()"><div class="row-acts"><a href="${{obsHref}}">3D ↗</a><a href="${{d.cog}}" download>GeoTIFF</a></div></td>
        </tr>`;
      }}).join('');

      tbody.querySelectorAll('tr').forEach(tr => {{
        tr.addEventListener('click', () => {{
          const hit = DATA.find(x => x.site_id === tr.dataset.id);
          if (hit) openDrawer(hit);
        }});
      }});
    }}

    document.querySelectorAll('.s-tab').forEach(b => b.addEventListener('click', () => {{
      scope = b.dataset.scope;
      document.querySelectorAll('.s-tab').forEach(x => x.classList.toggle('active', x === b));
      render();
    }}));
    document.getElementById('idxSearch').addEventListener('input', e => {{ query = e.target.value.trim(); render(); }});
    document.getElementById('idxSort').addEventListener('change', e => {{ sortBy = e.target.value; render(); }});
    document.getElementById('btnCopySha').addEventListener('click', () => {{
      navigator.clipboard?.writeText(SHA);
      const t = document.getElementById('shaTxt');
      const prev = t.textContent;
      t.textContent = 'SHA-256 copied ✓';
      setTimeout(() => t.textContent = prev, 1600);
    }});

    render();
  </script>
</body>
</html>
"""
    for p in OUT_PATHS:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(page)
        print(f"WROTE {p} ({len(page)//1024} KB, rows={len(enriched)})")

if __name__ == "__main__":
    main()
