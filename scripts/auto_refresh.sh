#!/usr/bin/env bash
# OpenNISAR Autonomous 12-Day Orbital Refresh Pipeline
# Runs daily via systemd timer on studio-01. Queries NASA ASF CMR for all 75 Watch + Archive
# sites and 18 flagship 20 m silver-halide plates; re-streams ONLY sites with a newer NASA
# granule, regenerates WebGL layers + COGs + plain-English HUD catalog + Visual Case Gallery,
# and publishes atomically to /srv/studio-nisar/assets/ (zero server restart required).
set -euo pipefail

LOG_DIR="/srv/studio-nisar/logs"
mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/refresh.log"

START_DATE="$(date -u -d '60 days ago' +%Y-%m-%d)"
END_DATE="$(date -u +%Y-%m-%d)"

{
  echo "================================================================="
  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] OpenNISAR auto-refresh starting (window: ${START_DATE} -> ${END_DATE})"

  # 1. Check & stream any newer 12-day passes across all 75 Watch + Archive sites
  docker exec studio-nisar /target/release/opennisar stream-scan \
    --manifest /scratch/sites_75.json \
    --start "$START_DATE" \
    --end "$END_DATE" \
    --concurrency 8 \
    --update-if-newer \
    --out /scratch/batch_75_report.json

  # 2. Check & stream any newer 20 m GCOV silver-halide plates across the 18 flagship cases
  docker exec studio-nisar /target/release/opennisar gcov-plates \
    --manifest /scratch/cases_18.json \
    --start "$START_DATE" \
    --end "$END_DATE" \
    --concurrency 8 \
    --update-if-newer

  # 3. Rebuild WebGL layers, EPSG:4326 COGs, plain-English UTC HUD stats, and Visual Case Gallery
  docker exec studio-nisar python3 /scratch/export_webgl_layers.py
  docker exec studio-nisar python3 /scratch/export_cogs_and_bulletin.py
  docker exec studio-nisar python3 /scratch/enrich_human_copy.py
  docker exec studio-nisar /target/release/opennisar gcov-plates --manifest /scratch/sites_75.json --concurrency 8 --update-if-newer
  docker exec studio-nisar /target/release/opennisar gcov-plates --manifest /scratch/india_icons_20.json --concurrency 8 --update-if-newer
  docker exec studio-nisar python3 /scratch/render_umbra_plates.py
  cp -f /srv/studio-nisar/scratch/plates_jpg/*.jpg /srv/studio-nisar/assets/plates/
  cp -f /srv/studio-nisar/scratch/webgl_layers/catalog.json /srv/studio-nisar/assets/layers/catalog.json
  cp -f /srv/studio-nisar/scratch/bulletin/cycle-2026-c01.html /srv/studio-nisar/assets/bulletin/cycle-2026-c01.html
  docker exec studio-nisar python3 /scratch/archive_pass_history.py
  mkdir -p /srv/studio-nisar/assets/history
  cp -rf /srv/studio-nisar/scratch/history/* /srv/studio-nisar/assets/history/
  cp -f /srv/studio-nisar/scratch/webgl_layers/catalog.json /srv/studio-nisar/assets/layers/catalog.json
  docker exec studio-nisar python3 /scratch/export_stac_v1.py

  # 4. Atomic publish into live assets directory (zero opennisar-web restart needed)
  mkdir -p /srv/studio-nisar/assets/{layers,cogs,plates,bulletin,stac/collections,stac/items}
  cp -f /srv/studio-nisar/scratch/webgl_layers/*.png /srv/studio-nisar/assets/layers/
  cp -f /srv/studio-nisar/scratch/cogs/*.tif /srv/studio-nisar/assets/cogs/
  cp -f /srv/studio-nisar/scratch/plates_jpg/*.jpg /srv/studio-nisar/assets/plates/
  cp -rf /srv/studio-nisar/scratch/stac/* /srv/studio-nisar/assets/stac/

  cp -f /srv/studio-nisar/scratch/webgl_layers/catalog.json /srv/studio-nisar/assets/layers/catalog.json.tmp
  mv -f /srv/studio-nisar/assets/layers/catalog.json.tmp /srv/studio-nisar/assets/layers/catalog.json

  cp -f /srv/studio-nisar/scratch/bulletin/cycle-2026-c01.html /srv/studio-nisar/assets/bulletin/cycle-2026-c01.html
  docker exec studio-nisar python3 /scratch/archive_pass_history.py
  mkdir -p /srv/studio-nisar/assets/history
  cp -rf /srv/studio-nisar/scratch/history/* /srv/studio-nisar/assets/history/
  cp -f /srv/studio-nisar/scratch/webgl_layers/catalog.json /srv/studio-nisar/assets/layers/catalog.json.tmp
  mv -f /srv/studio-nisar/assets/bulletin/cycle-2026-c01.html.tmp /srv/studio-nisar/assets/bulletin/cycle-2026-c01.html

  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] OpenNISAR auto-refresh COMPLETE"
} >> "$LOG_FILE" 2>&1
