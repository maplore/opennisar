# OpenNISAR (`ONR`)

**Open planetary radar engine, zero-FFI HDF5 streaming runtime, distributed citizen verification network, and remote MCP server for NASA–ISRO NISAR (L-band & S-band).**

> **Repository Status:** Private pre-launch development (`studio-01` loopback preview). Nothing is deployed publicly yet.

---

## Architecture & Crates

| Crate | Role | Key Properties |
|---|---|---|
| `opennisar-edge` | `#![no_std]` ESP32-S3 & SIMD radar kernels | **`#![forbid(unsafe_code)]`**, **0 B malloc**, `< 2 KB` stack; **`25.35 GB/s`** 4-byte HDF5 unshuffle (**9.86×** speedup), **`1.35 Gpx/s`** branchless backscatter dB (`< 0.0005 dB` error, **11.2×** speedup) |
| `opennisar-core` | 5-layer NISAR engine + pure-Rust HDF5 | **`#![forbid(unsafe_code)]`**, zero `libhdf5` FFI (`flate2`/`zlib-rs`), local `pread` + **`HttpRangeReader`** (streams `512×512` chunks directly from NASA ASF CloudFront), CRID/maturity provenance, `ExclusionMask` border policy, USGS PAGER event mode |
| `opennisar-cli` | Single-binary CLI | `check-auth`, `catalog`, `run`, `event poll`, `stats` |
| `opennisar-coordinator` | Planetary Discovery Network coordinator | PostGIS 17 H3-7 (~5 km) Work Units, 2-of-3 tolerance quorum, **blind Birdies** (`birdies.rs`), **5-stage Verification Ladder** (`ladder.rs`: `Flag → Candidate → Corroborated → Confirmed → Acted On`), 12-day Cycle Headline Metric |
| `opennisar-node` | Idle-compute radar worker | Runs `opennisar-edge` fused zero-alloc kernels, signs submissions with Ed25519 |
| `opennisar-scout` | Tiered Mixture-of-Scouts LLM worker | Queries `ONR-MCP` structured Evidence Dossiers (never raw phase), runs Tier-2 open-weight VLM falsification with Tier-1 deterministic graceful fallback |
| `opennisar-mcp` / `opennisar-web` | Counterfoil-standard remote MCP + Observatory | `POST /mcp` (JSON-RPC 2.0, 6 live PostGIS tools), `GET /mcp/server-card`, `/.well-known/mcp.json`, `/api/v1/cycles/current`, `/api/v1/missions`, `/api/v1/pulse`, `/api/v1/verify/{next,vote}` |

---

## Verified Live Results (2026 NASA NISAR Data)

- **Hindcast 01 — Bhote Koshi / Rasuwa, Nepal (`2026-07-26 → 2026-08-19` pre-failure `GOFF`):** Streamed directly over HTTPS Range via `PureHdf5Handle::open_http` in **`6.82 s`** (zero 1.1 GB download): `21,640/25,600` valid px (`SNR ≥ 5`), **Median = `1.09 m`**, **P99 = `24.30 m`**, **`477` px `≥ 5 m`** — see [`docs/HINDCAST_01_BHOTE_KOSHI.md`](docs/HINDCAST_01_BHOTE_KOSHI.md).
- **6 Validated Pilot AOIs:** Mexico City (>2 cm/mo subsidence, Iono ON/OFF), Delhi NCR, Northern Venezuela (>26 cm coseismic rupture), Aravalli Belt (20 m wrapped coherence), Joshimath–Badrinath (steep slope offsets), Assam Brahmaputra (cloud-free monsoon flood + `PROVISIONAL` soil moisture).
- **Zero-FFI Pure-Rust HDF5 Parity (`maplore-nisar` companion verification):** Bit-exact parity against `libhdf5` across 13.2 GB (4 real Dec 2026 granules, 15 datasets), `3.3 MB` static binary, `4.4 MB` startup RSS, `171–179 tiles/sec` (3.8× faster than `libhdf5`), and machine-checked `cargo-kani` proofs.

---

## Quick Verification

```bash
cargo check -p opennisar-edge --no-default-features
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace
```

An independent open planetary radar initiative · Credits: [Maplore](https://maplore.in)
