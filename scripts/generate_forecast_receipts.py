#!/usr/bin/env python3
"""
Compute the deterministic 4-factor OpenNISAR Risk Score (ORS, 0-100) for all 101
monitored corridors and lock immutable pre-pass Forecast Receipts:
  - /srv/studio-nisar/assets/receipts/forecast-cycle-2026-c01.json
  - /srv/studio-nisar/assets/receipts/forecast-cycle-2026-c01.csv
  - /srv/studio-nisar/assets/receipts/receipt_manifest.json (with exact SHA-256 digests)

Scoring Formula (ORS = S_mag + S_trend + S_geo + S_exp, max 100):
  1. S_mag   (0-35): Observed 12-day displacement / velocity magnitude
  2. S_trend (0-25): Spatial anomaly concentration (px_ge_5m / valid_px) + multi-pass persistence
  3. S_geo   (0-20): Geomorphic / hazard class susceptibility
  4. S_exp   (0-20): Historical failure precedent & downstream infrastructure exposure
"""
import csv, hashlib, json, os, re
from datetime import datetime, timedelta, timezone

CATALOG_PATH = "/srv/studio-nisar/assets/layers/catalog.json"
OUT_DIR = "/srv/studio-nisar/assets/receipts"
os.makedirs(OUT_DIR, exist_ok=True)

# Documented historical precedent & high-exposure corridors (S_exp boost)
HIGH_EXPOSURE = {
    "south_lhonak": (20, "Oct 2023 GLOF breach; Teesta valley hydro & bridges downstream"),
    "chungthang_teesta": (19, "Oct 2023 Teesta-III dam destruction; confluence town reconstruction"),
    "joshimath_badrinath": (19, "Jan 2023 ward-scale structural cracking; NH-7 strategic corridor"),
    "kinnaur_nigulsari": (18, "Aug 2021 fatal rockslide (28 dead); sole NH-5 lifeline"),
    "bhote_koshi": (18, "Post-2015 recurring highway & hydro gorge failures"),
    "campi_flegrei_vel48": (20, ">1.3 m bradyseismic uplift since 2005; 500k+ urban population"),
    "mexico_city_vel48": (19, "15-30 cm/yr aquifer subsidence; metro, water mains & AICM"),
    "jakarta_north": (18, "5-15 cm/yr coastal subsidence below mean high tide; sea wall"),
    "chorabari_kedarnath": (18, "June 2013 Mandakini GLOF disaster; high-volume pilgrim corridor"),
    "imja_tsho": (17, "Ice-cored 5,010 m terminal moraine above Khumbu settlements"),
    "tsho_rolpa": (17, "High-volume proglacial lake above Rolwaling & Tama Koshi"),
    "delhi_20m_coh": (16, "Localized urban aquifer bowls & Yamuna bridge approaches"),
    "mumbai_coast": (16, "Reclaimed coastal infrastructure under compound monsoon/tide load"),
    "venice_lagoon": (16, "Historic lagoon core & MOSE tidal barrier subsidence sensitivity"),
    "tapovan_vishnugad": (17, "Feb 2021 Chamoli rock-ice avalanche corridor; hydro infrastructure"),
    "ramban_nh44": (16, "Chronic NH-44 highway closures linking Jammu & Kashmir"),
    "kilauea_hawaii": (15, "Active summit caldera & East Rift volcanic deformation"),
    "mount_etna": (15, "Active flank sliding & volcanic inflation above Catania"),
    "san_andreas_parkfield": (15, "Active strike-slip fault creep benchmark segment"),
    "tehran_basin": (17, "Rapid metropolitan basin aquifer subsidence"),
    "mekong_delta": (16, "Low-lying delta compaction & saline intrusion exposure"),
}

GEO_WEIGHTS = {
    "Glacial Lakes": 19,
    "Landslide Corridors": 18,
    "Volcanoes": 18,
    "Glaciers": 16,
    "Tectonics": 16,
    "Subsidence": 15,
    "Coasts": 13,
    "Megacities": 12,
    "Forests": 10,
    "India Icons": 7,
    "Coastal Engineering": 8,
    "Surface Mining": 9,
    "Maritime Corridor": 7,
    "Coastal Strait": 7,
    "Desert Agriculture": 6,
    "Megacity": 10,
}

def parse_mag_score(sc):
    hs = (sc.get("hero_stat") or "").strip()
    is_watch = sc.get("product") == "Watch"
    m = re.search(r"([0-9]+(?:\.[0-9]+)?)", hs)
    val = float(m.group(1)) if m else 0.0
    if "cm/yr" in hs:
        return min(35, int(round(14 + min(val, 20.0) * 1.05)))
    if "cm" in hs:
        return min(35, int(round(12 + min(val, 3.0) * 7.2)))
    if hs == "20 m":
        # Structural backscatter icon (no interferometric shift rate yet)
        return 8
    if "High relief" in hs:
        return 24
    if "m" in hs and is_watch:
        return min(35, int(round(12 + min(val, 2.0) * 11.5)))
    if "m" in hs:
        return min(35, int(round(16 + min(val, 4.0) * 4.5)))
    return 14

def parse_trend_score(sc):
    px = sc.get("px_ge_5m") or 0
    valid = sc.get("valid_px") or 1
    ratio = min(1.0, px / max(1, valid))
    passes = len(sc.get("passes") or [])
    base = 6 if (sc.get("hero_stat") == "20 m") else 11
    conc = int(round(min(10.0, ratio * 45.0)))
    persist = min(6, passes * 2)
    return min(25, base + conc + persist)

def tier_for(score):
    if score >= 80:
        return "CRITICAL WATCH"
    if score >= 62:
        return "ELEVATED"
    if score >= 42:
        return "ADVISORY"
    return "BASELINE"

def next_pass_window(span_stat):
    try:
        dt = datetime.strptime(span_stat.strip(), "%b %d, %Y")
        nxt = dt + timedelta(days=12)
        return nxt.strftime("%Y-%m-%d")
    except Exception:
        return "2026-12-31"

def main():
    cat = json.load(open(CATALOG_PATH))
    issued_utc = "2026-12-22T09:00:00Z"
    records = []
    for sc in cat["scenes"]:
        sid = sc["id"]
        s_mag = parse_mag_score(sc)
        s_trend = parse_trend_score(sc)
        s_geo = GEO_WEIGHTS.get(sc.get("category") or "", 12)
        if sid in HIGH_EXPOSURE:
            s_exp, rationale = HIGH_EXPOSURE[sid]
        elif sc.get("product") == "Watch":
            s_exp = 13
            rationale = "Active Himalayan valley corridor with downstream settlements or road links"
        elif sc.get("hero_stat") == "20 m":
            s_exp = 6
            rationale = "Structural 20 m L-band calibration & landmark monitoring site"
        else:
            s_exp = 11
            rationale = "Regional basin deformation & infrastructure baseline"

        ors = min(100, s_mag + s_trend + s_geo + s_exp)
        tier = tier_for(ors)
        records.append({
            "site_id": sid,
            "title": sc["title"],
            "region": sc["region"],
            "program": "Himalayan Watch" if sc["product"] == "Watch" else "Earth Pulse",
            "category": sc.get("category") or "",
            "lat": round(sc["lat"], 4),
            "lon": round(sc["lon"], 4),
            "latest_pass": sc.get("span_stat") or "Dec 2026",
            "forecast_target_pass": next_pass_window(sc.get("span_stat") or ""),
            "observed_signal": sc.get("hero_stat") or "—",
            "crid": sc.get("crid") or "P05036",
            "ors_score": ors,
            "risk_tier": tier,
            "s_mag_35": s_mag,
            "s_trend_25": s_trend,
            "s_geo_20": s_geo,
            "s_exp_20": s_exp,
            "exposure_rationale": rationale,
        })

    records.sort(key=lambda r: (-r["ors_score"], r["site_id"]))

    payload = {
        "schema": "opennisar.forecast_receipt.v1",
        "cycle": "2026-C01",
        "issued_utc": issued_utc,
        "methodology": "ORS (0-100) = S_mag(0-35) + S_trend(0-25) + S_geo(0-20) + S_exp(0-20)",
        "caveat": "Pre-pass forecast risk score issued before the next 12-day NASA-ISRO NISAR acquisition. Flags candidate deformation priority for field/institutional verification; not a deterministic disaster prediction.",
        "total_sites": len(records),
        "tier_counts": {
            "CRITICAL WATCH": sum(1 for r in records if r["risk_tier"] == "CRITICAL WATCH"),
            "ELEVATED": sum(1 for r in records if r["risk_tier"] == "ELEVATED"),
            "ADVISORY": sum(1 for r in records if r["risk_tier"] == "ADVISORY"),
            "BASELINE": sum(1 for r in records if r["risk_tier"] == "BASELINE"),
        },
        "predictions": records,
    }

    json_path = os.path.join(OUT_DIR, "forecast-cycle-2026-c01.json")
    csv_path = os.path.join(OUT_DIR, "forecast-cycle-2026-c01.csv")

    json_bytes = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    with open(json_path, "wb") as f:
        f.write(json_bytes)

    fields = [
        "site_id", "title", "region", "program", "category", "lat", "lon",
        "latest_pass", "forecast_target_pass", "observed_signal", "crid",
        "ors_score", "risk_tier", "s_mag_35", "s_trend_25", "s_geo_20", "s_exp_20",
        "exposure_rationale",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in records:
            w.writerow(r)
    csv_bytes = open(csv_path, "rb").read()

    json_sha = hashlib.sha256(json_bytes).hexdigest()
    csv_sha = hashlib.sha256(csv_bytes).hexdigest()

    manifest = {
        "cycle": "2026-C01",
        "issued_utc": issued_utc,
        "total_sites": len(records),
        "tier_counts": payload["tier_counts"],
        "files": {
            "json": {"url": "/assets/receipts/forecast-cycle-2026-c01.json", "bytes": len(json_bytes), "sha256": json_sha},
            "csv": {"url": "/assets/receipts/forecast-cycle-2026-c01.csv", "bytes": len(csv_bytes), "sha256": csv_sha},
        },
        "top_10": records[:10],
    }
    with open(os.path.join(OUT_DIR, "receipt_manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)

    print("JSON SHA-256:", json_sha, f"({len(json_bytes)} B)")
    print("CSV  SHA-256:", csv_sha, f"({len(csv_bytes)} B)")
    print("TIERS:", payload["tier_counts"])
    print("TOP 8:")
    for r in records[:8]:
        print(f"  {r['ors_score']:3d} [{r['risk_tier']:14s}] {r['title']} ({r['s_mag_35']}+{r['s_trend_25']}+{r['s_geo_20']}+{r['s_exp_20']}) -> next {r['forecast_target_pass']}")

if __name__ == "__main__":
    main()
