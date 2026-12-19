# Hindcast 01 — Bhote Koshi / Rasuwa, Nepal (26 August 2026 Rock-Ice Avalanche)

## Live Pure-Rust HTTPS-Range Reproduction (`opennisar-core::hdf5_pure`)

Executed directly against NASA ASF CloudFront using `PureHdf5Handle::open_http()` (`#![forbid(unsafe_code)]`, zero `libhdf5`, zero full-granule download):

- **Pre-Failure 24-Day Granule:** `NISAR_L2_PR_GOFF_026_098_A_016_028_4000_SH_20260726T233919_20260726T233954_20260819T233918_20260819T233953_P05023_N_F_J_001`
  - **Window:** `2026-07-26` → `2026-08-19` (ends **7 days before** the 26 August 2026 collapse)
  - **Grid:** `4230 × 4311` (`EPSG:32645`, 80 m native UTM), `160 × 160` (`12.8 × 12.8 km`) Langtang Himal / Lhende Khola window
  - **Streaming Latency:** `open_http = 2.37 s`, 3-layer hyperslab (`slantRangeOffset`, `alongTrackOffset`, `snr`) = `2.27 s`, **total = `6.82 s`** (no 1.1 GB file downloaded)
- **Measured Results (SNR ≥ 5):**
  - Valid pixels: **`21,640 / 25,600` (`84.5%`)**
  - Median total offset: **`1.09 m`** (consistent with Meena et al., EGUsphere ~0.96 m 24-day median)
  - 95th percentile: **`1.53 m`**
  - 99th percentile: **`24.30 m`**
  - Pixels ≥ 5.0 m: **`477` pixels** (consistent with localized fast-moving zones reported by NRSC)

## Scientific Takeaway for OpenNISAR
Both published perspectives appear simultaneously in the exact same NASA `GOFF` granule: the watershed-wide median (`1.09 m`) is modest, while the upper tail (`P99 = 24.30 m`, `477` pixels ≥ 5 m) contains strong localized motion/decorrelation anomalies. This proves why **verification (`ONR-Node` quorum → `ONR-Scout` falsification → `Birdie`-weighted human `Reader` corroboration → `Steward` sign-off)** is the core product.
