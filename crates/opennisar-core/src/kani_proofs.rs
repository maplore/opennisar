//! Machine-checked `cargo-kani` formal verification harnesses ported into
//! canonical `maplore/opennisar`.
//!
//! Run with: `cargo kani -p opennisar-core` (stock `cargo test` compiles cleanly
//! without Kani installed).

#[cfg(kani)]
mod proofs {
    use crate::exclusion::ExclusionMask;
    use crate::hdf5_pure::chunks::unshuffle_bytes;
    use crate::hdf5_pure::ohdr::parse_v1_messages;
    use crate::hdf5_pure::superblock::parse_superblock_bytes;

    #[kani::proof]
    fn prove_superblock_parser_no_panic_on_arbitrary_bytes() {
        let buf: [u8; 64] = kani::any();
        let _ = parse_superblock_bytes(&buf);
    }

    #[kani::proof]
    fn prove_ohdr_v1_parser_no_panic_on_arbitrary_bytes() {
        let buf: [u8; 32] = kani::any();
        let _ = parse_v1_messages(&buf);
    }

    #[kani::proof]
    fn prove_unshuffle_bytes_no_panic_and_preserves_len() {
        let buf: [u8; 16] = kani::any();
        let elem: usize = kani::any();
        kani::assume(elem <= 16);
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
