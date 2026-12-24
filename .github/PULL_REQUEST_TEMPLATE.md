## Summary
<!-- What does this PR change and why? Link any related issue (#...). -->

## Scope
- [ ] Pure-Rust core / HDF5 streaming (`crates/opennisar-core`, `crates/opennisar-edge`, `crates/opennisar-wasm`)
- [ ] CLI / Server / MCP (`crates/opennisar-cli`, `crates/opennisar-web`, `crates/opennisar-mcp`)
- [ ] Observatory UI / editorial tools (`web/`, `scripts/`)
- [ ] Documentation / Corridor data (`docs/`, `aois/`)

## Verification & Guardrails
- [ ] `cargo test --workspace` passes locally
- [ ] `cargo clippy --workspace --all-targets -- -D warnings` passes with zero warnings
- [ ] Preserves zero-FFI / zero-`libhdf5` guarantee in core crates
- [ ] If touching SAR/HDF5 parsing or layers, cites the NASA JPL ATBD or ISRO V1.2.1 (`ISRO-SAC-PR-NISAR-2024-051`) dataset path
- [ ] Does not weaken `exclusion.rs` sensitive-site geofencing or leak credentials/tokens
