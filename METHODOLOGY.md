# OpenNISAR Parametric Risk Methodology (`ORS-AR6`)

**Canonical Public Specification for OpenNISAR Pulse, Himalayan Watch Risk Scoring, Retrospective Validation, and Cryptographic Pre-Pass Receipts.**

Maintained by [Maplore](https://maplore.in) · Live Index: [opennisar.org/assets/pulse/index.html](https://opennisar.org/assets/pulse/index.html)

---

## 1. Purpose & Open-Core Boundary

OpenNISAR publishes an open, auditable, cryptographically locked **12-day parametric risk ledger** across **101 critical-infrastructure and hazard corridors** (50 Himalayan Watch corridors + 51 India & global Earth Pulse corridors; 56 Indian infrastructure assets).

- **What is public (`CC BY 4.0`):** Every input NISAR granule ID, pass timestamp, ISO/TS 19159-3 quality flag, EPSG:4326 GeoTIFF COG, STAC 1.0.0 item, `ORS-AR6` score, IPCC AR6 (`H / E / V`) decomposition, 10,000-trial Monte Carlo expected loss, trigger tier, retrospective back-test ledger, and SHA-256 pre-pass receipt.
- **What is open-source (`Apache-2.0`):** `OpenNISAR Core` (`crates/opennisar-edge`, `crates/opennisar-core`, `crates/opennisar-wasm`) — the zero-FFI Pure-Rust HDF5 streaming, decoding, and rendering engine.
- **What is proprietary (`Maplore`):** The commercial parametric calibration weights, 5 km infrastructure asset-buffer valuation curves, and catastrophe-bond / GIFT City SPI structuring engine.

---

## 2. Standards Alignment

No single global certificate governs EO-derived parametric indices. OpenNISAR aligns with the three converging international reference frameworks used by reinsurers, sovereign disaster risk programs, and climate-conditioned catastrophe models:

1. **Sensor & Processing Provenance — ISO/TS 19159-3 (SAR/InSAR Calibration & Validation):**
   - All corridor metrics trace directly back to NASA–ISRO NISAR Level-2 validated products (`CRID P05036`, L-band 24 cm wavelength, 12-day exact repeat orbit).
   - Every corridor record carries an explicit `iso_19159_flag`, pass acquisition timestamp (`UTC`), and direct links to the underlying EPSG:4326 float32 GeoTIFF COG and STAC 1.0.0 item.
2. **Risk Decomposition — IPCC AR6 (`Risk = Hazard × Exposure × Vulnerability`):**
   - **Hazard (`H`, `0.00–1.00`):** Derived from 12-day L-band surface displacement magnitude, spatial anomaly density, and multi-pass persistence across the corridor footprint.
   - **Exposure (`E`, `0.00–1.00`):** Mapped across 5 km critical-infrastructure asset buffers (hydropower dams and spillways, national mountain highways such as NH-7/NH-5/NH-44, coastal ports, industrial corridors, and urban grids).
   - **Vulnerability (`V`, `0.00–1.00`):** Geomorphic fragility class (unconsolidated moraine dams, active rockslide talus, soft coastal alluvium, urban aquifer clay) conditioned on documented prior failure history.
3. **Parametric Payout Structure — World Bank GFDRR Stepped Triggers:**
   - Pre-pass `ORS-AR6` scores (`0–100`) map deterministically onto four stepped parametric tiers:
     - **`T0` (Baseline, `ORS < 40`):** `0%` payout — routine monitoring.
     - **`T1` (Advisory, `ORS 40–61`):** `30%` stepped payout — elevated deformation / pre-event warning.
     - **`T2` (Elevated Watch, `ORS 62–79`):** `65%` stepped payout — sustained multi-pass slope creep or subsidence.
     - **`T3` (Critical Watch, `ORS ≥ 80`):** `100%` stepped payout — critical attachment threshold breached.
   - Each corridor additionally publishes a **10,000-trial Monte Carlo** expected loss (`mc_expected_loss_pct`) and attachment probability (`mc_attach_prob`) reflecting sensor noise and atmospheric phase uncertainty.

---

## 3. Retrospective India Back-Test Ledger (2013–2025)

To quantify hit rate, false-alarm rate, and basis risk transparently, the methodology is evaluated retrospectively against **10 documented Indian events and negative controls** (8 historical catastrophe events + 2 stable control corridors):

- **True Positives (Hits):** `7 / 8` (**87.5% recall**)
- **False Positives (False Alarms):** `0 / 2` (**0.0% false-alarm rate**)
- **Brier Score:** `0.240`
- **Explicit Basis-Risk Disclosure (Miss):** **February 2021 Tapovan–Vishnugad / Rishiganga (Chamoli, Uttarakhand)** — sudden detachment of a high-altitude hanging rock-ice mass above Ronti Gad occurred with minimal multi-pass pre-event surface creep detectable at a 12-day L-band repeat cadence. This event is preserved explicitly in the published ledger (`india-backtest-ledger.json`, `SHA-256: 85ae9084f889c16647874ef69e87a86f2df01e4b6bf52e44bdaf073627de7612`) so underwriters and sponsors can price basis risk directly rather than hiding misses.

---

## 4. Cryptographic Pre-Pass Receipts & Immutable Time-Series Ledger

Every 12-day cycle is scored **before** the target satellite pass arrives and locked with FIPS 180-4 SHA-256 digests:

| Artifact | Canonical URL | SHA-256 Digest (Cycle `2026-C01`) |
| --- | --- | --- |
| Forecast Receipt (JSON) | `/assets/receipts/forecast-cycle-2026-c01.json` | `1b47595783bae8254aff9cd73d0c59e5d7e5a95b1d3df4231533832eb9461358` |
| Forecast Receipt (CSV) | `/assets/receipts/forecast-cycle-2026-c01.csv` | `c34ded13c46425a61c5bf6fa724b1a9ab9496ff288a269bb47947010457d6d0f` |
| India Back-Test Ledger (JSON) | `/assets/receipts/india-backtest-ledger.json` | `85ae9084f889c16647874ef69e87a86f2df01e4b6bf52e44bdaf073627de7612` |

Every 6-hourly autonomous refresh appends new passes and locked digests into immutable PostGIS tables (`corridor_timeseries` keyed by `UNIQUE (site_id, cycle_id, granule_id)` and `receipt_ledger` keyed by `receipt_sha256`), building a permanent, auditable multi-pass record across India's critical infrastructure.
