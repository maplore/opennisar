use std::path::PathBuf;
use std::process::Command;

fn fixtures_dir() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../..")
        .join("tests/fixtures/gnss")
}

fn run_validate_gnss(
    gnss_file: &str,
    nisar_file: &str,
    station: &str,
    corridor: &str,
    max_rms_mm: &str,
    out_path: &PathBuf,
) -> serde_json::Value {
    let dir = fixtures_dir();
    let status = Command::new(env!("CARGO_BIN_EXE_opennisar"))
        .args([
            "validate-gnss",
            "--gnss",
            dir.join(gnss_file).to_str().expect("valid gnss path"),
            "--nisar",
            dir.join(nisar_file).to_str().expect("valid nisar path"),
            "--station",
            station,
            "--corridor",
            corridor,
            "--max-rms-mm",
            max_rms_mm,
            "--out",
            out_path.to_str().expect("valid out path"),
        ])
        .status()
        .expect("run opennisar validate-gnss");
    assert!(
        status.success(),
        "opennisar validate-gnss failed for {station}"
    );
    let raw = std::fs::read_to_string(out_path).expect("read validation receipt JSON");
    serde_json::from_str(&raw).expect("parse validation receipt JSON")
}

#[test]
fn validate_gnss_cli_passes_ngl_and_igs_fixtures_deterministically() {
    let tmp = std::env::temp_dir().join(format!(
        "opennisar_gnss_test_{}",
        std::process::id()
    ));
    std::fs::create_dir_all(&tmp).expect("create temp dir");

    let cases = [
        (
            "RITE_campi_flegrei.tenv3",
            "RITE_nisar_los.csv",
            "RITE",
            "campi_flegrei_it",
            6u64,
        ),
        (
            "LCK4_lucknow.tenv3",
            "LCK4_nisar_los.csv",
            "LCK4",
            "indo_gangetic_lucknow",
            6u64,
        ),
        (
            "IISC_bengaluru.csv",
            "IISC_nisar_los.csv",
            "IISC",
            "bengaluru_bedrock",
            5u64,
        ),
    ];

    for (gnss, nisar, station, corridor, expected_epochs) in cases {
        let out = tmp.join(format!("{station}_receipt.json"));
        let rep = run_validate_gnss(gnss, nisar, station, corridor, "10.0", &out);
        assert_eq!(rep["station_id"], station);
        assert_eq!(rep["corridor_id"], corridor);
        assert_eq!(rep["matched_epochs"], expected_epochs);
        assert_eq!(rep["iso_19159_3_pass"], true);
        let rms = rep["rms_error_mm"].as_f64().expect("rms_error_mm present");
        let bias = rep["mean_bias_mm"].as_f64().expect("bias_mm present");
        assert!(rms < 1.0, "{station} rms too high: {rms}");
        assert!(bias.abs() < 0.5, "{station} bias too high: {bias}");
    }

    // Tight RMS gate (0.1 mm) must deterministically flag ISO gate failure on RITE
    let strict_out = tmp.join("RITE_strict_receipt.json");
    let strict_rep = run_validate_gnss(
        "RITE_campi_flegrei.tenv3",
        "RITE_nisar_los.csv",
        "RITE",
        "campi_flegrei_it",
        "0.1",
        &strict_out,
    );
    assert_eq!(strict_rep["iso_19159_3_pass"], false);

    let _ = std::fs::remove_dir_all(&tmp);
}
