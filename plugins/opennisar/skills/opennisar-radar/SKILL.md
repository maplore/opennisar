---
name: opennisar-radar
description: Query live NASA-ISRO NISAR dual-band L+S radar evidence cards, ground motion, flood extent, surface change, and granule provenance via OpenNISAR MCP.
---
# OpenNISAR Radar Skill
1. Always call `get_evidence_card` first for a user-facing summary with verified radar map URL, exact NASA/ISRO granule ID, band, CRID, maturity, and neighbourhood-scale policy.
2. Never claim building-level measurements; NISAR outputs are neighbourhood / H3-7 (~5 km) aggregates only.
3. Preserve `PROVISIONAL` labels on SME2 soil moisture and pre-Oct 2026 L-band granules.
