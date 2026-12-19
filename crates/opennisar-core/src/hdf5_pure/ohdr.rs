//! HDF5 Object Header (v1 & v2) and core message decoders (zero `unsafe`).

use super::reader::{Cursor, FileReader, UNDEF_ADDR};
use super::superblock::Superblock;

pub const MSG_NIL: u16 = 0x0000;
pub const MSG_DATASPACE: u16 = 0x0001;
pub const MSG_LINK_INFO: u16 = 0x0002;
pub const MSG_DATATYPE: u16 = 0x0003;
pub const MSG_FILL_VALUE_OLD: u16 = 0x0004;
pub const MSG_FILL_VALUE: u16 = 0x0005;
pub const MSG_LINK: u16 = 0x0006;
pub const MSG_DATA_LAYOUT: u16 = 0x0008;
pub const MSG_FILTER_PIPELINE: u16 = 0x000B;
pub const MSG_CONTINUATION: u16 = 0x0010;
pub const MSG_SYMBOL_TABLE: u16 = 0x0011;

const MAX_CONT_CHUNKS: usize = 64;
const MAX_CHUNK_BYTES: usize = 16 * 1024 * 1024;

#[derive(Clone, Debug)]
pub struct HeaderMessage {
    pub msg_type: u16,
    pub flags: u8,
    pub data: Vec<u8>,
}

/// Pure parser for a single v1 object header message chunk (verifiable by Kani).
pub fn parse_v1_messages(buf: &[u8]) -> Result<Vec<HeaderMessage>, String> {
    let mut cur = Cursor::new(buf);
    let mut out = Vec::new();
    while cur.remaining() >= 8 {
        let msg_type = cur.read_u16_le()?;
        let msg_size = cur.read_u16_le()? as usize;
        let flags = cur.read_u8()?;
        cur.skip(3)?; // reserved
        if cur.remaining() < msg_size {
            break;
        }
        let data = cur.read_bytes(msg_size)?.to_vec();
        if msg_type != MSG_NIL {
            out.push(HeaderMessage {
                msg_type,
                flags,
                data,
            });
        }
    }
    Ok(out)
}

/// Pure parser for a single v2 object header message chunk (verifiable by Kani).
pub fn parse_v2_messages(buf: &[u8], track_creation_order: bool) -> Result<Vec<HeaderMessage>, String> {
    let mut cur = Cursor::new(buf);
    let mut out = Vec::new();
    let hdr_bytes = if track_creation_order { 6 } else { 4 };
    while cur.remaining() >= hdr_bytes {
        let msg_type = cur.read_u8()? as u16;
        let msg_size = cur.read_u16_le()? as usize;
        let flags = cur.read_u8()?;
        if track_creation_order {
            cur.skip(2)?;
        }
        if cur.remaining() < msg_size {
            break;
        }
        let data = cur.read_bytes(msg_size)?.to_vec();
        if msg_type != MSG_NIL {
            out.push(HeaderMessage {
                msg_type,
                flags,
                data,
            });
        }
    }
    Ok(out)
}

/// Read all messages of an Object Header (v1 or v2), following `0x10` continuation chunks.
pub fn read_object_header(
    reader: &FileReader,
    sb: &Superblock,
    addr: u64,
) -> Result<Vec<HeaderMessage>, String> {
    if addr == UNDEF_ADDR {
        return Err("Undefined object header address".to_string());
    }
    let sig = reader.read_exact_at(addr, 4)?;
    if sig.as_slice() == b"OHDR" {
        read_ohdr_v2(reader, sb, addr)
    } else {
        read_ohdr_v1(reader, sb, addr)
    }
}

fn read_ohdr_v1(
    reader: &FileReader,
    sb: &Superblock,
    addr: u64,
) -> Result<Vec<HeaderMessage>, String> {
    let hdr = reader.read_exact_at(addr, 16)?;
    let mut cur = Cursor::new(&hdr);
    let ver = cur.read_u8()?;
    if ver != 1 {
        return Err(format!("Unsupported v1 object header version {ver} at {addr:#x}"));
    }
    cur.skip(1)?; // reserved
    let _total_msgs = cur.read_u16_le()?;
    let _refcnt = cur.read_u32_le()?;
    let hdr_size = cur.read_u32_le()? as usize;
    if hdr_size > MAX_CHUNK_BYTES {
        return Err(format!("Object header v1 size {hdr_size} exceeds limit"));
    }

    let mut queue = vec![(addr.checked_add(16).ok_or("OH v1 offset overflow")?, hdr_size)];
    let mut all = Vec::new();
    let mut chunks_seen = 0usize;

    while let Some((off, len)) = queue.pop() {
        chunks_seen += 1;
        if chunks_seen > MAX_CONT_CHUNKS {
            return Err("Too many object header continuation chunks".to_string());
        }
        if len > MAX_CHUNK_BYTES {
            return Err("Continuation chunk size exceeds limit".to_string());
        }
        let raw = reader.read_exact_at(off, len)?;
        for msg in parse_v1_messages(&raw)? {
            if msg.msg_type == MSG_CONTINUATION {
                let mut mc = Cursor::new(&msg.data);
                let coff = mc.read_offset(sb.offset_size)?;
                let clen = mc.read_length(sb.length_size)? as usize;
                if coff != UNDEF_ADDR && clen > 0 {
                    queue.push((coff, clen));
                }
            } else {
                all.push(msg);
            }
        }
    }
    Ok(all)
}

fn read_ohdr_v2(
    reader: &FileReader,
    sb: &Superblock,
    addr: u64,
) -> Result<Vec<HeaderMessage>, String> {
    let prefix = reader.read_exact_at(addr, 64.min((reader.len().saturating_sub(addr)) as usize))?;
    let mut cur = Cursor::new(&prefix);
    let sig = cur.read_bytes(4)?;
    if sig != b"OHDR" {
        return Err("Expected OHDR signature".to_string());
    }
    let ver = cur.read_u8()?;
    if ver != 2 {
        return Err(format!("Unsupported v2 object header version {ver}"));
    }
    let flags = cur.read_u8()?;
    if (flags & 0x20) != 0 {
        cur.skip(16)?; // access, mod, change, birth timestamps
    }
    if (flags & 0x10) != 0 {
        cur.skip(4)?; // max compact & min dense attr counts
    }
    let chunk0_sz_width = 1usize << (flags & 0x03);
    let chunk0_sz = cur.read_uint_le(chunk0_sz_width)? as usize;
    let track_order = (flags & 0x04) != 0;
    let chunk0_off = addr
        .checked_add(cur.pos() as u64)
        .ok_or("OH v2 offset overflow")?;

    // Note: chunk0_sz excludes the 4-byte checksum at the end of chunk 0,
    // whereas continuation chunks (OCHK) include 4-byte sig + messages + 4-byte checksum.
    let mut queue = vec![(chunk0_off, chunk0_sz, false)];
    let mut all = Vec::new();
    let mut chunks_seen = 0usize;

    while let Some((off, len, is_cont)) = queue.pop() {
        chunks_seen += 1;
        if chunks_seen > MAX_CONT_CHUNKS {
            return Err("Too many OHDR v2 continuation chunks".to_string());
        }
        if len > MAX_CHUNK_BYTES {
            return Err("OHDR v2 chunk size exceeds limit".to_string());
        }
        let raw = reader.read_exact_at(off, len)?;
        let msg_slice = if is_cont {
            if raw.len() < 8 || &raw[..4] != b"OCHK" {
                return Err(format!("Invalid OCHK continuation chunk at {off:#x}"));
            }
            &raw[4..raw.len() - 4]
        } else {
            &raw[..]
        };
        for msg in parse_v2_messages(msg_slice, track_order)? {
            if msg.msg_type == MSG_CONTINUATION {
                let mut mc = Cursor::new(&msg.data);
                let coff = mc.read_offset(sb.offset_size)?;
                let clen = mc.read_length(sb.length_size)? as usize;
                if coff != UNDEF_ADDR && clen >= 8 {
                    queue.push((coff, clen, true));
                }
            } else {
                all.push(msg);
            }
        }
    }
    Ok(all)
}

// ---------------------------------------------------------------------------
// Message Decoders
// ---------------------------------------------------------------------------

#[derive(Clone, Debug)]
pub struct Dataspace {
    pub dims: Vec<u64>,
}

pub fn parse_dataspace(data: &[u8], sb: &Superblock) -> Result<Dataspace, String> {
    let mut cur = Cursor::new(data);
    let ver = cur.read_u8()?;
    let ndims = cur.read_u8()? as usize;
    let _flags = cur.read_u8()?;
    match ver {
        1 => cur.skip(5)?, // reserved
        2 => {
            let ds_type = cur.read_u8()?;
            if ds_type == 0 {
                // Scalar
                return Ok(Dataspace { dims: Vec::new() });
            }
        }
        _ => return Err(format!("Unsupported dataspace version {ver}")),
    }
    if ndims > 16 {
        return Err(format!("Unsupported dataspace rank {ndims}"));
    }
    let mut dims = Vec::with_capacity(ndims);
    for _ in 0..ndims {
        dims.push(cur.read_length(sb.length_size)?);
    }
    Ok(Dataspace { dims })
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum StringPad {
    NullTerm,
    NullPad,
    SpacePad,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Datatype {
    FixedInt {
        size: usize,
        signed: bool,
        big_endian: bool,
    },
    Float {
        size: usize,
        big_endian: bool,
    },
    FixedString {
        size: usize,
        pad: StringPad,
    },
    VLenString,
}

impl Datatype {
    pub fn elem_size(&self) -> usize {
        match self {
            Datatype::FixedInt { size, .. } => *size,
            Datatype::Float { size, .. } => *size,
            Datatype::FixedString { size, .. } => *size,
            Datatype::VLenString => 16, // 4-byte len + 8-byte gcol addr + 4-byte obj idx (for off_sz=8)
        }
    }
}

pub fn parse_datatype(data: &[u8]) -> Result<Datatype, String> {
    let mut cur = Cursor::new(data);
    let class_and_ver = cur.read_u8()?;
    let cls = class_and_ver & 0x0F;
    let bf0 = cur.read_u8()?;
    let _bf1 = cur.read_u8()?;
    let _bf2 = cur.read_u8()?;
    let size = cur.read_u32_le()? as usize;

    match cls {
        0 => {
            // Fixed-point integer
            if !matches!(size, 1 | 2 | 4 | 8) {
                return Err(format!("Unsupported HDF5 integer byte size: {size}"));
            }
            let big_endian = (bf0 & 0x01) != 0;
            let signed = (bf0 & 0x08) != 0;
            Ok(Datatype::FixedInt {
                size,
                signed,
                big_endian,
            })
        }
        1 => {
            // IEEE floating-point
            if !matches!(size, 4 | 8) {
                return Err(format!("Unsupported HDF5 float byte size: {size}"));
            }
            let big_endian = (bf0 & 0x01) != 0;
            Ok(Datatype::Float { size, big_endian })
        }
        3 => {
            // Fixed-length string
            let pad = match bf0 & 0x0F {
                0 => StringPad::NullTerm,
                1 => StringPad::NullPad,
                2 => StringPad::SpacePad,
                _ => StringPad::NullPad,
            };
            Ok(Datatype::FixedString { size, pad })
        }
        9 => {
            // Variable-length
            let vlen_type = bf0 & 0x0F;
            if vlen_type == 1 {
                Ok(Datatype::VLenString)
            } else {
                Err(format!("Unsupported non-string VLen datatype (type={vlen_type})"))
            }
        }
        other => Err(format!("Unsupported HDF5 datatype class: {other}")),
    }
}

#[derive(Clone, Debug)]
pub enum Filter {
    Deflate,
    Shuffle { elem_bytes: usize },
    Fletcher32,
}

pub fn parse_filter_pipeline(data: &[u8]) -> Result<Vec<Filter>, String> {
    let mut cur = Cursor::new(data);
    let ver = cur.read_u8()?;
    let n_filters = cur.read_u8()? as usize;
    if ver == 1 {
        cur.skip(6)?; // reserved
    } else if ver != 2 {
        return Err(format!("Unsupported filter pipeline version {ver}"));
    }
    let mut filters = Vec::with_capacity(n_filters);
    for _ in 0..n_filters {
        let fid = cur.read_u16_le()?;
        let name_len = if ver == 1 || fid >= 256 {
            cur.read_u16_le()? as usize
        } else {
            0
        };
        let _flags = cur.read_u16_le()?;
        let n_cd = cur.read_u16_le()? as usize;
        if name_len > 0 {
            let skip_name = if ver == 1 {
                name_len.div_ceil(8) * 8
            } else {
                name_len
            };
            cur.skip(skip_name)?;
        }
        let mut cd = Vec::with_capacity(n_cd);
        for _ in 0..n_cd {
            cd.push(cur.read_u32_le()?);
        }
        if ver == 1 && (n_cd % 2) == 1 {
            cur.skip(4)?; // v1 pads odd client_data counts to 8 bytes
        }
        match fid {
            1 => filters.push(Filter::Deflate),
            2 => {
                let elem_bytes = cd.first().copied().unwrap_or(1) as usize;
                filters.push(Filter::Shuffle { elem_bytes });
            }
            3 => filters.push(Filter::Fletcher32),
            other => return Err(format!("Unsupported HDF5 filter id {other}")),
        }
    }
    Ok(filters)
}

#[derive(Clone, Debug)]
pub enum ChunkIndex {
    BTreeV1 {
        addr: u64,
    },
    SingleChunk {
        addr: u64,
        filtered_size: Option<u64>,
        filter_mask: u32,
    },
    Implicit {
        addr: u64,
    },
    FixedArray {
        addr: u64,
        page_bits: u8,
    },
    ExtensibleArray {
        addr: u64,
    },
    BTreeV2 {
        addr: u64,
    },
}

#[derive(Clone, Debug)]
pub enum DataLayout {
    Compact(Vec<u8>),
    Contiguous {
        addr: u64,
        size: u64,
    },
    Chunked {
        chunk_dims: Vec<u64>,
        index: ChunkIndex,
    },
}

pub fn parse_data_layout(data: &[u8], sb: &Superblock) -> Result<DataLayout, String> {
    let mut cur = Cursor::new(data);
    let ver = cur.read_u8()?;
    let cls = cur.read_u8()?;
    match (ver, cls) {
        (3, 0) | (4, 0) => {
            let sz = cur.read_u16_le()? as usize;
            let raw = cur.read_bytes(sz)?.to_vec();
            Ok(DataLayout::Compact(raw))
        }
        (3, 1) | (4, 1) => {
            let addr = cur.read_offset(sb.offset_size)?;
            let size = cur.read_length(sb.length_size)?;
            Ok(DataLayout::Contiguous { addr, size })
        }
        (3, 2) => {
            let ndims = cur.read_u8()? as usize; // includes element-size trailing dim
            if !(2..=17).contains(&ndims) {
                return Err(format!("Invalid v3 chunked dimensionality {ndims}"));
            }
            let addr = cur.read_offset(sb.offset_size)?;
            let mut chunk_dims = Vec::with_capacity(ndims - 1);
            for _ in 0..(ndims - 1) {
                chunk_dims.push(cur.read_u32_le()? as u64);
            }
            let _elem_bytes = cur.read_u32_le()?;
            Ok(DataLayout::Chunked {
                chunk_dims,
                index: ChunkIndex::BTreeV1 { addr },
            })
        }
        (4, 2) => {
            let flags = cur.read_u8()?;
            let ndims = cur.read_u8()? as usize;
            let dim_enc_sz = cur.read_u8()? as usize;
            if ndims == 0 || ndims > 16 {
                return Err(format!("Invalid v4 chunked dimensionality {ndims}"));
            }
            let mut chunk_dims = Vec::with_capacity(ndims);
            for _ in 0..ndims {
                chunk_dims.push(cur.read_uint_le(dim_enc_sz)?);
            }
            let idx_type = cur.read_u8()?;
            let index = match idx_type {
                1 => {
                    // Single chunk
                    let (filtered_size, filter_mask) = if (flags & 0x02) != 0 {
                        let fsz = cur.read_length(sb.length_size)?;
                        let fmask = cur.read_u32_le()?;
                        (Some(fsz), fmask)
                    } else {
                        (None, 0)
                    };
                    let addr = cur.read_offset(sb.offset_size)?;
                    ChunkIndex::SingleChunk {
                        addr,
                        filtered_size,
                        filter_mask,
                    }
                }
                2 => {
                    let addr = cur.read_offset(sb.offset_size)?;
                    ChunkIndex::Implicit { addr }
                }
                3 => {
                    let page_bits = cur.read_u8()?;
                    let addr = cur.read_offset(sb.offset_size)?;
                    ChunkIndex::FixedArray { addr, page_bits }
                }
                4 => {
                    cur.skip(5)?; // max_bits, idx_elms, min_ptr, min_data, page_bits
                    let addr = cur.read_offset(sb.offset_size)?;
                    ChunkIndex::ExtensibleArray { addr }
                }
                5 => {
                    cur.skip(6)?; // node_size(4), split_pct(1), merge_pct(1)
                    let addr = cur.read_offset(sb.offset_size)?;
                    ChunkIndex::BTreeV2 { addr }
                }
                other => return Err(format!("Unsupported v4 chunk index type {other}")),
            };
            Ok(DataLayout::Chunked { chunk_dims, index })
        }
        _ => Err(format!("Unsupported HDF5 layout version={ver} class={cls}")),
    }
}

pub fn parse_fill_value(data: &[u8]) -> Option<Vec<u8>> {
    let mut cur = Cursor::new(data);
    let ver = cur.read_u8().ok()?;
    match ver {
        1 | 2 => {
            let _alloc = cur.read_u8().ok()?;
            let _write = cur.read_u8().ok()?;
            let defined = cur.read_u8().ok()?;
            if defined == 0 {
                return None;
            }
            let sz = cur.read_u32_le().ok()? as usize;
            if sz == 0 || sz > 64 {
                return None;
            }
            cur.read_bytes(sz).ok().map(|s| s.to_vec())
        }
        3 => {
            let flags = cur.read_u8().ok()?;
            if (flags & 0x20) == 0 {
                return None;
            }
            let sz = cur.read_u32_le().ok()? as usize;
            if sz == 0 || sz > 64 {
                return None;
            }
            cur.read_bytes(sz).ok().map(|s| s.to_vec())
        }
        _ => None,
    }
}
