# GNSS Validation Fixture Bundle (`opennisar validate-gnss`)

Deterministic, public-domain synthetic benchmark fixtures formatted to the Nevada Geodetic Laboratory (UNR) `.tenv3` and generic IGS East/North/Up CSV specifications for CI smoke-testing of the ISO/TS 19159-3 validation harness (`crates/opennisar-core/src/validation.rs`).

## Included Stations

| Station | Corridor | Format | Scenario |
| :--- | :--- | :--- | :--- |
| `RITE` | `campi_flegrei_it` | UNR `.tenv3` + NISAR LOS CSV | Active caldera uplift (~+60 mm/yr vertical + subtle horizontal) across 6 epochs |
| `LCK4` | `indo_gangetic_lucknow` | UNR `.tenv3` + NISAR LOS CSV | Steady aquifer subsidence (~-30 mm/yr vertical) across 6 epochs |
| `IISC` | `bengaluru_bedrock` | Generic ENU CSV + NISAR LOS CSV | Stable crystalline bedrock control station (<1 mm RMS) across 5 epochs |

## Provenance & License

- Schema reference: Nevada Geodetic Laboratory (University of Nevada, Reno) `.tenv3` daily position time-series format (public domain scientific data format) and standard IGS ENU CSV (`date_iso,east_m,north_m,up_m`).
- Values in these fixtures are synthetic, deterministic benchmark series generated specifically for OpenNISAR CI verification under Apache-2.0, requiring zero network access or external credentials.

## Local Smoke Command

```bash
cargo run -p opennisar-cli -- validate-gnss \
  --gnss tests/fixtures/gnss/RITE_campi_flegrei.tenv3 \
  --nisar tests/fixtures/gnss/RITE_nisar_los.csv \
  --station RITE \
  --corridor campi_flegrei_it
```
