#![forbid(unsafe_code)]

pub mod auth;
pub mod catalog;
pub mod config;
#[cfg(feature = "db")]
pub mod db;
pub mod error;
pub mod exclusion;
pub mod hdf5_pure;
mod kani_proofs;
pub mod ingest;
pub mod layers;
pub mod events;
pub mod provenance;
pub mod stats;
pub mod validation;

#[cfg(test)]
mod tests {
    use super::*;
    use base64::engine::general_purpose::URL_SAFE_NO_PAD;
    use base64::Engine;
    use chrono::{TimeZone, Utc};
    use provenance::{parse_nisar_filename, Band, Direction, GranuleRecord, Maturity, Product, SeriesProvenance};
    use stats::compute_zonal_stats;

    fn make_jwt(uid: &str, exp: i64) -> String {
        let hdr = URL_SAFE_NO_PAD.encode(r#"{"typ":"JWT","alg":"RS256"}"#);
        let body = URL_SAFE_NO_PAD.encode(format!(r#"{{"uid":"{uid}","exp":{exp}}}"#));
        format!("{hdr}.{body}.sig")
    }

    #[test]
    fn token_expiry_and_redaction() {
        let now = Utc.with_ymd_and_hms(2026, 12, 18, 0, 0, 0).unwrap();
        let valid_jwt = make_jwt("spxlabs", now.timestamp() + 86_400 * 30);
        let tok = auth::EarthdataToken::parse_and_validate(&valid_jwt, now).unwrap();
        assert_eq!(tok.uid, "spxlabs");
        assert!((tok.days_remaining(now) - 30.0).abs() < 0.01);
        assert!(!format!("{tok:?}").contains(&valid_jwt));

        let expired_jwt = make_jwt("spxlabs", now.timestamp() - 60);
        let err = auth::EarthdataToken::parse_and_validate(&expired_jwt, now).unwrap_err();
        assert!(matches!(err, error::OpenNisarError::TokenExpired { .. }));

        let bad = auth::EarthdataToken::parse_and_validate("not-a-jwt", now).unwrap_err();
        assert!(matches!(bad, error::OpenNisarError::TokenMalformed(_)));
    }

    #[test]
    fn parse_real_l_band_and_s_band_filenames() {
        let gunw = parse_nisar_filename(
            "NISAR_L2_PR_GUNW_037_055_A_017_038_4000_SH_20261203T000452_20261203T000526_20261215T000452_20261215T000527_P05036_N_F_J_001.h5",
        )
        .unwrap();
        assert_eq!(gunw.band, Band::L);
        assert_eq!(gunw.product, Product::GUNW);
        assert_eq!(gunw.proc_type, "PR");
        assert_eq!(gunw.track, 55);
        assert_eq!(gunw.direction, Direction::A);
        assert_eq!(gunw.frame, Some(17));
        assert_eq!(gunw.bandwidth_mode.as_deref(), Some("4000"));
        assert_eq!(gunw.polarization.as_deref(), Some("SH"));
        assert_eq!(gunw.crid, "P05036");
        assert!(gunw.sec_time.is_some());

        let gcov = parse_nisar_filename(
            "NISAR_L2_PR_GCOV_037_113_A_011_4005_DHDH_A_20261207T003448_20261207T003523_P05036_N_F_J_001",
        )
        .unwrap();
        assert_eq!(gcov.product, Product::GCOV);
        assert_eq!(gcov.track, 113);
        assert_eq!(gcov.bandwidth_mode.as_deref(), Some("4005"));
        assert_eq!(gcov.polarization.as_deref(), Some("DHDH"));
        assert!(gcov.sec_time.is_none());

        let sband = parse_nisar_filename(
            "NISAR_S2_PR_GUNW_025_055_A_017_026_2000_SH_20260708T000452_20260708T000526_20260720T000452_20260720T000527_P00500_N_F_I_001.h5",
        )
        .unwrap();
        assert_eq!(sband.band, Band::S);
        assert_eq!(sband.crid, "P00500");
    }

    #[test]
    fn series_provenance_flags_mixed_crid_mode_and_rejects_mixed_band() {
        let mk = |id: &str, band: Band, crid: &str, bw: &str, mat: Maturity| GranuleRecord {
            granule_id: id.into(),
            source: "asf".into(),
            band,
            product: Product::GCOV,
            proc_type: "PR".into(),
            maturity: mat,
            crid: crid.into(),
            cycle: Some(37),
            track: 55,
            direction: Direction::A,
            frame: Some(17),
            bandwidth_mode: Some(bw.into()),
            polarization: Some("DHDH".into()),
            ref_time: Utc.with_ymd_and_hms(2026, 12, 1, 0, 0, 0).unwrap(),
            sec_time: None,
            download_url: None,
            s3_url: None,
            size_bytes: None,
            footprint_wkt: None,
            raw_meta: serde_json::json!({}),
        };

        let g1 = mk("g1", Band::L, "P05023", "4005", Maturity::PROVISIONAL);
        let g2 = mk("g2", Band::L, "P05036", "2005", Maturity::VALIDATED);
        let prov = SeriesProvenance::from_granules(&[g1.clone(), g2]).unwrap();
        assert!(prov.mixed_crid_flag);
        assert!(prov.mixed_mode_flag);
        assert!(prov.provisional_flag);
        assert!(prov.flags.contains(&"MIXED_CRID".to_string()));
        assert!(prov.flags.contains(&"MIXED_MODE".to_string()));
        assert!(prov.flags.contains(&"PROVISIONAL".to_string()));

        // Mixing L and S bands in one series MUST fail loudly.
        let gs = mk("gs", Band::S, "P00500", "2005", Maturity::VALIDATED);
        let err = SeriesProvenance::from_granules(&[g1, gs]).unwrap_err();
        assert!(matches!(err, error::OpenNisarError::MixedBandSeries(_)));
    }

    #[test]
    fn zonal_stats_ignores_nan_and_computes_percentiles() {
        let samples = [1.0f32, 2.0, 3.0, 4.0, 5.0, f32::NAN, f32::INFINITY];
        let s = compute_zonal_stats(&samples);
        assert_eq!(s.total_px, 7);
        assert_eq!(s.valid_px, 5);
        assert!((s.valid_share - 5.0 / 7.0).abs() < 1e-6);
        assert!((s.mean.unwrap() - 3.0).abs() < 1e-6);
        assert!((s.median.unwrap() - 3.0).abs() < 1e-6);
        assert!((s.p10.unwrap() - 1.4).abs() < 1e-6);
        assert!((s.p90.unwrap() - 4.6).abs() < 1e-6);
    }

    #[test]
    fn parse_isro_v121_sband_compact_pol_filename() {
        let parsed = parse_nisar_filename(
            "NISAR_S1_PR_RSLC_025_019_D_075_2500_CRNA_A_20260709T124208_20260709T124245_P00500_M_F_I_001.h5",
        )
        .unwrap();
        assert_eq!(parsed.band, Band::S);
        assert_eq!(parsed.product, Product::RSLC);
        assert_eq!(parsed.bandwidth_mode.as_deref(), Some("2500"));
        assert_eq!(parsed.polarization.as_deref(), Some("CRNA"));
        assert_eq!(parsed.crid, "P00500");
        assert!(hdf5_pure::isro_v121::is_sband_compact_pol(
            parsed.polarization.as_deref().unwrap()
        ));
    }
}
