# OpenNISAR — Verified Facts vs. Unverified Assumptions Log

This living register tracks every product-format, physics, and infrastructure assumption. No reader or layer module may hardcode an unverified path, sign convention, unit, or wavelength.

## 1. Verified Directly on Real Granules / Live APIs (18 Dec 2026)

| Item | Status | Evidence |
|---|---|---|
| `GUNW` L-band HDF5 layout (`spec 1.6.0`, `P05036`) | **Verified** | Inspected live Dec 2026 granule: `centerFrequency = 1.239e9 Hz` ($\lambda = 0.241963\text{ m}$), 80 m `unwrappedInterferogram/{POL}/{unwrappedPhase, coherenceMagnitude, connectedComponents, ionospherePhaseScreen, ionospherePhaseScreenUncertainty, validDataMask}` + `mask` (`uint32`), 20 m `wrappedInterferogram/{POL}/{wrappedInterferogram, coherenceMagnitude, validDataMask}`, 80 m `pixelOffsets/{POL}/{slantRangeOffset, alongTrackOffset, correlationSurfacePeak, validDataMask}`, 3D `metadata/radarGrid/{hydrostaticTroposphericPhaseScreen, wetTroposphericPhaseScreen, slantRangeSolidEarthTidesPhase, losUnitVectorX/Y, incidenceAngle, elevationAngle, heightAboveEllipsoid, referenceSlantRange, secondarySlantRange}` (`(20, 687, 702)`). |
| `GCOV` L-band HDF5 layout (`spec 1.6.0`, `P05036`) | **Verified** | Inspected live Dec 2026 granule: `frequencyA` (10 m, `33408x34056`, chunks `512x512`) and `frequencyB` (80 m, `4176x4257`) with `HHHH`, `HVHV` (linear gamma-0 power, `units="1"`), `numberOfLooks`, `mask` (`uint8`), `inputDataExceptionMask` (`uint16`), `rtcGammaToSigmaFactor`, `listOfCovarianceTerms`, `listOfPolarizations`. |
| NASA CMR Pilot AOI Granule Availability | **Verified** | Live CMR queries across all 6 pilot AOIs confirmed `GUNW`, `GCOV`, `SME2` across all 6 AOIs; confirmed `GOFF` is **0** for Mexico City, Aravalli, and Venezuela (present for Joshimath: 104, Delhi T055-A: 33, Assam: 54). Confirmed pre-event + coseismic `GUNW` pairs spanning 24 Jun 2026 Northern Venezuela quakes on both Asc (`T061-A`) and Desc (`T025-D`, `T097-D`). |
| Earthdata Token & ASF Redirect Behavior | **Verified** | JWT `uid=spxlabs` valid (59.0 days remaining); CMR auth `HTTP 200`; ASF `HEAD` returns `HTTP 303 -> d1mv8zhcvry6x4.cloudfront.net -> HTTP 200` (`SME2` 148.9 MB, `GOFF` 1,113.6 MB, `GUNW` 2,340.4 MB). Forwarding `Authorization: Bearer` to CloudFront breaks requests; must strip on redirect. |
| `SME2` Maturity | **Verified** | Only `NISAR_L3_SME2_BETA_V1` and `NISAR_L3_SME2_PROVISIONAL_V1` exist in CMR; no validated collection yet. All outputs must carry `PROVISIONAL`. |

## 2. Unverified Assumptions (Must Verify Before Depending On Them)

| # | Assumption / Gap | Blocker / Next Verification Step | Target Phase |
|---|---|---|---|
| U1 | **Exact `GOFF` HDF5 dataset paths, layer nesting (`layer1..layer3` vs flat), SNR dataset name, units, and fill values** | ASF `nisar.asf.earthdatacloud.nasa.gov` `GET` returned transient `HTTP 502` on 18 Dec 2026 ~05:43 UTC. Must open 1 real `GOFF` granule as soon as ASF `GET` recovers before coding Phase 4 reader. | Phase 1 / Phase 4 |
| U2 | **Exact `SME2` HDF5 dataset paths, EASE-Grid 2.0 CRS/projection metadata, and exact bit-flag definitions (dense veg, rain, urban, snow, ice, water, frozen)** | Same transient ASF `GET 502`. Must open 1 real `SME2` granule and read flag attributes/spec before coding Phase 6 reader. | Phase 1 / Phase 6 |
| U3 | **Remote windowed HTTPS read speed (`GDAL /vsicurl/` vs download→subset→delete) on `studio-01`** | Same transient ASF `GET 502`. Benchmark both paths from `studio-nisar` on first successful `GET` and auto-select faster path. | Phase 1 |
| U4 | **`GUNW` `unwrappedPhase` sign convention & `radarGrid` LUT sign convention (add vs subtract iono, wet/hydrostatic tropo, solid Earth tides)** | Verify directly against NASA–ISRO NISAR L2 GUNW Product Specification v1.6.0 (`description` attributes in HDF5 + official ATBD) and cross-check on Mexico City subsidence (known sinking > 2 cm/month). | Phase 2 |
| U5 | **Exact bitmask definitions for `GUNW` `unwrappedInterferogram/mask` (`uint32`) and `GCOV` `mask` (`uint8`) / `inputDataExceptionMask` (`uint16`)** | Inspect HDF5 `description` / flag attributes on local/fetched granules and official spec before writing masking code. | Phase 2 / Phase 5 |
| U6 | **3D `radarGrid` LUT vertical interpolation height source** | `radarGrid` LUTs are 3D `(heightAboveEllipsoid, y, x)`. Need Copernicus DEM (or `NISAR_L2_STATIC` DEM referenced in `staticLayersDataAccess`) to evaluate the exact height slice per pixel; verify availability of `staticLayersDataAccess` URLs. | Phase 2 |
| U7 | **Bhoonidhi S-band API access status, auth flow, and ISRO `NISAR_S2_*` HDF5 layout differences vs. L-band** | Must ask user for Bhoonidhi API status before Phase 8 and inspect 1 real `NISAR_S2_*` file per product (never assume L-band layout). | Phase 8 |
