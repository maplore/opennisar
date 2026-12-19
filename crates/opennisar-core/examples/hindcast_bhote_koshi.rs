use opennisar_core::hdf5_pure::PureHdf5Handle;
use std::time::Instant;

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let tok = std::env::var("EARTHDATA_TOKEN").expect("EARTHDATA_TOKEN required");
    // Exact 24-day pre-failure Bhote Koshi / Langtang Himal pair (2026-07-26 -> 2026-08-19, 7 days before 26 Aug 2026 collapse)
    let url = "https://nisar.asf.earthdatacloud.nasa.gov/NISAR/NISAR_L2_GOFF_PROVISIONAL_V1/NISAR_L2_PR_GOFF_026_098_A_016_028_4000_SH_20260726T233919_20260726T233954_20260819T233918_20260819T233953_P05023_N_F_J_001/NISAR_L2_PR_GOFF_026_098_A_016_028_4000_SH_20260726T233919_20260726T233954_20260819T233918_20260819T233953_P05023_N_F_J_001.h5";

    let t0 = Instant::now();
    let h = PureHdf5Handle::open_http(url, Some(&tok)).await?;
    let t_open = t0.elapsed();

    let gid = h.read_string_scalar("/science/LSAR/identification/granuleId")?;
    let xs = h.read_f64_1d("/science/LSAR/GOFF/grids/frequencyA/pixelOffsets/xCoordinates")?;
    let ys = h.read_f64_1d("/science/LSAR/GOFF/grids/frequencyA/pixelOffsets/yCoordinates")?;
    let epsg = h.read_i32_scalar("/science/LSAR/GOFF/grids/frequencyA/pixelOffsets/projection")?;

    // Bhote Koshi / Langtang Himal (28.28N, 85.38E -> UTM 45N ~ E=341000, N=3129000)
    let target_e = 341_000.0;
    let target_n = 3_129_000.0;
    let c_center = xs.iter().enumerate().min_by(|a, b| (a.1 - target_e).abs().partial_cmp(&(b.1 - target_e).abs()).unwrap()).map(|x| x.0).unwrap_or(xs.len() / 2);
    let r_center = ys.iter().enumerate().min_by(|a, b| (a.1 - target_n).abs().partial_cmp(&(b.1 - target_n).abs()).unwrap()).map(|x| x.0).unwrap_or(ys.len() / 2);

    let win = 160u64; // ~12.8 km x 12.8 km around Bhote Koshi / Lhende Khola source slope
    let r0 = (r_center as u64).saturating_sub(win / 2);
    let c0 = (c_center as u64).saturating_sub(win / 2);
    let rows = win.min(ys.len() as u64 - r0);
    let cols = win.min(xs.len() as u64 - c0);

    let ds_rg = "/science/LSAR/GOFF/grids/frequencyA/pixelOffsets/HH/layer1/slantRangeOffset";
    let ds_az = "/science/LSAR/GOFF/grids/frequencyA/pixelOffsets/HH/layer1/alongTrackOffset";
    let ds_snr = "/science/LSAR/GOFF/grids/frequencyA/pixelOffsets/HH/layer1/snr";

    let t1 = Instant::now();
    let rg = h.read_f32_hyperslab_2d(ds_rg, r0, c0, rows, cols, 1, 1)?;
    let az = h.read_f32_hyperslab_2d(ds_az, r0, c0, rows, cols, 1, 1)?;
    let snr = h.read_f32_hyperslab_2d(ds_snr, r0, c0, rows, cols, 1, 1)?;
    let t_read = t1.elapsed();

    let mut mags: Vec<f32> = Vec::new();
    for i in 0..rg.len() {
        if rg[i].is_finite() && az[i].is_finite() && snr[i].is_finite() && snr[i] >= 5.0 {
            let m = (rg[i] * rg[i] + az[i] * az[i]).sqrt();
            if m.is_finite() && m < 50.0 {
                mags.push(m);
            }
        }
    }
    mags.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let n = mags.len();
    let med = if n > 0 { mags[n / 2] } else { f32::NAN };
    let p95 = if n > 0 { mags[(n * 95) / 100] } else { f32::NAN };
    let p99 = if n > 0 { mags[(n * 99) / 100] } else { f32::NAN };
    let gt5 = mags.iter().filter(|&&v| v >= 5.0).count();

    println!("=== HINDCAST 01: BHOTE KOSHI (PURE-RUST HTTP-RANGE HDF5) ===");
    println!("Granule : {gid}");
    println!("Grid    : {}x{} (EPSG:{epsg}) | Window: ({r0},{c0}) {rows}x{cols}", ys.len(), xs.len());
    println!("Timing  : open_http={:.2}s | 3-layer hyperslab={:.2}s | total={:.2}s", t_open.as_secs_f64(), t_read.as_secs_f64(), t0.elapsed().as_secs_f64());
    println!("Valid px: {n}/{} (SNR>=5) | Median={med:.2} m | P95={p95:.2} m | P99={p99:.2} m | Pixels>=5m: {gt5}", rg.len());
    let mut grid = vec![f32::NAN; rg.len()];
    for i in 0..rg.len() {
        if rg[i].is_finite() && az[i].is_finite() && snr[i].is_finite() && snr[i] >= 5.0 {
            let m = (rg[i] * rg[i] + az[i] * az[i]).sqrt();
            if m.is_finite() && m < 50.0 {
                grid[i] = m;
            }
        }
    }
    let mut raw_out = Vec::with_capacity(grid.len() * 4);
    for v in &grid {
        raw_out.extend_from_slice(&v.to_le_bytes());
    }
    std::fs::write("/scratch/bhote_koshi_mag.f32", &raw_out)?;
    Ok(())
}
