# OpenNISAR Any-Place API & Open MCP Guide (v2.2 Beta)

Query NASA-ISRO NISAR L-band synthetic aperture radar (SAR) measurements for **any place on Earth** — returning a Trust-Stamped PNG map, quantitative displacement or change metrics with explicit error margins, dates, source scenes, Cloud-Optimized GeoTIFF (COG), H3-7 GeoJSON, STAC 1.0.0 item, Sentinel-1 historical cross-check metadata, and a citable permalink.

One canonical analysis engine (`services/anyplace/core.py`) powers all interfaces identically:
- **REST API v2** (`/api/v2/*`) — auto-generated OpenAPI 3.1 spec at `/api/v2/openapi.json` and Swagger UI at `/api/v2/docs`
- **Model Context Protocol (MCP)** (`/mcp` & `/.well-known/mcp.json`) — standard JSON-RPC 2.0 Streamable HTTP, client-neutral, returning both short plain text and `structuredContent`
- **OGC API - Processes 1.0** (`/ogc/*`) — standard geospatial execution for QGIS, ArcGIS, and `owslib`
- **Citable Permalink & Newsroom Embed** (`/a/{job_id}` & `/embed/{job_id}`) — BibTeX citation, JSON content negotiation (`Accept: application/json`), and iframe-ready card with baked-in Trust Label

---

## Get Your First Result in 60 Seconds

Set `BASE_URL` to `https://api.opennisar.org` (or your local/staging endpoint).

### 1. `curl` (Check a place → Submit → Poll → Download outputs)

```bash
BASE_URL="${BASE_URL:-https://api.opennisar.org}"

# 1. Check NISAR passes + Sentinel-1 historical cross-check availability (~0.4 s, zero compute)
curl -sS -X POST "$BASE_URL/api/v2/places/check" \
  -H "Content-Type: application/json" \
  -d '{"lat": 35.58, "lon": 51.18, "radius_km": 8.0}' | jq '{displacement: .layers.displacement, sentinel1: .sentinel1_crosscheck}'

# 2. Request a displacement analysis (returns cached result with HTTP 200, or queues with HTTP 202)
JOB_ID=$(curl -sS -X POST "$BASE_URL/api/v2/analyses" \
  -H "Content-Type: application/json" \
  -d '{"lat": 35.58, "lon": 51.18, "radius_km": 8.0, "layer": "displacement", "date_start": "2026-06-17", "date_end": "2026-12-26"}' \
  | jq -r '.job_id')
echo "Job ID: $JOB_ID · Permalink: $BASE_URL/a/$JOB_ID"

# 3. Poll until status is "completed" or "refused"
while true; do
  RESP=$(curl -sS "$BASE_URL/api/v2/analyses/$JOB_ID")
  STATUS=$(echo "$RESP" | jq -r '.status')
  echo "status=$STATUS progress=$(echo "$RESP" | jq -r '.progress_pct // 100')%"
  if [ "$STATUS" = "completed" ] || [ "$STATUS" = "refused" ] || [ "$STATUS" = "failed" ]; then
    echo "$RESP" | jq '{job_id, trust_label, finding_status, metric, dual_geometry_asc_desc, permalink, plain_text}'
    break
  fi
  sleep 4
done

# 4. Download standard artifacts
curl -sS "$BASE_URL/api/v2/analyses/$JOB_ID/map.png" -o opennisar_map.png
curl -sS "$BASE_URL/api/v2/analyses/$JOB_ID/layer.tif" -o opennisar_velocity.tif
curl -sS "$BASE_URL/api/v2/analyses/$JOB_ID/h3_7.geojson" -o opennisar_h3.geojson
curl -sS "$BASE_URL/api/v2/analyses/$JOB_ID/stac" -o opennisar_stac.json
```

### 2. Python (`urllib` — zero third-party dependencies)

```python
import json, os, time, urllib.request

BASE = os.environ.get("BASE_URL", "https://api.opennisar.org")

def api(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        headers={"Content-Type": "application/json"} if data else {},
        method=method,
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())

check = api("POST", "/api/v2/places/check", {"lat": 35.58, "lon": 51.18, "radius_km": 8.0})
print("Displacement available:", check["layers"]["displacement"]["available"])
print("Sentinel-1 RTC history:", check["sentinel1_crosscheck"].get("available"))

job = api("POST", "/api/v2/analyses", {
    "lat": 35.58, "lon": 51.18, "radius_km": 8.0,
    "layer": "displacement",
    "date_start": "2026-06-17", "date_end": "2026-12-26",
})
job_id = job["job_id"]

while job.get("status") not in ("completed", "refused", "failed"):
    time.sleep(3)
    job = api("GET", f"/api/v2/analyses/{job_id}")

print(job["plain_text"])
print("Trust label:", job["trust_label"], "| Permalink:", job["permalink"])
```

### 3. JavaScript (Node 18+ / Browser native `fetch`)

```javascript
const BASE = process.env.BASE_URL || "https://api.opennisar.org";

async function run() {
  const check = await fetch(`${BASE}/api/v2/places/check`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ lat: 35.58, lon: 51.18, radius_km: 8.0 }),
  }).then((r) => r.json());
  console.log("GUNW granules:", check.granule_counts.GUNW);

  let job = await fetch(`${BASE}/api/v2/analyses`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      lat: 35.58, lon: 51.18, radius_km: 8.0,
      layer: "displacement",
      date_start: "2026-06-17", date_end: "2026-12-26",
    }),
  }).then((r) => r.json());

  while (!["completed", "refused", "failed"].includes(job.status)) {
    await new Promise((r) => setTimeout(r, 3000));
    job = await fetch(`${BASE}/api/v2/analyses/${job.job_id}`).then((r) => r.json());
  }

  console.log(job.plain_text);
  console.log({ trust: job.trust_label, permalink: job.permalink, metric: job.metric });
}
run();
```

---

## REST API v2, OGC API - Processes & Permalink Endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/v2/health` | `GET` | Health and live concurrency, queue, and daily-budget counters |
| `/api/v2/openapi.json` / `/api/v2/docs` | `GET` | Auto-generated OpenAPI 3.1 schema and interactive Swagger UI |
| `/api/v2/layers` | `GET` | Radar layers (`displacement`, `coherence`, `backscatter`, `offsets`, `burnt_field`), coverage, and restrictions |
| `/api/v2/places/check` | `POST` / `GET` | Available NISAR tracks, pair counts, maturity, reviewed overlaps, and Planetary Computer Sentinel-1 cross-check metadata |
| `/api/v2/places/nearby` | `GET` | Spatial discovery ("What is moving near me?" / "What changed this month?") across curated `REVIEWED` cards + saved `AUTOMATIC` jobs |
| `/api/v2/analyses` | `POST` | Submit or coalesce/fetch cached analysis (supports `webhook_url`, `watch_new_passes`, `wait_secs`) |
| `/api/v2/analyses/{job_id}` | `GET` | Job status, progress, canonical result JSON, or refusal reason |
| `/api/v2/analyses/{job_id}/map.png` | `GET` | Trust-stamped PNG map with scale bar, north arrow, LOS sign, and H3-7 overlay |
| `/api/v2/analyses/{job_id}/layer.tif` | `GET` | Cloud-Optimized GeoTIFF (`EPSG:4326`, Float32) |
| `/api/v2/analyses/{job_id}/h3_7.geojson` | `GET` | Neighbourhood-scale H3 resolution-7 (`~5.16 km²`) polygon GeoJSON |
| `/api/v2/analyses/{job_id}/stac` | `GET` | STAC 1.0.0 Item JSON with `sar` and `proj` extensions |
| `/api/v2/alerts/subscribe` | `POST` | Subscribe a `job_id` to 12-day new-pass webhook alerts tied to PostGIS `corridor_timeseries` |
| `/a/{job_id}` | `GET` | Citable research & newsroom permalink (HTML + BibTeX + iframe snippet; returns JSON when `Accept: application/json`) |
| `/embed/{job_id}` | `GET` | Embeddable iframe card for newsrooms (allows cross-origin `<iframe>` embedding) |
| `/ogc`, `/ogc/conformance`, `/ogc/processes`, `/ogc/processes/opennisar-anyplace-analysis`, `/ogc/processes/opennisar-anyplace-analysis/execution`, `/ogc/jobs`, `/ogc/jobs/{job_id}`, `/ogc/jobs/{job_id}/results` | `GET` / `POST` | OGC API - Processes 1.0 interface over the same canonical core |

---

## Open MCP Server (`/mcp`)

OpenNISAR implements the open **Model Context Protocol (JSON-RPC 2.0 over Streamable HTTP)** with zero client-specific wording. Discovery manifest: `GET /.well-known/mcp.json`.

### Any-Place Tools (plus all 6 curated corridor tools preserved unchanged)

| Tool | Purpose |
|---|---|
| `list_layers` | Explain each radar layer, global vs restricted coverage, and units |
| `check_place` | Check NISAR tracks, pair counts, maturity, reviewed overlaps, and Sentinel-1 history without compute |
| `request_analysis` | Return a saved result immediately or queue an asynchronous computation |
| `get_analysis` | Retrieve progress, canonical JSON + plain text result, permalink, and artifact URLs |
| `discover_nearby` | Answer "What is moving near me?" or "What changed this month?" across reviewed + saved runs |

Every Any-Place tool returns concise plain text in `content[0]` (so text-only assistants still give a complete answer) plus full JSON in `content[1]` and `structuredContent`.

---

## Scientific Guarantees & Fixed Rules

1. **No forced numbers:** Hard QC gates (`>= 4` pairs, `>= 48` days, `>= 20%` valid in-swath pixels, `>= 0.35` median coherence, `>= 150` coherent pixels, `sigma <= 65 mm/yr`, area `SNR >= 2.0` or peak H3-7 `SNR >= 2.5`). Failing any gate returns `INCONCLUSIVE` or `no_confident_movement` with a plain reason.
2. **Trust labels everywhere:** `REVIEWED`, `AUTOMATIC`, or `INCONCLUSIVE` appear in JSON, plain text, STAC metadata, `/a/{id}`, `/embed/{id}`, and baked onto the PNG map.
3. **Full context & LOS sign:** `+mm/yr` = motion toward satellite (uplift); `-mm/yr` = motion away from satellite (subsidence). Every peak extreme is paired with the area typical median and `p05`/`p95`.
4. **Separate tracks + 2D decomposition + flat-plain discordance guard:** Ascending and descending tracks are never mixed. When both pass QC, approximate 2D vertical & east-west decompositions are reported for both typical and peak cells; on low-relief plains (`< 400 m`), strong opposing Asc/Desc ramps whose 2D vertical cancels inside noise are flagged `INCONCLUSIVE` (`dual_track_discordant_atmosphere`), while steep volcanic/slope sliding (e.g. Mount Etna) is preserved with `tracks_disagree: true`.
5. **Outer-halo robust deramp & 3-alternative reference ensemble:** Planar ramps are estimated strictly on outer-halo pixels using Huber IRLS only when `>= 3` compass quadrants contain coherent land (never extrapolating off coastlines). An automatic stable reference area is cross-checked against 3 spatially distinct alternatives, with reference spread folded into uncertainty.
6. **Neighbourhood scale only:** H3 resolution-7 (`~5.16 km²`) and area aggregates only — never single-building, single-field, or per-owner claims.
7. **Regional restrictions:** `offsets` (GOFF) covers cryosphere regions only; `burnt_field` is strictly restricted to validated Punjab & Haryana paddy belts (`73.8–77.2°E, 29.0–32.2°N`).
8. **Quotas & privacy:** Max `2,500 km²` per request; identical requests coalesce onto one shared job; `EARTHDATA_TOKEN` and DB credentials are scrubbed from all responses, artifacts, and logs.

---

## v2.1 Features: Place Names, Confidence Tiers, Global Fair Queue & MCP Reconnect

### Query by Place Name (Offline-First GeoNames + Disambiguation)
Pass `"place"` instead of `lat`/`lon` or `bbox` in `POST /api/v2/places/check`, `GET /api/v2/places/check?place=...`, `POST /api/v2/analyses`, `GET /api/v2/places/nearby?place=...`, or MCP tools `check_place`, `request_analysis`, and `discover_nearby`:

```bash
# Check coverage by place name (no coordinates needed!)
curl -sS "$BASE_URL/api/v2/places/check?place=Semarang,%20Indonesia" | jq {resolved_place, displacement: .layers.displacement}

# Submit an analysis by place name (or layer="offsets" for cryosphere glaciers)
curl -sS -X POST "$BASE_URL/api/v2/analyses"   -H "Content-Type: application/json"   -d {place: Aletsch Glacier, layer: offsets} | jq {job_id, status, queue_position, estimated_wait_secs, resolved_place}
```

- **Multi-country disambiguation:** Bare ambiguous names (e.g. `"San Jose"`, `"Hyderabad"`, `"Springfield"`) return HTTP `409` (`AMBIGUOUS_PLACE`) with ranked `candidates[]` (`name`, `admin1`, `country`, `lat`, `lon`, `population`). Re-submit with `"San Jose, Costa Rica"` or explicit `lat`/`lon`.
- **Attribution:** Local place resolution uses GeoNames (`cities5000`, CC BY 4.0) plus OpenNISAR geophysical landmarks (`< 3 ms`, no external rate limit).

### Trust Labels, Confidence Tiers & Dual-Track Agreement
- **Trust Labels:** `REVIEWED` (human-checked against GNSS/literature), `AUTOMATIC` (passed all automated QC gates), `INCONCLUSIVE` (noise, coverage, or opposing tracks prevented a reliable measurement).
- **Confidence (`high` | `medium` | `low`):** Independent of SNR alone — downgraded to `low` for single-direction cropland (`>= 35%` ESA WorldCover 10 m cropland), short windows (`< 90 days`), high reference-area spread (`>= 50 mm/yr`), or `can_t_tell`/`conflict` Asc vs Desc agreement.
- **Dual-Track Consensus:** When both Ascending and Descending tracks pass QC, headline cells MUST be supported by both directions; conflicting Asc/Desc tracks (e.g. horizontal volcano motion) suppress any single headline and report both tracks plus 2D vertical/east-west decomposition.
- **Typical 6-month uncertainty:** `±15 to ±45 mm/yr` (stacking 12–14 sequential 12-day L-band passes plus 3-alternative reference-area sensitivity). Single-track motion is always reported along the satellite line of sight (`LOS`), never labelled vertical subsidence/uplift without dual-track confirmation.

### Global Fair Queue & Honest Runtime Estimates
- Typical fresh runtime: **~55 s** (single track), **~95 s** (dual Asc+Desc), **~20–25 s** (`offsets`, `coherence`, `backscatter`), **< 1 s** (cached/coalesced).
- Identical spatial-quantized (~1 km) requests share a single in-flight job or 14-day engine-versioned cache hit (`engine_version: "2.1.0"`).
- No per-IP throttling (safe for hosted AI assistants sharing outbound IPs). When the global queue (`50` max) is full, the API returns HTTP `429` with `Retry-After` and an explicit wait estimate.

### MCP Client Upgrade / Reconnect Note
- The server advertises `capabilities.tools.listChanged: true` and exposes **11 tools** (6 curated + 5 any-place). If an already-connected MCP client caches an older 6-tool list, disconnect and reconnect `https://api.opennisar.org/mcp` to pick up all 11 tools.
