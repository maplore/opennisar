#!/usr/bin/env python3
"""
OpenNISAR Pre-Release Automated Regression & Accuracy Gate (tests/test_release_gate.py).
Run before every engine release and after every NASA/ISRO NISAR processor CRID update!
Usage:
    API_BASE=https://api.opennisar.org python3 tests/test_release_gate.py tests/benchmark_catalog_b1_b2.json
"""
import concurrent.futures
import json
import os
import sys
import time
import httpx

BASE = os.environ.get("API_BASE", "https://api.opennisar.org")
CATALOG = sys.argv[1] if len(sys.argv) > 1 else "tests/benchmark_catalog_b1_b2.json"
MAX_WORKERS = int(os.environ.get("WORKERS", "4"))


def run_job(payload: dict) -> dict:
    with httpx.Client(timeout=30.0) as c:
        r = c.post(f"{BASE}/api/v2/analyses", json=payload)
        if r.status_code not in (200, 202):
            return {"error": f"HTTP {r.status_code}: {r.text[:200]}"}
        data = r.json()
        jid = data.get("job_id")
        for _ in range(160):
            if data.get("status") in ("completed", "refused", "failed"):
                break
            time.sleep(3.0)
            rr = c.get(f"{BASE}/api/v2/analyses/{jid}")
            if rr.status_code == 200:
                data = rr.json()
        return data


def check_regression(item_id: str, r: dict) -> tuple[bool, str]:
    m = r.get("metric") or {}
    hl = m.get("headline_value")
    fs = r.get("finding_status")
    tl = r.get("trust_label")
    conf = r.get("confidence")
    dg = r.get("dual_geometry_asc_desc") or {}
    ws = (r.get("window") or {}).get("start", "")

    if item_id == "reg_quetta":
        pk = m.get("peak_h3_7_cell") or {}
        ok = (fs == "movement_detected" and bool(pk.get("dual_track_supported")) and hl is not None and -160 <= hl <= -40)
        return ok, f"hl={hl}, dual_supported={pk.get('dual_track_supported')}, cell={pk.get('h3_index')}"
    if item_id == "reg_jakarta":
        has_note = bool(r.get("reviewed_comparison_note"))
        ok = (tl == "AUTOMATIC" and fs == "movement_detected" and hl is not None and hl < -30 and has_note)
        return ok, f"hl={hl}, tracks={len(r.get('tracks',[]))}, reviewed_note={has_note}"
    if item_id == "reg_konya":
        pk = m.get("peak_h3_7_cell") or {}
        ok = (hl is None and fs == "cant_tell_single_track_cropland" and pk.get("headline_eligible") is False)
        return ok, f"hl={hl}, fs={fs}, conf={conf}, pke={pk.get('headline_eligible')}, crop={((r.get('land_cover') or {}).get('cropland_pct'))}%"
    if item_id == "reg_kilauea":
        ok = (hl is None and ws >= "2026-06-17")
        return ok, f"hl={hl}, fs={fs}, ws={ws}, ag={dg.get('agreement_status')}"
    if item_id in ("reg_bangkok", "reg_lagos"):
        ag = dg.get("agreement_status")
        ok = (ag != "agree") if (dg and abs((dg.get("ascending_typical_mm_yr") or 0) - (dg.get("descending_typical_mm_yr") or 0)) > 35) else True
        return ok, f"hl={hl}, fs={fs}, ag={ag}, note={str(dg.get('disagreement_note',''))[:60]}"
    if item_id == "reg_semarang":
        pk = m.get("peak_h3_7_cell") or {}
        local_ok = (dg.get("agreement_status") != "conflict") or (fs == "local_movement_in_conflicting_area" and conf == "low")
        ok = (hl is None) or (pk.get("center_in_bbox") is True and (pk.get("valid_px") or 0) >= 120 and local_ok)
        return ok, f"hl={hl}, fs={fs}, conf={conf}, ag={dg.get('agreement_status')}, valid_px={pk.get('valid_px')}"
    if item_id == "reg_santorini":
        ok = (tl == "AUTOMATIC" and conf == "low") or (tl == "INCONCLUSIVE" and r.get("error_code") == "QUALITY_GATE_REFUSAL")
        return ok, f"tl={tl}, conf={conf}, fs={fs}, pairs_used={(r.get('provenance') or {}).get('pairs_used')}"
    if item_id == "reg_grindavik":
        pk = m.get("peak_h3_7_cell") or {}
        elig_ok = (hl is not None) or (pk.get("headline_eligible") is False)
        ok = ((tl == "AUTOMATIC") or (r.get("error_code") == "PROCESSING_ERROR")) and elig_ok
        return ok, f"tl={tl}, fs={fs}, hl={hl}, pke={pk.get('headline_eligible')}, err={r.get('error_code')}"
    if item_id == "reg_aletsch":
        ok = (m.get("units") == "m" and (r.get("provenance") or {}).get("product") == "GOFF" and hl is not None and hl > 1.0)
        return ok, f"product={(r.get('provenance') or {}).get('product')}, hl={hl} {m.get('units')}"
    if item_id in ("reg_yellowstone", "reg_celaya", "reg_rafsanjan"):
        ok = (ws >= "2026-06-17") if item_id == "reg_celaya" else True
        return ok, f"tl={tl}, fs={fs}, hl={hl}, ws={ws}"
    return True, f"tl={tl}, fs={fs}, hl={hl}"


def main():
    with open(CATALOG) as f:
        cat = json.load(f)

    reg_fails = 0
    print(f"Running OpenNISAR Pre-Release Gate against {BASE}...", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {
            ex.submit(run_job, {
                "lat": it["lat"], "lon": it["lon"], "radius_km": it["radius_km"],
                "layer": it.get("layer", "displacement"),
                "date_start": it.get("date_start", "2026-06-17"),
                "date_end": it.get("date_end", "2026-12-26"),
            }): it
            for it in cat["regression"]
        }
        for fut in concurrent.futures.as_completed(futs):
            it = futs[fut]
            res = fut.result()
            ok, msg = check_regression(it["id"], res)
            if not ok:
                reg_fails += 1
            print(f"  [{'PASS' if ok else 'FAIL'}] {it['id']:16s} ({res.get('job_id','-'):16s}) {msg}", flush=True)

    # Check stable controls false-alarm rate
    fa = 0
    tot_ctrl = len(cat["b2_stable"])
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {
            ex.submit(run_job, {"lat": it["lat"], "lon": it["lon"], "radius_km": it["radius_km"], "layer": "displacement", "date_start": "2026-06-17", "date_end": "2026-12-26"}): it
            for it in cat["b2_stable"]
        }
        for fut in concurrent.futures.as_completed(futs):
            it = futs[fut]
            res = fut.result()
            m = res.get("metric") or {}
            is_fa = (res.get("trust_label") == "AUTOMATIC" and res.get("finding_status") in ("movement_detected", "local_movement_in_conflicting_area") and m.get("headline_value") is not None)
            if is_fa:
                fa += 1
            print(f"  [{'FA!!' if is_fa else 'CTRL'}] {it['id']:16s} ({res.get('job_id','-'):16s}) {res.get('trust_label')} {res.get('finding_status')} hl={m.get('headline_value')}", flush=True)

    print(f"\nGATE SUMMARY: regression_failures={reg_fails}/{len(cat['regression'])}, stable_false_alarms={fa}/{tot_ctrl} ({100.0*fa/max(tot_ctrl,1):.1f}%)")
    sys.exit(1 if (reg_fails > 0 or fa > 0) else 0)


if __name__ == "__main__":
    main()
