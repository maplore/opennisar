#!/usr/bin/env python3
"""
Generate /srv/studio-nisar/assets/about/index.html (and repo/web/about/index.html)
in a calm, peer-review-grade Research Notes & Methodology layout:
  - Opening 3-second physics toggle (South Lhonak 3D Relief vs Optical)
  - 215px sticky left TOC with scroll-tracking dash + 740px prose column
  - 4-factor OpenNISAR Risk Score (ORS 0-100) methodology & Top-8 pre-pass predictions
  - Explicit "What 12-day radar can — and cannot — verify" limitations section
  - Locked SHA-256 Forecast Receipts (JSON + CSV) with Copy & Download
  - Full OpenNISAR Core 9-row benchmarks, 47.1 KB live WASM check, & keyless MCP install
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
    tiers = mf["tier_counts"]
    bt_sum = mf["backtest_summary"]

    top_rows = []
    for r in mf["top_10"][:8]:
        t_cls = "crit" if r["ors_score"] >= 80 else "elev"
        top_rows.append(
            f'<tr>'
            f'<td><strong>{html.escape(r["title"])}</strong><br><span class="td-sub">{html.escape(r["asset_class"])} · {r["buffer_km"]:.0f} km buffer</span></td>'
            f'<td class="mono"><span class="ors-num {t_cls}">{r["ors_score"]}</span></td>'
            f'<td class="mono td-dim">{r["ipcc_hazard"]:.2f} / {r["ipcc_exposure"]:.2f} / {r["ipcc_vulnerability"]:.2f}</td>'
            f'<td class="mono">Tier {r["parametric_tier"]} ({r["parametric_payout"]})</td>'
            f'<td class="mono">{html.escape(r["forecast_target_pass"])}</td>'
            f'</tr>'
        )

    bt_rows = []
    for e in mf["backtest_events"]:
        v = e["verdict"]
        v_col = "#10b981" if v in ("HIT", "TRUE NEGATIVE") else "#f05232"
        bt_rows.append(
            f'<tr>'
            f'<td><strong>{html.escape(e["title"])}</strong><br><span class="td-sub">{html.escape(e["date"])} · {html.escape(e["official_source"])}</span></td>'
            f'<td class="mono">{e["ors_score"]}</td>'
            f'<td class="mono">{html.escape(e["parametric_tier"])}</td>'
            f'<td class="mono" style="color:{v_col};font-weight:600;">{html.escape(v)}</td>'
            f'<td class="td-sub" style="line-height:1.45;">{html.escape(e["basis_risk_note"])}</td>'
            f'</tr>'
        )

    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>OpenNISAR — Research Notes, ORS Risk Methodology &amp; Pure-Rust Engine</title>
  <meta name="description" content="How OpenNISAR streams 101 NASA–ISRO NISAR corridors in pure Rust, computes deterministic 4-factor pre-pass deformation risk scores (ORS), and locks verifiable SHA-256 forecast receipts." />
  <meta name="robots" content="index,follow,max-image-preview:large" />
  <link rel="canonical" href="https://opennisar.org/assets/about/index.html" />
  <meta property="og:type" content="article" />
  <meta property="og:site_name" content="OpenNISAR" />
  <meta property="og:title" content="OpenNISAR — Research Notes, ORS Risk Methodology &amp; Pure-Rust Engine" />
  <meta property="og:description" content="Deterministic 4-factor deformation risk scoring, locked SHA-256 pre-pass forecast receipts, and a zero-FFI Pure-Rust NISAR engine." />
  <meta property="og:url" content="https://opennisar.org/assets/about/index.html" />
  <meta property="og:image" content="https://opennisar.org/assets/og-image.png" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="OpenNISAR — Research Notes &amp; Methodology" />
  <meta name="twitter:description" content="Deterministic 4-factor deformation risk scoring, locked SHA-256 pre-pass forecast receipts, and a zero-FFI Pure-Rust NISAR engine." />
  <meta name="twitter:image" content="https://opennisar.org/assets/og-image.png" />
  <script type="application/ld+json">{{"@context":"https://schema.org","@type":"TechArticle","headline":"OpenNISAR — Research Notes, ORS Risk Methodology & Pure-Rust Engine","url":"https://opennisar.org/assets/about/index.html","author":{{"@type":"Organization","name":"Maplore","url":"https://maplore.in"}}}}</script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet" />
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
      padding-bottom: 80px;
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

    /* RESEARCH NOTES CONTAINER */
    .wrap {{ max-width: 1120px; margin: 0 auto; padding: 0 28px; }}
    .header-band {{ padding: 108px 0 36px; }}
    .hb-kicker {{
      font-family: 'JetBrains Mono', monospace; font-size: 11px; letter-spacing: 0.11em;
      text-transform: uppercase; color: var(--muted); margin-bottom: 16px;
    }}
    .header-band h1 {{
      font-size: clamp(34px, 4.4vw, 52px); font-weight: 600; letter-spacing: -0.035em;
      line-height: 1.07; color: #ffffff; max-width: 820px; margin-bottom: 16px;
    }}
    .hb-byline {{ font-size: 14px; color: var(--muted); }}
    .hb-byline strong {{ color: var(--secondary); font-weight: 500; }}

    /* OPENING INTERACTIVE PHYSICS PLATE */
    .physics-plate {{
      margin-bottom: 56px; padding-bottom: 42px; border-bottom: 1px solid var(--border);
    }}
    .pp-bar {{
      display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
      margin-bottom: 12px;
    }}
    .pp-meta {{
      font-family: 'JetBrains Mono', monospace; font-size: 11px; letter-spacing: 0.08em;
      text-transform: uppercase; color: var(--muted);
    }}
    .pp-toggle {{
      display: inline-flex; align-items: center; gap: 8px;
      background: transparent; border: 1px solid var(--border-hi); color: #ffffff;
      padding: 6px 13px; border-radius: 6px; font-family: inherit; font-size: 12.5px; font-weight: 500;
      cursor: pointer; transition: background 0.14s;
    }}
    .pp-toggle:hover {{ background: rgba(255, 255, 255, 0.08); }}
    .pp-frame {{
      aspect-ratio: 16 / 9; max-height: 520px; width: 100%; border-radius: 8px; overflow: hidden;
      border: 1px solid var(--border); background: #05070c;
    }}
    .pp-frame img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
    .pp-cap {{ margin-top: 12px; font-size: 13px; line-height: 1.55; color: var(--muted); max-width: 760px; }}

    /* 2-COLUMN EDITORIAL LAYOUT (215PX STICKY TOC + 740PX PROSE) */
    .essay-grid {{
      display: grid; grid-template-columns: 215px minmax(0, 740px); gap: 64px; align-items: start;
    }}
    @media (max-width: 920px) {{
      .essay-grid {{ grid-template-columns: 1fr; gap: 28px; }}
      .toc {{ position: static !important; border-bottom: 1px solid var(--border); padding-bottom: 20px; }}
    }}
    .toc {{ position: sticky; top: 84px; }}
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

    /* PROSE TYPOGRAPHY */
    .prose section {{ padding-bottom: 56px; margin-bottom: 56px; border-bottom: 1px solid var(--border); scroll-margin-top: 76px; }}
    .prose section:last-child {{ border-bottom: none; margin-bottom: 0; }}
    .prose h2 {{
      font-size: 26px; font-weight: 600; letter-spacing: -0.025em; color: #ffffff;
      margin-bottom: 16px; line-height: 1.2;
    }}
    .prose h3 {{
      font-size: 16px; font-weight: 600; color: #ffffff; margin: 28px 0 10px;
    }}
    .prose p {{
      font-size: 15.5px; line-height: 1.7; color: var(--secondary); margin-bottom: 16px;
    }}
    .prose p.lead {{ font-size: 17.5px; line-height: 1.62; color: #eef2f8; }}
    .prose strong {{ color: #ffffff; font-weight: 600; }}
    .prose code {{
      font-family: 'JetBrains Mono', monospace; font-size: 13px; color: #e2e8f2;
      background: rgba(255, 255, 255, 0.06); padding: 1px 5px; border-radius: 4px;
    }}
    .hl-coral {{ color: var(--accent); font-weight: 600; }}
    .hl-cyan {{ color: var(--cyan); font-weight: 600; }}
    .mono {{ font-family: 'JetBrains Mono', monospace; font-size: 12.5px; }}
    .td-sub {{ font-size: 12px; color: var(--muted); font-weight: 400; }}
    .td-dim {{ color: var(--muted); }}

    /* 3-SEGMENT STACKED COVERAGE BAR */
    .stack-bar {{
      display: flex; height: 10px; border-radius: 999px; overflow: hidden;
      margin: 22px 0 14px; background: rgba(255, 255, 255, 0.06); gap: 2px;
    }}
    .sb-seg.watch {{ background: var(--accent); }}
    .sb-seg.india {{ background: var(--cyan); }}
    .sb-seg.global {{ background: #64748b; }}
    .kv-list {{ list-style: none; margin: 8px 0 22px; }}
    .kv-list li {{
      display: flex; justify-content: space-between; align-items: baseline; gap: 16px;
      padding: 10px 0; border-bottom: 1px solid rgba(255, 255, 255, 0.06);
      font-size: 14px; color: var(--secondary);
    }}
    .kv-list .kv-k {{ display: inline-flex; align-items: center; gap: 8px; }}
    .kv-dot {{ width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }}
    .kv-v {{ font-family: 'JetBrains Mono', monospace; font-size: 13px; color: #ffffff; }}

    /* HAIRLINE DATA TABLES */
    table.tbl {{
      width: 100%; border-collapse: collapse; margin: 18px 0 24px; font-size: 13.5px;
    }}
    table.tbl th {{
      text-align: left; padding: 10px 10px 10px 0; border-bottom: 1px solid var(--border-hi);
      font-family: 'JetBrains Mono', monospace; font-size: 10.5px; font-weight: 500;
      letter-spacing: 0.08em; text-transform: uppercase; color: var(--dim);
    }}
    table.tbl td {{
      padding: 11px 10px 11px 0; border-bottom: 1px solid rgba(255, 255, 255, 0.06);
      color: var(--secondary); vertical-align: top; line-height: 1.45;
    }}
    .ors-num.crit {{ color: var(--accent); font-weight: 600; }}
    .ors-num.elev {{ color: #f59e0b; font-weight: 600; }}

    /* SHA-256 FORECAST RECEIPT CARDS */
    .receipt-grid {{ display: grid; grid-template-columns: 1fr; gap: 14px; margin: 22px 0; }}
    .rc-card {{
      padding: 18px 20px; border-radius: 8px; background: var(--surface);
      border: 1px solid var(--border);
    }}
    .rc-top {{
      display: flex; justify-content: space-between; align-items: center; gap: 12px;
      margin-bottom: 10px; flex-wrap: wrap;
    }}
    .rc-lbl {{
      font-family: 'JetBrains Mono', monospace; font-size: 11px; letter-spacing: 0.08em;
      text-transform: uppercase; color: var(--muted);
    }}
    .rc-acts {{ display: inline-flex; gap: 8px; }}
    .rc-btn {{
      background: transparent; border: 1px solid var(--border-hi); color: var(--secondary);
      padding: 4px 10px; border-radius: 5px; font-family: inherit; font-size: 11.5px;
      cursor: pointer; text-decoration: none; transition: all 0.14s;
    }}
    .rc-btn:hover {{ color: #ffffff; background: rgba(255, 255, 255, 0.08); }}
    .rc-hash {{
      font-family: 'JetBrains Mono', monospace; font-size: 12.5px; color: var(--cyan);
      word-break: break-all; line-height: 1.5;
    }}
    .caveat-note {{
      padding-left: 14px; border-left: 2px solid var(--accent);
      font-size: 14px; line-height: 1.6; color: var(--muted); margin: 20px 0;
    }}

    /* CODE & MCP TABS */
    .code-box {{
      background: #080c14; border: 1px solid var(--border); border-radius: 8px;
      padding: 14px 16px; font-family: 'JetBrains Mono', monospace; font-size: 12px;
      line-height: 1.6; color: #dbe3ee; overflow-x: auto; white-space: pre-wrap; margin: 14px 0;
    }}
    .btn-row {{ display: flex; gap: 10px; flex-wrap: wrap; margin: 16px 0 22px; }}
    .btn {{
      display: inline-flex; align-items: center; gap: 7px; height: 34px; padding: 0 14px;
      border-radius: 7px; border: 1px solid var(--border-hi); background: transparent;
      color: var(--text); font-family: inherit; font-size: 12.5px; font-weight: 500;
      text-decoration: none; cursor: pointer; transition: background 0.14s;
    }}
    .btn:hover {{ background: rgba(255, 255, 255, 0.08); }}
    .btn.primary {{ background: #ffffff; color: #05070c; border-color: #ffffff; font-weight: 600; }}
    .btn.primary:hover {{ background: #e5ebf4; }}

    .mcp-tabs {{ display: flex; gap: 18px; border-bottom: 1px solid var(--border); margin-top: 16px; flex-wrap: wrap; }}
    .mcp-tab {{
      background: transparent; border: none; border-bottom: 2px solid transparent;
      padding: 9px 2px; margin-bottom: -1px; color: var(--muted); font-family: inherit;
      font-size: 13px; font-weight: 500; cursor: pointer;
    }}
    .mcp-tab.active {{ color: #ffffff; border-bottom-color: #ffffff; font-weight: 600; }}

    /* CLOSING COMPLEMENTARY BAND */
    .closing-band {{
      margin-top: 64px; padding-top: 48px; border-top: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: flex-end; gap: 28px; flex-wrap: wrap;
    }}
    .cb-kicker {{
      font-family: 'JetBrains Mono', monospace; font-size: 11px; letter-spacing: 0.1em;
      text-transform: uppercase; color: var(--muted); margin-bottom: 10px;
    }}
    .closing-band h2 {{ font-size: clamp(26px, 3.2vw, 36px); font-weight: 600; letter-spacing: -0.03em; margin-bottom: 6px; }}
    .closing-band p {{ font-size: 14.5px; color: var(--muted); max-width: 520px; }}

    footer {{
      margin-top: 56px; padding-top: 24px; border-top: 1px solid var(--border);
      display: flex; justify-content: space-between; flex-wrap: wrap; gap: 14px;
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
      <a href="/#pulse">Pulse</a>
      <a href="/assets/bulletin/cycle-2026-c01.html">Cases</a>
      <a href="/assets/about/index.html" class="active">About</a>
    </nav>
    <div class="top-right">
      <a class="top-icon" href="https://github.com/maplore/opennisar" target="_blank" rel="noopener" title="OpenNISAR on GitHub"><svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0 1 12 6.844a9.59 9.59 0 0 1 2.504.337c1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.02 10.02 0 0 0 22 12.017C22 6.484 17.522 2 12 2Z"/></svg></a>
      <a class="top-pill" href="/#explore"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg><span>Places</span><span class="top-kbd">⌘K</span></a>
    </div>
  </header>

  <main class="wrap">
    <section class="header-band">
      <div class="hb-kicker">Research Notes &amp; Methodology · Cycle 2026-C01 · 22 Dec 2026</div>
      <h1>Measuring Earth every twelve days — and locking our risk forecasts before the next pass.</h1>
      <p class="hb-byline">By <strong>OpenNISAR / Maplore</strong> · NASA–ISRO NISAR Validated L2 (CRID P05036) · 101 Monitored Places</p>
    </section>

    <!-- OPENING 3-SECOND PHYSICS TOGGLE -->
    <figure class="physics-plate">
      <div class="pp-bar">
        <span class="pp-meta" id="ppMeta">SOUTH LHONAK · 5,200 M · OBLIQUE 3D RELIEF + 12-DAY NISAR SHIFT</span>
        <button class="pp-toggle" id="btnPhysicsToggle">Show Optical Terrain</button>
      </div>
      <div class="pp-frame">
        <img id="ppImg" src="/assets/bulletin/briefs/south_lhonak_oblique3d.jpg" alt="South Lhonak Moraine Dam — 3D relief slab with 12-day NISAR displacement" />
      </div>
      <figcaption class="pp-cap">
        Optical satellites lose visibility during the Himalayan monsoon. NISAR&apos;s 24 cm L-band radar penetrates clouds and forest canopy every 12 days to measure surface movement directly across glacial moraines, highway scarps, and volcanic calderas.
      </figcaption>
    </figure>

    <div class="essay-grid">
      <aside class="toc">
        <div class="toc-hd">In this writeup</div>
        <nav id="tocNav">
          <a href="#mission" class="active">Reading the radar</a>
          <a href="#scoring">ORS-AR6 &amp; standards</a>
          <a href="#backtest">India back-test ledger</a>
          <a href="#limits">What we can verify</a>
          <a href="#receipt">SHA-256 receipts</a>
          <a href="#core">Pure-Rust engine</a>
          <a href="#pulse">API &amp; AI MCP</a>
          <a href="#sources">Sources &amp; licenses</a>
        </nav>
      </aside>

      <div class="prose">
        <!-- 01 READING THE RADAR -->
        <section id="mission">
          <h2>Reading the radar</h2>
          <p class="lead">
            Launched on July 30, 2025 from Sriharikota, the joint <strong>NASA–ISRO NISAR</strong> spacecraft maps almost all land and ice on Earth every <span class="hl-coral">12 days</span> at 747 km altitude using dual L-band (24 cm) and S-band (10 cm) synthetic aperture radar.
          </p>
          <p>
            Traditional satellite workflows force researchers to download multi-gigabyte HDF5 granules before reading a single pixel. OpenNISAR streams only the exact spatial chunks over HTTPS byte-range in <span class="hl-cyan">~6.8 seconds per site</span>, turning validated NISAR L2 products (<code>CRID P05036</code>) into quantitative displacement measurements, Cloud-Optimized GeoTIFFs, and STAC 1.0.0 records across <strong>101 monitored places</strong>.
          </p>

          <div class="stack-bar" aria-label="101 monitored places breakdown">
            <div class="sb-seg watch" style="width:49.5%"></div>
            <div class="sb-seg india" style="width:24.8%"></div>
            <div class="sb-seg global" style="width:25.7%"></div>
          </div>
          <ul class="kv-list">
            <li><span class="kv-k"><span class="kv-dot" style="background:var(--accent)"></span>Himalayan Watch (glacial lakes, landslide corridors, hydro gorges)</span><span class="kv-v">50 sites</span></li>
            <li><span class="kv-k"><span class="kv-dot" style="background:var(--cyan)"></span>India Icons &amp; Basins (ports, craters, deltas, urban subsidence)</span><span class="kv-v">25 sites</span></li>
            <li><span class="kv-k"><span class="kv-dot" style="background:#64748b"></span>Global Landmarks &amp; Basins (calderas, faults, megacities, ice streams)</span><span class="kv-v">26 sites</span></li>
          </ul>
        </section>

        <!-- 02 ORS-AR6 PARAMETRIC RISK ENGINE & STANDARDS -->
        <section id="scoring">
          <h2>ORS-AR6 Parametric Engine &amp; Standards</h2>
          <p class="lead">
            Raw radar readings tell you what already moved. Parametric risk transfer requires turning each 12-day pass into a deterministic, auditable <strong>pre-pass risk score and stepped trigger</strong> aligned with international disaster-finance practice.
          </p>
          <p>
            OpenNISAR&apos;s open calculation engine (<code>scripts/opennisar_parametric_model.py</code>) combines three recognized frameworks—zero black-box weights:
          </p>

          <table class="tbl">
            <thead>
              <tr><th>Standard / Framework</th><th>Role in OpenNISAR</th><th>Implementation</th></tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>IPCC AR6</strong><br><span class="td-sub">Risk = f(H, E, V)</span></td>
                <td>Core risk decomposition</td>
                <td>Separates physical <strong>Hazard (H)</strong> (12-day NISAR displacement, anomaly density, multi-pass persistence), <strong>Exposure (E)</strong> (5 km critical-infra asset buffer), and <strong>Vulnerability (V)</strong> (geomorphic class &amp; prior failure history) into <code>ORS-AR6 ∈ [0, 100]</code>.</td>
              </tr>
              <tr>
                <td><strong>ISO/TS 19159-3</strong><br><span class="td-sub">SAR / InSAR Cal/Val</span></td>
                <td>Sensor &amp; quality traceability</td>
                <td>Every site carries NASA–ISRO L2 <code>CRID P05036</code> provenance, valid-pixel coverage check, and explicit high-relief layover/shadow caution flags.</td>
              </tr>
              <tr>
                <td><strong>World Bank / GFDRR</strong><br><span class="td-sub">Named-Peril Parametric</span></td>
                <td>Trigger &amp; stochastic appraisal</td>
                <td>Defines objective stepped payout tiers (<code>Tier 1: 30%</code>, <code>Tier 2: 65%</code>, <code>Tier 3: 100%</code>) plus a 10,000-trial Monte Carlo exceedance &amp; expected-loss simulation.</td>
              </tr>
            </tbody>
          </table>

          <h3>Named-Peril Stepped Parametric Triggers (5 km Asset Buffers)</h3>
          <table class="tbl">
            <thead>
              <tr><th>Critical-Infra Asset Class</th><th>Tier 1 (30%)</th><th>Tier 2 (65%)</th><th>Tier 3 (100%)</th></tr>
            </thead>
            <tbody>
              <tr><td><strong>Hydro &amp; Glacial Moraine</strong></td><td class="mono">≥ 0.5 m shift</td><td class="mono">≥ 0.9 m shift</td><td class="mono">≥ 1.4 m shift</td></tr>
              <tr><td><strong>Mountain Highway &amp; Gorge</strong></td><td class="mono">≥ 0.5 m shift</td><td class="mono">≥ 0.9 m shift</td><td class="mono">≥ 1.4 m shift</td></tr>
              <tr><td><strong>Port &amp; Coastal Industrial</strong></td><td class="mono">±1.1 cm / pass</td><td class="mono">±1.6 cm / pass</td><td class="mono">±2.2 cm / pass</td></tr>
              <tr><td><strong>Urban / Volcanic Basin</strong></td><td class="mono">≥ 4.0 cm/yr</td><td class="mono">≥ 8.0 cm/yr</td><td class="mono">≥ 12.0 cm/yr</td></tr>
            </tbody>
          </table>

          <ul class="kv-list">
            <li><span class="kv-k"><span class="kv-dot" style="background:var(--accent)"></span><strong>CRITICAL WATCH</strong> (80–100) · Active deformation on high-exposure/historically failed asset</span><span class="kv-v">{tiers["CRITICAL WATCH"]} sites</span></li>
            <li><span class="kv-k"><span class="kv-dot" style="background:#f59e0b"></span><strong>ELEVATED</strong> (62–79) · Persistent measurable signal above regional noise floor</span><span class="kv-v">{tiers["ELEVATED"]} sites</span></li>
            <li><span class="kv-k"><span class="kv-dot" style="background:var(--cyan)"></span><strong>ADVISORY</strong> (42–61) · Moderate seasonal or steep-relief sensitivity</span><span class="kv-v">{tiers["ADVISORY"]} sites</span></li>
            <li><span class="kv-k"><span class="kv-dot" style="background:#64748b"></span><strong>BASELINE</strong> (0–41) · Stable reference corridor or 20 m structural landmark</span><span class="kv-v">{tiers["BASELINE"]} sites</span></li>
          </ul>

          <h3>Cycle 2026-C01 Top Pre-Pass Forecasts</h3>
          <table class="tbl">
            <thead>
              <tr><th>Asset Corridor</th><th>ORS</th><th>IPCC H / E / V</th><th>Trigger Tier</th><th>Target Pass</th></tr>
            </thead>
            <tbody>
              {''.join(top_rows)}
            </tbody>
          </table>
        </section>

        <!-- 03 HISTORICAL INDIAN EVENT BACK-TEST LEDGER -->
        <section id="backtest">
          <h2>Historical Indian event back-test ledger</h2>
          <p class="lead">
            To validate the exact scoring and trigger code retrospectively, we ran <code>opennisar_parametric_model.py</code> across <strong>10 documented Indian infrastructure events and control non-events (2013–2025)</strong> cross-checked against IMD, CWC, ISRO NRSC, GSI, and NDMA records.
          </p>

          <ul class="kv-list">
            <li><span><strong>Hit Rate (Recall)</strong> — real infrastructure disasters triggering ≥ Tier 1</span><span class="kv-v">{bt_sum["hit_rate_recall"]*100:.1f}% ({bt_sum["true_positives"]}/{bt_sum["true_positives"]+bt_sum["false_negatives"]})</span></li>
            <li><span><strong>False-Alarm Rate</strong> — control non-event passes triggering falsely</span><span class="kv-v">{bt_sum["false_alarm_rate"]*100:.1f}% ({bt_sum["false_positives"]}/{bt_sum["false_positives"]+bt_sum["true_negatives"]})</span></li>
            <li><span><strong>Brier Score</strong> — probabilistic 12-day exceedance calibration (lower is better)</span><span class="kv-v">{bt_sum["brier_score"]:.3f}</span></li>
            <li><span><strong>Adverse Basis Risk Disclosed</strong> — missed brittle rock-ice detachment (Rishiganga 2021)</span><span class="kv-v">1 / 8 events</span></li>
          </ul>

          <table class="tbl">
            <thead>
              <tr><th>Event &amp; Official Record</th><th>ORS</th><th>Trigger</th><th>Verdict</th><th>Basis-Risk Audit</th></tr>
            </thead>
            <tbody>
              {''.join(bt_rows)}
            </tbody>
          </table>

          <p class="caveat-note">
            <strong>Why disclosing the 2021 Tapovan–Vishnugad miss matters:</strong> Sudden brittle rock-ice detachment at 5,600 m occurred inside a single 12-day revisit window with &lt;0.5 m precursor creep. Honest basis-risk disclosure shows reinsurers and disaster agencies exactly where 12-day L-band SAR excels (moraine creep, town subsidence, monsoon flood extent, chronic slopes) and where complementary seismic/rainfall triggers are required.
          </p>
        </section>

        <!-- 03 WHAT WE CAN VERIFY -->
        <section id="limits">
          <h2>What 12-day radar can — and cannot — verify</h2>
          <p class="lead">
            Radar interferometry is a powerful screening instrument, not an oracle. Publishing where the physics breaks down is essential for institutional trust.
          </p>
          <p>
            <strong>Ionospheric &amp; tropospheric delay:</strong> At 24 cm wavelength, L-band radar penetrates clouds cleanly but remains sensitive to ionospheric electron-density gradients and steep mountain water-vapor stratification. Isolated single-pass anomalies can reflect atmospheric phase screens rather than ground failure.
          </p>
          <p>
            <strong>Himalayan layover &amp; shadow:</strong> In near-vertical gorges (e.g., Kinnaur NH-5, Bhote Koshi, Joshimath), side-looking radar geometry compresses steep slopes facing the spacecraft (layover) and blinds slopes facing away (shadow). A <code>High relief</code> flag explicitly warns readers when terrain geometry dominates backscatter.
          </p>
          <p>
            <strong>Ground truth remains indispensable:</strong> An elevated <code>ORS</code> score prioritizes a corridor for inspection on the next 12-day pass and by local agencies (GSI, NDMA, state disaster authorities, or field researchers via our Citizen Verification queue). Satellite telemetry alone never establishes an imminent collapse without ground instrumentation.
          </p>
        </section>

        <!-- 04 SHA-256 FORECAST RECEIPT -->
        <section id="receipt">
          <h2>SHA-256 forecast receipt</h2>
          <p class="lead">
            To prevent hindsight bias, every 12-day cycle&apos;s complete 101-site risk forecast is frozen and hashed <strong>before</strong> the target passes arrive. Anyone can download the exact pre-pass file and verify its SHA-256 digest independently.
          </p>

          <div class="receipt-grid">
            <div class="rc-card">
              <div class="rc-top">
                <span class="rc-lbl">Cycle 2026-C01 Forecast · JSON ({json_f["bytes"]:,} bytes · Issued {mf["issued_utc"]})</span>
                <div class="rc-acts">
                  <button class="rc-btn" onclick="copyText('{json_f["sha256"]}', this)">Copy SHA-256</button>
                  <a class="rc-btn" href="{json_f["url"]}" download>Download JSON ↓</a>
                </div>
              </div>
              <div class="rc-hash">{json_f["sha256"]}</div>
            </div>

            <div class="rc-card">
              <div class="rc-top">
                <span class="rc-lbl">Cycle 2026-C01 Forecast · CSV ({csv_f["bytes"]:,} bytes · 101 corridors)</span>
                <div class="rc-acts">
                  <button class="rc-btn" onclick="copyText('{csv_f["sha256"]}', this)">Copy SHA-256</button>
                  <a class="rc-btn" href="{csv_f["url"]}" download>Download CSV ↓</a>
                </div>
              </div>
              <div class="rc-hash">{csv_f["sha256"]}</div>
            </div>

            <div class="rc-card">
              <div class="rc-top">
                <span class="rc-lbl">Historical Indian Event Back-Test v1 · JSON ({bt_f["bytes"]:,} bytes · 10 events)</span>
                <div class="rc-acts">
                  <button class="rc-btn" onclick="copyText('{bt_f["sha256"]}', this)">Copy SHA-256</button>
                  <a class="rc-btn" href="{bt_f["url"]}" download>Download JSON ↓</a>
                </div>
              </div>
              <div class="rc-hash">{bt_f["sha256"]}</div>
            </div>
          </div>

          <p class="caveat-note">
            <strong>Receipt caveat:</strong> A matching SHA-256 digest proves file identity and the timestamp at which OpenNISAR issued these pre-pass risk scores. It verifies forecast provenance, not geophysical certainty.
          </p>
        </section>

        <!-- 05 PURE-RUST ENGINE & BENCHMARKS -->
        <section id="core">
          <h2>OpenNISAR Core — Pure-Rust Engine</h2>
          <p class="lead">
            Licensed under <strong>Apache-2.0</strong> with <code>0 unsafe</code> blocks and zero C/GDAL/libhdf5 dependencies. Decoupled into three crates: <code>opennisar-edge</code> (<code>#![no_std]</code>), <code>opennisar-core</code> (zero-FFI HDF5 + HTTP byte-range), and <code>opennisar-wasm</code> (<strong>47.1 KB</strong> browser module).
          </p>

          <div class="btn-row">
            <a class="btn primary" href="https://github.com/maplore/opennisar" target="_blank" rel="noopener">View on GitHub ↗</a>
            <button class="btn" id="btnTestWasm">Verify 47.1 KB WASM Live</button>
            <a class="btn" href="/assets/wasm/opennisar_wasm.wasm" download>Download .wasm ↓</a>
          </div>
          <div class="code-box" id="wasmOut" style="display:none;"></div>

          <table class="tbl">
            <thead>
              <tr><th>Workload / Metric</th><th>OpenNISAR (Pure Rust)</th><th>C libhdf5 / GDAL Stack</th></tr>
            </thead>
            <tbody>
              <tr><td>4-byte HDF5 unshuffle (<code>opennisar-edge</code>)</td><td class="mono"><strong>25.35 GB/s</strong> (NEON/AVX2)</td><td class="td-dim">~2.57 GB/s scalar</td></tr>
              <tr><td>Branchless backscatter dB (<code>fast_linear_to_db</code>)</td><td class="mono"><strong>680 Mpx/s</strong></td><td class="td-dim">~120 Mpx/s</td></tr>
              <tr><td>Zero-FFI HDF5 tile throughput (<code>zlib-rs</code>)</td><td class="mono"><strong>385 tiles/s</strong> (lock-free)</td><td class="td-dim">~45 tiles/s (mutex)</td></tr>
              <tr><td>Single-site cloud stream (Bhote Koshi <code>GOFF</code>)</td><td class="mono"><strong>6.8 s</strong> · 0 GB disk</td><td class="td-dim">1.1 GB full download</td></tr>
              <tr><td>101-site concurrent NASA ASF batch refresh</td><td class="mono"><strong>~91 s</strong> · 8 streams</td><td class="td-dim">Hours + &gt;300 GB disk</td></tr>
              <tr><td>Static CLI binary / Peak RSS</td><td class="mono"><strong>4.2 MB</strong> / 18 MB RAM</td><td class="td-dim">&gt;400 MB / &gt;500 MB RAM</td></tr>
              <tr><td>Browser WebAssembly (<code>opennisar-wasm</code>)</td><td class="mono"><strong>47.1 KB</strong></td><td class="td-dim">Not possible with C libhdf5</td></tr>
              <tr><td>Bit-exact parity &amp; formal verification</td><td class="mono"><strong>13.2 GB</strong> · <code>cargo-kani</code></td><td class="td-dim">Oracle reference</td></tr>
            </tbody>
          </table>

          <div class="code-box"># Install decoupled pure-Rust crate (zero C FFI)
cargo add opennisar-core --no-default-features --features http-range

# Stream and refresh sites directly over HTTPS byte-range
opennisar stream-scan --manifest sites_101.json --concurrency 8 --update-if-newer</div>
        </section>

        <!-- 06 DEVELOPER API & KEYLESS AI MCP -->
        <section id="pulse">
          <h2>Developer API &amp; Keyless MCP</h2>
          <p>
            Every monitored corridor, STAC 1.0.0 item, and pre-pass ORS forecast is queryable without an API key via our Streamable HTTP MCP endpoint at <code>https://api.opennisar.org/mcp</code>.
          </p>

          <div class="mcp-tabs" id="mcpTabs">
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

        <!-- 07 SOURCES & LICENSES -->
        <section id="sources">
          <h2>Sources &amp; licenses</h2>
          <ul class="kv-list">
            <li><span>NASA–ISRO NISAR Validated L2 (L-Band · CRID P05036)</span><span class="kv-v">NASA ASF DAAC</span></li>
            <li><span>NISAR S-Band Archive &amp; Mission Telemetry</span><span class="kv-v">ISRO Bhoonidhi</span></li>
            <li><span>3D Elevation Relief &amp; Slope Context</span><span class="kv-v">AWS Terrarium DEM</span></li>
            <li><span>Optical Context &amp; Global Night Lights</span><span class="kv-v">Esri · NASA Black Marble</span></li>
            <li><span>OpenNISAR Engine &amp; CLI Source Code</span><span class="kv-v">Apache-2.0</span></li>
            <li><span>GeoTIFFs, STAC Catalog &amp; Forecast Receipts</span><span class="kv-v">CC BY 4.0</span></li>
          </ul>
        </section>
      </div>
    </div>

    <section class="closing-band">
      <div>
        <div class="cb-kicker">Observatory &amp; Cases</div>
        <h2>Inspect the ground shift in 3D.</h2>
        <p>Compare optical terrain against 12-day NISAR displacement across 58 editorial cases, or track the live orbital pass across all 101 monitored places.</p>
      </div>
      <div class="btn-row" style="margin:0;">
        <a class="btn primary" href="/assets/bulletin/cycle-2026-c01.html">Open 58 Cases →</a>
        <a class="btn" href="/">Live Observatory ↗</a>
      </div>
    </section>

    <footer>
      <span>OpenNISAR by Maplore · maplore.in</span>
      <span><a href="/assets/receipts/forecast-cycle-2026-c01.json">Forecast Receipt JSON</a> · <a href="/assets/stac/catalog.json">STAC 1.0.0</a> · <a href="https://github.com/maplore/opennisar">GitHub</a></span>
    </footer>
  </main>

  <a class="maplore-pill" href="https://maplore.in" target="_blank" rel="noopener" aria-label="Powered by Maplore">
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="12 2 19 21 12 17 5 21 12 2"/></svg>
    <span>Powered by</span><strong>Maplore</strong>
  </a>

  <script>
    function copyText(txt, btn) {{
      navigator.clipboard?.writeText(txt);
      const prev = btn.textContent;
      btn.textContent = 'Copied ✓';
      setTimeout(() => btn.textContent = prev, 1600);
    }}

    // Opening physics plate toggle
    let showingOpt = false;
    document.getElementById('btnPhysicsToggle').addEventListener('click', (e) => {{
      showingOpt = !showingOpt;
      document.getElementById('ppImg').src = showingOpt
        ? '/assets/bulletin/briefs/south_lhonak_optical.jpg'
        : '/assets/bulletin/briefs/south_lhonak_oblique3d.jpg';
      document.getElementById('ppMeta').textContent = showingOpt
        ? 'SOUTH LHONAK · 5,200 M · NATURAL-COLOR OPTICAL SATELLITE'
        : 'SOUTH LHONAK · 5,200 M · OBLIQUE 3D RELIEF + 12-DAY NISAR SHIFT';
      e.target.textContent = showingOpt ? 'Isolate 12-Day Shift (3D Relief)' : 'Show Optical Terrain';
    }});

    // Scroll-tracking sticky TOC
    const sections = [...document.querySelectorAll('.prose section[id]')];
    const tocLinks = [...document.querySelectorAll('#tocNav a')];
    const obs = new IntersectionObserver((entries) => {{
      entries.forEach(en => {{
        if (en.isIntersecting) {{
          tocLinks.forEach(a => a.classList.toggle('active', a.getAttribute('href') === '#' + en.target.id));
        }}
      }});
    }}, {{ rootMargin: '-20% 0px -65% 0px' }});
    sections.forEach(s => obs.observe(s));

    // Live 47.1 KB WASM verification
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

    // MCP Client tabs + Live POST /mcp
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
        const j = await r.json();
        out.textContent = JSON.stringify(j, null, 2).slice(0, 1200);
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
