# OpenNISAR Any-Place API & Open MCP Guide

Query NASA-ISRO NISAR L-band synthetic aperture radar (SAR) measurements for **any place on Earth** — returning a Trust-Stamped PNG map, quantitative displacement or change metrics with explicit error margins, dates, source scenes, Cloud-Optimized GeoTIFF (COG), H3-7 GeoJSON, STAC 1.0.0 item, and an embeddable permalink.

One canonical analysis engine powers all interfaces identically:
- **REST API v2** (`/api/v2/*`) — auto-generated OpenAPI 3.1 spec at `/api/v2/openapi.json` and interactive docs at `/api/v2/docs`
- **Model Context Protocol (MCP)** (`/mcp` & `/.well-known/mcp.json`) — standard JSON-RPC 2.0 Streamable HTTP, client-neutral, returning both short plain text and `structuredContent`
- **OGC API - Processes** (`/ogc/*`) — standard geospatial job execution for QGIS, ArcGIS, and scientific workflows
- **Embeddable Map & Citable Permalink** (`/embed/{job_id}`) — ready-to-embed HTML card with baked-in trust label and citation string

---

## Get Your First Result in 60 Seconds

Set `BASE_URL` to the OpenNISAR API endpoint (e.g., `https://api.opennisar.org` in production or `http://127.0.0.1:8961` in local/staging development).

### 1. `curl` (Check a place -> Submit -> Poll -> Download map)

```bash
BASE_URL="${BASE_URL:-https://api.opennisar.org}"

# Step 1: Check what NISAR data exists at a place (fast, ~0.4 s, zero compute)
curl -sS -X POST "$BASE_URL/api/v2/places/check" \
  -H "Content-Type: application/json" \
  -d '{"lat": 35.58, "lon": 51.18, "radius_km": 8.0}' | jq '.layers.displacement'

# Step 2: Request a displacement analysis (returns cached result immediately with HTTP 200, or queues with HTTP 202)
JOB_ID=$(curl -sS -X POST "$BASE_URL/api/v2/analyses" \
  -H "Content-Type: application/json" \
  -d '{"lat": 35.58, "lon": 51.18, "radius_km": 8.0, "layer": "displacement", "date_start": "2026-06-17", "date_end": "2026-12-26"}' \
  | jq -r '.job_id')
echo "Job ID: $JOB_ID"

# Step 3: Poll until status is "completed" or "refused"
while true; do
  RESP=$(curl -sS "$BASE_URL/api/v2/analyses/$JOB_ID")
  STATUS=$(echo "$RESP" | jq -r '.status')
  echo "status=$STATUS progress=$(echo "$RESP" | jq -r '.progress_pct // 100')%"
  if [ "$STATUS" = "completed" ] || [ "$STATUS" = "refused" ] || [ "$STATUS" = "failed" ]; then
    echo "$RESP" | jq '{job_id, trust_label, finding_status, metric, window, plain_text, assets}'
    break
  fi
  sleep 4
done

# Step 4: Download standard outputs (PNG map, Cloud-Optimized GeoTIFF, H3-7 GeoJSON, STAC 1.0.0)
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

# 1. Inspect available NISAR data and layers (no compute)
check = api("POST", "/api/v2/places/check", {"lat": 35.58, "lon": 51.18, "radius_km": 8.0})
print("Displacement available:", check["layers"]["displacement"]["available"])

# 2. Request analysis (saved/cached places return immediately; new places run asynchronously)
job = api("POST", "/api/v2/analyses", {
    "lat": 35.58, "lon": 51.18, "radius_km": 8.0,
    "layer": "displacement",
    "date_start": "2026-06-17", "date_end": "2026-12-26",
})
job_id = job["job_id"]

# 3. Poll until finished
while job.get("status") not in ("completed", "refused", "failed"):
    time.sleep(3)
    job = api("GET", f"/api/v2/analyses/{job_id}")

print(job["plain_text"])
print("Trust label:", job["trust_label"], "| Finding:", job["finding_status"])
print("Map PNG:", job["assets"]["map_png"])
```

### 3. JavaScript (Node 18+ / Browser native `fetch`)

```javascript
const BASE = process.env.BASE_URL || "https://api.opennisar.org";

async function run() {
  // 1. Check place coverage
  const check = await fetch(`${BASE}/api/v2/places/check`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ lat: 35.58, lon: 51.18, radius_km: 8.0 }),
  }).then((r) => r.json());
  console.log("GUNW granules:", check.granule_counts.GUNW);

  // 2. Request displacement analysis
  let job = await fetch(`${BASE}/api/v2/analyses`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      lat: 35.58, lon: 51.18, radius_km: 8.0,
      layer: "displacement",
      date_start: "2026-06-17", date_end: "2026-12-26",
    }),
  }).then((r) => r.json());

  // 3. Poll until terminal status
  while (!["completed", "refused", "failed"].includes(job.status)) {
    await new Promise((r) => setTimeout(r, 3000));
    job = await fetch(`${BASE}/api/v2/analyses/${job.job_id}`).then((r) => r.json());
  }

  console.log(job.plain_text);
  console.log({ trust: job.trust_label, finding: job.finding_status, metric: job.metric });
}
run();
```

---

## REST API v2 Endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/v2/health` | `GET` | Service health and live queue/concurrency/daily-cap telemetry |
| `/api/v2/openapi.json` | `GET` | Auto-generated OpenAPI 3.1 schema |
| `/api/v2/docs` | `GET` | Interactive Swagger UI |
| `/api/v2/layers` | `GET` | List all radar layers (`displacement`, `coherence`, `backscatter`, `offsets`, `burnt_field`), coverage, and restrictions |
| `/api/v2/places/check` | `POST` / `GET` | Check available NISAR tracks, pair counts, maturity, and matching reviewed cards (no compute) |
| `/api/v2/places/nearby` | `GET` | Discover what is moving or changed recently within `radius_km` of `(lat, lon)` |
| `/api/v2/analyses` | `POST` | Submit or retrieve a cached analysis job (accepts `bbox` or `lat`/`lon`/`radius_km`, optional `webhook_url`, optional `wait_secs`) |
| `/api/v2/analyses/{job_id}` | `GET` | Retrieve job status, progress, canonical result, or human-readable refusal reason |
| `/api/v2/analyses/{job_id}/map.png` | `GET` | Trust-stamped PNG map with scale bar, north arrow, LOS sign, and H3-7 overlay |
| `/api/v2/analyses/{job_id}/layer.tif` | `GET` | Cloud-Optimized GeoTIFF (EPSG:4326, Float32) |
| `/api/v2/analyses/{job_id}/h3_7.geojson` | `GET` | Neighbourhood-scale H3 resolution-7 (`~5.16 km²`) polygon GeoJSON |
| `/api/v2/analyses/{job_id}/stac` | `GET` | STAC 1.0.0 Item JSON with `sar` and `proj` extensions |
| `/embed/{job_id}` | `GET` | Embeddable HTML newsroom card and citable permanent link |
| `/ogc/processes` | `GET` | OGC API - Processes process listing |
| `/ogc/processes/opennisar-anyplace-analysis/execution` | `POST` | OGC API - Processes synchronous/asynchronous job execution |

---

## Open MCP Server (`/mcp`)

OpenNISAR implements the open **Model Context Protocol (JSON-RPC 2.0 over Streamable HTTP)** with zero client-specific assumptions. Discovery manifest: `GET /.well-known/mcp.json`.

### New Any-Place Tools (plus all 6 curated AOI tools preserved unchanged)

| Tool | Purpose |
|---|---|
| `list_layers` | Explain each radar layer, global vs restricted coverage, and units |
| `check_place` | Check NISAR tracks, pair counts, maturity, and reviewed overlaps without running compute |
| `request_analysis` | Return a saved result immediately or queue an asynchronous computation |
| `get_analysis` | Retrieve progress, canonical JSON + plain text result, artifact URLs, or refusal reason |
| `discover_nearby` | Answer "What is moving near me?" or "What changed this month?" around `(lat, lon)` |

Every tool returns both human-readable plain text in `content[0]` (so text-only assistants still give a complete answer) and full machine-readable JSON in `structuredContent` + `content[1]`.

### Generic MCP JSON-RPC Example

```bash
BASE_URL="${BASE_URL:-https://api.opennisar.org}"

# 1. Initialize session
curl -sS -X POST "$BASE_URL/mcp" -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"my-client","version":"1.0"}}}'

# 2. List all tools
curl -sS -X POST "$BASE_URL/mcp" -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'

# 3. Call check_place
curl -sS -X POST "$BASE_URL/mcp" -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"check_place","arguments":{"lat":35.58,"lon":51.18,"radius_km":8.0}}}'
```

---

## Scientific Guarantees & Fixed Rules

1. **No forced numbers:** Insufficient pairs (`< 4` pairs or `< 48` days), poor valid coverage (`< 20%`), poor coherence (`median < 0.35` or `< 150` coherent pixels), excessive noise (`sigma > 65 mm/yr`), or sub-noise signals (`SNR < 2.0`) never force a headline velocity — they return `INCONCLUSIVE` or `no_confident_movement` with a plain-English reason.
2. **Trust labels everywhere:** Every result carries `REVIEWED` (human-checked against external GNSS/Sentinel-1), `AUTOMATIC` (passed all automated QC gates, not human-reviewed), or `INCONCLUSIVE` (no headline number) in JSON, plain text, STAC metadata, and baked onto the PNG map.
3. **Full context & LOS sign:** Positive (`+mm/yr`) = motion toward satellite (uplift); negative (`-mm/yr`) = motion away from satellite (subsidence). Every headline extreme is paired with the area-wide typical median and `p05`/`p95`.
4. **Separate tracks:** Ascending and descending tracks are never mixed in a single stack. When both exist and disagree by `> 2σ`, both are reported alongside an approximate 2D vertical / east-west decomposition.
5. **Automatic reference ensemble:** A coherent, low-gradient reference patch outside the target area is selected automatically and cross-checked against 3 spatially distinct alternatives; reference spread is folded into the published uncertainty.
6. **Neighbourhood scale only:** Spatial summaries are aggregated to H3 resolution-7 cells (`~5.16 km²`). Single-building, single-field, or per-owner claims are never published.
7. **Regional restrictions:** `offsets` (GOFF) operates over cryosphere regions only; `burnt_field` is strictly restricted to the validated Punjab & Haryana paddy belts (`73.8–77.2°E, 29.0–32.2°N`).
8. **Quotas & caching:** Maximum request area is `2,500 km²`. Duplicate requests coalesce onto a single in-flight job; completed analyses are cached by quantized location, layer, and date window.

---

## Error Codes

| HTTP | Code | Meaning |
|---|---|---|
| `400` | `INVALID_LOCATION_OR_AREA` / `INVALID_REQUEST` | Missing coordinates, malformed bbox, or area exceeds `2,500 km²` |
| `404` | `ANALYSIS_NOT_FOUND` / `ARTIFACT_NOT_READY` | Unknown `job_id` or artifact not yet written |
| `429` | `QUEUE_FULL` / `DAILY_CAP_REACHED` | Server queue or daily fresh-job budget temporarily full (cached reads still succeed) |
| `200` | `NO_DATA_COVERAGE` / `INSUFFICIENT_PAIRS` / `QUALITY_GATE_REFUSAL` / `GOFF_CRYOSPHERE_ONLY` / `LAYER_OUT_OF_VALIDATED_REGION` | Scientific refusal returned cleanly with `trust_label: "INCONCLUSIVE"` and plain-English `reason` |
