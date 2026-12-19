# OpenNISAR MCP — Coherent Cross-Client Artifact & Evidence Card System (`opennisar.evidence_card.v1`)

**Transport:** Streamable HTTP (`POST /mcp`, JSON-RPC 2.0, MCP `2024-11-05`)  
**Discovery:** `GET /.well-known/mcp.json`  
**Live Server:** `crates/opennisar-web` (backed directly by PostGIS `aois`, `granules`, `runs`, `zonal_stats`, `event_alerts`, `work_units`)

---

## 1. Design Principle: One Canonical Truth, Every AI Surface
Rather than building siloed responses per client, every OpenNISAR MCP evidence query returns **one canonical `opennisar.evidence_card.v1` artifact** containing:
1. **Structured JSON fields** (`headline`, `primary_metric`, `summary`, `map_image_url`, `provenance`) for programmatic clients, web cards, and MCP Apps.
2. **Pre-formatted `markdown_card`** with bold headline, metric callout, verified radar map path, exact NASA/ISRO granule ID, band, CRID, maturity (`VALIDATED` / `PROVISIONAL`), and strict neighbourhood-scale policy (`~5 km` H3-7 aggregates only, never building-level).

## 2. Client Rendering Matrix
| AI Client | How `opennisar.evidence_card.v1` Renders | Provenance Guarantee |
| :--- | :--- | :--- |
| **Claude (Desktop / Web / Code)** | Renders `markdown_card` or Artifact card with embedded verified radar map PNG (`/assets/validation/*.png`) and clean citation footer. | Exact NASA/ISRO granule ID + CRID + maturity + band. |
| **ChatGPT (MCP / Actions)** | Displays plain-English headline, measured primary metric, embedded radar map, and neighbourhood-scale disclaimer badge. | `PROVISIONAL` stamped automatically on SME2 / pre-Oct 2026 scenes. |
| **Grok / Hermes / Terminal Agents** | Consumes compact high-signal `markdown_card` + `structured_json` for chained geospatial reasoning and automated alert pipelines. | Deterministic JSON schema + zero building-level hallucination. |
| **OpenNISAR Web Studio (`/api`)** | Live interactive preview executing real `POST /mcp` calls across all 6 pilot regions in `Claude`, `ChatGPT`, `Grok / Hermes`, and `Raw JSON` views. | 100% identical payload to external MCP callers. |

## 3. Exposed Live Tools (`tools/list`)
1. `list_aois` — All configured regions with live PostGIS granule totals.
2. `get_catalog_summary` — Indexed NASA/ISRO passes by AOI, band, product, maturity.
3. `get_zonal_stats` — Neighbourhood-scale zonal stats with uncertainty & provenance.
4. `get_granule_provenance` — Exact NASA/ISRO granule IDs, track, direction, CRID, maturity.
5. `get_rapid_events` — Active USGS PAGER orange/red 6-hour Urgent Response triggers.
6. `get_evidence_card` — Complete cross-client `opennisar.evidence_card.v1` artifact (JSON + Markdown + verified radar map URL).
