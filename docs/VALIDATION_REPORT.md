# OpenNISAR — Live L-Band Pilot Validation Report

All subsets below were streamed directly over HTTPS via windowed byte-range reads (signed CloudFront redirect, zero full-granule mirroring), written as local native-grid GeoTIFFs, and recorded with full provenance in PostgreSQL/PostGIS (`runs` + `zonal_stats`).

| AOI | Layer | Product | Native CRS | Track | CRID | Maturity | Shape | COG Size | Stream Time | Valid % | P10 / Median / P90 | Map Plate |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- |
| `mexico_city` | `displacement` | `GUNW` | `EPSG:32614` | `T19-A` | `P05036` | `VALIDATED` | `556x633` | 1144.6 KB | 4.16 s | 97.9% | `-15.413 / 0.000 / 9.153` (`los_displacement_mm`) | [Plate](maps/map_mexico_subsidence.png) |
| `delhi_ncr` | `displacement` | `GUNW` | `EPSG:32644` | `T55-A` | `P05036` | `VALIDATED` | `765x761` | 360.9 KB | 4.10 s | 17.0% | `-5.538 / 0.000 / 6.520` (`los_displacement_mm`) | [Plate](maps/map_delhi_yamuna_motion.png) |
| `joshimath_badrinath` | `offsets` | `GOFF` | `EPSG:32644` | `T55-A` | `P05036` | `VALIDATED` | `492x367` | 292.7 KB | 1.46 s | 27.5% | `-25.987 / -0.321 / 21.817` (`slant_range_offset_m`) | [Plate](maps/map_joshimath_offsets.png) |
| `aravalli_hr_rj` | `coherence` | `GUNW` | `EPSG:32643` | `T34-D` | `P05036` | `VALIDATED` | `2823x3237` | 19692.7 KB | 20.83 s | 62.6% | `0.243 / 0.470 / 0.759` (`wrapped_coherence_20m`) | [Plate](maps/map_aravalli_ridge_20m.png) |
| `venezuela_20260624` | `displacement` | `GUNW` | `EPSG:32620` | `T97-D` | `P05023` | `PROVISIONAL` | `770x3324` | 1802.0 KB | 8.07 s | 17.5% | `-112.582 / 0.000 / 150.171` (`coseismic_los_mm`) | [Plate](maps/map_venezuela_rupture.png) |
| `assam_flood_2026` | `soil_moisture` | `SME2` | `EPSG:6933` | `T141-A` | `P05023` | `PROVISIONAL` | `516x677` | 1074.5 KB | 1.24 s | 0.0% | `0.310 / 0.324 / 0.438` (`soil_moisture_m3_m3`) | [Plate](maps/map_assam_soil_moisture.png) |

## Visual Validation Plates

| Corridor | Radar Output |
| :--- | :--- |
| **Mexico City Basin (`GUNW`)** | ![Mexico City Subsidence](maps/map_mexico_subsidence.png) |
| **Delhi NCR / Yamuna (`GUNW`)** | ![Delhi Yamuna Motion](maps/map_delhi_yamuna_motion.png) |
| **Joshimath–Badrinath (`GOFF`)** | ![Joshimath Offsets](maps/map_joshimath_offsets.png) |
| **Aravalli Ridge (`GUNW` 20 m Coherence)** | ![Aravalli Ridge 20m](maps/map_aravalli_ridge_20m.png) |
| **Northern Venezuela (`GUNW` Coseismic)** | ![Venezuela Rupture](maps/map_venezuela_rupture.png) |
| **Assam Monsoon (`SME2`)** | ![Assam Soil Moisture](maps/map_assam_soil_moisture.png) |
