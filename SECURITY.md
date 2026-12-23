# Security & Data Provenance Policy

## Reporting a Vulnerability
If you discover a security issue in `OpenNISAR Core`, the MCP server (`https://api.opennisar.org/mcp`), or `opennisar.org`, please report it privately to **security@maplore.in** rather than opening a public GitHub issue.

We aim to acknowledge reports within 48 hours and publish coordinated fixes promptly.

## Memory Safety & Supply Chain
- `crates/opennisar-core` enforces `#![forbid(unsafe_code)]` with zero C/C++ FFI dependencies (`libhdf5`/`GDAL` are not linked).
- `crates/opennisar-edge` is `#![no_std]` with zero heap allocations.
- All published Pulse forecast receipts (`JSON` and `CSV`) are cryptographically locked with FIPS 180-4 SHA-256 digests prior to target satellite passes so tampering is immediately detectable.
