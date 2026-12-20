//! ISRO L&S Band Level-1 & Level-2 Data Product Format Document V1.2.1
//! (ISRO-SAC-PR-NISAR-2024-051, 21 April 2025) HDF5 dataset path resolver.
//!
//! Harmonizes ISRO-generated (`I`) and NASA/JPL-generated (`J`) granules:
//! - Direct `losDeformation` dataset inside ISRO `GUNW`/`RUNW` `interferogram` groups
//! - `mask` layer on `GUNW`/`GOFF`/`RIFG`/`RUNW`/`ROFF`
//! - `rtcGammaToSigmaFactor` on ISRO RTC-corrected `GSLC` (gamma0 -> sigma0)
//! - V1.2.1 renames with legacy JPL fallback:
//!   * `noiseEquivalentBackscatter` <-> `nesz`
//!   * `rfiMitigation` <-> `rfiCorrection`
//!   * `rfiLikelihood` in `calibration`
//!   * `temporalBaseline` in `orbit`

use super::PureHdf5Handle;
use crate::provenance::Band;

/// Resolve the band root group prefix (`/science/LSAR` or `/science/SSAR`).
pub fn band_root(band: Band) -> &'static str {
    match band {
        Band::L => "/science/LSAR",
        Band::S => "/science/SSAR",
    }
}

/// Return the first existing HDF5 path from `candidates`, or `None`.
pub fn first_existing<'a>(handle: &PureHdf5Handle, candidates: &[&'a str]) -> Option<&'a str> {
    candidates.iter().copied().find(|p| handle.exists(p))
}

/// Resolve the LOS deformation dataset path on ISRO V1.2.1 `GUNW` (if present).
/// JPL granules compute displacement from `unwrappedPhase`; ISRO V1.2.1 also
/// ships `losDeformation` directly inside the `interferogram` group.
pub fn resolve_gunw_los_deformation(handle: &PureHdf5Handle, band: Band, pol: &str) -> Option<String> {
    let root = band_root(band);
    let candidates = [
        format!("{root}/GUNW/grids/frequencyA/unwrappedInterferogram/{pol}/losDeformation"),
        format!("{root}/GUNW/grids/frequencyA/interferogram/{pol}/losDeformation"),
        format!("{root}/GUNW/grids/frequencyA/interferogram/losDeformation"),
    ];
    candidates.into_iter().find(|p| handle.exists(p))
}

/// Resolve the `mask` dataset path added in ISRO V1.2.1 for `GUNW` or `GOFF`.
pub fn resolve_v121_mask(handle: &PureHdf5Handle, band: Band, product: &str) -> Option<String> {
    let root = band_root(band);
    let candidates = [
        format!("{root}/{product}/grids/frequencyA/unwrappedInterferogram/mask"),
        format!("{root}/{product}/grids/frequencyA/pixelOffsets/mask"),
        format!("{root}/{product}/grids/frequencyA/mask"),
    ];
    candidates.into_iter().find(|p| handle.exists(p))
}

/// Resolve ISRO V1.2.1 `noiseEquivalentBackscatter` with fallback to legacy `nesz`.
pub fn resolve_nesz_path(handle: &PureHdf5Handle, band: Band, product: &str, pol: &str) -> Option<String> {
    let root = band_root(band);
    let candidates = [
        format!("{root}/{product}/metadata/calibrationInformation/frequencyA/{pol}/noiseEquivalentBackscatter"),
        format!("{root}/{product}/metadata/calibrationInformation/frequencyA/{pol}/nesz"),
    ];
    candidates.into_iter().find(|p| handle.exists(p))
}

/// Resolve ISRO V1.2.1 `rfiMitigation` with fallback to legacy `rfiCorrection`.
pub fn resolve_rfi_mitigation_path(handle: &PureHdf5Handle, band: Band, product: &str) -> Option<String> {
    let root = band_root(band);
    let candidates = [
        format!("{root}/{product}/metadata/processingInformation/parameters/rfiMitigation"),
        format!("{root}/{product}/metadata/processingInformation/parameters/rfiCorrection"),
    ];
    candidates.into_iter().find(|p| handle.exists(p))
}

/// Resolve ISRO RTC-corrected `GSLC` per-pixel `rtcGammaToSigmaFactor` dataset.
pub fn resolve_gslc_rtc_factor(handle: &PureHdf5Handle, band: Band) -> Option<String> {
    let root = band_root(band);
    let candidates = [
        format!("{root}/GSLC/grids/frequencyA/rtcGammaToSigmaFactor"),
        format!("{root}/GCOV/grids/frequencyA/rtcGammaToSigmaFactor"),
    ];
    candidates.into_iter().find(|p| handle.exists(p))
}

/// Returns `true` if a 4-character NISAR polarization token represents S-band
/// compact circular polarization (`CLNA` = LH/LV or `CRNA` = RH/RV).
pub fn is_sband_compact_pol(pol: &str) -> bool {
    matches!(pol.trim().to_ascii_uppercase().as_str(), "CLNA" | "CRNA" | "CL" | "CR")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn recognizes_isro_sband_compact_pol_and_roots() {
        assert_eq!(band_root(Band::L), "/science/LSAR");
        assert_eq!(band_root(Band::S), "/science/SSAR");
        assert!(is_sband_compact_pol("CRNA"));
        assert!(is_sband_compact_pol("CLNA"));
        assert!(!is_sband_compact_pol("DHNA"));
        assert!(!is_sband_compact_pol("SHNA"));
    }
}
