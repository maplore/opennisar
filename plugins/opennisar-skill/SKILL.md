---
name: opennisar
description: Query live NASA-ISRO NISAR 12-day radar ground motion, Himalayan Watch corridors, Earth Pulse sites, STAC 1.0.0 items, and Cloud-Optimized GeoTIFFs via OpenNISAR MCP.
---

# OpenNISAR Agent Onboarding

OpenNISAR exposes live NASA–ISRO NISAR L-band & S-band radar observations over Streamable HTTP MCP (keyless read access, zero API key required).

## 1. Connect via MCP
- **Endpoint:** `https://api.opennisar.org/mcp` (Streamable HTTP JSON-RPC 2.0)
- **Claude Code:**
  ```bash
  claude mcp add --transport http opennisar https://api.opennisar.org/mcp
  ```
- **Codex:**
  ```bash
  codex mcp add opennisar --url https://api.opennisar.org/mcp
  ```
- **Cursor / Windsurf / Generic `mcp.json`:**
  ```json
  {
    "mcpServers": {
      "opennisar": {
        "type": "http",
        "url": "https://api.opennisar.org/mcp"
      }
    }
  }
  ```

## 2. Available MCP Tools & Open Endpoints
- `get_evidence_card(aoi_id)` — Structured radar evidence card (`opennisar.evidence_card.v1`) backed by live PostGIS data (e.g., `campi_flegrei_it`, `san_joaquin_ca`, `amazon_rondonia`, `south_lhonak`, `bhote_koshi`, `kinnaur_nigulsari`).
- `list_aois()` / `get_pulse_index()` / `get_cycle_status()` — Live monitored corridors, planetary radar indices, and current 12-day orbital cycle status.
- `GET https://opennisar.org/assets/stac/catalog.json` — Spec-compliant STAC 1.0.0 Catalog (`watch` + `archive` collections, GeoJSON items, `EPSG:4326` Float32 COGs).
