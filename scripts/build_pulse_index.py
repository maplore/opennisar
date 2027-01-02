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

    total_sites = len(enriched)
    india_rows = [r for r in enriched if r["is_india"]]
    india_cnt = len(india_rows)
    india_avg = sum(r["ors_score"] for r in india_rows) / max(1, india_cnt)
    watch_cnt = sum(1 for r in enriched if r["program"] == "Himalayan Watch")

    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <link rel="icon" type="image/svg+xml" href="/assets/brand/favicon.svg" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>Pulse — OpenNISAR Parametric Infrastructure Risk Index</title>
  <meta name="description" content="Pulse is OpenNISAR's 12-day parametric risk index (ORS-AR6) across {total_sites} critical-infrastructure corridors ({india_cnt} Indian assets, {india_avg:.1f}/100 India composite), with IPCC AR6 decomposition, World Bank stepped triggers, Global Risk Meridian, and locked SHA-256 receipts." />
  <meta name="robots" content="index,follow,max-image-preview:large" />
  <link rel="canonical" href="https://opennisar.org/assets/pulse/index.html" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="OpenNISAR" />
  <meta property="og:title" content="Pulse — OpenNISAR Parametric Infrastructure Risk Index ({total_sites} Corridors)" />
  <meta property="og:description" content="Cycle 2026-C01 ORS-AR6 parametric risk index across {total_sites} corridors ({india_cnt} Indian assets), IPCC AR6 decomposition, World Bank stepped payout triggers, and locked SHA-256 pre-pass receipts." />
  <meta property="og:url" content="https://opennisar.org/assets/pulse/index.html" />
  <meta property="og:image" content="https://opennisar.org/assets/og-image.jpg?v=2" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="Pulse — OpenNISAR Parametric Infrastructure Risk Index" />
  <meta name="twitter:description" content="Live {total_sites}-corridor ORS-AR6 parametric risk index with Global Risk Meridian, IPCC AR6 decomposition, and locked SHA-256 receipts." />
  <meta name="twitter:image" content="https://opennisar.org/assets/og-image.jpg?v=2" />
  <script type="application/ld+json">{{"@context":"https://schema.org","@type":"Dataset","name":"OpenNISAR Pulse Parametric Infrastructure Risk Index (Cycle 2026-C01)","description":"{total_sites} monitored critical-infrastructure corridors ({india_cnt} Indian assets) scored with ORS-AR6, IPCC AR6 (H x E x V), 10,000-trial Monte Carlo expected loss, World Bank GFDRR stepped triggers, and locked SHA-256 receipts.","url":"https://opennisar.org/assets/pulse/index.html","license":"https://creativecommons.org/licenses/by/4.0/","creator":{{"@type":"Organization","name":"Maplore","url":"https://maplore.in"}}}}</script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600;700&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="/assets/nav-gsap.css?v=mob2" />
  <script src="/assets/vendor/gsap.min.js" defer></script>
  <script src="/assets/nav-gsap.js?v=mob2" defer></script>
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
      padding-bottom: 188px;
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

    .wrap {{ max-width: 1240px; margin: 0 auto; padding: 88px 28px 0; }}
    @media (max-width: 720px) {{ .wrap {{ padding: 76px 16px 0; }} }}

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

    /* FULL-BLEED EDGE-TO-EDGE GLOBAL RISK MERIDIAN DOCK (MATCHES HIMALAYAN WATCH · IBM PLEX SANS) */
    .pulse-dock {{
      position: fixed; bottom: 0; left: 0; right: 0; width: 100vw; z-index: 45;
      font-family: 'IBM Plex Sans', -apple-system, BlinkMacSystemFont, sans-serif;
      background: rgba(7, 10, 16, 0.92);
      backdrop-filter: blur(24px) saturate(145%);
      -webkit-backdrop-filter: blur(24px) saturate(145%);
      border-top: 1px solid rgba(255, 255, 255, 0.11);
      box-shadow: 0 -14px 40px rgba(0, 0, 0, 0.55);
    }}
    .pd-bar {{
      display: flex; align-items: center; justify-content: space-between; gap: 14px;
      height: 36px; padding: 0 20px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    }}
    .pulse-dock.collapsed .pd-bar {{ border-bottom: none; }}
    .pulse-dock.collapsed .pd-body {{ display: none; }}
    .pd-left {{
      display: flex; align-items: center; gap: 10px; min-width: 0; white-space: nowrap; overflow: hidden;
    }}
    .pd-maplore {{
      display: inline-flex; align-items: center; gap: 6px;
      text-decoration: none; color: #9ea8b8; font-size: 11.5px; font-weight: 500;
      padding-right: 12px; border-right: 1px solid rgba(255, 255, 255, 0.11);
      flex-shrink: 0; transition: color 0.15s ease;
    }}
    .pd-maplore:hover {{ color: #ffffff; }}
    .pd-maplore svg {{ color: #f05232; flex-shrink: 0; }}
    .pd-maplore strong {{ color: #f5f7fb; font-weight: 600; }}
    .pd-title {{ font-size: 12.5px; font-weight: 600; letter-spacing: -0.01em; color: #f5f7fb; }}
    .pd-meta {{
      font-family: 'IBM Plex Mono', monospace; font-size: 10.5px; color: #7e8899;
      font-variant-numeric: tabular-nums;
    }}
    .pd-active {{
      font-size: 11.5px; font-weight: 500; color: #d5dce8;
      overflow: hidden; text-overflow: ellipsis;
    }}
    .pd-active b {{
      font-family: 'IBM Plex Mono', monospace; font-size: 10.5px; font-weight: 500;
      color: #f05232; margin-left: 5px;
    }}
    .pd-ctrls {{ display: inline-flex; align-items: center; gap: 2px; flex-shrink: 0; }}
    .pd-btn {{
      position: relative; display: inline-flex; align-items: center; gap: 5px;
      height: 36px; padding: 0 10px; border: none; background: transparent;
      color: #8b95a5; font-family: 'IBM Plex Sans', sans-serif;
      font-size: 12px; font-weight: 500; cursor: pointer;
      transition: color 0.14s ease;
    }}
    .pd-btn:hover {{ color: #ffffff; }}
    .pd-btn.active {{ color: #ffffff; }}
    .pd-btn.active::after {{
      content: ''; position: absolute; left: 10px; right: 10px; bottom: 0;
      height: 1.5px; background: #f5f7fb;
    }}
    .pd-btn .pd-dot {{
      width: 6px; height: 6px; border-radius: 50%; background: #f05232;
      box-shadow: 0 0 8px rgba(240, 82, 50, 0.7);
    }}
    .pd-sep {{ width: 1px; height: 14px; background: rgba(255, 255, 255, 0.10); margin: 0 4px; }}
    .pd-toggle {{
      width: 26px; height: 26px; border-radius: 5px; border: none;
      background: transparent; color: #8b95a5; font-family: 'IBM Plex Mono', monospace;
      font-size: 14px; line-height: 1; cursor: pointer;
      display: inline-flex; align-items: center; justify-content: center;
      transition: color 0.14s ease, background-color 0.14s ease;
    }}
    .pd-toggle:hover {{ color: #ffffff; background: rgba(255, 255, 255, 0.08); }}
    .pd-body {{ position: relative; padding: 4px 16px 6px; }}
    .pd-svg {{ width: 100%; height: 112px; display: block; overflow: visible; }}
    .pd-node {{ cursor: pointer; }}
    .pd-node .pd-ndot {{ transition: fill 0.14s ease; }}
    .pd-node:hover .pd-ndot {{ fill: #ffffff; }}
    .pd-tip {{
      position: absolute; bottom: 118px; left: 0; transform: translateX(-50%);
      pointer-events: none; opacity: 0; z-index: 50;
      padding: 7px 11px; border-radius: 7px; white-space: nowrap;
      background: rgba(6, 9, 15, 0.96); backdrop-filter: blur(16px);
      border: 1px solid rgba(255, 255, 255, 0.16);
      box-shadow: 0 12px 30px rgba(0, 0, 0, 0.65);
      transition: opacity 0.14s ease;
    }}
    .pd-tip.show {{ opacity: 1; }}
    .pd-tip-name {{ font-size: 12px; font-weight: 600; color: #ffffff; line-height: 1.25; }}
    .pd-tip-meta {{
      font-family: 'IBM Plex Mono', monospace; font-size: 10px; color: #9aa5b6;
      margin-top: 2px; font-variant-numeric: tabular-nums;
    }}
    .pd-tip-meta strong {{ color: #f05232; font-weight: 500; }}
    .pd-tip-meta strong.elev {{ color: #e2e8f2; }}
    @media (max-width: 960px) {{
      .pd-bar {{ padding: 0 12px; }}
      .pd-body {{ padding: 4px 10px 6px; }}
      .pd-meta, .pd-active {{ display: none; }}
    }}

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
  
    /* === MOBILE IPHONE POLISH (<= 820px) === */
    @media (max-width: 820px) {{
      html, body {{ overflow-x: hidden; max-width: 100vw; }}
      .wrap {{ padding: 72px 14px 100px !important; max-width: 100vw !important; }}
      .masthead, .hero-box, .swiss-box {{ padding: 18px 16px !important; }}
      .controls, .filter-bar, .s-tabs {{ overflow-x: auto; -webkit-overflow-scrolling: touch; flex-wrap: nowrap !important; gap: 6px !important; padding-bottom: 4px; }}
      .search-in, input[type="search"], input[type="text"] {{ font-size: 16px !important; }}
      .table-wrap, .ledger-wrap {{ width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; }}
      table.ledger {{ min-width: 720px; font-size: 12.5px; }}
      .pulse-dock .pd-maplore-txt {{ display: none !important; }}
      .pulse-dock .pd-bar {{ padding: 0 10px !important; gap: 8px !important; }}
      .pulse-dock .pd-svg-wrap, .pulse-dock svg#meridianSvg {{ display: none !important; }}
      .pulse-dock.expanded .pd-svg-wrap, .pulse-dock.expanded svg#meridianSvg {{ display: block !important; }}
      .fd-maplore span, .pd-brand span {{ display: none; }}
      .fd-maplore {{ padding-right: 8px !important; }}
    }}

  </style>

  <!-- ANALYTICS_START -->
  <meta name="google-site-verification" content="Cz8X_6MBCO_0n7wuqaKa3QxJ8ubTA1jxy-gEgHAytU8" />
  <meta name="msvalidate.01" content="CED3538462EF40A9B9A460D411372307" />
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-2V8CMGG2EE"></script>
  <script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag("js",new Date());gtag("config","G-2V8CMGG2EE");</script>
  <!-- ANALYTICS_END -->
</head>
<body>
  <header class="topbar">
    <a class="tb-brand" href="/">
      <img class="tb-mark" id="brandMark" src="/assets/brand/zenith-mark-sm.svg" width="22" height="22" alt="" aria-hidden="true" /><img class="tb-word" src="/assets/brand/word.svg" height="13" alt="OpenNISAR" />
    </a>
    <nav class="tb-nav" aria-label="Primary">
      <a class="tb-lnk" href="/#watch">Himalayan Watch <span class="tb-cnt">{watch_cnt}</span></a>
      <a class="tb-lnk active" href="/assets/pulse/index.html">Pulse <span class="tb-cnt">{total_sites}</span></a>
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
          <div class="sb-s">{total_sites} corridors · 12-day repeat</div>
        </div>
        <div class="sb-cell">
          <div class="sb-k">India composite</div>
          <div class="sb-v">{india_avg:.1f} / 100</div>
          <div class="sb-s">{india_cnt} Indian assets</div>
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

    <section class="toolbar">
      <div class="scope-tabs" role="tablist">
        <button class="s-tab active" data-scope="all" role="tab">All <span class="s-cnt">{total_sites}</span></button>
        <button class="s-tab" data-scope="india" role="tab">India <span class="s-cnt" id="cntIndia"></span></button>
        <button class="s-tab" data-scope="watch" role="tab">Himalayas <span class="s-cnt">{watch_cnt}</span></button>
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
      <img id="drPreviewImg" src="" alt="Corridor editorial context map" decoding="async" />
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

  <!-- FULL-BLEED EDGE-TO-EDGE GLOBAL RISK MERIDIAN DOCK (IBM PLEX SANS) -->
  <section class="pulse-dock" id="pulseDock" aria-label="Pulse Global Risk Meridian">
    <div class="pd-bar">
      <div class="pd-left">
        <a class="pd-maplore" href="https://maplore.in" target="_blank" rel="noopener" aria-label="Powered by Maplore">
          <img src="/assets/maplore-mark.svg" width="13" height="15" alt="" aria-hidden="true" style="display:block;flex-shrink:0;" />
          <span>Powered by <strong>Maplore</strong></span>
        </a>
        <span class="pd-title" id="pdTitle">Global Risk Meridian</span>
        <span class="pd-meta" id="pdMeta">{total_sites} corridors · 125°W–145°E · ORS-AR6</span>
        <span class="pd-active" id="pdActive"></span>
      </div>
      <div class="pd-ctrls">
        <button class="pd-btn active" data-dock-scope="all">All {total_sites}</button>
        <button class="pd-btn" data-dock-scope="india">India {india_cnt}</button>
        <button class="pd-btn" data-dock-scope="critical"><span class="pd-dot"></span><span>Critical {crit_cnt}</span></button>
        <span class="pd-sep"></span>
        <button class="pd-toggle" id="btnPdCollapse" title="Collapse meridian profile" aria-label="Collapse meridian profile">−</button>
      </div>
    </div>
    <div class="pd-body" id="pdBody">
      <div class="pd-tip" id="pdTip">
        <div class="pd-tip-name" id="pdTipName"></div>
        <div class="pd-tip-meta" id="pdTipMeta"></div>
      </div>
      <svg class="pd-svg" id="pdSvg" viewBox="0 0 1400 108" role="img" aria-label="Longitude risk meridian profile across monitored corridors"></svg>
    </div>
  </section>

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
      document.getElementById('drObs').href = `/?from=pulse&q=${{item.lat.toFixed(3)}},${{item.lon.toFixed(3)}}&n=${{encodeURIComponent(item.title)}}`;
      document.getElementById('drCog').href = item.cog;
      document.getElementById('drStac').href = item.stac;
      document.getElementById('drawerBg').classList.add('open');
      document.getElementById('drawer').classList.add('open');
      updatePulseReticle(item);
    }}
    function closeDrawer() {{
      document.getElementById('drawerBg').classList.remove('open');
      document.getElementById('drawer').classList.remove('open');
    }}
    document.getElementById('drClose').addEventListener('click', closeDrawer);
    document.getElementById('drawerBg').addEventListener('click', closeDrawer);
    window.addEventListener('keydown', e => {{ if (e.key === 'Escape') closeDrawer(); }});

    let PD_NODES = {{}};
    function renderPulseMeridian(list) {{
      const svg = document.getElementById('pdSvg');
      const body = document.getElementById('pdBody');
      if (!svg || !body) return;
      const W = Math.max(960, Math.round(body.clientWidth - 32) || window.innerWidth - 32);
      const H = 112, L = 32, R = W - 10, Y_TOP = 16, Y_BASE = 88;
      svg.setAttribute('viewBox', `0 0 ${{W}} ${{H}}`);
      const isIndiaZoom = (scope === 'india' || scope === 'watch');
      const LON_MIN = isIndiaZoom ? 68.0 : -125.0;
      const LON_MAX = isIndiaZoom ? 97.5 : 145.0;

      document.getElementById('pdTitle').textContent = isIndiaZoom ? 'India & Himalayan Meridian' : 'Global Risk Meridian';
      document.getElementById('pdMeta').textContent = isIndiaZoom
        ? `${{list.length}} corridors · 68°E–97°E · ORS-AR6`
        : `${{list.length}} corridors · 125°W–145°E · ORS-AR6`;

      const xOf = (lon) => L + ((Math.max(LON_MIN, Math.min(LON_MAX, lon)) - LON_MIN) / (LON_MAX - LON_MIN)) * (R - L);
      const yOf = (ors) => Y_BASE - 4 - (Math.max(0, Math.min(100, ors)) / 100) * (Y_BASE - Y_TOP - 4);

      const sorted = [...list].sort((a, b) => a.lon - b.lon);
      PD_NODES = {{}};

      // Subtle highlighted India & Himalaya concentration band when in global view
      const indiaBand = !isIndiaZoom
        ? `<rect x="${{xOf(68).toFixed(1)}}" y="${{Y_TOP}}" width="${{(xOf(97) - xOf(68)).toFixed(1)}}" height="${{Y_BASE - Y_TOP}}" fill="rgba(240,82,50,0.055)"/>
           <line x1="${{xOf(68).toFixed(1)}}" y1="${{Y_TOP}}" x2="${{xOf(68).toFixed(1)}}" y2="${{Y_BASE}}" stroke="rgba(240,82,50,0.18)" stroke-dasharray="2 3"/>
           <line x1="${{xOf(97).toFixed(1)}}" y1="${{Y_TOP}}" x2="${{xOf(97).toFixed(1)}}" y2="${{Y_BASE}}" stroke="rgba(240,82,50,0.18)" stroke-dasharray="2 3"/>`
        : '';

      const y80 = yOf(80).toFixed(1), y62 = yOf(62).toFixed(1), y40 = yOf(40).toFixed(1);
      const grid = `
        <line x1="${{L}}" y1="${{y80}}" x2="${{R}}" y2="${{y80}}" stroke="rgba(240,82,50,0.34)" stroke-dasharray="3 4"/>
        <text x="${{L - 6}}" y="${{(+y80 + 3).toFixed(1)}}" text-anchor="end" fill="#f05232" font-family="IBM Plex Mono,monospace" font-size="8.5">80</text>
        <line x1="${{L}}" y1="${{y62}}" x2="${{R}}" y2="${{y62}}" stroke="rgba(255,255,255,0.09)" stroke-dasharray="2 4"/>
        <text x="${{L - 6}}" y="${{(+y62 + 3).toFixed(1)}}" text-anchor="end" fill="#7e8899" font-family="IBM Plex Mono,monospace" font-size="8.5">62</text>
        <line x1="${{L}}" y1="${{y40}}" x2="${{R}}" y2="${{y40}}" stroke="rgba(255,255,255,0.04)" stroke-dasharray="2 4"/>
        <text x="${{L - 6}}" y="${{(+y40 + 3).toFixed(1)}}" text-anchor="end" fill="#545e6f" font-family="IBM Plex Mono,monospace" font-size="8.5">40</text>`;

      const envPts = sorted.map(d => `${{xOf(d.lon).toFixed(1)}},${{yOf(d.ors_score).toFixed(1)}}`);
      const areaPath = sorted.length > 1
        ? `M ${{xOf(sorted[0].lon).toFixed(1)}} ${{Y_BASE}} L ${{envPts.join(' L ')}} L ${{xOf(sorted[sorted.length - 1].lon).toFixed(1)}} ${{Y_BASE}} Z`
        : '';

      const nodeEls = sorted.map(d => {{
        const x = xOf(d.lon), y = yOf(d.ors_score);
        PD_NODES[d.site_id] = {{ x, y, d }};
        const isCrit = d.ors_score >= 80;
        const isElev = d.ors_score >= 62 && !isCrit;
        const col = isCrit ? '#f05232' : (isElev ? '#d9e1ec' : '#6c7789');
        const stemCol = isCrit ? 'rgba(240,82,50,0.52)' : (isElev ? 'rgba(217,225,236,0.22)' : 'rgba(108,119,137,0.16)');
        const r = isCrit ? 3.6 : (isElev ? 2.6 : 2.1);
        return `<g class="pd-node" data-id="${{d.site_id}}">
          <line x1="${{x.toFixed(1)}}" y1="${{Y_BASE}}" x2="${{x.toFixed(1)}}" y2="${{y.toFixed(1)}}" stroke="${{stemCol}}" stroke-width="${{isCrit ? 1.2 : 0.9}}"/>
          ${{isCrit ? `<circle cx="${{x.toFixed(1)}}" cy="${{y.toFixed(1)}}" r="6.5" fill="rgba(240,82,50,0.16)"/>` : ''}}
          <circle class="pd-ndot" cx="${{x.toFixed(1)}}" cy="${{y.toFixed(1)}}" r="${{r}}" fill="${{col}}"/>
          <circle cx="${{x.toFixed(1)}}" cy="${{y.toFixed(1)}}" r="9" fill="transparent"/>
        </g>`;
      }}).join('');

      // Smart non-overlapping peak callouts (sorted by ORS descending, min 135px horizontal clearance)
      const placedX = [];
      const callouts = [...sorted].sort((a, b) => b.ors_score - a.ors_score).filter(d => {{
        const x = xOf(d.lon);
        if (x < L + 50 || x > R - 50) return false;
        if (placedX.some(px => Math.abs(px - x) < 138)) return false;
        placedX.push(x);
        return placedX.length <= 7;
      }}).map(d => {{
        const x = xOf(d.lon), y = yOf(d.ors_score);
        const shortName = d.title.split(' & ')[0].split(' / ')[0].replace(' Moraine Dam', '').replace(' Moraine', '').replace(' Basin', '');
        const ly = Math.max(11, y - 7);
        const col = d.ors_score >= 80 ? '#f05232' : '#9aa5b6';
        return `<g pointer-events="none">
          <text x="${{x.toFixed(1)}}" y="${{ly.toFixed(1)}}" text-anchor="middle" fill="#c6cfdd" font-family="IBM Plex Sans,sans-serif" font-size="9" font-weight="500">${{shortName}} <tspan fill="${{col}}" font-family="IBM Plex Mono,monospace" font-size="8.5">${{d.ors_score}}</tspan></text>
        </g>`;
      }}).join('');

      const bands = isIndiaZoom ? [
        {{ lon: 72.5, lbl: 'Western Coast & Gujarat' }},
        {{ lon: 76.2, lbl: 'Kashmir & Himachal' }},
        {{ lon: 80.2, lbl: 'Uttarakhand & Ganga' }},
        {{ lon: 85.4, lbl: 'Nepal & Bihar' }},
        {{ lon: 89.2, lbl: 'Sikkim, Bengal & Bhutan' }},
        {{ lon: 94.2, lbl: 'Brahmaputra & Arunachal' }}
      ] : [
        {{ lon: -96, lbl: 'Americas & Pacific Ring' }},
        {{ lon: 14, lbl: 'Europe & Mediterranean' }},
        {{ lon: 82.5, lbl: 'India & Himalayan Arc (56)' }},
        {{ lon: 124, lbl: 'SE Asia & West Pacific' }}
      ];
      const bandEls = bands.map(b => `<text x="${{xOf(b.lon).toFixed(1)}}" y="102" text-anchor="middle" fill="${{b.lbl.includes('India') ? '#c6cfdd' : '#6d7788'}}" font-family="IBM Plex Sans,sans-serif" font-size="9.5" font-weight="500">${{b.lbl}}</text>`).join('');

      const ticks = (isIndiaZoom ? [70, 75, 80, 85, 90, 95] : [-120, -60, 0, 60, 120]).map(lo => {{
        const tx = xOf(lo).toFixed(1);
        return `<line x1="${{tx}}" y1="${{Y_BASE}}" x2="${{tx}}" y2="${{Y_BASE + 3.5}}" stroke="rgba(255,255,255,0.20)"/>`;
      }}).join('');

      svg.innerHTML = `
        <defs>
          <linearGradient id="pdEnvFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#f05232" stop-opacity="0.14"/>
            <stop offset="100%" stop-color="#f05232" stop-opacity="0.01"/>
          </linearGradient>
        </defs>
        ${{indiaBand}}
        ${{grid}}
        ${{areaPath ? `<path d="${{areaPath}}" fill="url(#pdEnvFill)"/>` : ''}}
        ${{envPts.length > 1 ? `<polyline points="${{envPts.join(' ')}}" fill="none" stroke="rgba(240,82,50,0.28)" stroke-width="1"/>` : ''}}
        <line x1="${{L}}" y1="${{Y_BASE}}" x2="${{R}}" y2="${{Y_BASE}}" stroke="rgba(255,255,255,0.14)" stroke-width="1"/>
        ${{ticks}}
        ${{callouts}}
        ${{nodeEls}}
        <g id="pulseReticle" opacity="0" pointer-events="none">
          <line id="pdRetLine" x1="0" y1="${{Y_TOP}}" x2="0" y2="${{Y_BASE}}" stroke="#ffffff" stroke-opacity="0.45" stroke-width="1" stroke-dasharray="2 2"/>
          <circle id="pdRetRing" cx="0" cy="0" r="6.5" fill="none" stroke="#ffffff" stroke-width="1.5"/>
        </g>
        ${{bandEls}}`;

      const tip = document.getElementById('pdTip');
      const tipName = document.getElementById('pdTipName');
      const tipMeta = document.getElementById('pdTipMeta');
      svg.querySelectorAll('.pd-node').forEach(node => {{
        const item = PD_NODES[node.dataset.id];
        if (!item) return;
        node.addEventListener('mouseenter', () => {{
          const rect = svg.getBoundingClientRect();
          const px = (item.x / W) * rect.width + 16;
          tip.style.left = `${{Math.max(120, Math.min(body.clientWidth - 120, px))}}px`;
          tipName.textContent = item.d.title;
          const critCls = item.d.ors_score >= 80 ? '' : ' class="elev"';
          const ew = item.d.lon >= 0 ? 'E' : 'W';
          tipMeta.innerHTML = `<strong${{critCls}}>ORS ${{item.d.ors_score}}</strong> · T${{item.d.parametric_tier}} · EL ${{item.d.mc_expected_loss_pct.toFixed(1)}}% · ${{Math.abs(item.d.lon).toFixed(1)}}°${{ew}}`;
          tip.classList.add('show');
        }});
        node.addEventListener('mouseleave', () => tip.classList.remove('show'));
        node.addEventListener('click', () => openDrawer(item.d));
      }});
    }}

    function updatePulseReticle(item) {{
      const ret = document.getElementById('pulseReticle');
      const line = document.getElementById('pdRetLine');
      const ring = document.getElementById('pdRetRing');
      const actEl = document.getElementById('pdActive');
      if (!item || !ret) return;
      if (actEl) actEl.innerHTML = `· ${{item.title}}<b>ORS ${{item.ors_score}}</b>`;
      const hit = PD_NODES[item.site_id];
      if (!hit) {{ ret.setAttribute('opacity', '0'); return; }}
      const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      if (typeof window.gsap !== 'undefined' && !reduced) {{
        gsap.to(ret, {{ attr: {{ opacity: 1 }}, duration: 0.22, ease: 'power2.out' }});
        gsap.to(line, {{ attr: {{ x1: hit.x, x2: hit.x }}, duration: 0.36, ease: 'power3.out' }});
        gsap.to(ring, {{ attr: {{ cx: hit.x, cy: hit.y }}, duration: 0.36, ease: 'power3.out' }});
      }} else {{
        ret.setAttribute('opacity', '1');
        line.setAttribute('x1', hit.x); line.setAttribute('x2', hit.x);
        ring.setAttribute('cx', hit.x); ring.setAttribute('cy', hit.y);
      }}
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

      renderPulseMeridian(list);
      document.querySelectorAll('.pd-btn[data-dock-scope]').forEach(b => b.classList.toggle('active', b.dataset.dockScope === scope));

      const tbody = document.getElementById('ledgerBody');
      tbody.innerHTML = list.map((d, idx) => {{
        const isCrit = d.ors_score >= 80;
        const tCls = d.parametric_tier === 3 ? 't3' : (d.parametric_tier === 0 ? 't0' : '');
        const tLbl = d.parametric_tier > 0 ? `Tier ${{d.parametric_tier}} (${{d.parametric_payout}})` : 'Below trigger';
        const obsHref = `/?from=pulse&q=${{d.lat.toFixed(3)}},${{d.lon.toFixed(3)}}&n=${{encodeURIComponent(d.title)}}`;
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
    document.querySelectorAll('.pd-btn[data-dock-scope]').forEach(b => b.addEventListener('click', () => {{
      scope = b.dataset.dockScope;
      document.querySelectorAll('.s-tab').forEach(x => x.classList.toggle('active', x.dataset.scope === scope));
      render();
    }}));
    document.getElementById('btnPdCollapse')?.addEventListener('click', () => {{
      const dock = document.getElementById('pulseDock');
      const collapsed = dock.classList.toggle('collapsed');
      document.getElementById('btnPdCollapse').textContent = collapsed ? '+' : '−';
    }});
    let pdResizeTimer = null;
    window.addEventListener('resize', () => {{ clearTimeout(pdResizeTimer); pdResizeTimer = setTimeout(() => render(), 120); }});
    let searchTimer = null;
    document.getElementById('idxSearch').addEventListener('input', e => {{
      clearTimeout(searchTimer);
      const val = e.target.value.trim();
      searchTimer = setTimeout(() => {{ query = val; render(); }}, 70);
    }});
    window.addEventListener('keydown', e => {{
      if (e.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) {{
        e.preventDefault(); document.getElementById('idxSearch').focus();
      }}
    }});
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
