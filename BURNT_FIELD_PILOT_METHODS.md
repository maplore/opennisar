# OpenNISAR Burnt-Field Pilot — Punjab & Haryana (Sep–Dec 2026)

**Status:** Provisional Pilot (`P05023+P05036`) · **Window:** `2026-09-15` to `2026-12-15` · **Scale Policy:** Neighbourhood H3-7 (~5.16 km²) and block/tehsil aggregates only — never per-field or per-owner.

## 1. Scientific Question
Radar cannot see flames. This pilot tests whether **NASA-ISRO NISAR L-band backscatter (`GCOV` HH, HV, HV/HH at 20 m) and 20 m interferometric coherence (`GUNW`)** can separate **burnt paddy stubble** from **harvested-unburnt (baled/mulched/standing stubble)**, **ploughed/tilled**, and **irrigated** fields using passes before and after the burn — both at L-band alone and with **Sentinel-1 C-band RTC (`VV`, `VH`, `VH/VV`)** added. No thresholds were tuned to inflate scores; fixed out-of-sample 4-quadrant spatial cross-validation and blind cross-AOI transfer (including a 2.4%-burnt control district) were used throughout.

## 2. Pilot AOIs & Darkness Pass Cadence (`15 Sep – 15 Dec 2026`)
All four AOIs (~20 × 20 km each) lie in UTM Zone 43N (`EPSG:32643`) on an exact shared 20 m grid aligned to NISAR pixel edges:

| AOI ID | Location | Paddy Area | NISAR L-Band Tracks & IST Pass Times | GCOV / GUNW / S1 Passes | VIIRS+MODIS Fires |
|---|---|---:|---|---:|---:|
| `punjab_sangrur_burn` | Sunam–Dirba–Lehragaga, Sangrur (PB) | 38,456 ha (89.5%) | `T156A-F17` (05:43 IST), `T034D-F73` (19:09 IST) | 15 / 15 / 28 | 382 (6 night) |
| `punjab_ferozepur_burn` | Zira–Makhu–Mallanwala, Ferozepur (PB) | 38,418 ha (91.3%) | `T156A-F17` (05:43 IST), `T084A-F17` (05:51 IST), `T135D-F73` (19:17 IST) | 23 / 24 / 16 | 333 (1 night) |
| `haryana_fatehabad_burn` | Ratia–Tohana, Fatehabad (HR) | 38,387 ha (89.2%) | `T156A-F17` (05:43 IST), `T084A-F16` (05:50 IST), `T034D-F74` (19:09 IST) | 22 / 22 / 28 | 62 (13 night) |
| `punjab_hoshiarpur_ctrl` | Hoshiarpur Doaba Control (PB) | 10,717 ha (25.2%) | `T156A-F17` (05:43 IST), `T034D-F73` (19:09 IST), `T135D-F72` (19:17 IST) | 18 / 15 / 20 | 10 (2 night) |

Every NISAR pass occurred in darkness (`05:43–05:51 IST` ascending, `19:09–19:17 IST` descending), delivering a 2–5 day combined revisit in Ferozepur and Fatehabad and a 3–9 day revisit in Sangrur. Across 1,131 VIIRS (`VNP14IMG`, `VJ114IMG`, `VJ214IMG`) and MODIS (`MOD14`, `MYD14`) granules scanned, only 1 daytime fire in Sangrur occurred before noon IST; >95% of polar detections occurred between 12:00 and 16:30 IST. (Geostationary Himawari-9 / INSAT-3DR active-fire feeds were not available on public NASA CMR endpoints.)

## 3. Ground Truth Construction (4 Strictly Separate Classes)
Multi-date 0%-cloud Copernicus Sentinel-2 L2A cubes (8–9 clear dates per AOI: `Sep 18 → Oct 18 → Oct 28 → Nov 2 → Nov 7 → Nov 17 → Nov 22 → Dec 7/14`, honoring `earthsearch:boa_offset_applied=True` exact BOA reflectance) were cross-calibrated directly against date-matched VIIRS fire pixels (`<=120 m`) and Hoshiarpur unburnt harvest transitions. Inside the kharif paddy cropland mask (`early NDVI >= 0.48` and `post-harvest NDVI <= 0.30`, excluding water), pixels were separated into four mutually exclusive classes:
1. **Burnt (`Class 1`):** `NBR <= -0.16`, `BAIS2 >= 0.89`, `NDTI <= +0.015` (cellulose straw absorption destroyed), `albedo <= 0.205`, `MNDWI <= -0.25`, and `dNBR <= -0.12`, connected `>= 4 px` (`0.16 ha`). Result: **65.9%** of paddy burnt in Sangrur, **62.5%** in Ferozepur, **48.4%** in Fatehabad, and **2.4%** in Hoshiarpur control — consistent with iForest's Dec 2026 Punjab range (47%–69%). Over 92–95% of burnt pixels were already harvested before burning.
2. **Harvested-Unburnt (`Class 2`):** Harvested paddy retaining bright dry straw signature (`NDTI >= +0.045`, `NBR > -0.11`, `BAIS2 < 0.88`) and >500 m from any VIIRS/MODIS fire.
3. **Ploughed / Tilled Unburnt (`Class 3`):** Harvested paddy transitioning to bare mineral soil (`BSI >= 0.15`, `NDTI` drop to `0.005–0.075`, `NBR >= -0.13`, `BAIS2 <= 0.86`, `albedo >= 0.175`), >500 m from fire.
4. **Irrigated / Pre-Sowing Wet Unburnt (`Class 4`):** Harvested paddy showing sharp `rauni` irrigation wetting (`dMNDWI >= +0.10` or `MNDWI >= -0.28`, darkening `dalb <= -0.025`, non-char `NBR >= -0.12`, `BAIS2 <= 0.86`), >500 m from fire.

## 4. What Worked, What Did Not, and What Radar Cannot Tell Apart

### What Worked
- **Burnt vs Harvested-Unburnt separates strongly at L-band alone:** Burning removes standing stalks and dries topsoil, dropping L-band `HH` by `4.3–5.1 dB` (to `-14.7 to -16.4 dB` vs `-10.3 to -11.4 dB` unburnt), `HV` by `4.1–4.8 dB`, and 20 m `GUNW` coherence from `0.39–0.46` down to `0.24–0.29`. Out-of-sample 4-quadrant spatial CV pairwise **ROC-AUC = `0.932–0.969` (L-only)** and **`0.954–0.974` (L+C)**. Even a plain linear logistic regression on L-band alone reaches `0.878–0.943` overall AUC.
- **Both `GCOV` backscatter and `GUNW` 20 m coherence add independent skill:** Ablation in Fatehabad shows `GCOV` backscatter alone (`AUC 0.795`), `GUNW` 20 m coherence alone (`AUC 0.816`), and `GCOV + GUNW` combined (`AUC 0.859`).
- **Adding Sentinel-1 C-band (`5.6 cm`) consistently helps where ploughing is common:** Smooth burnt ash produces lower C-band `VH` (`-19.6 to -20.9 dB`) and deeper `Δ(VH/VV)` drops (`-2.0 to -2.3 dB`) than rough ploughed soil clods (`-18.6 to -19.2 dB`). Adding C-band raises Fatehabad blind cross-AOI AUC from `0.849 → 0.890` (cutting overall FPR `36.6% → 26.2%`) and halves blind FPR on the Hoshiarpur control from `6.9% → 3.1%`.
- **Neighbourhood H3-7 (~5.16 km²) burnt share tracks optical truth closely across the 2%–78% burn gradient:** Across all **367 H3-7 cells** in the four AOIs, radar vs Sentinel-2 burnt share achieves **Pearson `r = 0.954` (`R² = 0.910`, MAE `10.1 pp`) at L-band alone** and **`r = 0.969` (`R² = 0.939`, MAE `9.3 pp`) with L+C**.

### What Did Not Work / What Radar Cannot Reliably Tell Apart
- **Ploughed (tilled) unburnt soil is the primary physical confuser:** Deep tillage also destroys stubble volume scattering and breaks interferometric coherence (`0.31–0.36`), leaving only a `0.5–1.6 dB` L-band gap between burnt ash and freshly ploughed bare soil. Pairwise `Burnt vs Ploughed` AUC drops to **`0.816–0.855` (L-only)** (`15.4%–34.4%` within-AOI FPR; `27.5%–56.9%` blind cross-AOI FPR on ploughed pixels), improving to **`0.859–0.880`** with C-band added.
- **Systematic `+9.2 to +9.9 pp` positive burnt-area bias:** Radar predicts `+7.5 to +15.0 pp` higher burnt share than strict Sentinel-2 char truth (`73.5% vs 65.9%` in Sangrur; `63.4% vs 48.4%` in Fatehabad; `6.3% vs 2.4%` blind L+C in Hoshiarpur). This reflects both tillage false positives and burnt fields ploughed within 2–5 days before the next optical overpass.
- **Low-prevalence precision collapse in low-burn districts:** On the 2.4%-burnt Hoshiarpur control, blind L+C achieves 96.9% specificity (`FPR = 3.1%`), yet precision is only `46.1%` (`35.7%` L-only) by Bayes' rule because unburnt pixels outnumber burnt pixels ~40:1. Radar burnt-area maps should **never** be used for per-field enforcement or attribution.

### Quantitative Validation Summary (Out-of-Sample Spatial CV & Blind Transfer)
| AOI | Spatial CV L-only (Prec / Rec / AUC / FPR) | Spatial CV L+C (Prec / Rec / AUC / FPR) | Burnt vs Harv-Unburnt AUC (L / L+C) | Burnt vs Ploughed AUC (L / L+C) | Blind Cross-AOI AUC (L / L+C) | H3-7 MAE (L / L+C) |
|---|---|---|---|---|---|---|
| `punjab_sangrur_burn` | `0.982 / 0.893 / 0.942 / 0.150` | `0.983 / 0.897 / 0.952 / 0.140` | `0.968 / 0.973` | `0.816 / 0.859` | `0.929 / 0.945` | `7.7 / 7.8 pp` |
| `punjab_ferozepur_burn` | `0.980 / 0.883 / 0.940 / 0.155` | `0.981 / 0.895 / 0.950 / 0.143` | `0.969 / 0.974` | `0.855 / 0.880` | `0.925 / 0.943` | `9.8 / 10.3 pp` |
| `haryana_fatehabad_burn` | `0.923 / 0.822 / 0.886 / 0.214` | `0.941 / 0.847 / 0.920 / 0.166` | `0.932 / 0.954` | `0.826 / 0.875` | `0.849 / 0.890` | `14.9 / 14.9 pp` |
| `punjab_hoshiarpur_ctrl` | `0.301 / 0.752 / 0.915 / 0.110` | `0.366 / 0.749 / 0.926 / 0.082` | `0.956 / 0.964` | `0.849 / 0.877` | `0.909 / 0.900` | `8.0 / 3.8 pp` |

*(Note: High raw precision in Sangrur/Ferozepur reflects their high burnt base rate among clean labeled pixels; specificity `1 - FPR`, ROC-AUC, and the 2.4%-burnt Hoshiarpur control precision `30–46%` are reported alongside to avoid base-rate inflation.)*

## 5. Missed-Fire Audit (Radar + Sentinel-2 Agreement With No VIIRS/MODIS Within 500 m)
Counting spatially coherent patches (`>= 0.24 ha`, `>= 6 px`) independently marked burnt by **both** out-of-sample SAR (`L+C`) and Sentinel-2 optical char with **zero VIIRS (`VNP14IMG`/`VJ114IMG`/`VJ214IMG`) or MODIS (`MOD14`/`MYD14`) active-fire detections within 500 m** across the entire season:
- **Sangrur (`punjab_sangrur_burn`):** **1,087 of 1,882** agreed burnt patches (**`57.8%`**, `14,280 ha`; L-only: `1,101 / 1,896 = 58.1%`, `14,206 ha`).
- **Ferozepur (`punjab_ferozepur_burn`):** **1,124 of 2,093** agreed burnt patches (**`53.7%`**, `14,198 ha`; L-only: `1,172 / 2,175 = 53.9%`, `14,008 ha`).
- **Fatehabad (`haryana_fatehabad_burn`):** **4,328 of 4,623** agreed burnt patches (**`93.6%`**, `14,754 ha`; L-only: `4,583 / 4,893 = 93.7%`, `14,292 ha`).
- **Combined across the 3 paddy-belt AOIs:** **6,539 patches (`43,232 ha`)** at L+C (**6,856 patches / `42,506 ha`** at L-only) confirmed burnt by both radar and optical imagery without any VIIRS/MODIS active-fire match within 500 m.
- **Hoshiarpur Control (`punjab_hoshiarpur_ctrl`):** Only `109 ha` (`L+C`) / `157 ha` (`L-only`) agreed burnt across 10,717 ha of paddy (`1.0–1.5%`).

## 6. Mandatory Public Limits
1. **Radar maps the field after the fire.** It does not detect flames or provide real-time fire alerts.
2. **A 2 to 4 day revisit is not round the clock.** NISAR crosses Punjab/Haryana in darkness (`05:43–05:51` and `19:09–19:17 IST`), closing cloud/smoke gaps after evening burns, not providing continuous thermal watch.
3. **Burnt-area maps do not give emissions.** Stubble load, cutting height, residue moisture, and combustion efficiency vary sharply by variety and harvester.
4. **Results are neighbourhood-scale aggregates only.** Public products are aggregated strictly to H3 resolution-7 (~5.16 km²) hex cells and block/tehsil totals; no per-field or per-owner labels are published.

*Data provenance: NASA-ISRO NISAR L2 GCOV/GUNW (`P05023+P05036`), Microsoft Planetary Computer Sentinel-1 C-band RTC, NASA LPDAAC VIIRS (`VNP14IMG`, `VJ114IMG`, `VJ214IMG`) & MODIS (`MOD14`, `MYD14`), and AWS Copernicus Sentinel-2 L2A ("Contains modified Copernicus Sentinel data 2026").*
