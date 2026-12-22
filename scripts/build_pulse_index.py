#!/usr/bin/env python3
"""
Generate /srv/studio-nisar/assets/pulse/index.html (and repo/web/pulse/index.html):
A dedicated, institutional-grade Parametric Infrastructure Risk Index UI
following gemini-frontend-design craft:
  - Opens directly into live index data (no marketing hero banner)
  - Zero pre-heading eyebrow kickers, zero chip walls, sentence-case headers
  - Strict typography scale with tabular-nums, hairline dividers
  - Connected segmented scope filter + live search + column sorting
  - All 101 monitored corridors backed by Pure-Rust forecast-cycle-2026-c01.json
  - Click any row -> clean slide-over audit drawer (IPCC AR6 H/E/V, ISO 19159-3,
    World Bank GFDRR stepped trigger, 10k-trial Monte Carlo EL, GeoTIFF & 3D links)
"""
import html, json, os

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
    triggered_cnt = sum(1 for p in preds if p["parametric_tier"] >= 1)
    crit_cnt = mf["tier_counts"]["CRITICAL WATCH"]
    elev_cnt = mf["tier_counts"]["ELEVATED"]
    json_f = mf["files"]["json"]
    csv_f = mf["files"]["csv"]
    bt_sum = mf["backtest_summary"]

    # Enrich predictions with cog URL for the drawer
    enriched = []
    for i, p in enumerate(preds, 1):
        row = dict(p)
        row["rank"] = i
        row["cog"] = cog_map.get(p["site_id"], "/assets/stac/catalog.json")
        row["stac"] = f"/assets/stac/items/{p['site_id']}.json"
        reg_l = p["region"].lower()
        row["is_india"] = ("india" in reg_l) or any(k in reg_l for k in ("sikkim", "uttarakhand", "himachal", "ladakh", "jammu", "assam", "bihar", "gujarat", "maharashtra", "tamil nadu", "odisha", "kerala", "karnataka", "telangana", "west bengal", "andhra", "rajasthan", "manipur", "chandigarh", "arunachal"))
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
  <style>
    :root {{
      --bg: #05070c;
      --surface: #0b0f17;
      --surface-hi: #111723;
      --border: rgba(255, 255, 255, 0.08);
      --border-hi: rgba(255, 255, 255, 0.18);
      --text: #f5f7fb;
      --secondary: #c5cdd9;
      --muted: #8b95a5;
      --dim: #626c7d;
      --accent: #f05232;
      --amber: #f59e0b;
      --cyan: #38a8f8;
      --green: #10b981;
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

    /* DIRECT-TO-WORKSPACE INDEX CONTAINER (NO MARKETING HERO) */
    .wrap {{ max-width: 1320px; margin: 0 auto; padding: 76px 28px 0; }}
    @media (max-width: 720px) {{ .wrap {{ padding: 68px 16px 0; }} }}

    .idx-head {{
      display: flex; justify-content: space-between; align-items: flex-end; gap: 20px; flex-wrap: wrap;
      padding-bottom: 22px; border-bottom: 1px solid var(--border);
    }}
    .idx-head h1 {{
      font-size: clamp(26px, 3vw, 34px); font-weight: 600; letter-spacing: -0.03em;
      line-height: 1.12; color: #ffffff; margin-bottom: 6px;
    }}
    .idx-head p {{ font-size: 14.5px; color: var(--muted); max-width: 640px; line-height: 1.5; }}
    .idx-actions {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
    .act-btn {{
      display: inline-flex; align-items: center; gap: 6px; height: 34px; padding: 0 13px;
      border-radius: 7px; border: 1px solid var(--border-hi); background: transparent;
      color: var(--text); font-family: inherit; font-size: 13px; font-weight: 500;
      text-decoration: none; cursor: pointer;
      transition: background-color 0.16s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.16s cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .act-btn:hover {{ background: rgba(255, 255, 255, 0.07); }}
    .act-btn.primary {{ background: #ffffff; color: #05070c; border-color: #ffffff; font-weight: 600; }}
    .act-btn.primary:hover {{ background: #e4eaf3; }}

    /* COMPACT INDEX SUMMARY STRIP (HAIRLINES, TABULAR NUMS) */
    .summary-strip {{
      display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 18px;
      padding: 18px 0; border-bottom: 1px solid var(--border);
    }}
    @media (max-width: 900px) {{ .summary-strip {{ grid-template-columns: repeat(2, 1fr); gap: 14px; }} }}
    .ss-val {{ font-size: 22px; font-weight: 600; letter-spacing: -0.025em; color: #ffffff; line-height: 1.2; }}
    .ss-lbl {{ font-size: 13px; color: var(--muted); margin-top: 3px; }}
    .ss-hash {{
      display: inline-flex; align-items: center; gap: 6px; margin-top: 3px;
      font-family: 'JetBrains Mono', monospace; font-size: 12px; color: var(--cyan);
      background: transparent; border: none; cursor: pointer; padding: 0;
    }}
    .ss-hash:hover {{ text-decoration: underline; }}

    /* TOOLBAR: CONNECTED BORDERLESS TABS + INLINE SEARCH + SORT */
    .toolbar {{
      display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
      border-bottom: 1px solid var(--border); padding-top: 6px;
    }}
    .scope-tabs {{
      display: flex; align-items: center; gap: 22px; overflow-x: auto;
      max-width: 100%; scrollbar-width: none;
    }}
    .scope-tabs::-webkit-scrollbar {{ display: none; }}
    .s-tab {{
      display: inline-flex; align-items: center; gap: 6px;
      padding: 12px 2px 13px; margin-bottom: -1px; white-space: nowrap;
      border: none; border-bottom: 2px solid transparent; background: transparent;
      color: var(--muted); font-family: inherit; font-size: 13.5px; font-weight: 500; cursor: pointer;
      transition: color 0.16s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.16s cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .s-tab:hover {{ color: #e2e8f2; }}
    .s-tab.active {{ color: #ffffff; border-bottom-color: #ffffff; font-weight: 600; }}
    .s-cnt {{ font-size: 12px; color: var(--dim); }}

    .tb-controls {{ display: flex; align-items: center; gap: 10px; padding: 8px 0; flex-wrap: wrap; }}
    .search-box {{
      display: flex; align-items: center; gap: 8px; height: 34px; padding: 0 11px;
      border-radius: 7px; border: 1px solid var(--border); background: var(--surface);
      width: min(260px, 100%);
    }}
    @media (max-width: 640px) {{
      .topbar {{ padding: 0 14px; grid-template-columns: auto 1fr; }}
      .top-right {{ display: none; }}
      .top-nav {{ justify-content: flex-end; gap: 2px; }}
      .top-nav a {{ padding: 5px 8px; font-size: 12px; }}
    }}
    .search-box:focus-within {{ border-color: var(--border-hi); }}
    .search-box input {{
      flex: 1; background: transparent; border: none; outline: none;
      color: #ffffff; font-family: inherit; font-size: 13px;
    }}
    .search-box input::placeholder {{ color: var(--dim); }}
    .sort-sel {{
      height: 34px; padding: 0 10px; border-radius: 7px;
      border: 1px solid var(--border); background: var(--surface);
      color: var(--secondary); font-family: inherit; font-size: 13px; cursor: pointer;
    }}

    /* INSTITUTIONAL RISK LEDGER TABLE */
    .tbl-wrap {{ width: 100%; overflow-x: auto; }}
    table.ledger {{ width: 100%; border-collapse: collapse; min-width: 940px; }}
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
    .c-rank {{ color: var(--dim); width: 42px; font-size: 12.5px; }}
    .c-name {{ font-weight: 600; color: #ffffff; display: block; margin-bottom: 2px; }}
    .c-sub {{ font-size: 12.5px; color: var(--muted); }}

    .ors-cell {{ display: flex; align-items: center; gap: 10px; }}
    .ors-val {{ font-weight: 600; width: 26px; font-size: 14px; }}
    .ors-val.crit {{ color: var(--accent); }}
    .ors-val.elev {{ color: var(--amber); }}
    .ors-val.adv {{ color: var(--cyan); }}
    .ors-val.base {{ color: var(--muted); }}
    .ors-bar {{ width: 72px; height: 5px; border-radius: 99px; background: rgba(255,255,255,0.08); overflow: hidden; }}
    .ors-fill {{ height: 100%; border-radius: 99px; }}

    .hev-cell {{ font-size: 12.5px; color: var(--muted); white-space: nowrap; }}
    .trig-cell {{ font-weight: 500; white-space: nowrap; }}
    .trig-t3 {{ color: var(--accent); }}
    .trig-t2 {{ color: var(--amber); }}
    .trig-t1 {{ color: var(--cyan); }}
    .trig-t0 {{ color: var(--dim); }}

    .row-acts {{ display: inline-flex; gap: 12px; white-space: nowrap; }}
    .row-acts a {{ color: var(--secondary); text-decoration: none; font-size: 13px; font-weight: 500; }}
    .row-acts a:hover {{ color: #ffffff; }}

    /* AUDIT FOOTNOTE STRIP */
    .audit-foot {{
      margin-top: 28px; padding: 18px 0; border-top: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
      font-size: 13px; color: var(--muted);
    }}
    .audit-foot a {{ color: #ffffff; text-decoration: none; font-weight: 500; }}
    .audit-foot a:hover {{ text-decoration: underline; }}

    /* SLIDE-OVER INSPECTION DRAWER */
    .drawer-bg {{
      position: fixed; inset: 0; z-index: 80; background: rgba(2, 4, 8, 0.65);
      backdrop-filter: blur(8px); opacity: 0; pointer-events: none;
      transition: opacity 0.2s cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .drawer-bg.open {{ opacity: 1; pointer-events: auto; }}
    .drawer {{
      position: fixed; top: 0; right: 0; bottom: 0; z-index: 85;
      width: min(460px, 94vw); background: #090d16; border-left: 1px solid var(--border-hi);
      padding: 24px 24px 32px; overflow-y: auto;
      transform: translateX(100%); transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .drawer.open {{ transform: translateX(0); }}
    .dr-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 18px; }}
    .dr-title {{ font-size: 21px; font-weight: 600; letter-spacing: -0.02em; color: #ffffff; margin-bottom: 4px; }}
    .dr-sub {{ font-size: 13px; color: var(--muted); }}
    .dr-close {{
      background: transparent; border: 1px solid var(--border); color: var(--muted);
      width: 30px; height: 30px; border-radius: 6px; cursor: pointer; font-size: 15px;
    }}
    .dr-close:hover {{ color: #ffffff; border-color: var(--border-hi); }}
    .dr-kpis {{
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px;
      padding: 16px 0; border-top: 1px solid var(--border); border-bottom: 1px solid var(--border);
      margin-bottom: 18px;
    }}
    .dr-kv {{ font-size: 19px; font-weight: 600; color: #ffffff; }}
    .dr-kl {{ font-size: 12px; color: var(--muted); margin-top: 3px; }}
    .dr-sec {{ margin-bottom: 18px; }}
    .dr-sec h3 {{ font-size: 13px; font-weight: 600; color: #ffffff; margin-bottom: 8px; }}
    .dr-bar-row {{ display: grid; grid-template-columns: 100px 1fr 42px; align-items: center; gap: 10px; margin-bottom: 8px; font-size: 13px; color: var(--secondary); }}
    .dr-track {{ height: 6px; border-radius: 99px; background: rgba(255,255,255,0.08); overflow: hidden; }}
    .dr-fill {{ height: 100%; border-radius: 99px; }}
    .dr-note {{ font-size: 13.5px; line-height: 1.55; color: var(--muted); }}
    .dr-meta {{ font-family: 'JetBrains Mono', monospace; font-size: 11.5px; color: var(--dim); line-height: 1.6; padding: 12px 0; border-top: 1px solid var(--border); }}
    .dr-acts {{ display: flex; gap: 10px; flex-wrap: wrap; margin-top: 16px; }}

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
    @media (prefers-reduced-motion: reduce) {{
      * {{ transition: none !important; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <a class="brand" href="/">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" stroke-opacity="0.4"/><path d="M12 3a9 9 0 0 1 9 9"/><circle cx="12" cy="12" r="2.5" fill="currentColor" stroke="none"/></svg>
      <span>OpenNISAR</span>
    </a>
    <nav class="top-nav">
      <a href="/#watch">Himalayan Watch</a>
      <a href="/assets/pulse/index.html" class="active">Pulse</a>
      <a href="/assets/bulletin/cycle-2026-c01.html">Cases</a>
      <a href="/assets/about/index.html">About</a>
    </nav>
    <div class="top-right">
      <a class="top-icon" href="https://github.com/maplore/opennisar" target="_blank" rel="noopener" title="OpenNISAR on GitHub"><svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0 1 12 6.844a9.59 9.59 0 0 1 2.504.337c1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.02 10.02 0 0 0 22 12.017C22 6.484 17.522 2 12 2Z"/></svg></a>
      <a class="top-pill" href="/#explore"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg><span>Places</span><span class="top-kbd">⌘K</span></a>
    </div>
  </header>

  <main class="wrap">
    <section class="idx-head">
      <div>
        <h1>Parametric Infrastructure Risk Index</h1>
        <p>Cycle 2026-C01 pre-pass risk scores, IPCC AR6 hazard decomposition, and stepped parametric triggers across 101 monitored corridors.</p>
      </div>
      <div class="idx-actions">
        <a class="act-btn" href="{csv_f["url"]}" download>Export CSV ↓</a>
        <a class="act-btn" href="{json_f["url"]}" download>JSON Receipt ↓</a>
        <a class="act-btn primary" href="/assets/about/index.html#scoring">Methodology ↗</a>
      </div>
    </section>

    <section class="summary-strip" aria-label="Index summary">
      <div>
        <div class="ss-val">{india_avg:.1f} <span style="font-size:14px;color:var(--muted);font-weight:400;">/ 100</span></div>
        <div class="ss-lbl">India infrastructure composite</div>
      </div>
      <div>
        <div class="ss-val" style="color:var(--accent)">{crit_cnt}</div>
        <div class="ss-lbl">Critical watch (ORS ≥ 80)</div>
      </div>
      <div>
        <div class="ss-val" style="color:var(--amber)">{elev_cnt}</div>
        <div class="ss-lbl">Elevated watch (ORS 62–79)</div>
      </div>
      <div>
        <div class="ss-val">{triggered_cnt} <span style="font-size:14px;color:var(--muted);font-weight:400;">/ 101</span></div>
        <div class="ss-lbl">Active triggers (≥ Tier 1)</div>
      </div>
      <div>
        <div class="ss-val" style="color:var(--green)">{bt_sum["hit_rate_recall"]*100:.1f}%</div>
        <button class="ss-hash" id="btnCopySha" title="Copy Cycle 2026-C01 SHA-256 digest">SHA-256: {json_f["sha256"][:12]}…</button>
      </div>
    </section>

    <section class="toolbar">
      <div class="scope-tabs" role="tablist">
        <button class="s-tab active" data-scope="all" role="tab">All corridors <span class="s-cnt">101</span></button>
        <button class="s-tab" data-scope="india" role="tab">India infrastructure <span class="s-cnt" id="cntIndia"></span></button>
        <button class="s-tab" data-scope="watch" role="tab">Himalayan Watch <span class="s-cnt">50</span></button>
        <button class="s-tab" data-scope="global" role="tab">Global basins <span class="s-cnt" id="cntGlobal"></span></button>
        <button class="s-tab" data-scope="critical" role="tab">Critical watch <span class="s-cnt">{crit_cnt}</span></button>
      </div>
      <div class="tb-controls">
        <div class="search-box">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#626c7d" stroke-width="2"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          <input id="idxSearch" type="text" placeholder="Filter corridor, region, or asset..." autocomplete="off" />
        </div>
        <select class="sort-sel" id="idxSort" aria-label="Sort index">
          <option value="ors">Sort by ORS score</option>
          <option value="el">Sort by expected loss</option>
          <option value="tier">Sort by trigger tier</option>
          <option value="pass">Sort by target pass</option>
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
            <th>Observed signal</th>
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
      <span>Validated retrospectively across 10 Indian infrastructure events (2013–2025): {bt_sum["true_positives"]}/{bt_sum["true_positives"]+bt_sum["false_negatives"]} disasters caught, 0 false alarms.</span>
      <span><a href="/assets/about/index.html#backtest">Read Back-Test Ledger ↗</a> &nbsp;·&nbsp; <a href="/assets/about/index.html#receipt">Verify SHA-256 Receipts ↗</a></span>
    </div>
  </main>

  <!-- SLIDE-OVER AUDIT DRAWER -->
  <div class="drawer-bg" id="drawerBg"></div>
  <aside class="drawer" id="drawer" aria-label="Corridor risk audit">
    <div class="dr-top">
      <div>
        <div class="dr-title" id="drTitle">South Lhonak Moraine Dam</div>
        <div class="dr-sub" id="drSub">Hydro &amp; Glacial Moraine · Sikkim Himalayas</div>
      </div>
      <button class="dr-close" id="drClose" aria-label="Close">×</button>
    </div>

    <div class="dr-kpis">
      <div><div class="dr-kv" id="drOrs">88</div><div class="dr-kl" id="drTierLbl">Critical watch</div></div>
      <div><div class="dr-kv" id="drTrig">Tier 3</div><div class="dr-kl" id="drPay">100% payout</div></div>
      <div><div class="dr-kv" id="drEl">74.2%</div><div class="dr-kl">10k MC expected loss</div></div>
    </div>

    <div class="dr-sec">
      <h3>IPCC AR6 decomposition</h3>
      <div class="dr-bar-row"><span>Hazard (H)</span><div class="dr-track"><div class="dr-fill" id="barH" style="background:var(--accent)"></div></div><span id="valH">0.00</span></div>
      <div class="dr-bar-row"><span>Exposure (E)</span><div class="dr-track"><div class="dr-fill" id="barE" style="background:var(--cyan)"></div></div><span id="valE">0.00</span></div>
      <div class="dr-bar-row"><span>Vulnerability (V)</span><div class="dr-track"><div class="dr-fill" id="barV" style="background:#94a3b8"></div></div><span id="valV">0.00</span></div>
    </div>

    <div class="dr-sec">
      <h3>Exposure &amp; asset buffer</h3>
      <p class="dr-note" id="drRat"></p>
    </div>

    <div class="dr-meta" id="drMeta"></div>

    <div class="dr-acts">
      <a class="act-btn primary" id="drObs" href="#">Open in 3D Observatory ↗</a>
      <a class="act-btn" id="drCog" href="#" download>GeoTIFF ↓</a>
      <a class="act-btn" id="drStac" href="#" target="_blank" rel="noopener">STAC 1.0.0 ↗</a>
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

    function orsClass(s) {{ return s >= 80 ? 'crit' : s >= 62 ? 'elev' : s >= 42 ? 'adv' : 'base'; }}
    function orsColor(s) {{ return s >= 80 ? '#f05232' : s >= 62 ? '#f59e0b' : s >= 42 ? '#38a8f8' : '#64748b'; }}

    function openDrawer(item) {{
      document.getElementById('drTitle').textContent = item.title;
      document.getElementById('drSub').textContent = `${{item.asset_class}} · ${{item.region}} · ${{item.buffer_km}} km buffer`;
      const oEl = document.getElementById('drOrs');
      oEl.textContent = `${{item.ors_score}} / 100`;
      oEl.style.color = orsColor(item.ors_score);
      document.getElementById('drTierLbl').textContent = item.risk_tier;
      document.getElementById('drTrig').textContent = item.parametric_tier > 0 ? `Tier ${{item.parametric_tier}}` : 'Below trigger';
      document.getElementById('drPay').textContent = `${{item.parametric_payout}} stepped payout`;
      document.getElementById('drEl').textContent = `${{item.mc_expected_loss_pct.toFixed(1)}}%`;
      document.getElementById('barH').style.width = `${{Math.round(item.ipcc_hazard * 100)}}%`;
      document.getElementById('barE').style.width = `${{Math.round(item.ipcc_exposure * 100)}}%`;
      document.getElementById('barV').style.width = `${{Math.round(item.ipcc_vulnerability * 100)}}%`;
      document.getElementById('valH').textContent = item.ipcc_hazard.toFixed(2);
      document.getElementById('valE').textContent = item.ipcc_exposure.toFixed(2);
      document.getElementById('valV').textContent = item.ipcc_vulnerability.toFixed(2);
      document.getElementById('drRat').textContent = item.exposure_rationale;
      document.getElementById('drMeta').textContent =
        `${{item.iso_19159_flag}}\nLatest pass: ${{item.latest_pass}} · Target pass: ${{item.forecast_target_pass}}\nCoordinates: ${{item.lat.toFixed(3)}}, ${{item.lon.toFixed(3)}} · Attachment prob: ${{(item.mc_attach_prob*100).toFixed(1)}}%`;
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

      const tbody = document.getElementById('ledgerBody');
      tbody.innerHTML = list.map((d, idx) => {{
        const oc = orsClass(d.ors_score);
        const tc = d.parametric_tier === 3 ? 'trig-t3' : d.parametric_tier === 2 ? 'trig-t2' : d.parametric_tier === 1 ? 'trig-t1' : 'trig-t0';
        const tLbl = d.parametric_tier > 0 ? `Tier ${{d.parametric_tier}} (${{d.parametric_payout}})` : 'Below trigger';
        const obsHref = `/?q=${{d.lat.toFixed(3)}},${{d.lon.toFixed(3)}}&n=${{encodeURIComponent(d.title)}}`;
        return `<tr data-id="${{d.site_id}}">
          <td class="c-rank">${{idx + 1}}</td>
          <td><span class="c-name">${{d.title}}</span><span class="c-sub">${{d.asset_class}} · ${{d.region}}</span></td>
          <td><div class="ors-cell"><span class="ors-val ${{oc}}">${{d.ors_score}}</span><div class="ors-bar"><div class="ors-fill" style="width:${{d.ors_score}}%;background:${{orsColor(d.ors_score)}}"></div></div></div></td>
          <td class="hev-cell">${{d.ipcc_hazard.toFixed(2)}} / ${{d.ipcc_exposure.toFixed(2)}} / ${{d.ipcc_vulnerability.toFixed(2)}}</td>
          <td>${{d.observed_signal}}</td>
          <td class="trig-cell ${{tc}}">${{tLbl}}</td>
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
    document.getElementById('btnCopySha').addEventListener('click', (e) => {{
      navigator.clipboard?.writeText(SHA);
      const prev = e.target.textContent;
      e.target.textContent = 'SHA-256 copied ✓';
      setTimeout(() => e.target.textContent = prev, 1600);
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
