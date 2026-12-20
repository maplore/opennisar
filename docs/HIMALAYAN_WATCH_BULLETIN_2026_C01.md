# OpenNISAR Watch — Himalayan Arc Bulletin #01 (Cycle 2026-C01)

> **Issued:** 2026-12-20 12:06 UTC · **Sensor:** NASA–ISRO NISAR L-Band (24 cm, Validated `P05036`) · **License:** `CC BY 4.0`
> **Scope:** 49 live Himalayan hazard corridors streamed over HTTPS Byte-Range (`opennisar-core`, zero `libhdf5`) across Sikkim, Nepal, Uttarakhand, Himachal Pradesh, Bhutan, Ladakh, Arunachal Pradesh, and Jammu & Kashmir.

## Executive Summary

- **Corridors Monitored Live:** `49` active Himalayan corridors (`43` steep-slope GOFF offset corridors + `6` intermontane GUNW urban basins).
- **Processing & Provenance:** Every corridor was streamed directly from NASA ASF CloudFront using `opennisar-core` (pure Rust, `#![forbid(unsafe_code)]`, `0` C libraries, Kani formally verified) — all 75 global & Himalayan targets completed in **91 seconds** with zero multi-GB granule downloads.
- **Verification Calibration:** All automated flags are calibrated against **558 active blind Birdies** (historical Himalayan slope failures + verified stable slopes) before escalation to human domain stewards.
- **Scientific Notice:** Steep Himalayan topography (>35° slope) introduces L-band radar layover and shadow. High pixel-offset counts (`>= 5 m`) represent screening watch-list priorities requiring multi-pass persistence checks and local ground truth — **not** evacuation-grade warnings.

## Top 15 Priority Himalayan Slope Corridors (Dec 2026 Pass)

| Rank | Corridor | Region | Category | Median Shift | Pixels `>= 5 m` | Valid Px | CRID | GeoTIFF (COG) |
| ---: | :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- |
| 1 | **Satopanth Glacier & Tal** | Chamoli, Uttarakhand | Glacial Lakes | `33.30 m` | `10,645` | `16,327` | `P05036` | `satopanth_tal.tif` (79.0 KB) |
| 2 | **Mugling–Narayangadh Corridor** | Chitwan, Nepal | Highways & Dams | `78.29 m` | `10,307` | `14,036` | `P05036` | `mugling_narayangadh.tif` (64.5 KB) |
| 3 | **Chamlang South Tsho** | Khumbu, Nepal | Glacial Lakes | `1.89 m` | `7,204` | `17,514` | `P05036` | `chamlang_south.tif` (79.9 KB) |
| 4 | **Gepang Gath Glacial Lake** | Lahaul, Himachal | Glacial Lakes | `1.13 m` | `7,121` | `20,505` | `P05036` | `gepang_gath.tif` (88.4 KB) |
| 5 | **Chorabari & Kedarnath** | Rudraprayag, Uttarakhand | Glacial Lakes | `1.35 m` | `6,952` | `20,114` | `P05036` | `chorabari_kedarnath.tif` (88.7 KB) |
| 6 | **Samudra Tapu Lake** | Lahaul-Spiti, Himachal | Glacial Lakes | `0.78 m` | `6,409` | `22,836` | `P05036` | `samudra_tapu.tif` (90.6 KB) |
| 7 | **Seti Gorge / Annapurna IV** | Kaski, Nepal | Active Slopes | `0.72 m` | `6,347` | `18,454` | `P05036` | `seti_annapurna.tif` (83.8 KB) |
| 8 | **Zemu Glacier Valley** | North Sikkim, India | Active Slopes | `0.88 m` | `5,839` | `22,136` | `P05036` | `zemu_kanchenjunga.tif` (89.0 KB) |
| 9 | **Melamchi Valley Headwaters** | Sindhupalchok, Nepal | Active Slopes | `1.59 m` | `5,761` | `19,026` | `P05036` | `melamchi_headwaters.tif` (81.4 KB) |
| 10 | **Raunthi Peak / Rishiganga** | Chamoli, Uttarakhand | Active Slopes | `0.27 m` | `5,152` | `22,472` | `P05036` | `raunthi_rishiganga.tif` (90.1 KB) |
| 11 | **Langtang Lirung Headwall** | Rasuwa, Nepal | Active Slopes | `1.23 m` | `5,033` | `17,699` | `P05036` | `langtang_lirung.tif` (74.9 KB) |
| 12 | **Raphstreng Tsho** | Lunana, Bhutan | Glacial Lakes | `0.62 m` | `4,937` | `21,965` | `P05036` | `raphstreng_tsho.tif` (84.8 KB) |
| 13 | **Joshimath–Badrinath NH-7** | Chamoli, Uttarakhand | Highways & Dams | `96.62 m` | `4,723` | `5,436` | `P05036` | `joshimath_badrinath.tif` (28.3 KB) |
| 14 | **Thorthormi Glacial Lake** | Lunana, Bhutan | Glacial Lakes | `0.61 m` | `4,509` | `22,219` | `P05036` | `thorthormi_tsho.tif` (84.1 KB) |
| 15 | **Nathpa–Jhakri Sutlej Gorge** | Shimla / Kinnaur, HP | Highways & Dams | `0.60 m` | `4,490` | `19,701` | `P05036` | `nathpa_jhakri.tif` (83.9 KB) |

## Intermontane Urban Basins (L-Band GUNW Interferometry)

| Basin | Region | Metric Summary | CRID | GeoTIFF (COG) |
| :--- | :--- | :--- | :--- | :--- |
| **Kathmandu Valley Basin** | Nepal | -15.5 mm median · ±25 mm scale · 3,211 valid px · 5.5 s | `P05036` | `kathmandu_basin.tif` (14.4 KB) |
| **Dehradun Intermontane Basin** | Uttarakhand, India | +216.1 mm median · ±25 mm scale · 25,409 valid px · 8.5 s | `P05036` | `dehradun_doon.tif` (71.8 KB) |
| **Shimla Ridge & Slopes** | Himachal Pradesh | +209.9 mm median · ±25 mm scale · 25,435 valid px · 6.9 s | `P05036` | `shimla_ridge.tif` (72.9 KB) |
| **Gangtok Urban Slopes** | Sikkim, India | +220.5 mm median · ±25 mm scale · 24,865 valid px · 16.4 s | `P05036` | `gangtok_slopes.tif` (74.7 KB) |
| **Srinagar & Jhelum Basin** | Jammu & Kashmir | -896.5 mm median · ±25 mm scale · 23,280 valid px · 6.2 s | `P05036` | `srinagar_jhelum.tif` (62.8 KB) |
| **Pokhara Sinkhole Basin** | Kaski, Nepal | -51.5 mm median · ±25 mm scale · 21,582 valid px · 5.8 s | `P05036` | `pokhara_karst.tif` (75.5 KB) |

## Institutional Collaboration (MoES · NDMA · Wadia Institute · ICIMOD · NRSC)

All 49 Himalayan corridors and 24 global Archive scenes are published as open `EPSG:4326` Cloud-Optimized GeoTIFFs (COGs) and a STAC 1.0.0 catalog under `CC BY 4.0`. Institutional partners can ingest live 12-day corridor updates directly via our STAC catalog or Streamable HTTP MCP connector (`POST /mcp`).
