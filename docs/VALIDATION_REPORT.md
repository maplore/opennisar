# OpenNISAR — Live L-Band Pilot Validation Report

All subsets below were streamed directly over HTTPS via **windowed `rasterio` + GDAL `/vsicurl/`** (signed CloudFront redirect, zero full-granule mirroring), written as **native-grid GeoTIFFs** under `/srv/studio-nisar/data/subsets/`, and recorded with full provenance in PostgreSQL/PostGIS (`runs` + `zonal_stats`).

| AOI | Layer | Product | Native CRS | Track | CRID | Maturity | Shape | COG Size | `/vsicurl/` | Valid % | P10 / Median / P90 | Flags |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- |
| `mexico_city` | `displacement` | `GUNW` | `EPSG:32614` | `T19-A` | `P05036` | `VALIDATED` | `556x633` | 1144.6 KB | 4.16 s | 97.9% | `-15.413 / 0.000 / 9.153` (los_displacement_mm) | — |
| `delhi_ncr` | `displacement` | `GUNW` | `EPSG:32644` | `T55-A` | `P05036` | `VALIDATED` | `765x761` | 360.9 KB | 4.1 s | 17.0% | `-5.538 / 0.000 / 6.520` (los_displacement_mm) | — |
| `joshimath_badrinath` | `offsets` | `GOFF` | `EPSG:32644` | `T55-A` | `P05036` | `VALIDATED` | `492x367` | 292.7 KB | 1.46 s | 27.5% | `-25.987 / -0.321 / 21.817` (slant_range_offset_m) | — |
| `aravalli_hr_rj` | `coherence` | `GUNW` | `EPSG:32643` | `T34-D` | `P05036` | `VALIDATED` | `2823x3237` | 19692.7 KB | 20.83 s | 62.6% | `0.243 / 0.470 / 0.759` (wrapped_coherence_20m) | — |
| `venezuela_20260624` | `displacement` | `GUNW` | `EPSG:32620` | `T97-D` | `P05023` | `PROVISIONAL` | `770x3324` | 1802.0 KB | 8.07 s | 17.5% | `-112.582 / 0.000 / 150.171` (coseismic_los_mm) | PROVISIONAL |
| `assam_flood_2026` | `soil_moisture` | `SME2` | `EPSG:6933` | `T141-A` | `P05023` | `PROVISIONAL` | `516x677` | 1074.5 KB | 1.24 s | 0.0% | `0.310 / 0.324 / 0.438` (soil_moisture_m3_m3) | PROVISIONAL |
