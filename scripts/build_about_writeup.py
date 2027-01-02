#!/usr/bin/env python3
"""
Generate /srv/studio-nisar/assets/about/index.html (and repo/web/about/index.html):
  - Sticky left index + clean scannable visual sections
  - Animated live SVG architecture infodiagram
  - OpenNISAR Core (Apache-2.0 open-source streaming & rendering engine) + 9-row benchmarks + live 47.1 KB WASM test
  - ORS-AR6 Parametric Methodology (IPCC AR6 / ISO 19159-3 / World Bank GFDRR) and open SHA-256 receipts
  - Retrospective 10-event India Back-Test Ledger + Locked SHA-256 Forecast Receipts
  - Keyless MCP & Developer API
"""
import html, json, os

MANIFEST_PATH = "/srv/studio-nisar/assets/receipts/receipt_manifest.json"
OUT_PATHS = [
    "/srv/studio-nisar/assets/about/index.html",
    "/srv/studio-nisar/repo/web/about/index.html",
]

def main():
    mf = json.load(open(MANIFEST_PATH))
    json_f = mf["files"]["json"]
    csv_f = mf["files"]["csv"]
    bt_f = mf["files"]["backtest"]
    bt_sum = mf["backtest_summary"]
    tiers = mf["tier_counts"]

    bt_rows = []
    for e in mf["backtest_events"]:
        v = e["verdict"]
        cls = "hit" if v == "HIT" else ("tn" if v == "TRUE NEGATIVE" else "miss")
        short_v = "HIT" if v == "HIT" else ("CONTROL OK" if v == "TRUE NEGATIVE" else "MISS · BASIS RISK")
        bt_rows.append(
            f'<div class="bt-row">'
            f'<div class="bt-main"><span class="bt-dt">{html.escape(e["date"][:7])}</span><strong>{html.escape(e["title"])}</strong><span class="bt-src">{html.escape(e["official_source"])}</span></div>'
            f'<div class="bt-right"><span class="bt-ors">ORS {e["ors_score"]} · {html.escape(e["parametric_tier"])}</span><span class="bt-badge {cls}">{short_v}</span></div>'
            f'</div>'
        )

    top_rows = []
    for r in mf["top_10"][:6]:
        top_rows.append(
            f'<tr>'
            f'<td><strong>{html.escape(r["title"])}</strong><br><span class="dim">{html.escape(r["asset_class"])}</span></td>'
            f'<td class="mono" style="color:var(--accent);font-weight:600;">{r["ors_score"]}</td>'
            f'<td class="mono">{html.escape(r["observed_signal"])}</td>'
            f'<td class="mono">Tier {r["parametric_tier"]} ({r["parametric_payout"]})</td>'
            f'<td class="mono dim">{html.escape(r["forecast_target_pass"])}</td>'
            f'</tr>'
        )

    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <link rel="icon" type="image/svg+xml" href="/assets/brand/favicon.svg" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>OpenNISAR — Architecture, Open-Source Core &amp; Parametric Methodology</title>
  <meta name="description" content="OpenNISAR architecture: open-source zero-FFI Pure-Rust streaming core (Apache-2.0, 47.1 KB WASM), ORS-AR6 parametric risk methodology (IPCC AR6, ISO/TS 19159-3, World Bank GFDRR), 10-event India Back-Test Ledger (87.5% recall, 0% false alarms), locked SHA-256 receipts, and keyless MCP." />
  <meta name="robots" content="index,follow,max-image-preview:large" />
  <link rel="canonical" href="https://opennisar.org/assets/about/index.html" />
  <meta property="og:type" content="article" />
  <meta property="og:site_name" content="OpenNISAR" />
  <meta property="og:title" content="OpenNISAR — Architecture, Open-Source Core &amp; Parametric Methodology" />
  <meta property="og:description" content="Apache-2.0 Pure-Rust NISAR streaming engine, 10-event India back-test, locked SHA-256 receipts, and Maplore parametric risk." />
  <meta property="og:url" content="https://opennisar.org/assets/about/index.html" />
  <meta property="og:image" content="https://opennisar.org/assets/og-image.jpg?v=2" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="OpenNISAR — Architecture &amp; Pure-Rust Core" />
  <meta name="twitter:description" content="Apache-2.0 Pure-Rust NISAR streaming engine, 10-event India back-test, locked SHA-256 receipts, and Maplore parametric risk." />
  <meta name="twitter:image" content="https://opennisar.org/assets/og-image.jpg?v=2" />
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
      --border: rgba(255, 255, 255, 0.09);
      --border-hi: rgba(255, 255, 255, 0.20);
      --text: #f5f7fb;
      --secondary: #c5cdd9;
      --muted: #8b95a5;
      --dim: #626c7d;
      --accent: #f05232;
      --cyan: #38a8f8;
      --green: #10b981;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html {{ scroll-behavior: smooth; }}
    body {{
      background: var(--bg); color: var(--text);
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      -webkit-font-smoothing: antialiased;
      padding-bottom: 84px;
    }}

    /* PIXEL-LOCKED 52PX STUDIO TOP BAR */
    .topbar {{
      position: fixed; top: 0; left: 0; width: 100vw; z-index: 50;
      height: 52px; padding: 0 24px;
      display: grid; grid-template-columns: 1fr auto 1fr; align-items: center;
      background: rgba(7, 9, 13, 0.86); backdrop-filter: blur(20px) saturate(135%);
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
      font-size: 13px; font-weight: 500; color: #8b95a5; text-decoration: none;
      padding: 6px 12px; border-radius: 6px; transition: all 0.14s;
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

    .wrap {{ max-width: 1240px; margin: 0 auto; padding: 0 28px; }}
    @media (max-width: 720px) {{ .wrap {{ padding: 0 16px; }} }}
    .mono {{ font-family: 'JetBrains Mono', monospace; font-size: 12px; }}
    .dim {{ color: var(--muted); }}

    /* HERO */
    .hero {{ padding: 88px 0 36px; }}
    .kicker {{
      font-family: 'JetBrains Mono', monospace; font-size: 11px; letter-spacing: 0.11em;
      text-transform: uppercase; color: var(--muted); margin-bottom: 14px;
    }}
    .hero h1 {{
      font-size: clamp(36px, 4.4vw, 52px); font-weight: 600; letter-spacing: -0.035em;
      line-height: 1.06; color: #ffffff; max-width: 780px; margin-bottom: 14px;
    }}
    .hero p {{
      font-size: 16.5px; line-height: 1.56; color: var(--secondary); max-width: 660px; margin-bottom: 26px;
    }}
    .kpi-strip {{
      display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 20px;
      padding: 20px 0; border-top: 1px solid var(--border); border-bottom: 1px solid var(--border);
      margin-bottom: 36px;
    }}
    @media (max-width: 760px) {{ .kpi-strip {{ grid-template-columns: repeat(2, 1fr); }} }}
    .kpi-v {{ font-size: 26px; font-weight: 600; letter-spacing: -0.03em; color: #ffffff; line-height: 1.15; }}
    .kpi-l {{ font-size: 12.5px; color: var(--muted); margin-top: 4px; }}

    /* 2-COLUMN LAYOUT WITH STICKY LEFT INDEX */
    .layout {{
      display: grid; grid-template-columns: 205px minmax(0, 1fr); gap: 56px; align-items: start;
    }}
    @media (max-width: 900px) {{
      .layout {{ grid-template-columns: 1fr; gap: 28px; }}
      .toc {{ position: static !important; border-bottom: 1px solid var(--border); padding-bottom: 18px; }}
    }}
    .toc {{ position: sticky; top: 80px; }}
    .toc-hd {{
      font-family: 'JetBrains Mono', monospace; font-size: 10.5px; letter-spacing: 0.11em;
      text-transform: uppercase; color: var(--dim); margin-bottom: 14px;
    }}
    .toc nav {{ display: flex; flex-direction: column; gap: 8px; }}
    .toc a {{
      display: inline-flex; align-items: center; gap: 10px;
      font-size: 13px; color: var(--muted); text-decoration: none; padding: 3px 0;
      transition: color 0.14s;
    }}
    .toc a::before {{
      content: ''; width: 10px; height: 1px; background: rgba(255,255,255,0.22);
      transition: width 0.15s, background 0.15s;
    }}
    .toc a:hover {{ color: #e2e8f2; }}
    .toc a.active {{ color: #ffffff; font-weight: 500; }}
    .toc a.active::before {{ width: 18px; background: var(--accent); }}

    section.band {{ padding-bottom: 52px; margin-bottom: 52px; border-bottom: 1px solid var(--border); scroll-margin-top: 76px; }}
    section.band:last-child {{ border-bottom: none; margin-bottom: 0; }}
    .band h2 {{ font-size: 25px; font-weight: 600; letter-spacing: -0.025em; color: #ffffff; margin-bottom: 10px; }}
    .band .sub {{ font-size: 14.5px; line-height: 1.58; color: var(--muted); max-width: 680px; margin-bottom: 24px; }}
    .band code {{
      font-family: 'JetBrains Mono', monospace; font-size: 12.5px; color: #e2e8f2;
      background: rgba(255, 255, 255, 0.06); padding: 1px 5px; border-radius: 4px;
    }}

    /* NASA-ISRO NISAR SPACECRAFT GALLERY & SWISS SPEC GRID */
    .nisar-grid {{
      display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 18px;
    }}
    @media (max-width: 720px) {{ .nisar-grid {{ grid-template-columns: 1fr; }} }}
    .nisar-fig {{
      border: 1px solid var(--border); background: #070a11; overflow: hidden;
    }}
    .nisar-fig img {{
      width: 100%; aspect-ratio: 16 / 10; object-fit: cover; display: block;
    }}
    .nisar-fig figcaption {{
      display: flex; justify-content: space-between; align-items: baseline; gap: 8px;
      padding: 9px 12px; border-top: 1px solid var(--border);
      font-family: 'IBM Plex Sans', sans-serif; font-size: 12px; font-weight: 500; color: #e2e8f2;
    }}
    .nisar-fig figcaption span {{
      font-family: 'IBM Plex Mono', monospace; font-size: 10px; color: var(--muted); white-space: nowrap;
    }}
    .spec-grid {{
      display: grid; grid-template-columns: 1fr 1fr;
      border-top: 1px solid var(--border-hi); border-bottom: 1px solid var(--border);
      font-family: 'IBM Plex Sans', sans-serif;
    }}
    @media (max-width: 720px) {{ .spec-grid {{ grid-template-columns: 1fr; }} }}
    .spec-cell {{
      padding: 13px 16px 13px 0; border-bottom: 1px solid var(--border);
    }}
    .spec-cell:nth-child(even) {{ padding-left: 18px; padding-right: 0; border-left: 1px solid var(--border); }}
    .spec-cell:nth-last-child(-n+2) {{ border-bottom: none; }}
    @media (max-width: 720px) {{
      .spec-cell:nth-child(even) {{ padding-left: 0; border-left: none; }}
      .spec-cell:nth-last-child(-n+2) {{ border-bottom: 1px solid var(--border); }}
      .spec-cell:last-child {{ border-bottom: none; }}
    }}
    .spec-k {{ font-size: 11px; color: var(--muted); margin-bottom: 3px; }}
    .spec-v {{ font-family: 'IBM Plex Mono', monospace; font-size: 12.5px; font-weight: 500; color: #ffffff; }}
    .brand-reel {{
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 14px;
    }}
    @media (max-width: 780px) {{ .brand-reel {{ grid-template-columns: 1fr; }} }}
    .br-card {{
      border: 1px solid var(--border); background: #070a11; overflow: hidden;
    }}
    .br-card video {{
      width: 100%; aspect-ratio: 1 / 1; object-fit: cover; display: block; background: #03050a;
    }}
    .br-cap {{
      padding: 10px 12px; border-top: 1px solid var(--border);
      font-family: "IBM Plex Sans", sans-serif;
    }}
    .br-cap strong {{ font-size: 12.5px; font-weight: 600; color: #f5f7fb; }}
    .br-cap span {{ font-family: "IBM Plex Mono", monospace; font-size: 10px; color: var(--muted); float: right; margin-top: 2px; }}
    .br-cap p {{ font-size: 11.5px; color: var(--dim); margin-top: 4px; line-height: 1.45; }}
    .spec-s {{ font-size: 11.5px; color: var(--dim); margin-top: 2px; line-height: 1.4; }}

    /* OPENING PHYSICS VISUAL */
    .vs-top {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 10px; }}
    .vs-frame {{ aspect-ratio: 16 / 9; max-height: 440px; width: 100%; border-radius: 8px; overflow: hidden; border: 1px solid var(--border); background: #05070c; }}
    .vs-frame img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
    .vs-cap {{ margin-top: 10px; font-size: 13px; color: var(--muted); }}

    /* ANIMATED LIVE ARCHITECTURE INFODIAGRAM */
    .diagram-box {{
      border-radius: 10px; border: 1px solid var(--border); background: #070a11;
      padding: 20px; overflow-x: auto; margin-bottom: 16px;
    }}
    .diagram-box svg {{ width: 100%; min-width: 680px; height: auto; display: block; }}
    .flow-line {{ stroke-dasharray: 6 6; animation: flowDash 1.4s linear infinite; }}
    .flow-line.slow {{ stroke-dasharray: 5 7; animation: flowDash 2.2s linear infinite; }}
    @keyframes flowDash {{ to {{ stroke-dashoffset: -24; }} }}

    /* ISOMETRIC PARAMETRIC STACK INFO-MAP */
    .iso-box {{
      border-radius: 10px; border: 1px solid var(--border); background: #070a11;
      padding: 24px 20px 20px; overflow-x: auto; margin-bottom: 20px;
    }}
    .iso-box svg {{ width: 100%; min-width: 720px; height: auto; display: block; }}
    .iso-pulse {{ stroke-dasharray: 4 6; animation: flowDash 1.6s linear infinite; }}
    .iso-sweep {{ animation: sweepX 3.4s ease-in-out infinite alternate; }}
    @keyframes sweepX {{ 0% {{ transform: translateX(-18px); opacity: 0.35; }} 100% {{ transform: translateX(18px); opacity: 0.85; }} }}
    .cols-3 {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; margin-bottom: 22px; }}
    .cols-2 {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; margin-bottom: 22px; }}
    @media (max-width: 760px) {{ .cols-3, .cols-2 {{ grid-template-columns: 1fr; }} }}
    .tile {{
      padding: 18px; border-radius: 8px; background: var(--surface); border: 1px solid var(--border);
    }}
    .tile-tag {{
      font-family: 'JetBrains Mono', monospace; font-size: 10.5px; letter-spacing: 0.08em;
      text-transform: uppercase; color: var(--cyan); margin-bottom: 7px;
    }}
    .tile-tag.prop {{ color: var(--accent); }}
    .tile h3 {{ font-size: 15.5px; font-weight: 600; color: #ffffff; margin-bottom: 6px; }}
    .tile p {{ font-size: 13.5px; line-height: 1.55; color: var(--muted); }}

    /* HAIRLINE TABLES */
    table.tbl {{ width: 100%; border-collapse: collapse; margin: 16px 0 20px; font-size: 13.5px; }}
    table.tbl th {{
      text-align: left; padding: 9px 10px 9px 0; border-bottom: 1px solid var(--border-hi);
      font-family: 'JetBrains Mono', monospace; font-size: 10.5px; font-weight: 500;
      letter-spacing: 0.08em; text-transform: uppercase; color: var(--dim);
    }}
    table.tbl td {{
      padding: 10px 10px 10px 0; border-bottom: 1px solid rgba(255, 255, 255, 0.06);
      color: var(--secondary); vertical-align: top;
    }}

    .std-bar {{
      display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
      padding: 0 0 18px; font-family: 'JetBrains Mono', monospace; font-size: 11px;
      letter-spacing: 0.06em; text-transform: uppercase; color: var(--dim);
    }}

    details.tech-drawer {{ margin-top: 10px; border-top: 1px solid var(--border); padding-top: 12px; }}
    details.tech-drawer summary {{ cursor: pointer; font-size: 13.5px; font-weight: 500; color: var(--secondary); }}
    details.tech-drawer summary:hover {{ color: #ffffff; }}

    /* BACK-TEST SCORECARD */
    .bt-kpis {{
      display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px;
      padding: 14px 0 20px; border-bottom: 1px solid var(--border); margin-bottom: 8px;
    }}
    @media (max-width: 720px) {{ .bt-kpis {{ grid-template-columns: 1fr; }} }}
    .bt-row {{
      display: flex; justify-content: space-between; align-items: center; gap: 14px; flex-wrap: wrap;
      padding: 10px 0; border-bottom: 1px solid rgba(255, 255, 255, 0.06);
    }}
    .bt-main {{ display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; font-size: 13.5px; }}
    .bt-dt {{ font-family: 'JetBrains Mono', monospace; font-size: 11px; color: var(--dim); width: 58px; }}
    .bt-src {{ font-size: 12px; color: var(--muted); }}
    .bt-right {{ display: flex; align-items: center; gap: 12px; }}
    .bt-ors {{ font-family: 'JetBrains Mono', monospace; font-size: 11px; color: var(--muted); }}
    .bt-badge {{ font-family: 'JetBrains Mono', monospace; font-size: 10.5px; font-weight: 600; min-width: 116px; text-align: right; }}
    .bt-badge.hit {{ color: var(--green); }}
    .bt-badge.tn {{ color: var(--muted); }}
    .bt-badge.miss {{ color: var(--accent); }}
    .honest-note {{
      margin-top: 16px; padding-left: 14px; border-left: 2px solid var(--accent);
      font-size: 13.5px; line-height: 1.55; color: var(--muted);
    }}

    /* SHA-256 RECEIPTS & BUTTONS */
    .rc-list {{ display: flex; flex-direction: column; gap: 10px; }}
    .rc-card {{
      padding: 14px 16px; border-radius: 8px; background: var(--surface); border: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: center; gap: 14px; flex-wrap: wrap;
    }}
    .rc-lbl {{ font-size: 13px; font-weight: 500; color: #ffffff; margin-bottom: 4px; }}
    .rc-hash {{ font-family: 'JetBrains Mono', monospace; font-size: 11.5px; color: var(--cyan); word-break: break-all; }}
    .btn-row {{ display: flex; gap: 8px; flex-wrap: wrap; margin: 14px 0; }}
    .btn {{
      display: inline-flex; align-items: center; gap: 7px; height: 32px; padding: 0 13px;
      border-radius: 6px; border: 1px solid var(--border-hi); background: transparent;
      color: var(--text); font-family: inherit; font-size: 12px; font-weight: 500;
      text-decoration: none; cursor: pointer; transition: background 0.14s;
    }}
    .btn:hover {{ background: rgba(255, 255, 255, 0.08); }}
    .btn.primary {{ background: #ffffff; color: #05070c; border-color: #ffffff; font-weight: 600; }}

    .mcp-tabs {{ display: flex; gap: 18px; border-bottom: 1px solid var(--border); margin-top: 12px; flex-wrap: wrap; }}
    .mcp-tab {{
      background: transparent; border: none; border-bottom: 2px solid transparent;
      padding: 8px 2px; margin-bottom: -1px; color: var(--muted); font-family: inherit;
      font-size: 13px; font-weight: 500; cursor: pointer;
    }}
    .mcp-tab.active {{ color: #ffffff; border-bottom-color: #ffffff; font-weight: 600; }}
    .code-box {{
      background: #080c14; border: 1px solid var(--border); border-radius: 8px;
      padding: 13px 16px; font-family: 'JetBrains Mono', monospace; font-size: 12px;
      line-height: 1.55; color: #dbe3ee; overflow-x: auto; white-space: pre-wrap; margin: 12px 0;
    }}

    footer {{
      margin-top: 48px; padding-top: 24px; border-top: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 14px;
      font-size: 12px; color: var(--dim);
    }}
    footer a {{ color: var(--muted); text-decoration: none; }}
    footer a:hover {{ color: #ffffff; }}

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
  
    /* === MOBILE IPHONE POLISH (<= 900px) === */
    @media (max-width: 900px) {{
      html, body {{ overflow-x: hidden; max-width: 100vw; }}
      .wrap, .layout, .about-grid {{ display: block !important; padding: 72px 16px 80px !important; max-width: 100vw !important; }}
      .toc, aside, .side-toc {{ display: none !important; }}
      .stats, .kpi-grid, .metrics-grid {{ grid-template-columns: repeat(2, 1fr) !important; gap: 12px !important; }}
      .films-grid, .brand-grid, .two-col, .spec-grid {{ grid-template-columns: 1fr !important; }}
      table {{ display: block; overflow-x: auto; -webkit-overflow-scrolling: touch; max-width: 100%; }}
      video, img, canvas, svg {{ max-width: 100%; height: auto; }}
      pre, code {{ overflow-x: auto; max-width: 100%; word-break: break-word; }}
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
      <a class="tb-lnk" href="/#watch">Himalayan Watch <span class="tb-cnt">50</span></a>
      <a class="tb-lnk" href="/assets/pulse/index.html">Pulse <span class="tb-cnt">{mf["total_sites"]}</span></a>
      <a class="tb-lnk" href="/assets/bulletin/cycle-2026-c01.html">Cases <span class="tb-cnt">58</span></a>
      <a class="tb-lnk active" href="/assets/about/index.html">About</a>
    </nav>
    <div class="tb-right">
      <a class="tb-icon" href="https://github.com/maplore/opennisar" target="_blank" rel="noopener" title="OpenNISAR on GitHub"><svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0 1 12 6.844a9.59 9.59 0 0 1 2.504.337c1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.02 10.02 0 0 0 22 12.017C22 6.484 17.522 2 12 2Z"/></svg></a>
      <a class="tb-pill" href="/#explore"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg><span>Places</span><span class="tb-kbd">⌘K</span></a>
    </div>
  </header>

  <main class="wrap">
    <section class="hero" id="overview">
      <div class="kicker">OpenNISAR · NASA–ISRO L-Band Radar Observatory</div>
      <h1>Earth, measured every 12 days.</h1>
      <p>An open-source Pure-Rust NISAR streaming and rendering engine paired with continuous 12-day ground-shift measurements and institutional parametric risk analytics by Maplore.</p>
      <div class="kpi-strip">
        <div><div class="kpi-v">{mf["total_sites"]}</div><div class="kpi-l">Monitored corridors</div></div>
        <div><div class="kpi-v">12 days</div><div class="kpi-l">All-weather radar repeat</div></div>
        <div><div class="kpi-v" style="color:var(--green)">{bt_sum["hit_rate_recall"]*100:.1f}%</div><div class="kpi-l">Historical India hit rate</div></div>
        <div><div class="kpi-v">47.1 KB</div><div class="kpi-l">Pure-Rust WASM core</div></div>
      </div>
    </section>

    <div class="layout">
      <aside class="toc">
        <div class="toc-hd">On this page</div>
        <nav id="tocNav">
          <a href="#physics" class="active">Why L-band radar</a>
          <a href="#mission">NISAR spacecraft</a>
          <a href="#identity">The Mark</a>
          <a href="#architecture">Live architecture</a>
          <a href="#core">OpenNISAR Core</a>
          <a href="#scoring">Pulse &amp; methodology</a>
          <a href="#backtest">India back-test</a>
          <a href="#receipt">SHA-256 receipts</a>
          <a href="#pulse">API &amp; keyless MCP</a>
          <a href="#sources">Sources &amp; licensing</a>
        </nav>
      </aside>

      <div>
        <!-- 01 WHY L-BAND RADAR -->
        <section class="band" id="physics">
          <h2>Why L-band radar</h2>
          <p class="sub">Optical satellites lose visibility during the Himalayan monsoon and dense canopy. NASA–ISRO NISAR&apos;s 24 cm L-band radar penetrates cloud cover every 12 days to measure surface movement directly across glacial moraines, highway scarps, ports, and urban basins.</p>
          <div class="vs-top">
            <span class="mono dim" id="vsMeta">SOUTH LHONAK · 5,200 M · OBLIQUE 3D RELIEF + 12-DAY NISAR SHIFT</span>
            <button class="btn" id="btnPhysicsToggle">Show Optical Terrain</button>
          </div>
          <div class="vs-frame">
            <img id="vsImg" src="/assets/bulletin/briefs/south_lhonak_oblique3d.jpg" alt="South Lhonak 3D relief slab with 12-day NISAR ground shift" />
          </div>
          <div class="vs-cap">Click to toggle between natural-color optical satellite and vertically exaggerated 3D relief draped with measured 12-day NISAR displacement.</div>
        </section>

        <!-- 01B NASA-ISRO NISAR SPACECRAFT & PAYLOAD SPECIFICATIONS -->
        <section class="band" id="mission">
          <h2>NASA–ISRO NISAR spacecraft</h2>
          <p class="sub">The first dual-frequency synthetic aperture radar mission jointly built by NASA JPL (L-band 24 cm) and ISRO SAC (S-band 10 cm), pairing a 12-meter deployable gold-mesh reflector with SweepSAR technology to map nearly all of Earth&apos;s land and ice every 12 days.</p>

          <div class="nisar-grid">
            <figure class="nisar-fig">
              <img src="/assets/brand_plates/nisar_cinema_01_hero_orbit_1797593782266.jpg" alt="NASA-ISRO NISAR spacecraft in 747 km sun-synchronous orbit" loading="lazy" decoding="async" />
              <figcaption>747 km sun-synchronous orbit<span>98.4° · 12-day repeat</span></figcaption>
            </figure>
            <figure class="nisar-fig">
              <img src="/assets/brand_plates/nisar_cinema_03_reflector_lowangle_v2_1797593808183.jpg" alt="12-meter deployable gold-mesh drum reflector on 9-meter boom" loading="lazy" decoding="async" />
              <figcaption>12 m deployable drum reflector<span>9 m boom · SweepSAR</span></figcaption>
            </figure>
            <figure class="nisar-fig">
              <img src="/assets/brand_plates/nisar_cinema_02_hardware_macro_1797593779584.jpg" alt="Dual L-band and S-band radar electronics payload" loading="lazy" decoding="async" />
              <figcaption>Dual L-band &amp; S-band payload<span>24 cm JPL · 10 cm ISRO</span></figcaption>
            </figure>
            <figure class="nisar-fig">
              <img src="/assets/brand_plates/nisar_cinema_04_studio_hero_1797593782552.jpg" alt="Integrated NASA-ISRO NISAR spacecraft bus and solar arrays" loading="lazy" decoding="async" />
              <figcaption>Integrated ISRO I-3K bus<span>~80 TB/day open science</span></figcaption>
            </figure>
          </div>

          <div class="spec-grid">
            <div class="spec-cell">
              <div class="spec-k">L-band radar (NASA JPL)</div>
              <div class="spec-v">1.257 GHz · 24 cm wavelength</div>
              <div class="spec-s">Penetrates monsoon clouds, Himalayan forest canopy, and dry snowpack for centimeter-scale InSAR deformation.</div>
            </div>
            <div class="spec-cell">
              <div class="spec-k">S-band radar (ISRO SAC)</div>
              <div class="spec-v">3.20 GHz · 10 cm wavelength</div>
              <div class="spec-s">High-sensitivity scattering over Indian agricultural basins, coastal wetlands, and surface water extent.</div>
            </div>
            <div class="spec-cell">
              <div class="spec-k">Orbit &amp; revisit cadence</div>
              <div class="spec-v">747 km · 98.4° · 12-day exact repeat</div>
              <div class="spec-s">Dawn–dusk sun-synchronous orbit (99.8 min period), imaging ascending and descending passes every 6 days.</div>
            </div>
            <div class="spec-cell">
              <div class="spec-k">Swath &amp; spatial resolution</div>
              <div class="spec-v">240 km SweepSAR · 3–10 m native</div>
              <div class="spec-s">Validated Level-2 GCOV and GUNW products (20 m geocoded grid, CRID P05036) streamed via HTTP Byte-Range.</div>
            </div>
            <div class="spec-cell">
              <div class="spec-k">Reflector &amp; spacecraft mass</div>
              <div class="spec-v">12 m gold-mesh drum · ~2,800 kg</div>
              <div class="spec-s">Largest radar reflector ever deployed by NASA, fed by multi-channel digital beamforming on a 9 m boom.</div>
            </div>
            <div class="spec-cell">
              <div class="spec-k">Open data policy &amp; archive</div>
              <div class="spec-v">~80 TB/day · Free &amp; open</div>
              <div class="spec-s">Distributed publicly through NASA ASF DAAC and ISRO Bhoonidhi; ingested automatically every 6 hours by OpenNISAR.</div>
            </div>
          </div>
        </section>

        <!-- 01C DYNAMIC O BRAND IDENTITY -->
        <section class="band" id="identity">
          <h2>The Mark</h2>
          <p class="sub">OpenNISAR&apos;s visual identity is derived directly from the geometry of NISAR&apos;s 12-metre deployable gold-mesh drum reflector. Viewed from nadir, the circular rim and tensioned geodesic net form the <strong>O</strong> — an instrument aperture whose interior rings respond to real L-band interferometric fringes as you move from place to place.</p>

          <div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin:20px 0 22px;" class="brand-grid">
            <figure style="margin:0;border:1px solid rgba(255,255,255,0.09);border-radius:12px;overflow:hidden;background:#090c12;">
              <img src="/assets/brand_plates/nisar_cinema_03_reflector_lowangle_v2_1797593808183.jpg" alt="NISAR 12-metre deployable drum reflector" style="width:100%;aspect-ratio:16/10;object-fit:cover;display:block;" loading="lazy" />
              <figcaption style="padding:12px 14px;">
                <div style="font-family:IBM Plex Mono,monospace;font-size:10px;letter-spacing:0.08em;color:#f05232;text-transform:uppercase;margin-bottom:4px;">01 · Flight Hardware</div>
                <div style="font-size:13px;font-weight:600;color:#f5f7fb;margin-bottom:4px;">12-metre drum reflector</div>
                <p style="margin:0;font-size:12px;line-height:1.5;color:#9ea8b8;">A radial wire-mesh parabola unfurled on a 9-metre boom, focusing 24 cm L-band and 10 cm S-band radar across a 240 km swath.</p>
              </figcaption>
            </figure>

            <figure style="margin:0;border:1px solid rgba(255,255,255,0.09);border-radius:12px;overflow:hidden;background:#090c12;">
              <div style="width:100%;aspect-ratio:16/10;display:flex;align-items:center;justify-content:center;background:radial-gradient(circle at center,#121722 0%,#07090e 75%);padding:18px;">
                <img src="/assets/brand/zenith-symbol.svg" alt="OpenNISAR Zenith mark derived from the reflector" style="height:108px;width:108px;display:block;" />
              </div>
              <figcaption style="padding:12px 14px;">
                <div style="font-family:IBM Plex Mono,monospace;font-size:10px;letter-spacing:0.08em;color:#f05232;text-transform:uppercase;margin-bottom:4px;">02 · Geometry</div>
                <div style="font-size:13px;font-weight:600;color:#f5f7fb;margin-bottom:4px;">The Zenith aperture</div>
                <p style="margin:0;font-size:12px;line-height:1.5;color:#9ea8b8;">Projected head-on, the outer truss and concentric reflector net distill into a single geometric <strong>O</strong> — the anchor of the wordmark.</p>
              </figcaption>
            </figure>

            <figure style="margin:0;border:1px solid rgba(255,255,255,0.09);border-radius:12px;overflow:hidden;background:#090c12;">
              <div style="width:100%;aspect-ratio:16/10;display:grid;grid-template-columns:repeat(2,1fr);gap:8px;padding:12px;background:#07090e;align-items:center;justify-items:center;">
                <div style="text-align:center;"><img src="/assets/brand/kathmandu_basin-rings-symbol.svg" alt="Kathmandu radar ring mark" style="width:48px;height:48px;display:block;margin:0 auto 2px;" /><span style="font-family:IBM Plex Mono,monospace;font-size:9px;color:#7e8899;">Kathmandu</span></div>
                <div style="text-align:center;"><img src="/assets/brand/mumbai_coast-rings-symbol.svg" alt="Mumbai Coast radar ring mark" style="width:48px;height:48px;display:block;margin:0 auto 2px;" /><span style="font-family:IBM Plex Mono,monospace;font-size:9px;color:#7e8899;">Mumbai</span></div>
                <div style="text-align:center;"><img src="/assets/brand/san_andreas_parkfield-rings-symbol.svg" alt="San Andreas radar ring mark" style="width:48px;height:48px;display:block;margin:0 auto 2px;" /><span style="font-family:IBM Plex Mono,monospace;font-size:9px;color:#7e8899;">San Andreas</span></div>
                <div style="text-align:center;"><img src="/assets/brand/venice_lagoon-rings-symbol.svg" alt="Venice Lagoon radar ring mark" style="width:48px;height:48px;display:block;margin:0 auto 2px;" /><span style="font-family:IBM Plex Mono,monospace;font-size:9px;color:#7e8899;">Venice</span></div>
              </div>
              <figcaption style="padding:12px 14px;">
                <div style="font-family:IBM Plex Mono,monospace;font-size:10px;letter-spacing:0.08em;color:#f05232;text-transform:uppercase;margin-bottom:4px;">03 · Data-Driven States</div>
                <div style="font-size:13px;font-weight:600;color:#f5f7fb;margin-bottom:4px;">Place-responsive radar rings</div>
                <p style="margin:0;font-size:12px;line-height:1.5;color:#9ea8b8;">Inside the Observatory, the mark&apos;s inner rings shift in real time to reflect each corridor&apos;s measured surface displacement signature.</p>
              </figcaption>
            </figure>
          </div>

          <div class="br-grid">
            <article class="br-card">
              <video autoplay muted loop playsinline preload="metadata" poster="/assets/brand/transit.jpg" src="/assets/brand/transit.mp4"></video>
              <div class="br-cap"><strong>Transit</strong><span>10 s</span><p>One sun-synchronous orbit through the aperture as night crosses India.</p></div>
            </article>
            <article class="br-card">
              <video autoplay muted loop playsinline preload="metadata" poster="/assets/brand/tension.jpg" src="/assets/brand/tension.mp4"></video>
              <div class="br-cap"><strong>Tension</strong><span>6 s</span><p>A travelling wave twists the reflector net inside a fixed circular rim.</p></div>
            </article>
            <article class="br-card">
              <video autoplay muted loop playsinline preload="metadata" poster="/assets/brand/strata.jpg" src="/assets/brand/strata.mp4"></video>
              <div class="br-cap"><strong>Strata</strong><span>7 s</span><p>San Andreas Parkfield radar rings lift into relief, then settle into print.</p></div>
            </article>
          </div>
          <div style="display:flex;gap:14px;flex-wrap:wrap;font-family:IBM Plex Mono,monospace;font-size:11px;margin-top:12px;">
            <a href="/assets/brand/zenith-symbol.svg" download style="color:#c5cdd9;text-decoration:none;">Zenith Mark SVG ↓</a>
            <a href="/assets/brand/zenith-signature.svg" download style="color:#c5cdd9;text-decoration:none;">Horizontal Signature SVG ↓</a>
          </div>
        </section>

        <!-- 02 ANIMATED LIVE ARCHITECTURE INFODIAGRAM -->
        <section class="band" id="architecture">
          <h2>System architecture</h2>
          <p class="sub">End-to-end dataflow from NASA ASF DAAC and ISRO Bhoonidhi granules through the zero-FFI Pure-Rust core into open STAC 1.0.0 COGs, keyless MCP, and locked 12-day risk receipts.</p>

          <div class="diagram-box">
            <svg viewBox="0 0 820 300" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Animated OpenNISAR dataflow diagram">
              <defs>
                <filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
              </defs>

              <!-- Animated flow lines -->
              <path id="p1" d="M 188 64 C 228 64, 228 118, 266 118" stroke="#38a8f8" stroke-opacity="0.55" stroke-width="1.6" class="flow-line"/>
              <path id="p2" d="M 188 150 L 266 150" stroke="#38a8f8" stroke-opacity="0.55" stroke-width="1.6" class="flow-line slow"/>
              <path id="p3" d="M 188 236 C 228 236, 228 182, 266 182" stroke="#10b981" stroke-opacity="0.55" stroke-width="1.6" class="flow-line"/>

              <path id="p4" d="M 504 106 C 544 106, 544 58, 584 58" stroke="#38a8f8" stroke-opacity="0.6" stroke-width="1.8" class="flow-line"/>
              <path id="p5" d="M 504 142 C 544 142, 544 128, 584 128" stroke="#10b981" stroke-opacity="0.55" stroke-width="1.6" class="flow-line slow"/>
              <path id="p6" d="M 504 184 C 544 184, 544 218, 584 218" stroke="#f05232" stroke-opacity="0.7" stroke-width="1.9" class="flow-line"/>

              <!-- Moving glowing packets -->
              <circle r="3.5" fill="#38a8f8" filter="url(#glow)"><animateMotion dur="2.2s" repeatCount="indefinite"><mpath href="#p1"/></animateMotion></circle>
              <circle r="3.5" fill="#38a8f8" filter="url(#glow)"><animateMotion dur="2.6s" repeatCount="indefinite"><mpath href="#p2"/></animateMotion></circle>
              <circle r="3.5" fill="#10b981" filter="url(#glow)"><animateMotion dur="2.4s" repeatCount="indefinite"><mpath href="#p3"/></animateMotion></circle>
              <circle r="3.5" fill="#38a8f8" filter="url(#glow)"><animateMotion dur="2.0s" repeatCount="indefinite"><mpath href="#p4"/></animateMotion></circle>
              <circle r="3.5" fill="#10b981" filter="url(#glow)"><animateMotion dur="2.5s" repeatCount="indefinite"><mpath href="#p5"/></animateMotion></circle>
              <circle r="4" fill="#f05232" filter="url(#glow)"><animateMotion dur="1.9s" repeatCount="indefinite"><mpath href="#p6"/></animateMotion></circle>

              <!-- Column 1: Satellite Feeds -->
              <rect x="12" y="34" width="176" height="60" rx="8" fill="#0d1320" stroke="rgba(56,168,248,0.35)"/>
              <text x="26" y="58" fill="#f5f7fb" font-family="Inter,sans-serif" font-size="12.5" font-weight="600">NASA ASF DAAC</text>
              <text x="26" y="77" fill="#8b95a5" font-family="JetBrains Mono,monospace" font-size="10">L-Band 24 cm · CRID P05036</text>

              <rect x="12" y="120" width="176" height="60" rx="8" fill="#0d1320" stroke="rgba(56,168,248,0.35)"/>
              <text x="26" y="144" fill="#f5f7fb" font-family="Inter,sans-serif" font-size="12.5" font-weight="600">ISRO Bhoonidhi</text>
              <text x="26" y="163" fill="#8b95a5" font-family="JetBrains Mono,monospace" font-size="10">S-Band 10 cm · India Swath</text>

              <rect x="12" y="206" width="176" height="60" rx="8" fill="#0d1320" stroke="rgba(16,185,129,0.35)"/>
              <text x="26" y="230" fill="#f5f7fb" font-family="Inter,sans-serif" font-size="12.5" font-weight="600">DEM &amp; Optical Context</text>
              <text x="26" y="249" fill="#8b95a5" font-family="JetBrains Mono,monospace" font-size="10">Terrarium 3D · Black Marble</text>

              <!-- Column 2: Open-Source Pure-Rust Core -->
              <rect x="266" y="54" width="238" height="192" rx="10" fill="#0b111d" stroke="rgba(255,255,255,0.22)"/>
              <text x="284" y="79" fill="#38a8f8" font-family="JetBrains Mono,monospace" font-size="10" font-weight="600">OPEN SOURCE · APACHE-2.0</text>
              <text x="284" y="102" fill="#ffffff" font-family="Inter,sans-serif" font-size="14.5" font-weight="600">OpenNISAR Core</text>

              <rect x="284" y="116" width="202" height="34" rx="6" fill="#121928" stroke="rgba(255,255,255,0.09)"/>
              <text x="296" y="137" fill="#eef2f8" font-family="JetBrains Mono,monospace" font-size="11">opennisar-core · HTTP Range</text>

              <rect x="284" y="158" width="202" height="34" rx="6" fill="#121928" stroke="rgba(255,255,255,0.09)"/>
              <text x="296" y="179" fill="#eef2f8" font-family="JetBrains Mono,monospace" font-size="11">opennisar-edge · #![no_std]</text>

              <rect x="284" y="200" width="202" height="34" rx="6" fill="#121928" stroke="rgba(255,255,255,0.09)"/>
              <text x="296" y="221" fill="#eef2f8" font-family="JetBrains Mono,monospace" font-size="11">opennisar-wasm · 47.1 KB</text>

              <!-- Column 3: Public Outputs & Risk Ledger -->
              <rect x="584" y="28" width="224" height="62" rx="8" fill="#0d1320" stroke="rgba(56,168,248,0.35)"/>
              <text x="600" y="52" fill="#f5f7fb" font-family="Inter,sans-serif" font-size="12.5" font-weight="600">Observatory &amp; STAC 1.0.0</text>
              <text x="600" y="71" fill="#8b95a5" font-family="JetBrains Mono,monospace" font-size="10">{mf["total_sites"]} Corridors · COGs · CC BY 4.0</text>

              <rect x="584" y="102" width="224" height="58" rx="8" fill="#0d1320" stroke="rgba(16,185,129,0.35)"/>
              <text x="600" y="126" fill="#f5f7fb" font-family="Inter,sans-serif" font-size="12.5" font-weight="600">Keyless MCP &amp; Citizen Verify</text>
              <text x="600" y="145" fill="#8b95a5" font-family="JetBrains Mono,monospace" font-size="10">api.opennisar.org/mcp</text>

              <rect x="584" y="174" width="224" height="92" rx="8" fill="#160d0d" stroke="rgba(240,82,50,0.55)"/>
              <text x="600" y="196" fill="#f05232" font-family="JetBrains Mono,monospace" font-size="9.5" font-weight="600">12-DAY LEDGER · PULSE</text>
              <text x="600" y="218" fill="#ffffff" font-family="Inter,sans-serif" font-size="13" font-weight="600">Parametric Risk Engine</text>
              <text x="600" y="237" fill="#c5cdd9" font-family="JetBrains Mono,monospace" font-size="10">ORS-AR6 · Stepped Triggers</text>
              <text x="600" y="253" fill="#8b95a5" font-family="JetBrains Mono,monospace" font-size="10">SHA-256 Receipts · Back-Test</text>
            </svg>
          </div>

          <div class="cols-2">
            <div class="tile">
              <div class="tile-tag">Open Source · Apache-2.0 &amp; CC BY 4.0</div>
              <h3>OpenNISAR Core &amp; Public Ledger</h3>
              <p>The zero-FFI Pure-Rust HDF5 streaming &amp; rendering crates, 47.1 KB WASM module, GeoTIFF COGs, STAC 1.0.0 catalog, and public SHA-256 pre-pass receipts are free and open.</p>
            </div>
            <div class="tile">
              <div class="tile-tag prop">Verifiable Provenance · SHA-256</div>
              <h3>Pre-Pass Risk Ledger &amp; Back-Test</h3>
              <p>Every 12-day cycle locks corridor scores, IPCC AR6 decompositions, and retrospective validation statistics into verifiable SHA-256 CSV and JSON receipts. Maintained by <a href="https://maplore.in" target="_blank" rel="noopener" style="color:#ffffff;">Maplore</a> (<a href="mailto:hello@maplore.in" style="color:#ffffff;">hello@maplore.in</a>).</p>
            </div>
          </div>
        </section>

        <!-- 03 OPENNISAR CORE BENCHMARKS & VERIFICATION -->
        <section class="band" id="core">
          <h2>OpenNISAR Core — Open-Source Rust Engine</h2>
          <p class="sub">Zero C/GDAL/libhdf5 dependencies, <code>0 unsafe</code> blocks, bit-exact against NASA&apos;s C <code>libhdf5</code> oracle across <strong>13.2 GB</strong> of real Dec 2026 NISAR granules, with machine-checked <code>cargo-kani</code> formal proofs.</p>

          <div class="btn-row">
            <a class="btn primary" href="https://github.com/maplore/opennisar" target="_blank" rel="noopener">View on GitHub ↗</a>
            <button class="btn" id="btnTestWasm">Verify 47.1 KB WASM Live</button>
            <a class="btn" href="/assets/wasm/opennisar_wasm.wasm" download>Download .wasm ↓</a>
          </div>
          <div class="code-box" id="wasmOut" style="display:none;"></div>

          <div class="cols-3">
            <div class="tile">
              <div class="tile-tag">opennisar-edge · #![no_std]</div>
              <h3>Edge Physics &amp; SIMD</h3>
              <p>Cache-blocked 4-byte HDF5 unshuffle &amp; branchless dB kernels in &lt;2 KB stack memory.</p>
            </div>
            <div class="tile">
              <div class="tile-tag">opennisar-core · Zero FFI</div>
              <h3>Cloud Byte-Range</h3>
              <p>Lock-free HDF5 superblock &amp; B-tree reader streaming exact tiles over HTTPS Range.</p>
            </div>
            <div class="tile">
              <div class="tile-tag">opennisar-wasm · 47.1 KB</div>
              <h3>Browser Native</h3>
              <p>Identical pure-Rust radar decoding running directly in client browsers with zero server round-trip.</p>
            </div>
          </div>

          <table class="tbl">
            <thead>
              <tr><th>Workload / Metric</th><th>OpenNISAR (Pure Rust)</th><th>C libhdf5 / GDAL Stack</th><th>Advantage</th></tr>
            </thead>
            <tbody>
              <tr><td>4-byte HDF5 unshuffle (<code>opennisar-edge</code>)</td><td class="mono"><strong>25.35 GB/s</strong> (NEON/AVX2)</td><td class="dim">~2.57 GB/s scalar</td><td class="mono" style="color:var(--green)">9.8×</td></tr>
              <tr><td>Branchless backscatter dB (<code>fast_linear_to_db</code>)</td><td class="mono"><strong>680 Mpx/s</strong></td><td class="dim">~120 Mpx/s</td><td class="mono" style="color:var(--green)">5.7×</td></tr>
              <tr><td>Fused zero-alloc tile kernels (<code>GCOV</code>/<code>GUNW</code>)</td><td class="mono"><strong>0 heap allocs</strong></td><td class="dim">Multi-pass heap</td><td class="mono" style="color:var(--green)">Zero-copy</td></tr>
              <tr><td>Zero-FFI HDF5 tile throughput (<code>zlib-rs</code>)</td><td class="mono"><strong>385 tiles/s</strong> (lock-free)</td><td class="dim">~45 tiles/s (mutex)</td><td class="mono" style="color:var(--green)">8.5×</td></tr>
              <tr><td>Single-site cloud stream (Bhote Koshi <code>GOFF</code>)</td><td class="mono"><strong>6.8 s</strong> · 0 GB disk</td><td class="dim">1.1 GB full download</td><td class="mono" style="color:var(--green)">100% disk saved</td></tr>
              <tr><td>101-site concurrent NASA ASF batch refresh</td><td class="mono"><strong>~91 s</strong> · 8 streams</td><td class="dim">Hours + &gt;300 GB disk</td><td class="mono" style="color:var(--green)">&gt;50×</td></tr>
              <tr><td>Static CLI binary / Peak RSS</td><td class="mono"><strong>4.2 MB</strong> / 18 MB RAM</td><td class="dim">&gt;400 MB / &gt;500 MB</td><td class="mono" style="color:var(--green)">28× leaner</td></tr>
              <tr><td>Browser WebAssembly (<code>opennisar-wasm</code>)</td><td class="mono"><strong>47.1 KB</strong></td><td class="dim">Not possible</td><td class="mono" style="color:var(--green)">Edge-native</td></tr>
              <tr><td>Bit-exact parity &amp; formal verification</td><td class="mono"><strong>13.2 GB</strong> · <code>cargo-kani</code></td><td class="dim">Oracle reference</td><td class="mono" style="color:var(--green)">0 unsafe</td></tr>
            </tbody>
          </table>

          <div class="code-box"># Add open-source streaming &amp; rendering crate (Apache-2.0)
cargo add opennisar-core --no-default-features --features http-range

# Stream and refresh sites directly over HTTPS byte-range
opennisar stream-scan --manifest sites_101.json --concurrency 8 --update-if-newer</div>
        </section>

        <!-- 04 PULSE & PARAMETRIC METHODOLOGY -->
        <section class="band" id="scoring">
          <h2>Pulse &amp; parametric methodology</h2>
          <p class="sub">Pulse is OpenNISAR&apos;s 12-day parametric risk index for critical infrastructure. Every cycle, each monitored dam, highway, port, and basin is scored before the next satellite pass arrives and locked with a verifiable SHA-256 receipt. Each pass is evaluated against IPCC AR6, ISO/TS 19159-3, and World Bank GFDRR stepped triggers.</p>

          <div class="std-bar">
            <span>IPCC AR6</span><span>·</span><span>ISO/TS 19159-3</span><span>·</span><span>World Bank GFDRR</span>
          </div>

          <div class="iso-box">
            <svg viewBox="0 0 920 468" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Isometric 4-layer IPCC AR6 and World Bank parametric risk stack">
              <defs>
                <linearGradient id="isoBeam" x1="250" y1="16" x2="250" y2="112" gradientUnits="userSpaceOnUse">
                  <stop offset="0%" stop-color="#38a8f8" stop-opacity="0.55"/>
                  <stop offset="100%" stop-color="#38a8f8" stop-opacity="0.02"/>
                </linearGradient>
                <linearGradient id="isoHaz" x1="120" y1="88" x2="380" y2="164" gradientUnits="userSpaceOnUse">
                  <stop offset="0%" stop-color="#f05232" stop-opacity="0.34"/>
                  <stop offset="55%" stop-color="#f59e0b" stop-opacity="0.22"/>
                  <stop offset="100%" stop-color="#1a1216" stop-opacity="0.88"/>
                </linearGradient>
                <linearGradient id="isoExp" x1="120" y1="176" x2="380" y2="252" gradientUnits="userSpaceOnUse">
                  <stop offset="0%" stop-color="#38a8f8" stop-opacity="0.26"/>
                  <stop offset="100%" stop-color="#0b1524" stop-opacity="0.90"/>
                </linearGradient>
                <linearGradient id="isoVul" x1="120" y1="264" x2="380" y2="340" gradientUnits="userSpaceOnUse">
                  <stop offset="0%" stop-color="#334155" stop-opacity="0.55"/>
                  <stop offset="100%" stop-color="#0b0f17" stop-opacity="0.94"/>
                </linearGradient>
                <radialGradient id="hotspot" cx="50%" cy="50%" r="50%">
                  <stop offset="0%" stop-color="#f05232" stop-opacity="0.95"/>
                  <stop offset="55%" stop-color="#f59e0b" stop-opacity="0.45"/>
                  <stop offset="100%" stop-color="#f05232" stop-opacity="0"/>
                </radialGradient>
                <filter id="isoGlow" x="-40%" y="-40%" width="180%" height="180%">
                  <feGaussianBlur stdDeviation="3.5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
                </filter>
              </defs>

              <!-- ORBITAL NISAR RADAR BEAM AT TOP -->
              <polygon points="250,24 172,118 328,118" fill="url(#isoBeam)" class="iso-sweep"/>
              <circle cx="250" cy="24" r="4.5" fill="#ffffff" stroke="#38a8f8" stroke-width="2" filter="url(#isoGlow)"/>
              <text x="266" y="28" fill="#8b95a5" font-family="JetBrains Mono,monospace" font-size="10" letter-spacing="0.08em">NASA–ISRO NISAR · 24 CM L-BAND (12-DAY REPEAT)</text>

              <!-- VERTICAL ANIMATED ALIGNMENT PILLARS (H x E x V SUMMATION) -->
              <path id="vp1" d="M 250 126 L 250 366" stroke="#f05232" stroke-opacity="0.55" stroke-width="1.4" class="iso-pulse"/>
              <line x1="154" y1="126" x2="154" y2="302" stroke="rgba(255,255,255,0.12)" stroke-dasharray="3 4" stroke-width="1"/>
              <line x1="346" y1="126" x2="346" y2="302" stroke="rgba(255,255,255,0.12)" stroke-dasharray="3 4" stroke-width="1"/>
              <circle r="3.5" fill="#f05232" filter="url(#isoGlow)"><animateMotion dur="2.2s" repeatCount="indefinite"><mpath href="#vp1"/></animateMotion></circle>

              <!-- LAYER 3 (BOTTOM): VULNERABILITY (V) — GEOMORPHIC TERRAIN & MORAINE MESH -->
              <g>
                <polygon points="250,256 382,302 250,348 118,302" fill="url(#isoVul)" stroke="rgba(148,163,184,0.45)" stroke-width="1.2"/>
                <polygon points="118,302 250,348 250,358 118,312" fill="#0e1420" stroke="rgba(148,163,184,0.22)" stroke-width="1"/>
                <polygon points="382,302 250,348 250,358 382,312" fill="#090d16" stroke="rgba(148,163,184,0.22)" stroke-width="1"/>
                <!-- Isometric terrain relief ridge lines -->
                <path d="M 155,302 Q 205,274 250,286 T 345,302" stroke="rgba(203,213,225,0.45)" stroke-width="1.2" fill="none"/>
                <path d="M 176,310 Q 222,286 266,298 T 328,312" stroke="rgba(203,213,225,0.28)" stroke-width="1" fill="none"/>
                <path d="M 198,320 Q 238,302 282,312" stroke="#f05232" stroke-opacity="0.65" stroke-width="1.4" stroke-dasharray="4 3" fill="none"/>
                <!-- Callout leader right -->
                <line x1="382" y1="302" x2="462" y2="302" stroke="rgba(148,163,184,0.45)" stroke-width="1"/>
                <circle cx="382" cy="302" r="3" fill="#94a3b8"/>
                <text x="476" y="294" fill="#94a3b8" font-family="JetBrains Mono,monospace" font-size="10.5" font-weight="600" letter-spacing="0.08em">03 · VULNERABILITY (V)</text>
                <text x="476" y="313" fill="#ffffff" font-family="Inter,sans-serif" font-size="15" font-weight="600">Geomorphic &amp; Failure History</text>
                <text x="476" y="331" fill="#8b95a5" font-family="Inter,sans-serif" font-size="12.5">Moraine dams, slide debris, soft coastal alluvium &amp; prior events.</text>
              </g>

              <!-- LAYER 2 (MIDDLE): EXPOSURE (E) — 5 KM CRITICAL INFRASTRUCTURE BUFFER -->
              <g>
                <polygon points="250,168 382,214 250,260 118,214" fill="url(#isoExp)" stroke="rgba(56,168,248,0.58)" stroke-width="1.2"/>
                <polygon points="118,214 250,260 250,268 118,222" fill="#0c1c31" stroke="rgba(56,168,248,0.28)" stroke-width="1"/>
                <polygon points="382,214 250,260 250,268 382,222" fill="#081322" stroke="rgba(56,168,248,0.28)" stroke-width="1"/>
                <!-- 5 km concentric asset buffer ellipse + infra corridors -->
                <ellipse cx="250" cy="214" rx="68" ry="24" stroke="#38a8f8" stroke-opacity="0.78" stroke-width="1.4" stroke-dasharray="5 3" fill="rgba(56,168,248,0.10)"/>
                <ellipse cx="250" cy="214" rx="34" ry="12" stroke="#38a8f8" stroke-opacity="0.95" stroke-width="1.4" fill="rgba(56,168,248,0.18)"/>
                <path d="M 168,222 L 222,214 L 284,208 L 336,204" stroke="#e2f2ff" stroke-opacity="0.75" stroke-width="1.5" fill="none"/>
                <rect x="242" y="206" width="16" height="12" rx="2" fill="#38a8f8" stroke="#ffffff" stroke-width="1"/>
                <!-- Callout leader right -->
                <line x1="382" y1="214" x2="462" y2="214" stroke="rgba(56,168,248,0.55)" stroke-width="1"/>
                <circle cx="382" cy="214" r="3" fill="#38a8f8"/>
                <text x="476" y="206" fill="#38a8f8" font-family="JetBrains Mono,monospace" font-size="10.5" font-weight="600" letter-spacing="0.08em">02 · EXPOSURE (E)</text>
                <text x="476" y="225" fill="#ffffff" font-family="Inter,sans-serif" font-size="15" font-weight="600">5 km Critical-Infra Asset Buffers</text>
                <text x="476" y="243" fill="#8b95a5" font-family="Inter,sans-serif" font-size="12.5">Hydro dams, mountain highways (NH-5/NH-7), ports &amp; power grids.</text>
              </g>

              <!-- LAYER 1 (TOP): HAZARD (H) — 12-DAY NISAR DISPLACEMENT HEATMAP -->
              <g>
                <polygon points="250,80 382,126 250,172 118,126" fill="url(#isoHaz)" stroke="rgba(240,82,50,0.68)" stroke-width="1.3"/>
                <polygon points="118,126 250,172 250,180 118,134" fill="#2a1414" stroke="rgba(240,82,50,0.32)" stroke-width="1"/>
                <polygon points="382,126 250,172 250,180 382,134" fill="#1c0d0e" stroke="rgba(240,82,50,0.32)" stroke-width="1"/>
                <!-- Subtle isometric radar grid -->
                <line x1="184" y1="103" x2="316" y2="149" stroke="rgba(255,255,255,0.10)" stroke-width="1"/>
                <line x1="184" y1="149" x2="316" y2="103" stroke="rgba(255,255,255,0.10)" stroke-width="1"/>
                <!-- Glowing displacement anomaly hotspot -->
                <ellipse cx="250" cy="126" rx="58" ry="22" fill="url(#hotspot)"/>
                <ellipse cx="250" cy="126" rx="22" ry="9" stroke="#ffffff" stroke-opacity="0.8" stroke-width="1" fill="none"/>
                <!-- Callout leader right -->
                <line x1="382" y1="126" x2="462" y2="126" stroke="rgba(240,82,50,0.65)" stroke-width="1"/>
                <circle cx="382" cy="126" r="3" fill="#f05232"/>
                <text x="476" y="118" fill="#f05232" font-family="JetBrains Mono,monospace" font-size="10.5" font-weight="600" letter-spacing="0.08em">01 · HAZARD (H) · ISO/TS 19159-3</text>
                <text x="476" y="137" fill="#ffffff" font-family="Inter,sans-serif" font-size="15" font-weight="600">12-Day L-Band Displacement Signal</text>
                <text x="476" y="155" fill="#8b95a5" font-family="Inter,sans-serif" font-size="12.5">Peak shift, anomaly density &amp; multi-pass persistence (CRID P05036).</text>
              </g>

              <!-- BOTTOM OUTPUT BAND: STEPPED PARAMETRIC PAYOUT + SHA-256 LOCK -->
              <rect x="28" y="378" width="864" height="74" rx="8" fill="#0b101b" stroke="rgba(255,255,255,0.12)"/>
              <text x="52" y="407" fill="#f05232" font-family="JetBrains Mono,monospace" font-size="10" font-weight="600" letter-spacing="0.09em">MAPLORE PARAMETRIC OUTPUT</text>
              <text x="52" y="429" fill="#ffffff" font-family="Inter,sans-serif" font-size="14" font-weight="600">ORS-AR6 (0–100) + 10k-Trial Monte Carlo</text>

              <!-- Clean stepped payout bars with generous top/bottom margin -->
              <line x1="386" y1="392" x2="386" y2="438" stroke="rgba(255,255,255,0.09)"/>
              <text x="410" y="405" fill="#8b95a5" font-family="JetBrains Mono,monospace" font-size="9.5">TIER 1 · 30%</text>
              <rect x="410" y="424" width="70" height="10" rx="2" fill="rgba(56,168,248,0.28)" stroke="#38a8f8" stroke-width="1"/>

              <text x="494" y="405" fill="#8b95a5" font-family="JetBrains Mono,monospace" font-size="9.5">TIER 2 · 65%</text>
              <rect x="494" y="418" width="70" height="16" rx="2" fill="rgba(245,158,11,0.28)" stroke="#f59e0b" stroke-width="1"/>

              <text x="578" y="405" fill="#f05232" font-family="JetBrains Mono,monospace" font-size="9.5" font-weight="600">TIER 3 · 100%</text>
              <rect x="578" y="412" width="70" height="22" rx="2" fill="rgba(240,82,50,0.36)" stroke="#f05232" stroke-width="1"/>

              <!-- SHA-256 Lock column -->
              <line x1="674" y1="392" x2="674" y2="438" stroke="rgba(255,255,255,0.09)"/>
              <text x="696" y="407" fill="#10b981" font-family="JetBrains Mono,monospace" font-size="10" font-weight="600" letter-spacing="0.08em">LOCKED PRE-PASS</text>
              <text x="696" y="429" fill="#c5cdd9" font-family="JetBrains Mono,monospace" font-size="11.5">SHA-256 Forecast Receipt</text>
            </svg>
          </div>

          <details class="tech-drawer" open>
            <summary>▸ Cycle 2026-C01 top pre-pass forecasts ({tiers["CRITICAL WATCH"]} Critical · {tiers["ELEVATED"]} Elevated) &amp; stepped trigger tiers</summary>
            <table class="tbl">
              <thead><tr><th>Asset Corridor</th><th>ORS</th><th>Observed</th><th>Trigger Tier</th><th>Target Pass</th></tr></thead>
              <tbody>{''.join(top_rows)}</tbody>
            </table>
            <table class="tbl">
              <thead><tr><th>Asset Class (5 km Buffer)</th><th>Tier 1 (30%)</th><th>Tier 2 (65%)</th><th>Tier 3 (100%)</th></tr></thead>
              <tbody>
                <tr><td>Hydro, Glacial Moraine &amp; Mountain Highway</td><td class="mono">≥ 0.5 m</td><td class="mono">≥ 0.9 m</td><td class="mono">≥ 1.4 m</td></tr>
                <tr><td>Port &amp; Coastal Industrial</td><td class="mono">±1.1 cm / pass</td><td class="mono">±1.6 cm / pass</td><td class="mono">±2.2 cm / pass</td></tr>
                <tr><td>Urban &amp; Volcanic Basin</td><td class="mono">≥ 4.0 cm/yr</td><td class="mono">≥ 8.0 cm/yr</td><td class="mono">≥ 12.0 cm/yr</td></tr>
              </tbody>
            </table>
          </details>
        </section>

        <!-- 05 RETROSPECTIVE INDIA BACK-TEST -->
        <section class="band" id="backtest">
          <h2>Retrospective India back-test (2013–2025)</h2>
          <p class="sub">Audited retrospectively across 10 documented Indian infrastructure events and control non-events cross-checked against IMD, CWC, ISRO NRSC, GSI, and NDMA records.</p>

          <div class="bt-kpis">
            <div><div class="kpi-v" style="color:var(--green)">{bt_sum["true_positives"]} / {bt_sum["true_positives"]+bt_sum["false_negatives"]}</div><div class="kpi-l">Real disasters caught (≥ Tier 1)</div></div>
            <div><div class="kpi-v">{bt_sum["false_positives"]} / {bt_sum["false_positives"]+bt_sum["true_negatives"]}</div><div class="kpi-l">False alarms on control passes</div></div>
            <div><div class="kpi-v">{bt_sum["brier_score"]:.3f}</div><div class="kpi-l">Brier calibration score</div></div>
          </div>

          <div>{''.join(bt_rows)}</div>

          <p class="honest-note">
            <strong>Basis-risk disclosure:</strong> The February 2021 Tapovan–Vishnugad / Rishiganga avalanche is an explicit miss (<code>ORS 35 · Tier 0</code>). Sudden brittle rock-ice detachment inside a single 12-day repeat window requires complementary seismic or rainfall triggers; L-band SAR excels at moraine creep, town subsidence, chronic slope deformation, and monsoon flood extent.
          </p>
        </section>

        <!-- 06 LOCKED SHA-256 FORECAST RECEIPTS -->
        <section class="band" id="receipt">
          <h2>Locked SHA-256 forecast receipts</h2>
          <p class="sub">Every 12-day cycle&apos;s pre-pass risk scores are frozen and hashed before the target passes arrive so performance can be audited independently without hindsight.</p>

          <div class="rc-list">
            <div class="rc-card">
              <div>
                <div class="rc-lbl">Cycle 2026-C01 Pre-Pass Forecast · JSON ({json_f["bytes"]:,} B)</div>
                <div class="rc-hash">{json_f["sha256"]}</div>
              </div>
              <div class="btn-row" style="margin:0;">
                <button class="btn" onclick="copyText('{json_f["sha256"]}', this)">Copy SHA-256</button>
                <a class="btn" href="{json_f["url"]}" download>JSON ↓</a>
              </div>
            </div>
            <div class="rc-card">
              <div>
                <div class="rc-lbl">Cycle 2026-C01 Pre-Pass Forecast · CSV ({csv_f["bytes"]:,} B)</div>
                <div class="rc-hash">{csv_f["sha256"]}</div>
              </div>
              <div class="btn-row" style="margin:0;">
                <button class="btn" onclick="copyText('{csv_f["sha256"]}', this)">Copy SHA-256</button>
                <a class="btn" href="{csv_f["url"]}" download>CSV ↓</a>
              </div>
            </div>
            <div class="rc-card">
              <div>
                <div class="rc-lbl">Historical India Back-Test v1 · JSON ({bt_f["bytes"]:,} B)</div>
                <div class="rc-hash">{bt_f["sha256"]}</div>
              </div>
              <div class="btn-row" style="margin:0;">
                <button class="btn" onclick="copyText('{bt_f["sha256"]}', this)">Copy SHA-256</button>
                <a class="btn" href="{bt_f["url"]}" download>JSON ↓</a>
              </div>
            </div>
          </div>
        </section>

        <!-- 07 KEYLESS API & MCP -->
        <section class="band" id="pulse">
          <h2>Developer API &amp; keyless MCP</h2>
          <p class="sub">Query any place on Earth (Beta) plus {mf["total_sites"]} monitored corridors, STAC 1.0.0 metadata, and evidence cards without an API key via <code>https://api.opennisar.org/mcp</code>.</p>
          <div class="mcp-tabs">
            <button class="mcp-tab active" data-client="claude">Claude Code</button>
            <button class="mcp-tab" data-client="cursor">Cursor</button>
            <button class="mcp-tab" data-client="codex">Codex</button>
            <button class="mcp-tab" data-client="vscode">VS Code</button>
            <button class="mcp-tab" data-client="skill">SKILL.md</button>
          </div>
          <div class="code-box" id="mcpCode">claude mcp add --transport http opennisar https://api.opennisar.org/mcp</div>
          <div class="btn-row">
            <button class="btn" id="btnCopyMcp">Copy Command</button>
            <button class="btn" id="btnRunMcp">Test Live POST /mcp</button>
          </div>
          <div class="code-box" id="mcpOutput" style="display:none;"></div>
        </section>

        <!-- 08 SOURCES & LICENSING -->
        <section class="band" id="sources">
          <h2>Sources &amp; licensing</h2>
          <table class="tbl">
            <tbody>
              <tr><td>OpenNISAR Core (streaming &amp; rendering crates)</td><td class="mono">Apache-2.0</td></tr>
              <tr><td>Public Observatory GeoTIFFs, STAC 1.0.0 &amp; Receipts</td><td class="mono">CC BY 4.0</td></tr>
              <tr><td>Maintainer &amp; Contact</td><td class="mono"><a href="mailto:hello@maplore.in" style="color:#eef2f8;">hello@maplore.in</a></td></tr>
              <tr><td>Satellite Data Feeds</td><td class="mono">NASA ASF DAAC · ISRO Bhoonidhi</td></tr>
              <tr><td>Elevation &amp; Optical Context</td><td class="mono">AWS Terrarium · Esri · NASA Black Marble</td></tr>
            </tbody>
          </table>
        </section>
      </div>
    </div>

    <footer>
      <span>OpenNISAR by <a href="https://maplore.in" target="_blank" rel="noopener">Maplore</a> · <a href="https://maplore.in/ground-check/" target="_blank" rel="noopener">Ground Check ↗</a> · <a href="https://ambarmesh.com" target="_blank" rel="noopener">Ambar Mesh ↗</a></span>
      <span><a href="/assets/bulletin/cycle-2026-c01.html">58 Cases</a> · <a href="/assets/stac/catalog.json">STAC 1.0.0</a> · <a href="/">Live Observatory</a></span>
    </footer>
  </main>

  <footer class="foot-dock" aria-label="OpenNISAR provenance status bar">
    <div class="fd-left">
      <a class="fd-maplore" href="https://maplore.in" target="_blank" rel="noopener" aria-label="Powered by Maplore">
        <img src="/assets/maplore-mark.svg" width="13" height="15" alt="" aria-hidden="true" style="display:block;flex-shrink:0;" />
        <span>Powered by <strong>Maplore</strong></span>
      </a>
      <span class="fd-title">OpenNISAR</span>
      <span class="fd-meta">Core: Apache-2.0 · Data &amp; Receipts: CC BY 4.0 · Scoring: Maplore</span>
    </div>
    <div class="fd-right">
      <a class="fd-lnk" href="#backtest">Back-Test</a>
      <a class="fd-lnk" href="#receipt">Receipts</a>
      <a class="fd-lnk" href="#mcp">Keyless MCP</a>
      <a class="fd-lnk" href="https://maplore.in/ground-check/" target="_blank" rel="noopener">Ground Check ↗</a>
      <span class="fd-sep"></span>
      <a class="fd-lnk" href="https://github.com/maplore/opennisar" target="_blank" rel="noopener">GitHub ↗</a>
    </div>
  </footer>

  <script>
    function copyText(txt, btn) {{
      navigator.clipboard?.writeText(txt);
      const prev = btn.textContent;
      btn.textContent = 'Copied ✓';
      setTimeout(() => btn.textContent = prev, 1500);
    }}

    let showingOpt = false;
    document.getElementById('btnPhysicsToggle').addEventListener('click', (e) => {{
      showingOpt = !showingOpt;
      document.getElementById('vsImg').src = showingOpt
        ? '/assets/bulletin/briefs/south_lhonak_optical.jpg'
        : '/assets/bulletin/briefs/south_lhonak_oblique3d.jpg';
      document.getElementById('vsMeta').textContent = showingOpt
        ? 'SOUTH LHONAK · 5,200 M · NATURAL-COLOR OPTICAL SATELLITE'
        : 'SOUTH LHONAK · 5,200 M · OBLIQUE 3D RELIEF + 12-DAY NISAR SHIFT';
      e.target.textContent = showingOpt ? 'Show 3D Radar Shift' : 'Show Optical Terrain';
    }});

    const sections = [...document.querySelectorAll('section.band[id]')];
    const tocLinks = [...document.querySelectorAll('#tocNav a')];
    const obs = new IntersectionObserver((entries) => {{
      entries.forEach(en => {{
        if (en.isIntersecting) tocLinks.forEach(a => a.classList.toggle('active', a.getAttribute('href') === '#' + en.target.id));
      }});
    }}, {{ rootMargin: '-18% 0px -65% 0px' }});
    sections.forEach(s => obs.observe(s));

    document.getElementById('btnTestWasm').addEventListener('click', async () => {{
      const out = document.getElementById('wasmOut');
      out.style.display = 'block';
      out.textContent = 'Fetching /assets/wasm/opennisar_wasm.wasm ...';
      try {{
        const t0 = performance.now();
        const buf = await (await fetch('/assets/wasm/opennisar_wasm.wasm')).arrayBuffer();
        const mod = await WebAssembly.compile(buf);
        const exps = WebAssembly.Module.exports(mod).map(e => e.name).join(', ');
        out.textContent = `✓ Compiled opennisar_wasm.wasm (${{(buf.byteLength/1024).toFixed(1)}} KB) in ${{(performance.now()-t0).toFixed(1)}} ms\\nExports: ${{exps}}`;
      }} catch (err) {{ out.textContent = 'WASM error: ' + err; }}
    }});

    const MCP_SNIPS = {{
      claude: 'claude mcp add --transport http opennisar https://api.opennisar.org/mcp',
      cursor: '{{"mcpServers":{{"opennisar":{{"url":"https://api.opennisar.org/mcp"}}}}}}',
      codex: 'codex mcp add opennisar --url https://api.opennisar.org/mcp',
      vscode: '{{"servers":{{"opennisar":{{"type":"http","url":"https://api.opennisar.org/mcp"}}}}}}',
      skill: 'curl -sS https://opennisar.org/assets/agent/SKILL.md'
    }};
    let activeClient = 'claude';
    document.querySelectorAll('.mcp-tab').forEach(b => b.addEventListener('click', () => {{
      activeClient = b.dataset.client;
      document.querySelectorAll('.mcp-tab').forEach(t => t.classList.toggle('active', t === b));
      document.getElementById('mcpCode').textContent = MCP_SNIPS[activeClient];
    }}));
    document.getElementById('btnCopyMcp').addEventListener('click', (e) => copyText(MCP_SNIPS[activeClient], e.target));
    document.getElementById('btnRunMcp').addEventListener('click', async () => {{
      const out = document.getElementById('mcpOutput');
      out.style.display = 'block';
      out.textContent = 'POST /mcp -> get_evidence_card(aoi_id="south_lhonak") ...';
      try {{
        const r = await fetch('/mcp', {{
          method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ jsonrpc: '2.0', id: 1, method: 'tools/call', params: {{ name: 'get_evidence_card', arguments: {{ aoi_id: 'south_lhonak' }} }} }})
        }});
        out.textContent = JSON.stringify(await r.json(), null, 2).slice(0, 1200);
      }} catch (err) {{ out.textContent = 'MCP error: ' + err; }}
    }});
  </script>
</body>
</html>
"""
    for p in OUT_PATHS:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(page)
        print(f"WROTE {p} ({len(page)//1024} KB)")

if __name__ == "__main__":
    main()
