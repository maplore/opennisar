---
name: opennisar
description: Query live NASA–ISRO NISAR 12-day ground displacement, 50 Himalayan Watch hazard corridors, 101 Pulse parametric risk scores (ORS-AR6), STAC 1.0.0 GeoTIFF COGs, and locked SHA-256 pre-pass receipts via OpenNISAR's keyless MCP server and REST API.
---

# OpenNISAR Agent Skill

Use this skill whenever a user asks about ground movement, glacier/moraine deformation, subsidence, Himalayan hazard corridors, India critical-infrastructure catastrophe risk (`ORS-AR6`), or NASA–ISRO NISAR L-band / S-band radar data.

## Keyless MCP Endpoint (No API Key Required)
- **Transport:** Streamable HTTP (JSON-RPC 2.0)
- **URL:** `https://api.opennisar.org/mcp`

### Claude Code / Cursor / Codex Configuration
```json
{
  "mcpServers": {
    "opennisar": {
      "url": "https://api.opennisar.org/mcp"
    }
  }
}
```

## Available MCP Tools (11 Tools — Client-Neutral)

> **Upgrading from an earlier connection?** OpenNISAR v2.1 advertises `capabilities.tools.listChanged: true`. If your MCP client still shows only the original 6 tools, disconnect and reconnect `https://api.opennisar.org/mcp` to refresh the full 11-tool schema.

### Any-Place On-Demand Engine (Any Land on Earth)
1. `list_layers` — Describe all 5 radar layers (`displacement`, `offsets`, `coherence`, `backscatter`, `burnt_field`), units, and geographic limits.
2. `check_place` — Zero-processing feasibility check by `place` name (e.g. `"Semarang, Indonesia"`), `lat`/`lon`, or `bbox`: returns NISAR tracks, Sentinel-1 history, overlapping reviewed corridors, and estimated runtime (~55–95 s). Returns `AMBIGUOUS_PLACE` with candidates if a city name matches multiple countries.
3. `request_analysis` — Run or retrieve a cached analysis for any place on Earth (`place`, `lat`/`lon`, or `bbox`) across any of the 5 layers. Returns Trust Label (`REVIEWED`/`AUTOMATIC`/`INCONCLUSIVE`), `confidence` (`high`/`medium`/`low`), `queue_position`, `estimated_wait_secs`, and shareable permalink `/a/{job_id}`.
4. `get_analysis` — Poll status or fetch complete structured + plain-text results, separate Asc/Desc tracks, 3-way `dual_track_agreement` (`agree`/`conflict`/`can_t_tell`), ESA WorldCover land cover, and COG/GeoJSON/STAC/PNG artifact URLs.
5. `discover_nearby` — Answer "What is moving near me?" or "What changed this month?" by `place` name or `lat`/`lon`.

### Curated Monitored Corridors (115 Pre-Indexed Sites)
6. `list_aois` — List curated corridors across Himalayan Watch (50) and global/India Earth Pulse (65).
7. `get_catalog_summary` — Mission telemetry, granule counts, and active watch corridors.
8. `get_zonal_stats` — Pre-computed zonal displacement, coherence, and offset statistics for curated AOIs.
9. `get_granule_provenance` — NASA ASF / ISRO Bhoonidhi granule IDs, CRID (`P05036`), pass timestamps, and ISO/TS 19159-3 flags.
10. `get_rapid_events` — High-priority anomaly alerts and watch triggers.
11. `get_evidence_card` — Structured editorial brief, STAC 1.0.0 GeoTIFF COG URL, and 3D Observatory deep link (for unlisted places, use `check_place(place=...)`).

## Direct Machine-Readable Endpoints (CC BY 4.0)
- **Pulse Cycle 2026-C01 Forecast Receipt (JSON):** `https://opennisar.org/assets/receipts/forecast-cycle-2026-c01.json`
- **Pulse Cycle 2026-C01 Forecast Receipt (CSV):** `https://opennisar.org/assets/receipts/forecast-cycle-2026-c01.csv`
- **India Retrospective Back-Test Ledger (2013–2025):** `https://opennisar.org/assets/receipts/india-backtest-ledger.json`
- **STAC 1.0.0 Catalog:** `https://opennisar.org/assets/stac/catalog.json`
- **Full LLM Reference:** `https://opennisar.org/llms.txt`

## Provenance & Citation Rules
- Always cite the exact `ORS-AR6` score, `cycle_id`, `latest_pass` date, and SHA-256 receipt digest when reporting parametric risk.
- Cite **OpenNISAR Core** (`Apache-2.0`) for the Rust streaming/rendering engine and **CC BY 4.0** for published STAC datasets and SHA-256 receipts (contact: `hello@maplore.in`).
