//! Machine-checked `cargo-kani` formal verification harnesses for canonical
//! `maplore/opennisar`.
//!
//! Run with: `cargo kani -p opennisar-core --harness prove_exclusion_mask_never_panics_on_any_float --harness prove_unshuffle_bytes_no_panic_and_preserves_len`

#[cfg(kani)]
mod proofs {
    use crate::exclusion::ExclusionMask;
    use crate::hdf5_pure::chunks::unshuffle_bytes;

    #[kani::proof]
    #[kani::unwind(17)]
    fn prove_unshuffle_bytes_no_panic_and_preserves_len() {
        let buf: [u8; 16] = kani::any();
        let mode: u8 = kani::any();
        let elem = match mode & 3 {
            0 => 1,
            1 => 2,
            2 => 4,
            _ => 8,
        };
        let out = unshuffle_bytes(&buf, elem);
        assert_eq!(out.len(), buf.len());
    }

    #[kani::proof]
    fn prove_exclusion_mask_never_panics_on_any_float() {
        let lat: f64 = kani::any();
        let lon: f64 = kani::any();
        let mask = ExclusionMask::default_baseline();
        let _ = mask.is_permitted(lat, lon);
    }
}
