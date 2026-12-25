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
pub fn resolve_gunw_los_deformation(
    handle: &PureHdf5Handle,
    band: Band,
    pol: &str,
) -> Option<String> {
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
pub fn resolve_nesz_path(
    handle: &PureHdf5Handle,
    band: Band,
    product: &str,
    pol: &str,
) -> Option<String> {
    let root = band_root(band);
    let candidates = [
        format!("{root}/{product}/metadata/calibrationInformation/frequencyA/{pol}/noiseEquivalentBackscatter"),
        format!("{root}/{product}/metadata/calibrationInformation/frequencyA/{pol}/nesz"),
    ];
    candidates.into_iter().find(|p| handle.exists(p))
}

/// Resolve ISRO V1.2.1 `rfiMitigation` with fallback to legacy `rfiCorrection`.
pub fn resolve_rfi_mitigation_path(
    handle: &PureHdf5Handle,
    band: Band,
    product: &str,
) -> Option<String> {
    let root = band_root(band);
    let candidates = [
        format!("{root}/{product}/metadata/processingInformation/parameters/rfiMitigation"),
        format!("{root}/{product}/metadata/processingInformation/parameters/rfiCorrection"),
    ];
    candidates.into_iter().find(|p| handle.exists(p))
}

/// Resolve ISRO V1.2.1 `rfiLikelihood` inside `calibrationInformation`.
pub fn resolve_rfi_likelihood_path(
    handle: &PureHdf5Handle,
    band: Band,
    product: &str,
    pol: &str,
) -> Option<String> {
    let root = band_root(band);
    let candidates = [
        format!("{root}/{product}/metadata/calibrationInformation/frequencyA/{pol}/rfiLikelihood"),
        format!("{root}/{product}/metadata/calibrationInformation/frequencyA/rfiLikelihood"),
    ];
    candidates.into_iter().find(|p| handle.exists(p))
}

/// Resolve ISRO V1.2.1 `temporalBaseline` inside `metadata/orbit`.
pub fn resolve_temporal_baseline_path(
    handle: &PureHdf5Handle,
    band: Band,
    product: &str,
) -> Option<String> {
    let root = band_root(band);
    let candidates = [
        format!("{root}/{product}/metadata/orbit/temporalBaseline"),
        format!("{root}/{product}/metadata/identification/temporalBaseline"),
    ];
    candidates.into_iter().find(|p| handle.exists(p))
}

/// Resolve ISRO RTC-corrected `GSLC` or `GCOV` per-pixel `rtcGammaToSigmaFactor` dataset.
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
    matches!(
        pol.trim().to_ascii_uppercase().as_str(),
        "CLNA" | "CRNA" | "CL" | "CR"
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::hdf5_pure::ohdr::MSG_LINK;
    use crate::hdf5_pure::superblock::HDF5_SIGNATURE;
    use crate::layers::cross_band::compare_l_and_s_displacement;
    use std::collections::BTreeMap;
    use std::fs;
    use std::path::PathBuf;
    use std::sync::atomic::{AtomicU64, Ordering};

    static FIXTURE_SEQ: AtomicU64 = AtomicU64::new(0);

    #[derive(Default)]
    struct H5Node {
        children: BTreeMap<String, H5Node>,
    }

    impl H5Node {
        fn insert_path(&mut self, path: &str) {
            let mut cur = self;
            for part in path.split('/').filter(|s| !s.is_empty()) {
                cur = cur.children.entry(part.to_string()).or_default();
            }
        }
    }

    fn encode_link_msg(name: &str, child_addr: u64) -> Vec<u8> {
        // Link message v1, flags=0x00 (hard link, 1-byte name length, no creation order/charset)
        let mut out = Vec::with_capacity(3 + name.len() + 8);
        out.push(1);
        out.push(0x00);
        out.push(name.len() as u8);
        out.extend_from_slice(name.as_bytes());
        out.extend_from_slice(&child_addr.to_le_bytes());
        out
    }

    fn encode_ohdr_v2(links: &[(String, u64)]) -> Vec<u8> {
        let mut chunk0 = Vec::new();
        for (name, addr) in links {
            let data = encode_link_msg(name, *addr);
            chunk0.push(MSG_LINK as u8);
            chunk0.extend_from_slice(&(data.len() as u16).to_le_bytes());
            chunk0.push(0x00); // msg flags
            chunk0.extend_from_slice(&data);
        }
        let mut out = Vec::with_capacity(12 + chunk0.len());
        out.extend_from_slice(b"OHDR");
        out.push(2); // version
        out.push(0x01); // 2-byte chunk0 size, no timestamps/attr phases/creation order
        out.extend_from_slice(&(chunk0.len() as u16).to_le_bytes());
        out.extend_from_slice(&chunk0);
        out.extend_from_slice(&0u32.to_le_bytes()); // checksum trailer
        out
    }

    fn write_node(buf: &mut Vec<u8>, node: &H5Node) -> u64 {
        let mut links = Vec::with_capacity(node.children.len());
        for (name, child) in &node.children {
            let child_addr = write_node(buf, child);
            links.push((name.clone(), child_addr));
        }
        let addr = buf.len() as u64;
        buf.extend_from_slice(&encode_ohdr_v2(&links));
        addr
    }

    /// Build a minimal valid HDF5 v2 file with compact v2 OHDR groups for the given paths.
    fn build_synthetic_hdf5(paths: &[&str]) -> PathBuf {
        let mut root = H5Node::default();
        for p in paths {
            root.insert_path(p);
        }
        // Reserve 48 bytes for Superblock v2 (8 sig + 1 ver + 1 off + 1 len + 1 flags + 4*8 addrs + 4 csum)
        let mut buf = vec![0u8; 48];
        let root_addr = write_node(&mut buf, &root);
        let eof_addr = buf.len() as u64;

        let mut sb = Vec::with_capacity(48);
        sb.extend_from_slice(&HDF5_SIGNATURE);
        sb.push(2); // superblock v2
        sb.push(8); // offset_size
        sb.push(8); // length_size
        sb.push(0); // consistency flags
        sb.extend_from_slice(&0u64.to_le_bytes()); // base_addr
        sb.extend_from_slice(&u64::MAX.to_le_bytes()); // superblock extension addr
        sb.extend_from_slice(&eof_addr.to_le_bytes()); // eof_addr
        sb.extend_from_slice(&root_addr.to_le_bytes()); // root_oh_addr
        sb.extend_from_slice(&0u32.to_le_bytes()); // checksum placeholder
        buf[..48].copy_from_slice(&sb);

        let seq = FIXTURE_SEQ.fetch_add(1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!(
            "opennisar_isro_v121_{}_{}.h5",
            std::process::id(),
            seq
        ));
        fs::write(&path, buf).expect("write synthetic hdf5 fixture");
        path
    }

    #[test]
    fn recognizes_isro_sband_compact_pol_and_roots() {
        assert_eq!(band_root(Band::L), "/science/LSAR");
        assert_eq!(band_root(Band::S), "/science/SSAR");
        assert!(is_sband_compact_pol("CRNA"));
        assert!(is_sband_compact_pol("CLNA"));
        assert!(!is_sband_compact_pol("DHNA"));
        assert!(!is_sband_compact_pol("SHNA"));
    }

    #[test]
    fn resolves_isro_v121_sband_and_lband_paths_in_synthetic_hdf5() {
        let fixture = build_synthetic_hdf5(&[
            "/science/SSAR/GCOV/grids/frequencyA/rtcGammaToSigmaFactor",
            "/science/SSAR/GCOV/metadata/calibrationInformation/frequencyA/CLNA/rfiLikelihood",
            "/science/SSAR/GCOV/metadata/calibrationInformation/frequencyA/CLNA/noiseEquivalentBackscatter",
            "/science/SSAR/GCOV/metadata/calibrationInformation/frequencyA/CLNA/nesz",
            "/science/SSAR/GCOV/metadata/processingInformation/parameters/rfiMitigation",
            "/science/SSAR/GCOV/metadata/processingInformation/parameters/rfiCorrection",
            "/science/SSAR/GUNW/grids/frequencyA/interferogram/CLNA/losDeformation",
            "/science/SSAR/GUNW/grids/frequencyA/unwrappedInterferogram/mask",
            "/science/SSAR/GUNW/metadata/orbit/temporalBaseline",
            "/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/losDeformation",
            "/science/LSAR/GUNW/metadata/calibrationInformation/frequencyA/HH/nesz",
            "/science/LSAR/GUNW/metadata/processingInformation/parameters/rfiCorrection",
            "/science/LSAR/GOFF/grids/frequencyA/pixelOffsets/mask",
        ]);
        let handle = PureHdf5Handle::open(&fixture).expect("open synthetic hdf5");

        // ISRO S-band GCOV RTC factor & calibration metadata
        assert_eq!(
            resolve_gslc_rtc_factor(&handle, Band::S).as_deref(),
            Some("/science/SSAR/GCOV/grids/frequencyA/rtcGammaToSigmaFactor")
        );
        assert_eq!(resolve_gslc_rtc_factor(&handle, Band::L), None);
        assert_eq!(
            resolve_rfi_likelihood_path(&handle, Band::S, "GCOV", "CLNA").as_deref(),
            Some("/science/SSAR/GCOV/metadata/calibrationInformation/frequencyA/CLNA/rfiLikelihood")
        );
        assert_eq!(
            resolve_rfi_likelihood_path(&handle, Band::L, "GUNW", "HH"),
            None
        );

        // V1.2.1 names take precedence over legacy JPL fallbacks
        assert_eq!(
            resolve_nesz_path(&handle, Band::S, "GCOV", "CLNA").as_deref(),
            Some("/science/SSAR/GCOV/metadata/calibrationInformation/frequencyA/CLNA/noiseEquivalentBackscatter")
        );
        assert_eq!(
            resolve_rfi_mitigation_path(&handle, Band::S, "GCOV").as_deref(),
            Some("/science/SSAR/GCOV/metadata/processingInformation/parameters/rfiMitigation")
        );

        // Legacy JPL fallback resolves when only legacy names exist
        assert_eq!(
            resolve_nesz_path(&handle, Band::L, "GUNW", "HH").as_deref(),
            Some("/science/LSAR/GUNW/metadata/calibrationInformation/frequencyA/HH/nesz")
        );
        assert_eq!(
            resolve_rfi_mitigation_path(&handle, Band::L, "GUNW").as_deref(),
            Some("/science/LSAR/GUNW/metadata/processingInformation/parameters/rfiCorrection")
        );

        // Direct losDeformation, V1.2.1 mask, and orbit temporalBaseline
        assert_eq!(
            resolve_gunw_los_deformation(&handle, Band::S, "CLNA").as_deref(),
            Some("/science/SSAR/GUNW/grids/frequencyA/interferogram/CLNA/losDeformation")
        );
        assert_eq!(
            resolve_gunw_los_deformation(&handle, Band::L, "HH").as_deref(),
            Some("/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/losDeformation")
        );
        assert_eq!(
            resolve_v121_mask(&handle, Band::S, "GUNW").as_deref(),
            Some("/science/SSAR/GUNW/grids/frequencyA/unwrappedInterferogram/mask")
        );
        assert_eq!(
            resolve_v121_mask(&handle, Band::L, "GOFF").as_deref(),
            Some("/science/LSAR/GOFF/grids/frequencyA/pixelOffsets/mask")
        );
        assert_eq!(
            resolve_temporal_baseline_path(&handle, Band::S, "GUNW").as_deref(),
            Some("/science/SSAR/GUNW/metadata/orbit/temporalBaseline")
        );
        assert_eq!(resolve_temporal_baseline_path(&handle, Band::L, "GUNW"), None);

        let _ = fs::remove_file(&fixture);
    }

    #[test]
    fn cross_band_parity_handles_all_nan_and_sband_compact_pol() {
        let nan_only = compare_l_and_s_displacement(&[f32::NAN, f32::NAN], &[1.0, f32::NAN], 3.0, 2.0);
        assert_eq!(nan_only.overlap_pixels, 0);
        assert!(!nan_only.agrees_within_uncertainty);
        assert!(nan_only.mean_diff_mm.is_none());

        let exact = compare_l_and_s_displacement(&[-8.0, -8.5, -9.0], &[-8.2, -8.4, -8.9], 2.5, 1.5);
        assert_eq!(exact.overlap_pixels, 3);
        assert!(exact.agrees_within_uncertainty);
        assert!(exact.max_abs_diff_mm.unwrap() < 0.25);
    }
}
