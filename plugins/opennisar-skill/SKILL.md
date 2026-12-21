---
name: opennisar
description: Query live NASA-ISRO NISAR 12-day radar ground motion, Himalayan glacial lake watch corridors, Earth Pulse sites, STAC 1.0.0 items, and Cloud-Optimized GeoTIFFs via OpenNISAR MCP.
---

# OpenNISAR Agent Onboarding

OpenNISAR exposes live NASA–ISRO NISAR L-band & S-band radar observations over Streamable HTTP MCP (keyless, zero API key required on private preview).

## 1. Connect via MCP
- **Endpoint:** `http://localhost:8960/mcp` (Streamable HTTP JSON-RPC 2.0)
- **Claude Code:**
  ```bash
  claude mcp add --transport http opennisar http://localhost:8960/mcp
  ```
- **Codex:**
  ```bash
  codex mcp add opennisar --url http://localhost:8960/mcp
  ```
- **Cursor / Windsurf / Generic `mcp.json`:**
  ```json
  {
    "mcpServers": {
      "opennisar": {
        "type": "http",
        "url": "http://localhost:8960/mcp"
      }
    }
  }
  ```

## 2. Available Tools & Open Endpoints
- `get_evidence_card(aoi_id)` — Structured radar evidence card (`opennisar.evidence_card.v1`) backed by live PostGIS data (e.g., `campi_flegrei_it`, `san_joaquin_ca`, `amazon_rondonia`, `south_lhonak`, `bhote_koshi`).
- `GET /assets/stac/catalog.json` — Spec-compliant STAC 1.0.0 Catalog (`watch` + `archive` collections, 73+ GeoJSON items, `EPSG:4326` COGs).
- `GET /assets/layers/catalog.json` — Full 81-site live observatory metadata & exact UTC acquisition timestamps.
