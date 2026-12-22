#!/usr/bin/env python3
"""
OpenNISAR / Maplore — Immutable PostGIS Time-Series & Receipt Ledger Ingestor
Appends every 12-day NISAR corridor observation + ORS-AR6 parametric score +
SHA-256 receipt digest into studio-nisar-db (corridor_timeseries & receipt_ledger).
Idempotent via UNIQUE (site_id, cycle_id, granule_id) so historical passes are never lost.
"""
import hashlib
import json
import pathlib
import subprocess
import sys

ASSETS = pathlib.Path("/srv/studio-nisar/assets")
RECEIPT_JSON = ASSETS / "receipts" / "forecast-cycle-2026-c01.json"
RECEIPT_CSV = ASSETS / "receipts" / "forecast-cycle-2026-c01.csv"
CATALOG_JSON = ASSETS / "layers" / "catalog.json"
HISTORY_DIR = ASSETS / "history"


def sql_str(val):
    if val is None:
        return "NULL"
    return "'" + str(val).replace("'", "''") + "'"


def main():
    if not RECEIPT_JSON.exists() or not CATALOG_JSON.exists():
        print("ERROR: Missing forecast receipt or catalog.json", file=sys.stderr)
        sys.exit(1)

    raw_bytes = RECEIPT_JSON.read_bytes()
    receipt_sha = hashlib.sha256(raw_bytes).hexdigest()
    fc = json.loads(raw_bytes.decode("utf-8"))
    cat = json.loads(CATALOG_JSON.read_text(encoding="utf-8"))
    scenes_by_id = {s["id"]: s for s in cat.get("scenes", [])}

    cycle_id = fc.get("cycle_id", "2026-C01")
    preds = fc.get("predictions", [])
    india_scores = [p["ors_score"] for p in preds if (6.0 <= float(p.get("lat", 0)) <= 37.5 and 68.0 <= float(p.get("lon", 0)) <= 97.5) or "india" in str(p.get("region", "")).lower()]
    india_comp = round(sum(india_scores) / max(1, len(india_scores)), 2)
    crit_cnt = sum(1 for p in preds if p.get("ors_score", 0) >= 80)

    sql_lines = ["BEGIN;"]

    # 1. Record locked SHA-256 receipt in receipt_ledger
    sql_lines.append(
        f"INSERT INTO receipt_ledger (receipt_sha256, cycle_id, corridor_count, india_composite, critical_count, json_path, csv_path) "
        f"VALUES ({sql_str(receipt_sha)}, {sql_str(cycle_id)}, {len(preds)}, {india_comp}, {crit_cnt}, "
        f"{sql_str('/assets/receipts/forecast-cycle-2026-c01.json')}, {sql_str('/assets/receipts/forecast-cycle-2026-c01.csv')}) "
        f"ON CONFLICT (receipt_sha256) DO UPDATE SET india_composite = EXCLUDED.india_composite, critical_count = EXCLUDED.critical_count;"
    )

    # 2. Append current cycle observations for all 101 corridors
    for p in preds:
        sid = p["site_id"]
        sc = scenes_by_id.get(sid, {})
        lat = float(p.get("lat", sc.get("lat", 0.0)))
        lon = float(p.get("lon", sc.get("lon", 0.0)))
        pass_date = p.get("latest_pass", sc.get("span_stat", "2026-12-19"))
        granule_id = sc.get("granule_id") or f"{sid}_{cycle_id}_{pass_date.replace(' ', '_')}"
        sql_lines.append(
            f"INSERT INTO corridor_timeseries "
            f"(site_id, cycle_id, pass_date, granule_id, geom, region, asset_class, observed_signal, "
            f"ors_score, risk_tier, ipcc_h, ipcc_e, ipcc_v, parametric_tier, parametric_payout, "
            f"mc_expected_loss_pct, mc_attach_prob, receipt_sha256) "
            f"VALUES ({sql_str(sid)}, {sql_str(cycle_id)}, {sql_str(pass_date)}, {sql_str(granule_id)}, "
            f"ST_SetSRID(ST_MakePoint({lon}, {lat}), 4326), "
            f"{sql_str(p.get('region', sc.get('region', '')))}, {sql_str(p.get('asset_class', ''))}, "
            f"{sql_str(p.get('observed_signal', sc.get('hero_stat', '')))}, "
            f"{int(p['ors_score'])}, {sql_str(p['risk_tier'])}, "
            f"{float(p['ipcc_hazard']):.4f}, {float(p['ipcc_exposure']):.4f}, {float(p['ipcc_vulnerability']):.4f}, "
            f"{int(p['parametric_tier'])}, {sql_str(p['parametric_payout'])}, "
            f"{float(p['mc_expected_loss_pct']):.3f}, {float(p['mc_attach_prob']):.4f}, {sql_str(receipt_sha)}) "
            f"ON CONFLICT (site_id, cycle_id, granule_id) DO NOTHING;"
        )

        # 3. Also backfill any prior archived passes from /assets/history/<sid>.json
        hist_file = HISTORY_DIR / f"{sid}.json"
        if hist_file.exists():
            try:
                hist = json.loads(hist_file.read_text(encoding="utf-8"))
                passes = hist.get("passes", []) if isinstance(hist, dict) else (hist if isinstance(hist, list) else [])
                for idx, hp in enumerate(passes):
                    hdate = str(hp.get("date") or hp.get("pass_utc") or hp.get("acquired") or f"hist-{idx}")
                    hgran = str(hp.get("granule_id") or hp.get("granule") or f"{sid}_hist_{hdate}")
                    hcycle = str(hp.get("cycle_id") or "HIST")
                    hsig = str(hp.get("observed_signal") or hp.get("hero_stat") or p.get("observed_signal", ""))
                    sql_lines.append(
                        f"INSERT INTO corridor_timeseries "
                        f"(site_id, cycle_id, pass_date, granule_id, geom, region, asset_class, observed_signal, "
                        f"ors_score, risk_tier, ipcc_h, ipcc_e, ipcc_v, parametric_tier, parametric_payout, "
                        f"mc_expected_loss_pct, mc_attach_prob, receipt_sha256) "
                        f"VALUES ({sql_str(sid)}, {sql_str(hcycle)}, {sql_str(hdate)}, {sql_str(hgran)}, "
                        f"ST_SetSRID(ST_MakePoint({lon}, {lat}), 4326), "
                        f"{sql_str(p.get('region', ''))}, {sql_str(p.get('asset_class', ''))}, {sql_str(hsig)}, "
                        f"{int(p['ors_score'])}, {sql_str(p['risk_tier'])}, "
                        f"{float(p['ipcc_hazard']):.4f}, {float(p['ipcc_exposure']):.4f}, {float(p['ipcc_vulnerability']):.4f}, "
                        f"{int(p['parametric_tier'])}, {sql_str(p['parametric_payout'])}, "
                        f"{float(p['mc_expected_loss_pct']):.3f}, {float(p['mc_attach_prob']):.4f}, {sql_str(receipt_sha)}) "
                        f"ON CONFLICT (site_id, cycle_id, granule_id) DO NOTHING;"
                    )
            except Exception:
                pass

    sql_lines.append("COMMIT;")
    sql_lines.append(
        "SELECT count(*) AS total_rows, count(DISTINCT site_id) AS unique_corridors, "
        "count(DISTINCT cycle_id) AS cycles FROM corridor_timeseries;"
    )
    sql_lines.append("SELECT count(*) AS locked_receipts FROM receipt_ledger;")

    proc = subprocess.run(
        ["docker", "exec", "-i", "studio-nisar-db", "psql", "-U", "opennisar", "-d", "opennisar", "-v", "ON_ERROR_STOP=1"],
        input="\n".join(sql_lines),
        text=True,
        capture_output=True,
    )
    if proc.returncode != 0:
        print(proc.stderr, file=sys.stderr)
        sys.exit(proc.returncode)

    print(f"[ingest_timeseries_ledger] Receipt SHA-256: {receipt_sha[:16]}... ({len(preds)} corridors)")
    for line in proc.stdout.splitlines():
        if any(k in line for k in ("total_rows", "locked_receipts", "|")) and not line.strip().startswith("INSERT"):
            print(" ", line)


if __name__ == "__main__":
    main()
