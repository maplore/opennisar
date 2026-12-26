#!/usr/bin/env bash
# OpenNISAR Autonomous 6-Hourly Orbital Refresh Pipeline
# Runs every 6 hours via systemd timer:
#   1. Delta-only NASA ASF CMR scan & Rust stream-scan (--update-if-newer)
#   2. WebGL layers, COGs, pass history archive, and STAC 1.0.0 export
#   3. Optional external receipt scorer hook (OPENNISAR_SCORER_BIN) -> fresh SHA-256 forecast receipts
#   4. Immutable PostGIS time-series & receipt ledger append (studio-nisar-db)
#   5. Atomic rebuild of Pulse, Cases, and About (zero legacy overwrites, zero restarts)
set -euo pipefail

LOG_DIR="/srv/studio-nisar/logs"
mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/refresh.log"

START_DATE="$(date -u -d '60 days ago' +%Y-%m-%d)"
END_DATE="$(date -u +%Y-%m-%d)"

{
  echo "================================================================="
  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] OpenNISAR 6-hourly refresh starting (window: ${START_DATE} -> ${END_DATE})"

  # 1. Delta-only Rust stream-scan across all monitored corridors + 20 m GCOV plates
  docker exec studio-nisar /target/release/opennisar stream-scan \
    --manifest /scratch/sites_75.json \
    --start "$START_DATE" \
    --end "$END_DATE" \
    --concurrency 8 \
    --update-if-newer \
    --out /scratch/batch_75_report.json || true

  docker exec studio-nisar /target/release/opennisar gcov-plates \
    --manifest /scratch/cases_18.json \
    --start "$START_DATE" \
    --end "$END_DATE" \
    --concurrency 8 \
    --update-if-newer || true

  docker exec studio-nisar /target/release/opennisar gcov-plates \
    --manifest /scratch/sites_75.json \
    --concurrency 8 \
    --update-if-newer || true

  docker exec studio-nisar /target/release/opennisar gcov-plates \
    --manifest /scratch/india_icons_20.json \
    --concurrency 8 \
    --update-if-newer || true

  # 2. Rebuild WebGL layers, plain-English UTC HUD stats, plates, pass history & STAC 1.0.0
  docker exec studio-nisar python3 /scratch/export_webgl_layers.py || true
  docker exec studio-nisar python3 /scratch/enrich_human_copy.py || true
  docker exec studio-nisar python3 /scratch/render_umbra_plates.py || true
  docker exec studio-nisar python3 /scratch/archive_pass_history.py || true
  docker exec studio-nisar python3 /scratch/export_stac_v1.py || true
  docker exec studio-nisar python3 /scratch/export_pilot_stac_and_cogs.py || true
  docker exec studio-nisar python3 /workspace/scripts/build_mcp_artifacts.py || true
  mkdir -p /srv/studio-nisar/assets/mcp && cp -f /srv/studio-nisar/scratch/mcp/* /srv/studio-nisar/assets/mcp/ 2>/dev/null || true

  mkdir -p /srv/studio-nisar/assets/{layers,cogs,plates,history,receipts,pulse,bulletin,about,stac/collections,stac/items}
  cp -f /srv/studio-nisar/scratch/webgl_layers/*.png /srv/studio-nisar/assets/layers/ 2>/dev/null || true
  cp -f /srv/studio-nisar/scratch/cogs/*.tif /srv/studio-nisar/assets/cogs/ 2>/dev/null || true
  cp -f /srv/studio-nisar/scratch/plates_jpg/*.jpg /srv/studio-nisar/assets/plates/ 2>/dev/null || true
  cp -rf /srv/studio-nisar/scratch/history/* /srv/studio-nisar/assets/history/ 2>/dev/null || true
  cp -rf /srv/studio-nisar/scratch/stac/* /srv/studio-nisar/assets/stac/ 2>/dev/null || true
  if [ -f /srv/studio-nisar/scratch/webgl_layers/catalog.json ]; then
    cp -f /srv/studio-nisar/scratch/webgl_layers/catalog.json /srv/studio-nisar/assets/layers/catalog.json.tmp
    mv -f /srv/studio-nisar/assets/layers/catalog.json.tmp /srv/studio-nisar/assets/layers/catalog.json
  fi

  # 3. Optional external receipt scorer hook -> lock fresh SHA-256 receipts atomically
  TMP_RECEIPTS="/srv/studio-nisar/scratch/receipts_tmp"
  mkdir -p "$TMP_RECEIPTS"
  if [ -n "${OPENNISAR_SCORER_BIN:-}" ] && [ -x "${OPENNISAR_SCORER_BIN}" ]; then
    "${OPENNISAR_SCORER_BIN}" \
      /srv/studio-nisar/assets/layers/catalog.json \
      "$TMP_RECEIPTS"
    cp -f "$TMP_RECEIPTS"/* /srv/studio-nisar/assets/receipts/ && cp -f /srv/studio-nisar/assets/receipts/historical-backtest-india-v1.json /srv/studio-nisar/assets/receipts/india-backtest-ledger.json
  fi

  # 4. Append all corridor passes + locked SHA-256 receipt into immutable PostGIS time-series ledger
  python3 /srv/studio-nisar/repo/scripts/ingest_timeseries_ledger.py

  # 5. Rebuild Pulse, Cases, and About atomically (never overwrites with legacy bulletin!)
  python3 /srv/studio-nisar/repo/scripts/build_pulse_index.py
  python3 /srv/studio-nisar/repo/scripts/build_investigative_cases.py
  python3 /srv/studio-nisar/repo/scripts/build_about_writeup.py

  # 6. Check Any-Place new-pass webhook watchers against newly landed 12-day granules
  docker exec studio-nisar bash -lc 'PYTHONPATH=/scratch/pydeps:/workspace/services/anyplace ANYPLACE_INTERNAL_URL=http://127.0.0.1:8962 PUBLIC_BASE_URL=https://api.opennisar.org python3 /workspace/scripts/anyplace_pass_watch.py' || true

  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] OpenNISAR 6-hourly refresh COMPLETE"
} >> "$LOG_FILE" 2>&1
