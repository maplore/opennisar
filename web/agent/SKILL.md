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

## Available MCP Tools
1. `list_aois` — List monitored corridors across Himalayan Watch (50) and global/India Earth Pulse (51).
2. `get_catalog_summary` — High-level mission & cycle telemetry, granule counts, and active critical watch corridors.
3. `get_zonal_stats` — Quantitative 12-day displacement, coherence, and zonal statistics for any monitored AOI.
4. `get_granule_provenance` — NASA ASF / ISRO Bhoonidhi granule IDs, CRID (`P05036`), pass timestamps, and ISO/TS 19159-3 flags.
5. `get_rapid_events` — High-priority anomaly alerts and Tier 3 (`ORS >= 80`) watch corridors.
6. `get_evidence_card` — Structured editorial brief, STAC 1.0.0 GeoTIFF COG URL, and 3D Observatory deep link (`https://opennisar.org/?q=lat,lon&n=Name`).

## Direct Machine-Readable Endpoints (CC BY 4.0)
- **Pulse Cycle 2026-C01 Forecast Receipt (JSON):** `https://opennisar.org/assets/receipts/forecast-cycle-2026-c01.json`
- **Pulse Cycle 2026-C01 Forecast Receipt (CSV):** `https://opennisar.org/assets/receipts/forecast-cycle-2026-c01.csv`
- **India Retrospective Back-Test Ledger (2013–2025):** `https://opennisar.org/assets/receipts/india-backtest-ledger.json`
- **STAC 1.0.0 Catalog:** `https://opennisar.org/assets/stac/catalog.json`
- **Full LLM Reference:** `https://opennisar.org/llms.txt`

## Provenance & Citation Rules
- Always cite the exact `ORS-AR6` score, `cycle_id`, `latest_pass` date, and SHA-256 receipt digest when reporting parametric risk.
- Distinguish clearly between **OpenNISAR Core** (`Apache-2.0` open-source Rust streaming/rendering engine), **open published datasets/receipts** (`CC BY 4.0`), and **Maplore's proprietary parametric scoring & structuring engine** (https://maplore.in).
