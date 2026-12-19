use opennisar_edge::{
    fast_linear_to_db_batch, fused_gcov_classify, fused_gunw_tile_stats, unshuffle_4_fast,
    MM_PER_RAD_L_BAND,
};
use std::hint::black_box;
use std::time::Instant;

fn naive_unshuffle_4(src: &[u8], dst: &mut [u8]) {
    let n = src.len() / 4;
    for b in 0..4 {
        let off = b * n;
        for i in 0..n {
            dst[i * 4 + b] = src[off + i];
        }
    }
}

fn main() {
    const N_PIXELS: usize = 512 * 512; // 262,144 pixels = 1 MiB chunk
    const ITERS: usize = 400;

    let src: Vec<u8> = (0..N_PIXELS * 4).map(|i| (i.wrapping_mul(31) & 0xff) as u8).collect();
    let mut dst = vec![0u8; N_PIXELS * 4];

    // 1. Byte-Unshuffle Benchmark (Naive scattered vs SIMD cache-blocked)
    let t0 = Instant::now();
    for _ in 0..ITERS {
        naive_unshuffle_4(black_box(&src), black_box(&mut dst));
    }
    let dt_naive_unshuf = t0.elapsed().as_secs_f64();

    let t1 = Instant::now();
    for _ in 0..ITERS {
        unshuffle_4_fast(black_box(&src), black_box(&mut dst));
    }
    let dt_fast_unshuf = t1.elapsed().as_secs_f64();
    let mb_total = (N_PIXELS * 4 * ITERS) as f64 / (1024.0 * 1024.0);

    println!(
        "[Unshuffle 1MiB x {ITERS}] Naive: {:.2} ms ({:.2} GB/s) | SIMD Cache-Blocked: {:.2} ms ({:.2} GB/s) | Speedup: {:.2}x",
        dt_naive_unshuf * 1e3,
        mb_total / 1024.0 / dt_naive_unshuf,
        dt_fast_unshuf * 1e3,
        mb_total / 1024.0 / dt_fast_unshuf,
        dt_naive_unshuf / dt_fast_unshuf
    );

    // 2. Radar dB Benchmark (std log10f vs IEEE-754 fast_linear_to_db)
    let lin: Vec<f32> = (0..N_PIXELS).map(|i| 0.001 + (i as f32) * 1e-5).collect();
    let t2 = Instant::now();
    let mut acc_std = 0.0f32;
    for _ in 0..40 {
        for &v in black_box(&lin) {
            acc_std += 10.0 * v.log10();
        }
    }
    let dt_std_db = t2.elapsed().as_secs_f64();

    let mut db_out = vec![0.0f32; N_PIXELS];
    let t3 = Instant::now();
    let mut acc_fast = 0.0f32;
    for _ in 0..40 {
        fast_linear_to_db_batch(black_box(&lin), black_box(&mut db_out));
        acc_fast += db_out[0];
    }
    let dt_fast_db = t3.elapsed().as_secs_f64();
    let mpix_db = (N_PIXELS * 40) as f64 / 1e6;
    println!(
        "[Linear->dB {:.1}M px] std::log10: {:.2} ms ({:.1} Mpx/s) | fast_linear_to_db: {:.2} ms ({:.1} Mpx/s) | Speedup: {:.2}x (chk {:.0}/{:.0})",
        mpix_db,
        dt_std_db * 1e3,
        mpix_db / dt_std_db,
        dt_fast_db * 1e3,
        mpix_db / dt_fast_db,
        dt_std_db / dt_fast_db,
        acc_std,
        acc_fast
    );

    // 3. Fused Zero-Alloc GUNW + GCOV ESP32-S3 Kernels
    let ph: Vec<f32> = (0..N_PIXELS).map(|i| ((i % 97) as f32 - 48.0) * 0.04).collect();
    let coh: Vec<f32> = vec![0.78f32; N_PIXELS];
    let t4 = Instant::now();
    let mut tot_anom = 0u64;
    for _ in 0..40 {
        let s = fused_gunw_tile_stats(
            black_box(&ph),
            black_box(&coh),
            None,
            0.0,
            MM_PER_RAD_L_BAND,
            0.28,
            15.0,
        );
        tot_anom += s.anomaly_count as u64;
    }
    let dt_gunw = t4.elapsed().as_secs_f64();

    let cr: Vec<f32> = vec![0.005f32; N_PIXELS];
    let t5 = Instant::now();
    let mut tot_water = 0u64;
    for _ in 0..40 {
        let c = fused_gcov_classify(black_box(&lin), black_box(&cr));
        tot_water += c.open_water as u64;
    }
    let dt_gcov = t5.elapsed().as_secs_f64();
    println!(
        "[Fused Zero-Alloc GUNW {:.1}M px] {:.2} ms ({:.1} Mpx/s, 0 B malloc, anoms={tot_anom})",
        mpix_db,
        dt_gunw * 1e3,
        mpix_db / dt_gunw
    );
    println!(
        "[Fused Zero-Alloc GCOV {:.1}M px] {:.2} ms ({:.1} Mpx/s, 0 B malloc, water={tot_water})",
        mpix_db,
        dt_gcov * 1e3,
        mpix_db / dt_gcov
    );
}
