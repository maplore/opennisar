//! HDF5 Superblock parser supporting versions 0, 2, and 3 (zero `unsafe`).

use super::reader::{Cursor, FileReader, UNDEF_ADDR};

pub const HDF5_SIGNATURE: [u8; 8] = [0x89, b'H', b'D', b'F', b'\r', b'\n', 0x1a, b'\n'];

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Superblock {
    pub version: u8,
    pub offset_size: u8,
    pub length_size: u8,
    pub base_addr: u64,
    pub eof_addr: u64,
    pub root_oh_addr: u64,
}

/// Pure slice parser for HDF5 Superblock v0, v2, and v3 (verifiable by Kani).
pub fn parse_superblock_bytes(buf: &[u8]) -> Result<Superblock, String> {
    let mut cur = Cursor::new(buf);
    let sig = cur.read_bytes(8)?;
    if sig != HDF5_SIGNATURE {
        return Err("Not a valid HDF5 file (missing 8-byte signature)".to_string());
    }
    let version = cur.read_u8()?;
    match version {
        0 => {
            let _free_space_ver = cur.read_u8()?;
            let _root_sym_ver = cur.read_u8()?;
            let _res1 = cur.read_u8()?;
            let _sohm_ver = cur.read_u8()?;
            let offset_size = cur.read_u8()?;
            let length_size = cur.read_u8()?;
            validate_sizes(offset_size, length_size)?;
            let _res2 = cur.read_u8()?;
            let _group_leaf_k = cur.read_u16_le()?;
            let _group_internal_k = cur.read_u16_le()?;
            let _file_flags = cur.read_u32_le()?;
            let base_addr = cur.read_offset(offset_size)?;
            let _free_space_addr = cur.read_offset(offset_size)?;
            let eof_addr = cur.read_offset(offset_size)?;
            let _driver_addr = cur.read_offset(offset_size)?;
            // Root Group Symbol Table Entry: link_name_offset + object_header_address
            let _link_name_off = cur.read_offset(offset_size)?;
            let root_oh_addr = cur.read_offset(offset_size)?;
            if root_oh_addr == UNDEF_ADDR {
                return Err("HDF5 v0 superblock has undefined root object header".to_string());
            }
            Ok(Superblock {
                version,
                offset_size,
                length_size,
                base_addr,
                eof_addr,
                root_oh_addr,
            })
        }
        2 | 3 => {
            let offset_size = cur.read_u8()?;
            let length_size = cur.read_u8()?;
            validate_sizes(offset_size, length_size)?;
            let _flags = cur.read_u8()?;
            let base_addr = cur.read_offset(offset_size)?;
            let _sb_ext_addr = cur.read_offset(offset_size)?;
            let eof_addr = cur.read_offset(offset_size)?;
            let root_oh_addr = cur.read_offset(offset_size)?;
            let _checksum = cur.read_u32_le()?;
            if root_oh_addr == UNDEF_ADDR {
                return Err("HDF5 v2/v3 superblock has undefined root object header".to_string());
            }
            Ok(Superblock {
                version,
                offset_size,
                length_size,
                base_addr,
                eof_addr,
                root_oh_addr,
            })
        }
        _ => Err("Unsupported HDF5 superblock version".to_string()),
    }
}

fn validate_sizes(offset_size: u8, length_size: u8) -> Result<(), String> {
    if !matches!(offset_size, 2 | 4 | 8) || !matches!(length_size, 2 | 4 | 8) {
        return Err("Unsupported HDF5 offset/length sizes".to_string());
    }
    Ok(())
}

/// Locate and parse the HDF5 superblock (supports optional user-block at 0, 512, 1024, 2048, ...).
pub fn read_superblock(reader: &FileReader) -> Result<Superblock, String> {
    let mut off = 0u64;
    let max_probe = reader.len().min(65536);
    while off + 16 <= max_probe {
        let probe_len = (reader.len() - off).min(256) as usize;
        let bytes = reader.read_exact_at(off, probe_len)?;
        if bytes.len() >= 8 && bytes[..8] == HDF5_SIGNATURE {
            return parse_superblock_bytes(&bytes);
        }
        off = if off == 0 { 512 } else { off.saturating_mul(2) };
    }
    Err("Not a valid HDF5 file: signature not found".to_string())
}
