# OpenNISAR — Unified Nomenclature (`ONR-*`) & Site Architecture (`opennisar.org`)

## 1. Simplified Brand & Component Nomenclature

- **Brand:** **OpenNISAR** (independent standalone site; Maplore credited in footnote - **Parent:** **Maplore** (`maplore.in`) credits only)
- **Product Name (everywhere):** **OpenNISAR** (`opennisar.org`)
- **System Modules (`ONR-*`):**
  - **`ONR-CORE`** — Open-source Rust 5-layer L-band & S-band scientific engine + CLI (`opennisar`).
  - **`ONR-NODE`** — Cross-platform Tauri + Rust idle-compute screensaver (live 3D orbital track + 5 km H3 Work Units + 3-node quorum + 5-second visual verification companion).
  - **`ONR-PULSE`** — Live open Planetary Pulse Index (4 H3 sub-indices, Biome Guilds, Co-Discovery Citations).
  - **`ONR-MCP`** — Streamable-HTTP MCP server (`https://opennisar.org/mcp` + `/.well-known/mcp.json`) for citizens, researchers, journalists, and AI agents.
  - **`ONR-RAPID`** — Event Mode (USGS PAGER orange/red -> 6-hour Urgent Response displacement/fringes/offsets/coherence -> archived & auto-superseded by Standard PR).
  - **`ONR-PRO`** — Paid custom AOIs, polygon dossiers (Parquet/COG/GeoJSON), webhook alerts, dual-band L+S cross-checks, and sovereign on-prem government/agency deployments.

- **Five Scientific Layers (literal names inside `ONR-CORE`):**
  1. **Displacement** (`GUNW` phase, 80 m)
  2. **Coherence Change** (`GUNW` wrapped coherence, 20 m)
  3. **Pixel Offsets** (`GOFF` + `GUNW` blended offsets, 80 m)
  4. **Backscatter Change** (`GCOV`, 10 m / 20 m / 80 m)
  5. **Soil Moisture** (`SME2`, 200 m EASE-Grid 2.0, L-band, `PROVISIONAL`)

---

## 2. Site Architecture & Content Plan (`opennisar.org`)

**Design & Data Principle (Counterfoil discipline):**
- Matte-obsidian scientific instrument aesthetic (`DM Serif Display` + `IBM Plex Mono` + `Inter`, 1 px structural hairlines, zero neon slop).
- **Every number on the site is generated and bound from verified PostGIS/H3 payloads** — never hand-typed.
- **Neighbourhood/H3 scale only** — never emit building-level claims. Every datum carries granule ID, band, track, direction, CRID, maturity, and uncertainty.

### Sitemap (7 Clean Routes)

| Route | Title | Audience | Content & Live Data Surface |
|---|---|---|---|
| **`/`** | **OpenNISAR — Live Planetary Radar Intelligence** | Everyone | **Hero:** Live 3D orbital globe showing NISAR (12 m AstroMesh reflector, 747 km dawn–dusk orbit, 240 km SweepSAR swath, live ground-station downlinks `AS3/SG2/SAN/ANT/PA`) + live `ONR-PULSE` counters (active H3 cells, verified passes, 6 pilot AOI snapshots). **Below fold:** The 5 layers explained visually, the `ONR-*` stack, and 4 audience entry cards (Citizens/Node, Developers/Core, Researchers/MCP, Gov & B2B/Pro). |
| **`/pulse`** | **`ONR-PULSE` — Planetary Pulse Index** | Citizens, NGOs, journalists | Interactive H3 hex explorer for the 4 open sub-indices (**Geohazard & Crust**, **Cryosphere & Water**, **Biosphere & Canopy**, **Humanity & Infrastructure**), live Biome Guild standings (Himalayan Glaciers, Western Ghats, Sundarbans, Gangetic Basin), and latest quorum-verified regional bulletins. |
| **`/node`** | **`ONR-NODE` — Idle Compute & Verification** | Citizens, universities, space clubs | Download `ONR-NODE` (macOS/Linux/Windows Tauri app), preview of the idle orbital screensaver + 5-second visual verification card, how 3-node quorum consensus works, Campus Guild leaderboard, and Co-Discovery Citation lookup. |
| **`/mission`** | **The Instrument & Physics** | Curious public, students, researchers | Interactive visual breakdown of NISAR from `MISSION_REFERENCE.md`: the 12 m AstroMesh reflector, 9 m boom, I-3K bus, SweepSAR scan-on-receive animation, L-band (`24 cm`) vs. S-band (`9.4 cm`) penetration diagram, why split-spectrum `frequencyB` removes ionosphere, and our open `ASSUMPTIONS.md` / validation methodology. |
| **`/mcp`** | **`ONR-MCP` — Agent & Researcher Access** | Developers, researchers, journalists, AI users | One-click Streamable-HTTP MCP config (`https://opennisar.org/mcp`) for Claude, Cursor, ChatGPT, and custom clients; live interactive tool reference (`get_ground_motion`, `get_flood_extent`, `get_surface_change`, `get_soil_moisture`, `get_granule_provenance`); transparent rate limits & free vs. Pro key setup. |
| **`/rapid`** | **`ONR-RAPID` — Disaster & Event Feed** | Disaster agencies, newsrooms, insurers | Live USGS PAGER orange/red tracker, 6-hour Urgent Response (UR) event dossiers (LOS displacement, wrapped fringes, offsets, coherence loss) with explicit `UR -> PR Superseded` provenance badges, plus webhook/API integration docs. |
| **`/pro`** | **`ONR-PRO` — Custom AOIs, B2B & Sovereign** | Journalists, B2B (insurance/infra/agri), governments | Clear pricing tiers (`$0` Open/Community, `$49–$99/mo` Researcher & Journalist, `$499–$1,500/mo` B2B, Custom Annual SLA Government/Sovereign), sample downloadable evidence dossier (Parquet/COG/GeoJSON + provenance audit), and on-prem single-binary Rust + Bhoonidhi S-band deployment specs. |
