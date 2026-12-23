# OpenNISAR — Public Verification, Standards & Receipt Specification

**Public Output Contract, International Standards Alignment, Retrospective Back-Test Summary, and Cryptographic Pre-Pass Receipt Verification.**

Maintained by [Maplore](https://maplore.in) · Contact: [hello@maplore.in](mailto:hello@maplore.in)

---

## 1. Scope of This Document

OpenNISAR publishes an auditable, cryptographically locked **12-day risk ledger** (`ORS-AR6`) across **101 monitored hazard and critical-infrastructure corridors** (50 Himalayan Watch corridors and 51 India & global Earth Pulse corridors).

This specification defines the **public data provenance, output schema, standards alignment, retrospective validation record, and SHA-256 verification protocol** so journalists, researchers, and downstream users can independently verify every published cycle without needing access to internal calibration weights.

- **Open-Source Engine (`Apache-2.0`):** [`crates/opennisar-edge`](crates/opennisar-edge/README.md), [`crates/opennisar-core`](crates/opennisar-core/README.md), and [`crates/opennisar-wasm`](crates/opennisar-wasm/README.md) — the zero-FFI Pure-Rust HDF5 streaming, decoding, and rendering crates.
- **Published Open Data & Receipts (`CC BY 4.0`):** Input NISAR granule IDs, acquisition timestamps, ISO/TS 19159-3 quality flags, EPSG:4326 GeoTIFF COGs, STAC 1.0.0 items, published corridor tiers, retrospective back-test ledger, and locked SHA-256 cycle receipts.

---

## 2. International Standards Alignment

Published corridor records align with three widely adopted scientific and disaster-risk reference frameworks:

1. **Sensor & Processing Provenance — ISO/TS 19159-3 (SAR/InSAR Calibration & Validation):**
   - Every corridor observation traces directly to validated NASA–ISRO NISAR Level-2 products (`CRID P05036`, L-band 24 cm wavelength, 12-day exact repeat orbit).
   - Each published record carries an explicit `iso_19159_flag`, UTC pass timestamp, and direct links to the underlying EPSG:4326 float32 GeoTIFF COG and STAC 1.0.0 item.
2. **Conceptual Risk Framework — IPCC AR6 (`Hazard × Exposure × Vulnerability`):**
   - Published outputs decompose corridor risk into normalized **`Hazard (H)`**, **`Exposure (E)`**, and **`Vulnerability (V)`** indicators (`0.00–1.00`), reflecting measured multi-pass L-band radar change, corridor infrastructure density, and geomorphic setting.
3. **Stepped Output Tiers — World Bank GFDRR Scale:**
   - Corridor scores (`0–100`) map onto four public severity tiers:
     - **`T0` (Baseline):** Routine monitoring (`0%` stepped indicator)
     - **`T1` (Advisory):** Elevated surface deformation or pre-event watch (`30%` stepped indicator)
     - **`T2` (Elevated Watch):** Sustained multi-pass slope creep or basin subsidence (`65%` stepped indicator)
     - **`T3` (Critical Watch):** High-severity deformation threshold reached (`100%` stepped indicator)
   - Published receipts also report model uncertainty estimates (`mc_attach_prob` and `mc_expected_loss_pct`).

---

## 3. Retrospective India Back-Test Ledger (2013–2025)

To provide transparent out-of-sample evidence of hit rate, false-alarm rate, and basis risk, the published index is evaluated against **10 documented Indian events and negative controls** (8 historical disaster corridors + 2 stable control corridors):

- **True Positives (Hits):** `7 / 8` (**87.5% recall**)
- **False Positives (False Alarms):** `0 / 2` (**0.0% false-alarm rate**)
- **Brier Score:** `0.240`
- **Explicit Basis-Risk Disclosure (Miss):** **February 2021 Tapovan–Vishnugad / Rishiganga (Chamoli, Uttarakhand)** — sudden detachment of a high-altitude hanging rock-ice mass above Ronti Gad occurred with minimal multi-pass pre-event surface creep detectable at a 12-day L-band repeat cadence. This miss is preserved explicitly in the published ledger (`india-backtest-ledger.json`, `SHA-256: 85ae9084f889c16647874ef69e87a86f2df01e4b6bf52e44bdaf073627de7612`) so downstream readers understand the physical limits of 12-day repeat radar.

---

## 4. Cryptographic Pre-Pass Receipts & Audit Trail

Every 12-day cycle is scored **before** the target satellite pass arrives and locked with FIPS 180-4 SHA-256 digests so historical forecasts cannot be silently altered retroactively:

| Artifact | Path | SHA-256 Digest (Cycle `2026-C01`) |
| :--- | :--- | :--- |
| Forecast Receipt (JSON) | `/assets/receipts/forecast-cycle-2026-c01.json` | `1b47595783bae8254aff9cd73d0c59e5d7e5a95b1d3df4231533832eb9461358` |
| Forecast Receipt (CSV) | `/assets/receipts/forecast-cycle-2026-c01.csv` | `c34ded13c46425a61c5bf6fa724b1a9ab9496ff288a269bb47947010457d6d0f` |
| India Back-Test Ledger (JSON) | `/assets/receipts/india-backtest-ledger.json` | `85ae9084f889c16647874ef69e87a86f2df01e4b6bf52e44bdaf073627de7612` |

To verify any downloaded receipt locally:

```bash
shasum -a 256 forecast-cycle-2026-c01.json
```

For technical verification questions or institutional inquiries, contact **[hello@maplore.in](mailto:hello@maplore.in)**.
