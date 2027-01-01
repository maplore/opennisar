#!/usr/bin/env python3
"""
Generate /srv/studio-nisar/assets/bulletin/cycle-2026-c01.html
combining:
  1. Featured Investigative Stage (01-12):
     - Draggable pixel-aligned Optical <-> NISAR Editorial split-compare slider
     - Floating pre-rendered Oblique 3D Terrain Slab on pure #05070c
     - Raw 20 m NASA JPL Dual-Pol toggle + Lightbox
     - Hairline 3-metric dossier with live ORS Risk Score (from locked forecast receipt)
     - Quiet 01-12 oblique-slab filmstrip selector
  2. Full 58-Case Editorial Atlas (7 Watch + 25 India Icons + 26 Global Icons)
     with borderless icon tabs (zero chip clutter).
"""
import html, json, os
from urllib.parse import quote

ASSETS_ROOT = "/srv/studio-nisar/assets"
CATALOG_PATH = "/srv/studio-nisar/assets/layers/catalog.json"
RECEIPT_PATH = "/srv/studio-nisar/assets/receipts/forecast-cycle-2026-c01.json"


def resolve_editorial_img(sid: str, fallback: str | None = None) -> str:
    rel = f"/assets/bulletin/briefs/{sid}_editorial.jpg"
    if os.path.exists(os.path.join(ASSETS_ROOT, "bulletin", "briefs", f"{sid}_editorial.jpg")):
        return rel
    if fallback:
        return fallback
    plate = f"/assets/plates/{sid}_20m.jpg"
    if os.path.exists(os.path.join(ASSETS_ROOT, "plates", f"{sid}_20m.jpg")):
        return plate
    return rel
OUT_PATHS = [
    "/srv/studio-nisar/assets/bulletin/cycle-2026-c01.html",
    "/srv/studio-nisar/scratch/bulletin/cycle-2026-c01.html",
    "/srv/studio-nisar/repo/web/bulletin/cycle-2026-c01.html",
]

STORIES = [
    {
        "id": "south_lhonak", "num": "01", "group": "watch", "group_label": "Himalayan Watch",
        "headline": "Residual moraine creep above the 2023 breach zone.",
        "context": "South Lhonak sits at 5,200 m in North Sikkim, feeding the Teesta basin. Persistent high-altitude cloud cover blinds optical satellites for months; NISAR's 24 cm L-band radar penetrates monsoon clouds every 12 days to track lateral moraine movement.",
        "ground_truth": "On October 4, 2023, a slope failure into South Lhonak triggered a GLOF that breached Teesta-III at Chungthang. Current radar monitoring isolates the north lateral ridge and remaining moraine walls above the drained basin.",
    },
    {
        "id": "joshimath_badrinath", "num": "02", "group": "watch", "group_label": "Himalayan Watch",
        "headline": "Town-scale slope stress on ancient landslide debris.",
        "context": "Joshimath is built on unconsolidated moraine deposits overlooking the Alaknanda and Dhauliganga confluence, carrying National Highway 7 toward Badrinath and the Mana border.",
        "ground_truth": "Following structural cracking across Marwari and Singhdhar wards in January 2023, 12-day interferometry tracks whether drainage mitigation stabilizes the slope across monsoon cycles.",
    },
    {
        "id": "bhote_koshi", "num": "03", "group": "watch", "group_label": "Himalayan Watch",
        "headline": "Active gorge slopes along the Nepal–Tibet trade corridor.",
        "context": "The steep Bhote Koshi and Rasuwa gorge carries primary overland trade and run-of-river hydropower intakes through fractured Himalayan gneiss under dense subtropical forest canopy.",
        "ground_truth": "Repeated monsoon rockslides—intensified since the 2015 Gorkha earthquake—periodically sever the highway. L-band radar penetrates forest cover to isolate active slide blocks.",
    },
    {
        "id": "kinnaur_nigulsari", "num": "04", "group": "watch", "group_label": "Himalayan Watch",
        "headline": "Recurring rockfall scarp cutting National Highway 5.",
        "context": "Carved into near-vertical granite cliffs above the Sutlej River in Kinnaur, NH-5 is the sole all-weather arterial road linking Shimla to Spiti and the eastern Himachal border.",
        "ground_truth": "The August 2021 Nigulsari rockslide killed 28 commuters, and subsequent 2023–2025 failures repeatedly closed the highway. Twelve-day displacement tracking watches the upper crown crack.",
    },
    {
        "id": "chungthang_teesta", "num": "05", "group": "watch", "group_label": "Himalayan Watch",
        "headline": "Post-flood valley flanks at the Lachen–Lachung confluence.",
        "context": "Chungthang occupies the narrow alluvial fan where the Lachen and Lachung rivers merge into the Teesta. Steep valley walls immediately above the town were undercut during the 2023 flood surge.",
        "ground_truth": "The October 2023 GLOF swept away the 1,200 MW Teesta-III dam and valley bridges. As reconstruction advances, 12-day passes monitor toe-erosion instability along both riverbanks.",
    },
    {
        "id": "imja_tsho", "num": "06", "group": "watch", "group_label": "Himalayan Watch",
        "headline": "Ice-cored terminal moraine in the Everest–Khumbu basin.",
        "context": "Imja Tsho expanded from supraglacial ponds in the 1960s into a deep proglacial lake impounded by an ice-cored moraine at 5,010 m, upstream of Dingboche and Pangboche.",
        "ground_truth": "Engineers lowered lake levels by 3.4 m in 2016 via an outlet channel, yet ongoing glacier calving and buried-ice melt require continuous deformation surveillance of the terminal moraine.",
    },
    {
        "id": "chorabari_kedarnath", "num": "07", "group": "watch", "group_label": "Himalayan Watch",
        "headline": "High-relief headwall above the Mandakini pilgrim corridor.",
        "context": "Kedarnath sits on an outwash plain directly below the Chorabari and Companion glaciers in Rudraprayag, where extreme monsoon cloudbursts trigger rapid debris mobilization.",
        "ground_truth": "The June 2013 cloudburst and Chorabari moraine breach devastated the Mandakini Valley. Radar tracking monitors seasonal snowpack loading and lateral moraine stability above the town.",
    },
    {
        "id": "campi_flegrei_vel48", "num": "08", "group": "global", "group_label": "Urban & Volcanic",
        "headline": "Bradyseismic volcanic uplift beneath metropolitan Naples.",
        "context": "Campi Flegrei is a 13 km-wide active volcanic caldera home to more than 500,000 residents across Pozzuoli, Bagnoli, and western Naples—one of the highest-exposure urban volcanic zones on Earth.",
        "ground_truth": "Since 2005, hydrothermal pressurization has lifted the Pozzuoli coastline by over 1.3 m, accelerating through 2024–2026 alongside shallow earthquake swarms. NISAR maps the caldera uplift bowl every 12 days.",
    },
    {
        "id": "mexico_city_vel48", "num": "09", "group": "global", "group_label": "Urban Subsidence",
        "headline": "Aquifer compaction sinking a megacity on ancient Lake Texcoco.",
        "context": "Built over compressible lacustrine clays of former Lake Texcoco, Mexico City relies heavily on groundwater extraction that irreversibly compacts subterranean clay beds across the basin.",
        "ground_truth": "Parts of eastern Mexico City and the airport zone subside at 15–30 cm/yr, fracturing water mains and metro viaducts. Twelve-day L-band interferometry resolves differential settlement block by block.",
    },
    {
        "id": "delhi_20m_coh", "num": "10", "group": "india", "group_label": "India Basin",
        "headline": "Groundwater stress and Yamuna floodplain response in Delhi NCR.",
        "context": "Across Delhi, Gurugram, and Noida, dense urban expansion sits atop Indo-Gangetic alluvium undergoing intensive borewell extraction alongside seasonal Yamuna river flooding.",
        "ground_truth": "Prior radar studies documented localized subsidence bowls exceeding 10 cm/yr near Dwarka and IGI Airport. NISAR's 12-day coherence tracks both urban settlement and Yamuna bridge approaches.",
    },
    {
        "id": "mumbai_coast", "num": "11", "group": "india", "group_label": "India Coast",
        "headline": "Reclaimed coastal margins and creek basins under monsoon load.",
        "context": "Greater Mumbai spans seven reclaimed islands, Thane Creek mangroves, and western coastal infrastructure exposed to compound king-tide and extreme monsoon rainfall events.",
        "ground_truth": "Differential compaction on historic and modern reclamation compounds localized flooding along the Mithi River. Cloud-piercing radar maintains uninterrupted 12-day coverage through the monsoon.",
    },
    {
        "id": "jakarta_north", "num": "12", "group": "global", "group_label": "Coastal Subsidence",
        "headline": "Coastal land subsidence outpacing sea-level rise along Java Sea.",
        "context": "North Jakarta's Penjaringan, Muara Baru, and Tanjung Priok districts sit on soft coastal alluvium where deep groundwater pumping has dropped neighborhoods below mean high tide.",
        "ground_truth": "Subsidence rates of 5–15 cm/yr routinely force emergency sea-wall reinforcement as land sinks far faster than global sea-level rise. Twelve-day radar quantifies seawall and port settlement.",
    },
]

def is_india_scene(sc):
    reg = (sc.get("region") or "").lower()
    cat = (sc.get("category") or "").lower()
    return "india" in reg or "india" in cat or sc["id"] in {
        "delhi_20m_coh", "mumbai_coast", "sundarbans_delta", "assam_brahmaputra", "kosi_megafan"
    }

def main():
    cat = json.load(open(CATALOG_PATH))
    scenes = {s["id"]: s for s in cat["scenes"]}
    receipt = json.load(open(RECEIPT_PATH))
    pred_map = {p["site_id"]: p for p in receipt["predictions"]}

    # Build JS data array for the 12 Featured Stage items
    featured_data = []
    for st in STORIES:
        sc = scenes.get(st["id"])
        if not sc:
            continue
        pr = pred_map.get(st["id"], {})
        lat, lon = sc["lat"], sc["lon"]
        featured_data.append({
            "id": st["id"],
            "num": st["num"],
            "group": st["group"],
            "group_label": st["group_label"],
            "title": sc["title"],
            "region": sc["region"],
            "headline": st["headline"],
            "context": st["context"],
            "ground_truth": st["ground_truth"],
            "hero_stat": sc.get("hero_stat") or "—",
            "hero_label": sc.get("hero_label") or "Observed shift",
            "span_stat": sc.get("span_stat") or "Dec 2026",
            "next_pass": pr.get("forecast_target_pass") or "Dec 31",
            "ors_score": pr.get("ors_score", 75),
            "risk_tier": pr.get("risk_tier", "ELEVATED"),
            "asset_class": pr.get("asset_class", "Critical Corridor"),
            "parametric_tier": f"Tier {pr.get('parametric_tier', 0)} ({pr.get('parametric_payout', '0%')})",
            "coord": f"{abs(lat):.3f}° {'N' if lat >= 0 else 'S'}, {abs(lon):.3f}° {'E' if lon >= 0 else 'W'}",
            "crid": sc.get("crid") or "P05036",
            "opt": f"/assets/bulletin/briefs/{st['id']}_optical.jpg",
            "ed": resolve_editorial_img(st['id'], sc.get("plate")),
            "oblique": f"/assets/bulletin/briefs/{st['id']}_oblique3d.jpg",
            "raw": sc.get("plate") or f"/assets/bulletin/briefs/{st['id']}_editorial.jpg",
            "obs": f"/?q={lat:.3f},{lon:.3f}&n={quote(sc['title'])}",
            "cog": sc.get("cog") or "/assets/stac/catalog.json",
            "stac": f"/assets/stac/items/{st['id']}.json",
        })

    # Build 58-case Editorial Atlas cards
    story_ids = {s["id"] for s in STORIES}
    atlas_cards = []
    watch_count = 0
    india_count = 0
    global_count = 0

    ordered_ids = [s["id"] for s in STORIES if s["group"] == "watch"] + [
        s["id"] for s in cat["scenes"] if s["product"] == "Archive"
    ]
    seen = set()
    for sid in ordered_ids:
        if sid in seen or sid not in scenes:
            continue
        seen.add(sid)
        sc = scenes[sid]
        pr = pred_map.get(sid, {})
        is_w = sc["product"] == "Watch"
        in_in = (not is_w) and is_india_scene(sc)
        if is_w:
            watch_count += 1
        elif in_in:
            india_count += 1
        else:
            global_count += 1

        tags = ["all"]
        if sid in story_ids:
            tags.append("briefs")
        if is_w:
            tags.append("watch")
        elif in_in:
            tags.append("india")
        else:
            tags.append("global")

        title = html.escape(sc["title"])
        region = html.escape(sc["region"])
        cat_lbl = html.escape(sc.get("category") or "Earth Pulse")
        hero_stat = html.escape(sc.get("hero_stat") or "20 m")
        span_stat = html.escape(sc.get("span_stat") or "Dec 2026")
        ors = pr.get("ors_score", 50)
        tier = pr.get("risk_tier", "BASELINE")
        asset_cls = html.escape(pr.get("asset_class") or cat_lbl)
        p_tier = f"T{pr.get('parametric_tier', 0)}"
        tier_cls = "crit" if ors >= 80 else ("elev" if ors >= 62 else "base")
        summary = html.escape((sc.get("plain_summary") or sc.get("subtitle") or sc.get("question") or "").strip())
        lat, lon = sc["lat"], sc["lon"]
        coord_str = f"{abs(lat):.2f}° {'N' if lat >= 0 else 'S'}, {abs(lon):.2f}° {'E' if lon >= 0 else 'W'}"
        raw_img = sc.get("plate") or f"/assets/plates/{sid}_20m.jpg"
        ed_img = resolve_editorial_img(sid, raw_img)
        cog_url = sc.get("cog") or "/assets/stac/catalog.json"
        obs_url = f"/?q={lat:.3f},{lon:.3f}&n={quote(sc['title'])}"
        kicker_pfx = "HIMALAYAS" if is_w else ("INDIA" if in_in else "GLOBAL")

        atlas_cards.append(f"""
      <article class="atlas-card" data-tags="{' '.join(tags)}">
        <div class="b-frame" data-ed="{ed_img}" data-raw="{raw_img}" data-title="{title}" data-caption="{summary}" data-obs="{obs_url}" data-cog="{cog_url}">
          <img src="{ed_img}" alt="{title} — desaturated editorial context map with NISAR radar" loading="lazy" decoding="async" />
          <div class="b-view-toggle" onclick="event.stopPropagation()">
            <button class="vt-btn active" data-view="ed">Editorial</button>
            <button class="vt-btn" data-view="raw">Raw 20 m</button>
          </div>
        </div>
        <div class="ac-meta">
          <span class="ac-kicker {'watch' if is_w else ''}">{kicker_pfx} · {asset_cls.upper()}</span>
          <span class="ac-ors {tier_cls}" title="OpenNISAR Risk Score (IPCC AR6) & Parametric Trigger Tier">ORS {ors} · {p_tier}</span>
        </div>
        <h3 class="ac-title">{title}</h3>
        <p class="ac-sum">{summary}</p>
        <div class="ac-foot">
          <span class="ac-coord">{hero_stat} · {span_stat} · {coord_str}</span>
          <div class="ac-links">
            <a href="{obs_url}">Inspect 3D ↗</a>
            <a href="{cog_url}" download>GeoTIFF ↓</a>
          </div>
        </div>
      </article>""")

    total_cases = watch_count + india_count + global_count
    thumbs_html = "\n".join(
        f'<button class="th-item {"active" if i == 0 else ""}" data-idx="{i}" title="{html.escape(d["title"])}">'
        f'<img src="{d["oblique"]}" alt="{html.escape(d["title"])}" loading="lazy" decoding="async" />'
        f'<span class="th-num">{d["num"]}</span></button>'
        for i, d in enumerate(featured_data)
    )

    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <link rel="icon" type="image/svg+xml" href="/assets/brand/favicon.svg" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>OpenNISAR — Cases ({total_cases} Editorial Maps, 3D Relief Slabs &amp; Forecast Scores)</title>
  <meta name="description" content="12 featured investigative briefs with pixel-aligned optical-vs-NISAR 12-day shift split sliders and oblique 3D terrain relief slabs, plus a 58-corridor editorial radar atlas across India, the Himalayas, and global basins." />
  <meta name="robots" content="index,follow,max-image-preview:large" />
  <link rel="canonical" href="https://opennisar.org/assets/bulletin/cycle-2026-c01.html" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="OpenNISAR" />
  <meta property="og:title" content="OpenNISAR — Investigative Cases &amp; Editorial Radar Atlas" />
  <meta property="og:description" content="58 curated places with Optical vs NISAR split-compare, oblique 3D terrain slabs, and locked pre-pass risk scores." />
  <meta property="og:url" content="https://opennisar.org/assets/bulletin/cycle-2026-c01.html" />
  <meta property="og:image" content="https://opennisar.org/assets/og-image.jpg?v=2" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="OpenNISAR — Investigative Cases &amp; Editorial Radar Atlas" />
  <meta name="twitter:description" content="58 curated places with Optical vs NISAR split-compare, oblique 3D terrain slabs, and locked pre-pass risk scores." />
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
      --border: rgba(255, 255, 255, 0.09);
      --border-hi: rgba(255, 255, 255, 0.22);
      --text: #f5f7fb;
      --secondary: #c5cdd9;
      --muted: #8b95a5;
      --dim: #626c7d;
      --accent: #f05232;
      --cyan: #38a8f8;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: var(--bg); color: var(--text);
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      -webkit-font-smoothing: antialiased;
      padding-bottom: 72px;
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

    .wrap {{ max-width: 1240px; margin: 0 auto; padding: 0 28px; }}
    @media (max-width: 720px) {{ .wrap {{ padding: 0 16px; }} }}

    /* FEATURED INVESTIGATIVE STAGE (BENEATH-THE-TREES INSPIRED RESTRAINT, OPENNISAR IDENTITY) */
    .stage-sec {{ padding: 88px 0 54px; border-bottom: 1px solid var(--border); }}
    .stage-eyebrow {{
      font-family: 'JetBrains Mono', monospace; font-size: 11px; letter-spacing: 0.11em;
      text-transform: uppercase; color: var(--muted); margin-bottom: 24px;
      display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;
    }}
    .stage-eyebrow a {{ color: var(--secondary); text-decoration: none; }}
    .stage-eyebrow a:hover {{ color: #ffffff; }}

    .stage-grid {{
      display: grid; grid-template-columns: minmax(0, 1.24fr) minmax(0, 1fr); gap: 48px; align-items: start;
    }}
    @media (max-width: 960px) {{ .stage-grid {{ grid-template-columns: 1fr; gap: 28px; }} }}

    /* INTERACTIVE SPLIT-COMPARE + OBLIQUE 3D VIEWPORT */
    .stage-viewport {{
      position: relative; aspect-ratio: 16 / 9; border-radius: 8px; overflow: hidden;
      background: #05070c; border: 1px solid var(--border); user-select: none;
    }}
    .sv-img {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; display: block; pointer-events: none; }}
    .sv-compare {{ position: absolute; inset: 0; }}
    .sv-compare.hidden, .sv-single.hidden {{ display: none; }}
    .sv-after-wrap {{ position: absolute; inset: 0; overflow: hidden; clip-path: inset(0 0 0 50%); }}
    .sv-divider {{
      position: absolute; top: 0; bottom: 0; left: 50%; width: 1px;
      background: rgba(255, 255, 255, 0.82); pointer-events: none; z-index: 6;
    }}
    .sv-handle {{
      position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%);
      width: 34px; height: 34px; border-radius: 50%;
      background: rgba(5, 7, 12, 0.88); border: 1.5px solid rgba(255, 255, 255, 0.88);
      color: #ffffff; display: flex; align-items: center; justify-content: center;
      font-size: 13px; pointer-events: none; z-index: 7; box-shadow: 0 4px 18px rgba(0,0,0,0.7);
    }}
    .sv-range {{
      position: absolute; inset: 0; width: 100%; height: 100%; opacity: 0; cursor: ew-resize; z-index: 9;
    }}
    .sv-tag {{
      position: absolute; top: 14px; z-index: 5; pointer-events: none;
      font-family: 'JetBrains Mono', monospace; font-size: 10.5px; letter-spacing: 0.08em;
      padding: 4px 8px; border-radius: 4px; background: rgba(5, 7, 12, 0.82);
      border: 1px solid rgba(255, 255, 255, 0.14); color: #e2e8f2;
    }}
    .sv-tag.left {{ left: 14px; }}
    .sv-tag.right {{ right: 14px; }}
    .sv-single {{ position: absolute; inset: 0; background: #05070c; cursor: zoom-in; }}

    /* QUIET BORDERLESS ICON CONTROLS BELOW STAGE (ZERO CHIPS!) */
    .stage-ctrls {{
      display: flex; align-items: center; justify-content: space-between; gap: 16px;
      margin-top: 14px; flex-wrap: wrap;
    }}
    .sc-left {{ display: flex; align-items: center; gap: 20px; flex-wrap: wrap; }}
    .sc-btn {{
      display: inline-flex; align-items: center; gap: 6px;
      background: transparent; border: none; color: var(--muted);
      font-family: inherit; font-size: 13px; font-weight: 500; cursor: pointer;
      padding: 4px 0; transition: color 0.14s;
    }}
    .sc-btn:hover {{ color: #e2e8f2; }}
    .sc-btn.active {{ color: #ffffff; font-weight: 600; }}
    .sc-note {{ font-family: 'JetBrains Mono', monospace; font-size: 11px; color: var(--dim); }}

    /* HAIRLINE RIGHT DOSSIER */
    .d-eyebrow {{
      font-family: 'JetBrains Mono', monospace; font-size: 11px; letter-spacing: 0.09em;
      text-transform: uppercase; color: var(--accent); margin-bottom: 10px;
    }}
    .d-eyebrow.pulse {{ color: var(--cyan); }}
    .d-title {{
      font-size: clamp(28px, 3vw, 38px); font-weight: 600; letter-spacing: -0.03em;
      line-height: 1.08; color: #ffffff; margin-bottom: 12px;
    }}
    .d-lead {{ font-size: 15px; line-height: 1.55; color: var(--secondary); margin-bottom: 22px; }}

    /* 3 CRISP METRICS SEPARATED BY HAIRLINES (NO BOXED SAAS CARDS) */
    .d-kpis {{
      display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px;
      padding: 18px 0; border-top: 1px solid var(--border); border-bottom: 1px solid var(--border);
      margin-bottom: 20px;
    }}
    .dk-val {{ font-size: 20px; font-weight: 600; letter-spacing: -0.02em; color: #ffffff; line-height: 1.2; }}
    .dk-lbl {{ font-size: 11.5px; color: var(--muted); margin-top: 4px; }}

    .d-block {{ margin-bottom: 16px; }}
    .d-block h3 {{
      font-family: 'JetBrains Mono', monospace; font-size: 10.5px; letter-spacing: 0.09em;
      text-transform: uppercase; color: var(--dim); margin-bottom: 6px; font-weight: 500;
    }}
    .d-block p {{ font-size: 13.5px; line-height: 1.6; color: var(--secondary); }}

    .d-links {{
      display: flex; align-items: center; gap: 18px; flex-wrap: wrap;
      padding-top: 10px; font-size: 13.5px; font-weight: 500;
    }}
    .d-links a {{ color: var(--secondary); text-decoration: none; transition: color 0.14s; }}
    .d-links a:hover {{ color: #ffffff; }}
    .d-links a.lead {{ color: #ffffff; font-weight: 600; }}

    /* 01-12 OBLIQUE 3D FILMSTRIP SELECTOR */
    .filmstrip {{
      display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 8px;
      margin-top: 28px;
    }}
    @media (max-width: 900px) {{ .filmstrip {{ grid-template-columns: repeat(6, minmax(0, 1fr)); }} }}
    .th-item {{
      position: relative; aspect-ratio: 4 / 3; border-radius: 4px; overflow: hidden;
      border: 1px solid rgba(255, 255, 255, 0.10); background: #05070c;
      cursor: pointer; padding: 0; transition: border-color 0.15s, opacity 0.15s;
      opacity: 0.62;
    }}
    .th-item:hover {{ opacity: 0.92; border-color: rgba(255, 255, 255, 0.30); }}
    .th-item.active {{ opacity: 1; border-color: #ffffff; box-shadow: 0 0 0 1px #ffffff; }}
    .th-item img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
    .th-num {{
      position: absolute; bottom: 4px; left: 6px;
      font-family: 'JetBrains Mono', monospace; font-size: 10px; color: rgba(255,255,255,0.85);
      text-shadow: 0 1px 6px rgba(0,0,0,0.95);
    }}

    /* BORDERLESS ICON TAB BAR FOR FULL 58-CASE ATLAS */
    .atlas-hdr {{ padding: 48px 0 0; border-bottom: 1px solid var(--border); }}
    .atlas-hdr h2 {{ font-size: 26px; font-weight: 600; letter-spacing: -0.025em; color: #ffffff; margin-bottom: 8px; }}
    .atlas-hdr p {{ font-size: 14.5px; color: var(--muted); max-width: 660px; margin-bottom: 22px; }}
    .mh-bar {{ display: flex; justify-content: space-between; align-items: center; gap: 20px; flex-wrap: wrap; }}
    .f-tabs {{ display: flex; align-items: center; gap: 24px; flex-wrap: wrap; }}
    .f-tab {{
      display: inline-flex; align-items: center; gap: 7px;
      padding: 12px 2px 13px; margin-bottom: -1px;
      border: none; border-bottom: 2px solid transparent;
      background: transparent; color: var(--muted);
      font-family: inherit; font-size: 13.5px; font-weight: 500;
      cursor: pointer; transition: color 0.15s, border-color 0.15s;
    }}
    .f-tab svg {{ opacity: 0.68; flex-shrink: 0; }}
    .f-tab .ft-cnt {{ font-family: 'JetBrains Mono', monospace; font-size: 11px; color: var(--dim); }}
    .f-tab:hover {{ color: #e2e8f2; }}
    .f-tab.active {{ color: #ffffff; border-bottom-color: #ffffff; font-weight: 600; }}
    .f-tab.active svg {{ opacity: 1; }}
    .f-tab.active .ft-cnt {{ color: var(--secondary); }}
    .mh-all {{
      display: inline-flex; align-items: center; gap: 6px;
      padding: 10px 0 12px; font-size: 13px; font-weight: 500;
      color: var(--muted); text-decoration: none;
    }}
    .mh-all:hover {{ color: #ffffff; }}

    .atlas-grid {{
      display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 40px 28px;
      padding: 36px 0 48px; border-bottom: 1px solid var(--border);
    }}
    @media (max-width: 860px) {{ .atlas-grid {{ grid-template-columns: 1fr; }} }}
    .atlas-card {{
      content-visibility: auto; contain-intrinsic-size: 360px; display: flex; flex-direction: column; }}
    .atlas-card.hidden {{ display: none; }}
    .b-frame {{
      position: relative; aspect-ratio: 16 / 9; border-radius: 8px; overflow: hidden;
      background: #0a0e16; border: 1px solid var(--border); cursor: zoom-in;
    }}
    .b-frame img {{ width: 100%; height: 100%; object-fit: cover; display: block; transition: transform 0.5s ease; }}
    .b-frame:hover img {{ transform: scale(1.018); }}
    .b-view-toggle {{
      position: absolute; bottom: 10px; left: 10px; z-index: 6;
      display: inline-flex; padding: 2px; border-radius: 6px;
      background: rgba(5, 7, 12, 0.84); backdrop-filter: blur(10px);
      border: 1px solid rgba(255, 255, 255, 0.14);
    }}
    .vt-btn {{
      border: none; background: transparent; color: var(--muted);
      font-family: inherit; font-size: 11px; font-weight: 500;
      padding: 4px 9px; border-radius: 4px; cursor: pointer;
    }}
    .vt-btn.active {{ background: #ffffff; color: #05070c; font-weight: 600; }}
    .ac-meta {{
      display: flex; justify-content: space-between; align-items: center; gap: 10px;
      margin: 12px 0 6px; font-family: 'JetBrains Mono', monospace; font-size: 10.5px;
    }}
    .ac-kicker {{ color: var(--cyan); letter-spacing: 0.06em; }}
    .ac-kicker.watch {{ color: var(--accent); }}
    .ac-ors {{ font-weight: 500; white-space: nowrap; }}
    .ac-ors.crit {{ color: var(--accent); }}
    .ac-ors.elev {{ color: #f59e0b; }}
    .ac-ors.base {{ color: var(--muted); }}
    .ac-title {{ font-size: 19px; font-weight: 600; letter-spacing: -0.02em; color: #ffffff; margin-bottom: 5px; }}
    .ac-sum {{ font-size: 13.5px; line-height: 1.55; color: var(--muted); margin-bottom: 12px; flex: 1; }}
    .ac-foot {{
      display: flex; justify-content: space-between; align-items: center;
      padding-top: 10px; border-top: 1px solid rgba(255, 255, 255, 0.06); font-size: 12px;
    }}
    .ac-coord {{ font-family: 'JetBrains Mono', monospace; font-size: 11px; color: var(--dim); }}
    .ac-links {{ display: flex; gap: 14px; }}
    .ac-links a {{ color: var(--secondary); text-decoration: none; font-weight: 500; }}
    .ac-links a:hover {{ color: #ffffff; }}

    /* LIGHTBOX */
    .lightbox {{
      position: fixed; inset: 0; z-index: 100; background: rgba(2, 4, 8, 0.96);
      backdrop-filter: blur(16px); display: none; flex-direction: column;
      align-items: center; justify-content: center; padding: 28px;
    }}
    .lightbox.open {{ display: flex; }}
    .lightbox img {{ max-width: 92vw; max-height: 78vh; border-radius: 8px; border: 1px solid var(--border-hi); }}
    .lb-foot {{
      margin-top: 16px; width: min(1040px, 92vw);
      display: flex; justify-content: space-between; align-items: center; gap: 20px; flex-wrap: wrap;
    }}
    .lb-title {{ font-size: 17px; font-weight: 600; color: #ffffff; }}
    .lb-cap {{ font-size: 13px; color: var(--muted); margin-top: 2px; }}
    .lb-acts {{ display: flex; gap: 12px; align-items: center; }}
    .lb-acts a, .lb-acts button {{
      background: transparent; border: 1px solid var(--border-hi); color: #ffffff;
      padding: 7px 14px; border-radius: 6px; font-size: 12.5px; text-decoration: none; cursor: pointer;
    }}

    footer {{
      padding: 32px 0 16px; display: flex; justify-content: space-between; align-items: center;
      flex-wrap: wrap; gap: 14px; font-size: 12px; color: var(--dim);
    }}
    footer a {{ color: var(--muted); text-decoration: none; }}
    footer a:hover {{ color: #ffffff; }}

    .maplore-pill {{
      position: fixed; bottom: 18px; left: 20px; z-index: 45;
      display: inline-flex; align-items: center; gap: 6px;
      height: 28px; padding: 0 11px 0 9px; border-radius: 999px;
      background: rgba(9, 12, 18, 0.80); backdrop-filter: blur(16px);
      border: 1px solid rgba(255, 255, 255, 0.11); color: #8b95a5; text-decoration: none;
      font-size: 11px; font-weight: 450; transition: all 0.15s;
    }}
    .maplore-pill svg {{ color: #f05232; flex-shrink: 0; }}
    .maplore-pill strong {{ color: #f5f7fb; font-weight: 600; font-size: 11.5px; }}
    .maplore-pill:hover {{ background: rgba(16, 20, 30, 0.94); border-color: rgba(255, 255, 255, 0.22); color: #d0d7e3; }}
  
    /* === MOBILE IPHONE POLISH (<= 820px) === */
    @media (max-width: 820px) {{
      html, body {{ overflow-x: hidden; max-width: 100vw; }}
      .wrap {{ padding: 72px 14px 80px !important; max-width: 100vw !important; }}
      .grid, .cases-grid, .cards {{ grid-template-columns: 1fr !important; gap: 16px !important; }}
      .tabs, .filters, .filter-row {{ overflow-x: auto; -webkit-overflow-scrolling: touch; flex-wrap: nowrap !important; padding-bottom: 4px; }}
      .search, input[type="search"], input[type="text"] {{ font-size: 16px !important; }}
      img {{ max-width: 100%; height: auto; }}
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
      <a class="tb-lnk" href="/assets/pulse/index.html">Pulse <span class="tb-cnt">103</span></a>
      <a class="tb-lnk active" href="/assets/bulletin/cycle-2026-c01.html">Cases <span class="tb-cnt">58</span></a>
      <a class="tb-lnk" href="/assets/about/index.html">About</a>
    </nav>
    <div class="tb-right">
      <a class="tb-icon" href="https://github.com/maplore/opennisar" target="_blank" rel="noopener" title="OpenNISAR on GitHub"><svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0 1 12 6.844a9.59 9.59 0 0 1 2.504.337c1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.02 10.02 0 0 0 22 12.017C22 6.484 17.522 2 12 2Z"/></svg></a>
      <a class="tb-pill" href="/#explore"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg><span>Places</span><span class="tb-kbd">⌘K</span></a>
    </div>
  </header>

  <main class="wrap">
    <!-- 01 FEATURED STAGE: SPLIT-COMPARE + FLOATING OBLIQUE 3D RELIEF SLABS -->
    <section class="stage-sec">
      <div class="stage-eyebrow">
        <span>01 — SELECTED CORRIDORS · CYCLE 2026-C01</span>
        <a href="/assets/about/index.html#receipt">SHA-256 Forecast Receipt &amp; ORS Methodology ↗</a>
      </div>

      <div class="stage-grid">
        <div>
          <div class="stage-viewport" id="stageViewport">
            <div class="sv-compare" id="svCompare">
              <img class="sv-img" id="svOpt" src="" alt="Optical satellite context" />
              <div class="sv-after-wrap" id="svAfterWrap">
                <img class="sv-img" id="svEd" src="" alt="NISAR editorial 12-day ground shift" />
              </div>
              <span class="sv-tag left">OPTICAL SATELLITE</span>
              <span class="sv-tag right">NISAR 12-DAY SHIFT</span>
              <div class="sv-divider" id="svDivider"></div>
              <div class="sv-handle" id="svHandle">↔</div>
              <input class="sv-range" id="svRange" type="range" min="4" max="96" value="50" aria-label="Compare optical and NISAR radar" />
            </div>
            <div class="sv-single hidden" id="svSingle">
              <img class="sv-img" id="svSingleImg" src="" alt="Oblique 3D terrain slab" />
            </div>
          </div>

          <div class="stage-ctrls">
            <div class="sc-left">
              <button class="sc-btn active" data-smode="compare">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M18 8L22 12L18 16"/><path d="M6 8L2 12L6 16"/><line x1="12" y1="3" x2="12" y2="21"/></svg>
                <span>Compare</span>
              </button>
              <button class="sc-btn" data-smode="oblique">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><polygon points="12 2 22 8.5 12 15 2 8.5 12 2"/><polyline points="2 15.5 12 22 22 15.5"/></svg>
                <span>Oblique 3D</span>
              </button>
              <button class="sc-btn" data-smode="raw">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><line x1="12" y1="3" x2="12" y2="12"/></svg>
                <span>Raw 20 m</span>
              </button>
              <button class="sc-btn" id="btnStageEnlarge">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/></svg>
                <span>Enlarge</span>
              </button>
            </div>
            <span class="sc-note" id="scNote">Drag to compare · CRID P05036</span>
          </div>
        </div>

        <div>
          <div class="d-eyebrow" id="dEyebrow">01 / HIMALAYAN WATCH</div>
          <h1 class="d-title" id="dTitle">South Lhonak Moraine Dam</h1>
          <p class="d-lead" id="dLead"></p>

          <div class="d-kpis">
            <div>
              <div class="dk-val" id="dkShift">1.5 m</div>
              <div class="dk-lbl" id="dkShiftLbl">Observed shift</div>
            </div>
            <div>
              <div class="dk-val" id="dkOrs">91 / 100</div>
              <div class="dk-lbl" id="dkTier">CRITICAL WATCH</div>
            </div>
            <div>
              <div class="dk-val" id="dkPass">Dec 19, 2026</div>
              <div class="dk-lbl" id="dkNext">Next pass Dec 31</div>
            </div>
          </div>

          <div class="d-block">
            <h3>Context</h3>
            <p id="dContext"></p>
          </div>
          <div class="d-block">
            <h3>Ground Truth &amp; Pass Check</h3>
            <p id="dGround"></p>
          </div>

          <div class="d-links">
            <a class="lead" id="dObs" href="#">Inspect in 3D ↗</a>
            <a id="dCog" href="#" download>GeoTIFF ↓</a>
            <a id="dStac" href="#" target="_blank" rel="noopener">STAC 1.0.0 ↗</a>
            <a href="/assets/about/index.html#scoring">ORS Scoring ↗</a>
          </div>
        </div>
      </div>

      <div class="filmstrip" id="filmstrip">
        {thumbs_html}
      </div>
    </section>

    <!-- 02 FULL 58-CASE EDITORIAL RADAR ATLAS -->
    <section class="atlas-hdr">
      <h2>All {total_cases} Editorial Cases</h2>
      <p>Every Himalayan corridor, Indian landmark, and global basin rendered in desaturated context cartography with its locked pre-pass OpenNISAR Risk Score (ORS).</p>
      <div class="mh-bar">
        <div class="f-tabs" id="filterTabs" role="tablist">
          <button class="f-tab active" data-filter="all" role="tab">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>
            <span>All</span><span class="ft-cnt">{total_cases}</span>
          </button>
          <button class="f-tab" data-filter="briefs" role="tab">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/></svg>
            <span>Briefs</span><span class="ft-cnt">12</span>
          </button>
          <button class="f-tab" data-filter="watch" role="tab">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="m8 3 4 8 5-5 5 15H2L8 3z"/></svg>
            <span>Himalayas</span><span class="ft-cnt">{watch_count}</span>
          </button>
          <button class="f-tab" data-filter="india" role="tab">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/></svg>
            <span>India</span><span class="ft-cnt">{india_count}</span>
          </button>
          <button class="f-tab" data-filter="global" role="tab">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/></svg>
            <span>Global</span><span class="ft-cnt">{global_count}</span>
          </button>
        </div>
        <a class="mh-all" href="/#explore">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>
          <span>All 103 places ↗</span>
        </a>
      </div>
    </section>

    <section class="atlas-grid" id="atlasGrid">
      {''.join(atlas_cards)}
    </section>

    <footer>
      <span>Data &amp; GeoTIFFs under CC BY 4.0 · OpenNISAR Core under Apache-2.0</span>
      <span><a href="/assets/about/index.html#receipt">SHA-256 Forecast Receipt</a> · <a href="/assets/stac/catalog.json">STAC 1.0.0</a></span>
    </footer>
  </main>

  <div class="lightbox" id="lightbox" onclick="if(event.target===this) closeLightbox()">
    <img id="lbImg" src="" alt="" />
    <div class="lb-foot">
      <div>
        <div class="lb-title" id="lbTitle"></div>
        <div class="lb-cap" id="lbCap"></div>
      </div>
      <div class="lb-acts">
        <a id="lbObs" href="#">Inspect in 3D ↗</a>
        <a id="lbCog" href="#" download>GeoTIFF ↓</a>
        <button onclick="closeLightbox()">Close</button>
      </div>
    </div>
  </div>

  <footer class="foot-dock" aria-label="OpenNISAR Cases status bar">
    <div class="fd-left">
      <a class="fd-maplore" href="https://maplore.in" target="_blank" rel="noopener" aria-label="Powered by Maplore">
        <img src="/assets/maplore-mark.svg" width="13" height="15" alt="" aria-hidden="true" style="display:block;flex-shrink:0;" />
        <span>Powered by <strong>Maplore</strong></span>
      </a>
      <span class="fd-title">Cases</span>
      <span class="fd-meta">Cycle 2026-C01 · 12 featured briefs · 58 verified scenes</span>
    </div>
    <div class="fd-right">
      <a class="fd-lnk" href="/#watch">Himalayan Watch</a>
      <a class="fd-lnk" href="/assets/pulse/index.html">Pulse Index</a>
      <a class="fd-lnk" href="https://maplore.in/ground-check/" target="_blank" rel="noopener">Ground Check ↗</a>
      <span class="fd-sep"></span>
      <a class="fd-lnk" href="/assets/stac/catalog.json" target="_blank" rel="noopener">STAC 1.0.0 ↗</a>
    </div>
  </footer>

  <script>
    const FEATURED = {json.dumps(featured_data, ensure_ascii=False)};
    let curIdx = 0;
    let curMode = 'compare';

    function setSlider(pct) {{
      document.getElementById('svAfterWrap').style.clipPath = `inset(0 0 0 ${{pct}}%)`;
      document.getElementById('svDivider').style.left = `${{pct}}%`;
      document.getElementById('svHandle').style.left = `${{pct}}%`;
    }}
    document.getElementById('svRange').addEventListener('input', (e) => setSlider(e.target.value));

    function setStageMode(mode) {{
      curMode = mode;
      const d = FEATURED[curIdx];
      document.querySelectorAll('.sc-btn[data-smode]').forEach(b => b.classList.toggle('active', b.dataset.smode === mode));
      const cmp = document.getElementById('svCompare');
      const sng = document.getElementById('svSingle');
      const note = document.getElementById('scNote');
      if (mode === 'compare') {{
        cmp.classList.remove('hidden'); sng.classList.add('hidden');
        note.textContent = `Drag to compare · ${{d.coord}} · CRID ${{d.crid}}`;
      }} else {{
        cmp.classList.add('hidden'); sng.classList.remove('hidden');
        document.getElementById('svSingleImg').src = mode === 'oblique' ? d.oblique : d.raw;
        note.textContent = mode === 'oblique' ? `Heights exaggerated · AWS Terrarium DEM + NISAR shift` : `20 m NASA JPL Dual-Pol backscatter · CRID ${{d.crid}}`;
      }}
    }}

    function loadFeatured(idx) {{
      curIdx = (idx + FEATURED.length) % FEATURED.length;
      const d = FEATURED[curIdx];
      document.querySelectorAll('.th-item').forEach((el, i) => el.classList.toggle('active', i === curIdx));
      document.getElementById('svOpt').src = d.opt;
      document.getElementById('svEd').src = d.ed;
      const ey = document.getElementById('dEyebrow');
      ey.textContent = `${{d.num}} / ${{d.asset_class.toUpperCase()}} · ${{d.region.toUpperCase()}}`;
      ey.className = 'd-eyebrow' + (d.group === 'watch' ? '' : ' pulse');
      document.getElementById('dTitle').textContent = d.title;
      document.getElementById('dLead').textContent = d.headline;
      document.getElementById('dkShift').textContent = d.hero_stat;
      document.getElementById('dkShiftLbl').textContent = `${{d.hero_label}} · ${{d.parametric_tier}}`;
      const orsEl = document.getElementById('dkOrs');
      orsEl.textContent = `${{d.ors_score}} / 100`;
      orsEl.style.color = d.ors_score >= 80 ? '#f05232' : (d.ors_score >= 62 ? '#f59e0b' : '#38a8f8');
      document.getElementById('dkTier').textContent = `ORS · ${{d.risk_tier}}`;
      document.getElementById('dkPass').textContent = d.span_stat;
      document.getElementById('dkNext').textContent = `Target pass ${{d.next_pass}}`;
      document.getElementById('dContext').textContent = d.context;
      document.getElementById('dGround').textContent = d.ground_truth;
      document.getElementById('dObs').href = d.obs;
      document.getElementById('dCog').href = d.cog;
      document.getElementById('dStac').href = d.stac;
      setStageMode(curMode);
    }}

    document.querySelectorAll('.sc-btn[data-smode]').forEach(b => b.addEventListener('click', () => setStageMode(b.dataset.smode)));
    document.querySelectorAll('.th-item').forEach(b => b.addEventListener('click', () => loadFeatured(Number(b.dataset.idx))));

    function openLightbox(src, title, cap, obs, cog) {{
      document.getElementById('lbImg').src = src;
      document.getElementById('lbTitle').textContent = title;
      document.getElementById('lbCap').textContent = cap;
      document.getElementById('lbObs').href = obs;
      document.getElementById('lbCog').href = cog;
      document.getElementById('lightbox').classList.add('open');
    }}
    function closeLightbox() {{ document.getElementById('lightbox').classList.remove('open'); }}

    document.getElementById('btnStageEnlarge').addEventListener('click', () => {{
      const d = FEATURED[curIdx];
      const src = curMode === 'oblique' ? d.oblique : (curMode === 'raw' ? d.raw : d.ed);
      openLightbox(src, d.title, d.headline, d.obs, d.cog);
    }});
    document.getElementById('svSingle').addEventListener('click', () => document.getElementById('btnStageEnlarge').click());

    document.querySelectorAll('.f-tab').forEach(btn => {{
      btn.addEventListener('click', () => {{
        const f = btn.dataset.filter;
        document.querySelectorAll('.f-tab').forEach(b => b.classList.toggle('active', b === btn));
        document.querySelectorAll('.atlas-card').forEach(el => {{
          const tags = (el.dataset.tags || '').split(' ');
          el.classList.toggle('hidden', !tags.includes(f));
        }});
      }});
    }});

    document.querySelectorAll('.b-frame').forEach(frame => {{
      const img = frame.querySelector('img');
      frame.querySelectorAll('.vt-btn').forEach(btn => {{
        btn.addEventListener('click', () => {{
          frame.querySelectorAll('.vt-btn').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          img.src = btn.dataset.view === 'raw' ? frame.dataset.raw : frame.dataset.ed;
        }});
      }});
      frame.addEventListener('click', () => openLightbox(img.src, frame.dataset.title, frame.dataset.caption, frame.dataset.obs, frame.dataset.cog));
    }});

    window.addEventListener('keydown', e => {{
      if (e.key === 'Escape') closeLightbox();
    }});

    loadFeatured(0);
    setSlider(50);
  </script>
</body>
</html>
"""
    for p in OUT_PATHS:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(page)
        print(f"WROTE {p} ({len(page)//1024} KB, total={total_cases})")

if __name__ == "__main__":
    main()
