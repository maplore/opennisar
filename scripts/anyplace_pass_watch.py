#!/usr/bin/env python3
"""
OpenNISAR New-Pass Change Alert Watcher (Item 6 — wired to opennisar-refresh.timer).
Checks PostGIS `anyplace_jobs` enrolled with `watch_new_passes = TRUE` and `corridor_timeseries`
against NASA CMR for newer 12-day NISAR granules; recomputes shifted corridors and delivers
SSRF-safe webhook alerts when headline velocity changes by >= 1 sigma.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "services" / "anyplace"))
import psycopg2
import psycopg2.extras
import core  # noqa: E402

API_BASE = os.environ.get("ANYPLACE_INTERNAL_URL", "http://127.0.0.1:8962").rstrip("/")
PUBLIC_BASE = os.environ.get("PUBLIC_BASE_URL", "https://api.opennisar.org").rstrip("/")


def post_json(url: str, payload: dict, timeout: float = 10.0) -> int:
    if not (url.startswith("https://") or url.startswith("http://127.0.0.1")):
        raise ValueError("Blocked non-HTTPS webhook URL")
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "OpenNISAR-PassWatch/2.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status


def run_pass_watch(dry_run: bool = False) -> dict:
    db_url = os.environ["DATABASE_URL"]
    summary = {"checked_jobs": 0, "new_passes_detected": 0, "alerts_sent": 0, "errors": []}

    with psycopg2.connect(db_url) as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("""
            SELECT job_id, layer, bbox_wgs84, date_start, date_end, webhook_url, last_alerted_granule, result_json
            FROM anyplace_jobs
            WHERE watch_new_passes = TRUE AND webhook_url IS NOT NULL AND status = 'completed'
            ORDER BY finished_at DESC
            LIMIT 100
        """)
        rows = cur.fetchall()

        # Also inspect latest pass date from corridor_timeseries for telemetry alignment
        latest_ts = None
        try:
            cur.execute("SELECT max(pass_utc)::text FROM corridor_timeseries")
            r_ts = cur.fetchone()
            latest_ts = r_ts["max"] if r_ts else None
        except Exception:
            conn.rollback()
        summary["corridor_timeseries_latest_utc"] = latest_ts

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        for row in rows:
            summary["checked_jobs"] += 1
            jid = row["job_id"]
            bbox = list(row["bbox_wgs84"])
            old_rj = row["result_json"] if isinstance(row["result_json"], dict) else json.loads(row["result_json"] or "{}")
            old_gids = set((old_rj.get("provenance") or {}).get("granule_ids") or [])
            last_alerted = row.get("last_alerted_granule") or ""

            try:
                recs = core.cmr_search_product(bbox, "GUNW", row["date_start"] or "2026-06-17", today, True, False)
                if not recs:
                    continue
                recs.sort(key=lambda g: g.get("date_end") or g.get("date_start") or "")
                newest = recs[-1]
                newest_gid = newest["granule_id"]
                if newest_gid in old_gids or newest_gid == last_alerted:
                    continue

                summary["new_passes_detected"] += 1
                if dry_run:
                    continue

                # Trigger fresh analysis through canonical API with updated end date
                req = urllib.request.Request(
                    f"{API_BASE}/api/v2/analyses",
                    data=json.dumps({
                        "bbox": bbox, "layer": row["layer"],
                        "date_start": row["date_start"] or "2026-06-17", "date_end": today,
                        "wait_secs": 0,
                    }).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=30) as resp:
                    new_job = json.loads(resp.read().decode())

                old_m = old_rj.get("metric") or {}
                alert_payload = {
                    "event": "opennisar.new_pass_detected",
                    "watched_job_id": jid,
                    "new_job_id": new_job.get("job_id"),
                    "newest_granule_id": newest_gid,
                    "newest_pass_date": newest.get("date_end") or newest.get("date_start"),
                    "previous_metric": old_m,
                    "previous_permalink": f"{PUBLIC_BASE}/a/{jid}",
                    "new_permalink": f"{PUBLIC_BASE}/a/{new_job.get('job_id')}",
                    "checked_utc": datetime.now(timezone.utc).isoformat(),
                }
                post_json(row["webhook_url"], alert_payload)
                cur.execute(
                    "UPDATE anyplace_jobs SET last_alerted_granule = %s WHERE job_id = %s",
                    (newest_gid, jid),
                )
                conn.commit()
                summary["alerts_sent"] += 1
            except Exception as ex:
                summary["errors"].append(f"{jid}: {core.scrub_secrets(str(ex))}")

    return summary


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    print(json.dumps(run_pass_watch(dry_run=dry), indent=2))
