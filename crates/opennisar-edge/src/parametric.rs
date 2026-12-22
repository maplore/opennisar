//! Pure-Rust, `#![no_std]`, `#![forbid(unsafe_code)]` Parametric Risk & Calculation Agent
//! aligned with:
//!   - IPCC AR6: Risk = f(Hazard, Exposure, Vulnerability)
//!   - ISO/TS 19159-3: SAR/InSAR calibration, valid-pixel ratio & high-relief layover flags
//!   - World Bank / GFDRR (2015, 2017): Named-peril stepped parametric triggers +
//!     10,000-trial deterministic Monte Carlo exceedance & expected-loss appraisal
//!   - FIPS 180-4 SHA-256: Zero-dependency cryptographic forecast & back-test receipts.

/// Signal unit parsed from validated NISAR L2 products (CRID P05036).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SignalUnit {
    Backscatter,
    CmPerYear,
    CmPerPass,
    HighReliefMeters,
    Meters,
    Index,
}

/// Risk tier classification for pre-pass forecasts.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RiskTier {
    CriticalWatch,
    Elevated,
    Advisory,
    Baseline,
}

impl RiskTier {
    #[inline]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::CriticalWatch => "CRITICAL WATCH",
            Self::Elevated => "ELEVATED",
            Self::Advisory => "ADVISORY",
            Self::Baseline => "BASELINE",
        }
    }
}

/// Input parameters for a single corridor or retrospective event evaluation.
#[derive(Debug, Clone, Copy)]
pub struct ParametricInput {
    pub signal_val: f32,
    pub unit: SignalUnit,
    pub is_watch: bool,
    pub px_ge_5m: u32,
    pub valid_px: u32,
    pub passes_count: u8,
    pub exposure: f32,
    pub vulnerability: f32,
    pub seed: u64,
}

/// Deterministic output from the OpenNISAR Parametric Calculation Agent.
#[derive(Debug, Clone, Copy)]
pub struct ParametricAssessment {
    pub ors_score: u8,
    pub risk_tier: RiskTier,
    pub ipcc_hazard: f32,
    pub ipcc_exposure: f32,
    pub ipcc_vulnerability: f32,
    pub p_exceed_12d: f32,
    pub mc_attach_prob: f32,
    pub mc_expected_loss_pct: f32,
    pub parametric_tier: u8,
    pub parametric_payout_pct: u8,
    pub iso_19159_flag: &'static str,
}

#[inline]
fn clamp_f32(v: f32, lo: f32, hi: f32) -> f32 {
    if v < lo { lo } else if v > hi { hi } else { v }
}

/// `#![no_std]` fast `exp(x)` (4th-order range-reduced polynomial, <0.2% error in [-10, 10]).
#[inline]
fn fast_exp(x: f32) -> f32 {
    let x = clamp_f32(x, -16.0, 16.0);
    // exp(x) = 2^(x / ln2)
    let k = x * 1.442_695_04_f32;
    let ki = if k >= 0.0 { k as i32 } else { (k as i32) - 1 };
    let kf = k - (ki as f32);
    let r = kf * 0.693_147_18_f32;
    let poly = 1.0 + r * (1.0 + r * (0.5 + r * (0.166_666_67 + r * 0.041_666_67)));
    let scale = f32::from_bits((((ki + 127).clamp(1, 254)) as u32) << 23);
    poly * scale
}

/// `#![no_std]` deterministic `xorshift64*` PRNG for reproducible Monte Carlo trials.
#[inline]
fn xorshift64(state: &mut u64) -> u64 {
    let mut x = *state;
    if x == 0 { x = 0x9E37_79B9_7F4A_7C15; }
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    *state = x;
    x.wrapping_mul(0x2545_F491_4F6C_DD1D)
}

/// Approximate standard normal N(0,1) via Irwin-Hall (sum of 12 uniforms - 6), zero trig/libm.
#[inline]
fn next_normal(state: &mut u64) -> f32 {
    let mut sum = 0.0_f32;
    let mut i = 0;
    while i < 12 {
        let u = ((xorshift64(state) >> 40) as f32) * (1.0 / 16_777_216.0);
        sum += u;
        i += 1;
    }
    sum - 6.0
}

/// Stepped World Bank / GFDRR named-peril parametric trigger (Tier 0..3).
#[inline]
pub fn stepped_trigger(unit: SignalUnit, val: f32, anom_ratio: f32) -> (u8, u8) {
    match unit {
        SignalUnit::Backscatter => (0, 0),
        SignalUnit::CmPerYear => {
            if val >= 12.0 { (3, 100) }
            else if val >= 8.0 { (2, 65) }
            else if val >= 4.0 { (1, 30) }
            else { (0, 0) }
        }
        SignalUnit::CmPerPass => {
            if val >= 2.2 { (3, 100) }
            else if val >= 1.6 { (2, 65) }
            else if val >= 1.1 { (1, 30) }
            else { (0, 0) }
        }
        SignalUnit::HighReliefMeters | SignalUnit::Meters | SignalUnit::Index => {
            if val >= 1.4 || (unit == SignalUnit::HighReliefMeters && anom_ratio >= 0.08) {
                (3, 100)
            } else if val >= 0.9 {
                (2, 65)
            } else if val >= 0.5 {
                (1, 30)
            } else {
                (0, 0)
            }
        }
    }
}

/// Evaluate IPCC AR6 `ORS-AR6` score, stepped parametric trigger, ISO 19159-3 flag,
/// and 10,000-trial Monte Carlo exceedance & expected-loss appraisal.
pub fn evaluate_parametric(inp: ParametricInput) -> ParametricAssessment {
    let h_mag = match inp.unit {
        SignalUnit::CmPerYear => clamp_f32(inp.signal_val / 16.0, 0.0, 1.0),
        SignalUnit::CmPerPass => clamp_f32(inp.signal_val / 2.6, 0.0, 1.0),
        SignalUnit::Backscatter => 0.18,
        SignalUnit::HighReliefMeters => 0.72,
        SignalUnit::Meters => {
            let denom = if inp.is_watch { 1.75 } else { 3.5 };
            clamp_f32(inp.signal_val / denom, 0.0, 1.0)
        }
        SignalUnit::Index => 0.35,
    };

    let denom_px = if inp.valid_px == 0 { 1000.0 } else { inp.valid_px as f32 };
    let anom_ratio = clamp_f32((inp.px_ge_5m as f32) / denom_px, 0.0, 1.0);
    let persist = clamp_f32((inp.passes_count as f32) * 0.05, 0.0, 0.18);

    let hazard_h = if inp.unit == SignalUnit::Backscatter {
        0.18
    } else {
        clamp_f32(0.72 * h_mag + 0.16 * clamp_f32(anom_ratio * 4.5, 0.0, 1.0) + persist, 0.0, 1.0)
    };

    // Non-linear IPCC AR6 interaction (H^0.85 approximated cleanly without libm: H * (1 + 0.15*(1-H)))
    let h_pow = if hazard_h <= 0.0 { 0.0 } else { clamp_f32(hazard_h + 0.15 * hazard_h * (1.0 - hazard_h), 0.0, 1.0) };
    let interaction = h_pow * (0.45 + 0.55 * inp.exposure) * (0.45 + 0.55 * inp.vulnerability);
    let additive = 0.48 * hazard_h + 0.27 * inp.exposure + 0.25 * inp.vulnerability;
    let raw_score = 100.0 * (0.58 * interaction + 0.42 * additive);
    let ors_score = clamp_f32(raw_score + 0.5, 8.0, 98.0) as u8;

    let p_exceed_12d = 1.0 / (1.0 + fast_exp(-((ors_score as f32) - 68.0) / 11.5));

    // Deterministic 10,000-trial Monte Carlo stochastic appraisal (World Bank GFDRR 2015/2017)
    let mut state = inp.seed ^ 0xA076_1D64_78BD_642F;
    let mut attach_hits: u32 = 0;
    let mut payout_sum: f32 = 0.0;
    let trials: u32 = 10_000;
    let mut t: u32 = 0;
    while t < trials {
        let sim_h = clamp_f32(hazard_h + next_normal(&mut state) * 0.14, 0.0, 1.2);
        let p = if sim_h >= 0.82 { 1.0 } else if sim_h >= 0.62 { 0.65 } else if sim_h >= 0.42 { 0.30 } else { 0.0 };
        if p > 0.0 {
            attach_hits += 1;
            payout_sum += p;
        }
        t += 1;
    }
    let mc_attach_prob = (attach_hits as f32) / (trials as f32);
    let mc_expected_loss_pct = if inp.unit == SignalUnit::Backscatter {
        0.0
    } else {
        (payout_sum / (trials as f32)) * 100.0
    };

    let (parametric_tier, parametric_payout_pct) = stepped_trigger(inp.unit, inp.signal_val, anom_ratio);
    let risk_tier = if ors_score >= 80 {
        RiskTier::CriticalWatch
    } else if ors_score >= 62 {
        RiskTier::Elevated
    } else if ors_score >= 42 {
        RiskTier::Advisory
    } else {
        RiskTier::Baseline
    };

    let iso_19159_flag = if inp.unit == SignalUnit::HighReliefMeters {
        "ISO19159-3: HIGH-RELIEF LAYOVER/SHADOW CAUTION"
    } else if inp.valid_px < 500 {
        "ISO19159-3: SPARSE VALID PIXELS"
    } else {
        "ISO19159-3: NOMINAL L2 CALIBRATED (CRID P05036)"
    };

    ParametricAssessment {
        ors_score,
        risk_tier,
        ipcc_hazard: hazard_h,
        ipcc_exposure: inp.exposure,
        ipcc_vulnerability: inp.vulnerability,
        p_exceed_12d,
        mc_attach_prob,
        mc_expected_loss_pct,
        parametric_tier,
        parametric_payout_pct,
        iso_19159_flag,
    }
}

/// Zero-dependency, `#![no_std]`, `#![forbid(unsafe_code)]` FIPS 180-4 SHA-256.
pub fn sha256(data: &[u8]) -> [u8; 32] {
    const K: [u32; 64] = [
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
        0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
        0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
        0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
    ];
    let mut h: [u32; 8] = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
        0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
    ];

    let bit_len = (data.len() as u64) * 8;
    let mut compress = |block: &[u8; 64]| {
        let mut w = [0u32; 64];
        for i in 0..16 {
            w[i] = u32::from_be_bytes([block[i * 4], block[i * 4 + 1], block[i * 4 + 2], block[i * 4 + 3]]);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16].wrapping_add(s0).wrapping_add(w[i - 7]).wrapping_add(s1);
        }
        let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut hh] = h;
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let t1 = hh.wrapping_add(s1).wrapping_add(ch).wrapping_add(K[i]).wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let t2 = s0.wrapping_add(maj);
            hh = g; g = f; f = e; e = d.wrapping_add(t1);
            d = c; c = b; b = a; a = t1.wrapping_add(t2);
        }
        h[0] = h[0].wrapping_add(a); h[1] = h[1].wrapping_add(b);
        h[2] = h[2].wrapping_add(c); h[3] = h[3].wrapping_add(d);
        h[4] = h[4].wrapping_add(e); h[5] = h[5].wrapping_add(f);
        h[6] = h[6].wrapping_add(g); h[7] = h[7].wrapping_add(hh);
    };

    let full_blocks = data.len() / 64;
    for b in 0..full_blocks {
        let mut blk = [0u8; 64];
        blk.copy_from_slice(&data[b * 64..(b + 1) * 64]);
        compress(&blk);
    }
    let rem = &data[full_blocks * 64..];
    let mut last = [0u8; 64];
    last[..rem.len()].copy_from_slice(rem);
    last[rem.len()] = 0x80;
    if rem.len() >= 56 {
        compress(&last);
        last = [0u8; 64];
    }
    last[56..64].copy_from_slice(&bit_len.to_be_bytes());
    compress(&last);

    let mut out = [0u8; 32];
    for i in 0..8 {
        out[i * 4..(i + 1) * 4].copy_from_slice(&h[i].to_be_bytes());
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_sha256_nist_abc() {
        let d = sha256(b"abc");
        let expected: [u8; 32] = [
            0xba, 0x78, 0x16, 0xbf, 0x8f, 0x01, 0xcf, 0xea,
            0x41, 0x41, 0x40, 0xde, 0x5d, 0xae, 0x22, 0x23,
            0xb0, 0x03, 0x61, 0xa3, 0x96, 0x17, 0x7a, 0x9c,
            0xb4, 0x10, 0xff, 0x61, 0xf2, 0x00, 0x15, 0xad,
        ];
        assert_eq!(d, expected);
    }

    #[test]
    fn test_south_lhonak_vs_control_monotonicity() {
        let high = evaluate_parametric(ParametricInput {
            signal_val: 1.6, unit: SignalUnit::Meters, is_watch: true,
            px_ge_5m: 4200, valid_px: 40000, passes_count: 3,
            exposure: 0.96, vulnerability: 0.95, seed: 42,
        });
        let ctrl = evaluate_parametric(ParametricInput {
            signal_val: 0.4, unit: SignalUnit::CmPerPass, is_watch: false,
            px_ge_5m: 120, valid_px: 40000, passes_count: 1,
            exposure: 0.80, vulnerability: 0.44, seed: 42,
        });
        assert!(high.ors_score >= 80);
        assert_eq!(high.parametric_tier, 3);
        assert!(ctrl.ors_score < 42);
        assert_eq!(ctrl.parametric_tier, 0);
    }
}
