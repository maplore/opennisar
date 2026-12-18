# OpenNISAR

**OpenNISAR** is an open-source, end-to-end Rust processing engine, CLI, and geospatial data platform that turns raw NASA–ISRO NISAR L-band and S-band synthetic aperture radar (SAR) granules into **five analysis-ready, provenance-locked Earth-observation layers** for any Area of Interest (AOI).

> Built under [Maplore](https://maplore.in). Native-grid rasters, neighbourhood-scale polygon and H3 hexagonal statistics, full granule-to-row traceability, and zero silent interpolation.

---

## Five Analysis-Ready Layers

| # | Layer | Source Products | Native Grid | Key Outputs |
|---|---|---|---|---|
| 1 | **Displacement** | `GUNW` (L & S) | 80 m UTM | Toggleable ionosphere/troposphere/solid-Earth-tide corrections, fixed reference region, sequential chain sum with explicit gap & whole-cycle jump flags, Asc+Desc vertical & east-west decomposition, velocity + uncertainty |
| 2 | **Coherence Change** | `GUNW` 20 m wrapped coherence | 20 m UTM | Per-pixel coherence baseline + seasonal term, 2-pair persistence or backscatter confirmation, confidence score |
| 3 | **Pixel Offsets** | `GOFF` + `GUNW` blended offsets | 80 m UTM | SNR-filtered, outlier-removed, median-filtered range & azimuth offsets (metres from metadata spacing), phase cross-check |
| 4 | **Backscatter Change** | `GCOV` (L & S) | 10 m / 20 m / 80 m UTM | Strict like-with-like dB log-ratio (same band, track, frame, direction, bandwidth mode, pol), darkening (open water) + brightening (flooded vegetation), HV/HH cross-pol ratio |
| 5 | **Soil Moisture** | `SME2` (L-band only) | 200 m EASE-Grid 2.0 | Full quality-flag honouring, polygon aggregation, explicitly labeled `PROVISIONAL` until validated release |

---

## Product Ecosystem

One deterministic Rust crate (`opennisar-core`) powers every surface with zero physics drift:

1. **`opennisar` Engine & CLI** *(Apache-2.0)* — Single binary for developers, GIS engineers, and researchers. One command rebuilds any AOI, layer, and band end-to-end.
2. **OpenNISAR Public MCP** *(Streamable HTTP + `/.well-known/mcp.json`)* — Free read-only access for citizens, researchers, and AI agents to verified neighbourhood/H3-scale aggregates with exact NASA/ISRO granule IDs, CRIDs, maturity, and uncertainty.
3. **Planetary Pulse Index & Distributed Compute Network** *(Stage C)* — Tauri + Rust idle-compute screensaver slicing ~5 km H3 Work Units, 3-node quorum consensus (2/3 physical agreement), 5-second visual verification cards, Biome Guilds, and permanent Co-Discovery Citations.
4. **Pro, Newsroom, B2B & Government Plans** — Custom AOIs & corridors, 6-hour Urgent Response (UR) disaster feeds (USGS PAGER orange/red, archived & auto-superseded by PR), downloadable publication dossiers, dual-band L+S verification, and sovereign on-prem single-binary deployments.

---

## Documentation

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Complete scientific pipeline specification, Phase 0 Recon findings, Planetary Pulse Index, MCP & monetization model, and 3-stage build plan.
- [`docs/INFRASTRUCTURE.md`](docs/INFRASTRUCTURE.md) — Isolated `studio-nisar` container architecture, resource caps, PostGIS schema, credential handling, and Maplore parent linkage.
- [`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md) — Living log of every verified HDF5/catalog fact and every unverified assumption.
- [`migrations/0001_init.sql`](migrations/0001_init.sql) — PostgreSQL 17 + PostGIS + H3 schema.
- [`aois/`](aois/) — Config-driven pilot AOI definitions (TOML).

---

## Quickstart (Isolated Container Stack)

```bash
# Start PostgreSQL 17 + PostGIS and the Rust compute container
docker-compose up -d

# Run commands inside the isolated studio-nisar container
docker exec -it studio-nisar cargo --version
```

## License

Apache-2.0
