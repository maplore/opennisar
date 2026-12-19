//! HDF5 Chunk indexing, pure-Rust filter pipeline (`zlib-rs` + Byte-Unshuffle + Fletcher32),
//! strided 2D hyperslab bounds math, and datatype decoding. Zero `unsafe`.

use super::group::collect_bt2_records;
use super::ohdr::{ChunkIndex, Datatype, Filter, StringPad};
use super::reader::{Cursor, FileReader, UNDEF_ADDR};
use super::superblock::Superblock;
use flate2::read::ZlibDecoder;
use std::collections::HashMap;
use std::io::Read;

pub const MAX_CHUNK_DECOMPRESSED: usize = 64 * 1024 * 1024; // 64 MiB cap
pub const MAX_HYPERSLAB_ELEMS: usize = 64 * 1024 * 1024; // 64M f32 = 256 MiB cap

/// Verified 2D strided hyperslab geometry (pure math, proved panic/overflow-free by Kani).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct HyperslabPlan {
    pub row0: u64,
    pub col0: u64,
    pub rows: u64,
    pub cols: u64,
    pub step_r: u64,
    pub step_c: u64,
    pub max_r: u64,
    pub max_c: u64,
    pub total_elems: usize,
    pub chunk_r_start: u64,
    pub chunk_r_end: u64, // inclusive chunk index
    pub chunk_c_start: u64,
    pub chunk_c_end: u64, // inclusive chunk index
}

/// Checked 2D strided hyperslab & intersecting chunk-range calculator (verifiable by Kani).
#[allow(clippy::too_many_arguments)]
pub fn compute_hyperslab_plan(
    dim_r: u64,
    dim_c: u64,
    chunk_r: u64,
    chunk_c: u64,
    row0: u64,
    col0: u64,
    rows: u64,
    cols: u64,
    step_r: u64,
    step_c: u64,
) -> Result<HyperslabPlan, String> {
    if rows == 0 || cols == 0 {
        return Err("Hyperslab rows and cols must be > 0".to_string());
    }
    if dim_r == 0 || dim_c == 0 || chunk_r == 0 || chunk_c == 0 {
        return Err("Dataset and chunk dimensions must be > 0".to_string());
    }
    let sr = step_r.max(1);
    let sc = step_c.max(1);
    let max_r = rows
        .checked_sub(1)
        .and_then(|d| d.checked_mul(sr))
        .and_then(|o| row0.checked_add(o))
        .ok_or_else(|| "Hyperslab row bounds overflow".to_string())?;
    let max_c = cols
        .checked_sub(1)
        .and_then(|d| d.checked_mul(sc))
        .and_then(|o| col0.checked_add(o))
        .ok_or_else(|| "Hyperslab col bounds overflow".to_string())?;
    if max_r >= dim_r || max_c >= dim_c {
        return Err("Hyperslab out of bounds".to_string());
    }
    let total_u64 = rows
        .checked_mul(cols)
        .ok_or_else(|| "Hyperslab element count overflow".to_string())?;
    let total_elems = usize::try_from(total_u64)
        .map_err(|_| "Hyperslab element count exceeds usize".to_string())?;
    if total_elems > MAX_HYPERSLAB_ELEMS {
        return Err("Hyperslab size exceeds defensive cap".to_string());
    }

    Ok(HyperslabPlan {
        row0,
        col0,
        rows,
        cols,
        step_r: sr,
        step_c: sc,
        max_r,
        max_c,
        total_elems,
        chunk_r_start: row0 / chunk_r,
        chunk_r_end: max_r / chunk_r,
        chunk_c_start: col0 / chunk_c,
        chunk_c_end: max_c / chunk_c,
    })
}

/// Exact reverse HDF5 Byte-Shuffle filter (pure safe Rust, verifiable by Kani).
pub fn unshuffle_bytes(src: &[u8], elem_bytes: usize) -> Vec<u8> {
    if elem_bytes <= 1 || src.len() < elem_bytes {
        return src.to_vec();
    }
    if elem_bytes == 4 {
        let mut dst = vec![0u8; src.len()];
        opennisar_edge::unshuffle_4_fast(src, &mut dst);
        return dst;
    }
    if elem_bytes == 2 {
        let mut dst = vec![0u8; src.len()];
        opennisar_edge::unshuffle_2_fast(src, &mut dst);
        return dst;
    }
    let n_elems = src.len() / elem_bytes;
    let remainder = src.len() % elem_bytes;
    let mut dst = vec![0u8; src.len()];
    for byte_idx in 0..elem_bytes {
        let plane_off = byte_idx * n_elems;
        for elem_idx in 0..n_elems {
            dst[elem_idx * elem_bytes + byte_idx] = src[plane_off + elem_idx];
        }
    }
    if remainder > 0 {
        let tail_start = n_elems * elem_bytes;
        dst[tail_start..].copy_from_slice(&src[tail_start..]);
    }
    dst
}

/// Apply HDF5 filter pipeline in reverse order on read (minimized allocations for <= 50 MB RSS).
pub fn decode_chunk_filters(
    raw: &[u8],
    filters: &[Filter],
    filter_mask: u32,
    expected_uncompressed: usize,
) -> Result<Vec<u8>, String> {
    if expected_uncompressed > MAX_CHUNK_DECOMPRESSED {
        return Err(format!(
            "Chunk uncompressed size {expected_uncompressed} exceeds limit"
        ));
    }
    let mut owned: Option<Vec<u8>> = None;
    for (idx, filt) in filters.iter().enumerate().rev() {
        if idx < 32 && ((filter_mask >> idx) & 1) != 0 {
            continue;
        }
        let cur: &[u8] = owned.as_deref().unwrap_or(raw);
        match filt {
            Filter::Deflate => {
                let mut dec = ZlibDecoder::new(cur);
                let mut out = Vec::with_capacity(expected_uncompressed);
                let mut limited = dec.by_ref().take((MAX_CHUNK_DECOMPRESSED + 1) as u64);
                limited
                    .read_to_end(&mut out)
                    .map_err(|e| format!("HDF5 zlib-rs deflate decode failed: {e}"))?;
                if out.len() > MAX_CHUNK_DECOMPRESSED {
                    return Err("HDF5 decompressed chunk exceeded defensive cap".to_string());
                }
                owned = Some(out);
            }
            Filter::Shuffle { elem_bytes } => {
                let out = unshuffle_bytes(cur, *elem_bytes);
                owned = Some(out);
            }
            Filter::Fletcher32 => {
                if cur.len() < 4 {
                    return Err("Truncated Fletcher32 chunk".to_string());
                }
                let payload_len = cur.len() - 4;
                let stored = u32::from_le_bytes([
                    cur[payload_len],
                    cur[payload_len + 1],
                    cur[payload_len + 2],
                    cur[payload_len + 3],
                ]);
                let computed = fletcher32_hdf5(&cur[..payload_len]);
                if stored != computed {
                    return Err(format!(
                        "HDF5 Fletcher32 mismatch: stored={stored:#010x}, computed={computed:#010x}"
                    ));
                }
                owned = Some(cur[..payload_len].to_vec());
            }
        }
    }
    Ok(owned.unwrap_or_else(|| raw.to_vec()))
}

/// HDF5's exact Fletcher32 checksum over 16-bit big-endian words (zero-padded if odd length).
fn fletcher32_hdf5(data: &[u8]) -> u32 {
    let mut sum1: u32 = 0;
    let mut sum2: u32 = 0;
    let mut i = 0usize;
    while i < data.len() {
        let hi = data[i] as u32;
        let lo = if i + 1 < data.len() { data[i + 1] as u32 } else { 0 };
        let word = (hi << 8) | lo;
        sum1 = (sum1 + word) % 65535;
        sum2 = (sum2 + sum1) % 65535;
        i += 2;
    }
    (sum2 << 16) | sum1
}

// ---------------------------------------------------------------------------
// Chunk Location Index (2D)
// ---------------------------------------------------------------------------

#[derive(Clone, Copy, Debug)]
pub struct ChunkEntry {
    pub addr: u64,
    pub size: u64,
    pub filter_mask: u32,
}

/// Look up all allocated 2D chunks whose `(chunk_r_idx, chunk_c_idx)` fall inside `[r_lo..=r_hi] x [c_lo..=c_hi]`.
#[allow(clippy::too_many_arguments)]
pub fn query_2d_chunks(
    reader: &FileReader,
    sb: &Superblock,
    index: &ChunkIndex,
    dims: [u64; 2],
    chunk_dims: [u64; 2],
    elem_bytes: usize,
    r_lo: u64,
    r_hi: u64,
    c_lo: u64,
    c_hi: u64,
) -> Result<HashMap<(u64, u64), ChunkEntry>, String> {
    let mut out = HashMap::new();
    let raw_chunk_bytes = chunk_dims[0]
        .checked_mul(chunk_dims[1])
        .and_then(|v| v.checked_mul(elem_bytes as u64))
        .ok_or("Chunk byte size overflow")?;

    match index {
        ChunkIndex::BTreeV1 { addr } => {
            if *addr == UNDEF_ADDR {
                return Ok(out);
            }
            let min_off_r = r_lo.saturating_mul(chunk_dims[0]);
            let max_off_r = r_hi.saturating_mul(chunk_dims[0]);
            let min_off_c = c_lo.saturating_mul(chunk_dims[1]);
            let max_off_c = c_hi.saturating_mul(chunk_dims[1]);
            walk_chunk_btree_v1(
                reader,
                sb,
                *addr,
                chunk_dims,
                (min_off_r, max_off_r, min_off_c, max_off_c),
                &mut out,
            )?;
        }
        ChunkIndex::SingleChunk {
            addr,
            filtered_size,
            filter_mask,
        } => {
            if *addr != UNDEF_ADDR && r_lo == 0 && c_lo == 0 {
                out.insert(
                    (0, 0),
                    ChunkEntry {
                        addr: *addr,
                        size: filtered_size.unwrap_or(raw_chunk_bytes),
                        filter_mask: *filter_mask,
                    },
                );
            }
        }
        ChunkIndex::Implicit { addr } => {
            if *addr == UNDEF_ADDR {
                return Ok(out);
            }
            let nc_total = dims[1].div_ceil(chunk_dims[1]);
            for cr in r_lo..=r_hi {
                for cc in c_lo..=c_hi {
                    let linear = cr * nc_total + cc;
                    let c_addr = addr
                        .checked_add(linear.checked_mul(raw_chunk_bytes).ok_or("Implicit chunk offset overflow")?)
                        .ok_or("Implicit chunk address overflow")?;
                    out.insert(
                        (cr, cc),
                        ChunkEntry {
                            addr: c_addr,
                            size: raw_chunk_bytes,
                            filter_mask: 0,
                        },
                    );
                }
            }
        }
        ChunkIndex::FixedArray { addr, .. } => {
            if *addr != UNDEF_ADDR {
                read_fixed_array_chunks(
                    reader,
                    sb,
                    *addr,
                    dims,
                    chunk_dims,
                    raw_chunk_bytes,
                    (r_lo, r_hi, c_lo, c_hi),
                    &mut out,
                )?;
            }
        }
        ChunkIndex::ExtensibleArray { addr } => {
            if *addr != UNDEF_ADDR {
                return Err(format!(
                    "Extensible Array chunk index at {addr:#x} not yet needed/encountered"
                ));
            }
        }
        ChunkIndex::BTreeV2 { addr } => {
            if *addr != UNDEF_ADDR {
                read_bt2_chunks(
                    reader,
                    sb,
                    *addr,
                    chunk_dims,
                    raw_chunk_bytes,
                    (r_lo, r_hi, c_lo, c_hi),
                    &mut out,
                )?;
            }
        }
    }
    Ok(out)
}

fn walk_chunk_btree_v1(
    reader: &FileReader,
    sb: &Superblock,
    root_addr: u64,
    chunk_dims: [u64; 2],
    bounds: (u64, u64, u64, u64), // (min_r, max_r, min_c, max_c) in element offsets
    out: &mut HashMap<(u64, u64), ChunkEntry>,
) -> Result<(), String> {
    let (min_r, max_r, min_c, max_c) = bounds;
    let osz = sb.offset_size as usize;
    // Key for 2D chunked B-tree v1: chunk_size(4) + filter_mask(4) + 3*u64 coords (row, col, 0) = 32 bytes
    let key_sz = 8 + 3 * 8;
    let mut stack = vec![root_addr];
    let mut visited = 0usize;

    while let Some(node_addr) = stack.pop() {
        visited += 1;
        if visited > 65536 {
            return Err("Chunk B-tree v1 traversal exceeded safety limit".to_string());
        }
        let nhdr = reader.read_exact_at(node_addr, 8 + osz * 2)?;
        let mut nc = Cursor::new(&nhdr);
        if nc.read_bytes(4)? != b"TREE" {
            return Err(format!("Invalid chunk B-tree v1 signature at {node_addr:#x}"));
        }
        let ntype = nc.read_u8()?;
        let nlevel = nc.read_u8()?;
        let entries = nc.read_u16_le()? as usize;
        if ntype != 1 {
            return Err(format!("Expected chunk B-tree v1 type 1, got {ntype}"));
        }
        let _left = nc.read_offset(sb.offset_size)?;
        let _right = nc.read_offset(sb.offset_size)?;

        let body_len = entries
            .checked_mul(key_sz + osz)
            .and_then(|v| v.checked_add(key_sz))
            .ok_or("Chunk B-tree v1 body overflow")?;
        let body = reader.read_exact_at(
            node_addr
                .checked_add((8 + osz * 2) as u64)
                .ok_or("Chunk B-tree v1 addr overflow")?,
            body_len,
        )?;
        let mut bc = Cursor::new(&body);

        // Read (entries + 1) keys and `entries` child pointers interleaved: K0, P0, K1, P1, ..., K_n
        let mut keys = Vec::with_capacity(entries + 1);
        let mut ptrs = Vec::with_capacity(entries);
        for i in 0..=entries {
            let csz = bc.read_u32_le()? as u64;
            let fmask = bc.read_u32_le()?;
            let kr = bc.read_u64_le()?;
            let kc = bc.read_u64_le()?;
            let _k_elem = bc.read_u64_le()?;
            keys.push((csz, fmask, kr, kc));
            if i < entries {
                ptrs.push(bc.read_offset(sb.offset_size)?);
            }
        }

        if nlevel == 0 {
            for i in 0..entries {
                let (csz, fmask, kr, kc) = keys[i];
                if kr >= min_r && kr <= max_r && kc >= min_c && kc <= max_c {
                    let c_addr = ptrs[i];
                    if c_addr != UNDEF_ADDR {
                        out.insert(
                            (kr / chunk_dims[0], kc / chunk_dims[1]),
                            ChunkEntry {
                                addr: c_addr,
                                size: csz,
                                filter_mask: fmask,
                            },
                        );
                    }
                }
            }
        } else {
            // Internal node: keys are sorted lexicographically by (kr, kc).
            // Child i covers keys in [keys[i], keys[i+1]].
            for i in 0..entries {
                let (_, _, lo_r, lo_c) = keys[i];
                let (_, _, hi_r, hi_c) = keys[i + 1];
                // Prune subtrees strictly after (max_r, max_c) or strictly before (min_r, min_c)
                if (lo_r, lo_c) > (max_r, max_c) || (hi_r, hi_c) < (min_r, min_c) {
                    continue;
                }
                let child = ptrs[i];
                if child != UNDEF_ADDR {
                    stack.push(child);
                }
            }
        }
    }
    Ok(())
}

#[allow(clippy::too_many_arguments)]
fn read_fixed_array_chunks(
    reader: &FileReader,
    sb: &Superblock,
    fahd_addr: u64,
    dims: [u64; 2],
    chunk_dims: [u64; 2],
    raw_chunk_bytes: u64,
    bounds: (u64, u64, u64, u64),
    out: &mut HashMap<(u64, u64), ChunkEntry>,
) -> Result<(), String> {
    let hdr_len = 8 + sb.length_size as usize + sb.offset_size as usize + 4;
    let raw = reader.read_exact_at(fahd_addr, hdr_len)?;
    let mut cur = Cursor::new(&raw);
    if cur.read_bytes(4)? != b"FAHD" {
        return Err(format!("Invalid FAHD signature at {fahd_addr:#x}"));
    }
    let _ver = cur.read_u8()?;
    let client_id = cur.read_u8()?; // 0 = unfiltered, 1 = filtered
    let entry_size = cur.read_u8()? as usize;
    let _page_bits = cur.read_u8()?;
    let max_entries = cur.read_length(sb.length_size)? as usize;
    let dblk_addr = cur.read_offset(sb.offset_size)?;
    if dblk_addr == UNDEF_ADDR {
        return Ok(());
    }
    let dblk_hdr_len = 6 + sb.offset_size as usize;
    let dblk_raw = reader.read_exact_at(
        dblk_addr,
        dblk_hdr_len + max_entries.saturating_mul(entry_size),
    )?;
    if &dblk_raw[..4] != b"FADB" {
        return Err(format!("Invalid FADB signature at {dblk_addr:#x}"));
    }
    let (r_lo, r_hi, c_lo, c_hi) = bounds;
    let nc_total = dims[1].div_ceil(chunk_dims[1]);
    let entries_base = &dblk_raw[dblk_hdr_len..];
    for cr in r_lo..=r_hi {
        for cc in c_lo..=c_hi {
            let idx = (cr * nc_total + cc) as usize;
            let off = idx * entry_size;
            if off + entry_size > entries_base.len() {
                continue;
            }
            let mut ec = Cursor::new(&entries_base[off..off + entry_size]);
            let addr = ec.read_offset(sb.offset_size)?;
            if addr == UNDEF_ADDR {
                continue;
            }
            let (size, filter_mask) = if client_id == 1 {
                let sz_w = entry_size.saturating_sub(sb.offset_size as usize + 4);
                let sz = ec.read_uint_le(sz_w)?;
                let fm = ec.read_u32_le()?;
                (sz, fm)
            } else {
                (raw_chunk_bytes, 0)
            };
            out.insert(
                (cr, cc),
                ChunkEntry {
                    addr,
                    size,
                    filter_mask,
                },
            );
        }
    }
    Ok(())
}

#[allow(clippy::too_many_arguments)]
fn read_bt2_chunks(
    reader: &FileReader,
    sb: &Superblock,
    bt2_addr: u64,
    chunk_dims: [u64; 2],
    raw_chunk_bytes: u64,
    bounds: (u64, u64, u64, u64),
    out: &mut HashMap<(u64, u64), ChunkEntry>,
) -> Result<(), String> {
    let bthd_len = 16 + sb.offset_size as usize + 2 + sb.length_size as usize + 4;
    let raw = reader.read_exact_at(bt2_addr, bthd_len)?;
    let mut cur = Cursor::new(&raw);
    if cur.read_bytes(4)? != b"BTHD" {
        return Err(format!("Invalid chunk BTHD signature at {bt2_addr:#x}"));
    }
    let _ver = cur.read_u8()?;
    let btype = cur.read_u8()?; // 10 = unfiltered, 11 = filtered
    let node_size = cur.read_u32_le()? as usize;
    let rec_size = cur.read_u16_le()? as usize;
    let depth = cur.read_u16_le()?;
    cur.skip(2)?;
    let root_addr = cur.read_offset(sb.offset_size)?;
    let root_nrec = cur.read_u16_le()? as usize;
    if root_addr == UNDEF_ADDR || root_nrec == 0 {
        return Ok(());
    }
    let mut recs = Vec::new();
    collect_bt2_records(
        reader, sb, root_addr, depth, root_nrec, node_size, rec_size, &mut recs,
    )?;
    let (r_lo, r_hi, c_lo, c_hi) = bounds;
    let filtered = btype == 11;
    for rec in recs {
        let mut rc = Cursor::new(&rec);
        let addr = rc.read_offset(sb.offset_size)?;
        let (size, filter_mask) = if filtered {
            let sz_w = rec_size.saturating_sub(sb.offset_size as usize + 4 + 16);
            let sz = rc.read_uint_le(sz_w.max(1))?;
            let fm = rc.read_u32_le()?;
            (sz, fm)
        } else {
            (raw_chunk_bytes, 0)
        };
        let kr = rc.read_u64_le()?;
        let kc = rc.read_u64_le()?;
        let cr = kr / chunk_dims[0];
        let cc = kc / chunk_dims[1];
        if addr != UNDEF_ADDR && cr >= r_lo && cr <= r_hi && cc >= c_lo && cc <= c_hi {
            out.insert(
                (cr, cc),
                ChunkEntry {
                    addr,
                    size,
                    filter_mask,
                },
            );
        }
    }
    Ok(())
}

// ---------------------------------------------------------------------------
// Datatype Conversions & Global Heap VLen String Reader
// ---------------------------------------------------------------------------

#[inline]
pub fn decode_f32_elem(raw: &[u8], dtype: &Datatype) -> Result<f32, String> {
    match *dtype {
        Datatype::Float {
            size: 4,
            big_endian,
        } => {
            let b: [u8; 4] = raw
                .get(..4)
                .ok_or("Short f32 element")?
                .try_into()
                .map_err(|_| "Short f32")?;
            Ok(if big_endian {
                f32::from_be_bytes(b)
            } else {
                f32::from_le_bytes(b)
            })
        }
        Datatype::Float { size: 8, .. } => Ok(decode_f64_elem(raw, dtype)? as f32),
        Datatype::FixedInt {
            size,
            signed,
            big_endian,
        } => Ok(decode_int_as_f64(raw, size, signed, big_endian)? as f32),
        _ => Err(format!("Cannot convert HDF5 datatype {dtype:?} to f32")),
    }
}

#[inline]
pub fn decode_f64_elem(raw: &[u8], dtype: &Datatype) -> Result<f64, String> {
    match *dtype {
        Datatype::Float {
            size: 8,
            big_endian,
        } => {
            let b: [u8; 8] = raw
                .get(..8)
                .ok_or("Short f64 element")?
                .try_into()
                .map_err(|_| "Short f64")?;
            Ok(if big_endian {
                f64::from_be_bytes(b)
            } else {
                f64::from_le_bytes(b)
            })
        }
        Datatype::Float { size: 4, .. } => Ok(decode_f32_elem(raw, dtype)? as f64),
        Datatype::FixedInt {
            size,
            signed,
            big_endian,
        } => decode_int_as_f64(raw, size, signed, big_endian),
        _ => Err(format!("Cannot convert HDF5 datatype {dtype:?} to f64")),
    }
}

#[inline]
pub fn decode_i32_elem(raw: &[u8], dtype: &Datatype) -> Result<i32, String> {
    match *dtype {
        Datatype::FixedInt {
            size,
            signed,
            big_endian,
        } => Ok(decode_int_as_f64(raw, size, signed, big_endian)? as i32),
        Datatype::Float { .. } => Ok(decode_f64_elem(raw, dtype)? as i32),
        _ => Err(format!("Cannot convert HDF5 datatype {dtype:?} to i32")),
    }
}

#[inline]
fn decode_int_as_f64(raw: &[u8], size: usize, signed: bool, be: bool) -> Result<f64, String> {
    if raw.len() < size {
        return Err("Short integer element".to_string());
    }
    match (size, signed, be) {
        (1, false, _) => Ok(raw[0] as f64),
        (1, true, _) => Ok((raw[0] as i8) as f64),
        (2, false, false) => Ok(u16::from_le_bytes([raw[0], raw[1]]) as f64),
        (2, false, true) => Ok(u16::from_be_bytes([raw[0], raw[1]]) as f64),
        (2, true, false) => Ok(i16::from_le_bytes([raw[0], raw[1]]) as f64),
        (2, true, true) => Ok(i16::from_be_bytes([raw[0], raw[1]]) as f64),
        (4, false, false) => Ok(u32::from_le_bytes([raw[0], raw[1], raw[2], raw[3]]) as f64),
        (4, false, true) => Ok(u32::from_be_bytes([raw[0], raw[1], raw[2], raw[3]]) as f64),
        (4, true, false) => Ok(i32::from_le_bytes([raw[0], raw[1], raw[2], raw[3]]) as f64),
        (4, true, true) => Ok(i32::from_be_bytes([raw[0], raw[1], raw[2], raw[3]]) as f64),
        (8, false, false) => Ok(u64::from_le_bytes(raw[..8].try_into().unwrap()) as f64),
        (8, false, true) => Ok(u64::from_be_bytes(raw[..8].try_into().unwrap()) as f64),
        (8, true, false) => Ok(i64::from_le_bytes(raw[..8].try_into().unwrap()) as f64),
        (8, true, true) => Ok(i64::from_be_bytes(raw[..8].try_into().unwrap()) as f64),
        _ => Err(format!("Unsupported integer size {size}")),
    }
}

pub fn decode_string_scalar(
    reader: &FileReader,
    sb: &Superblock,
    raw: &[u8],
    dtype: &Datatype,
) -> Result<String, String> {
    match *dtype {
        Datatype::FixedString { size, pad } => {
            let slice = raw.get(..size.min(raw.len())).unwrap_or(raw);
            let trimmed = match pad {
                StringPad::NullTerm => {
                    let nul = slice.iter().position(|&b| b == 0).unwrap_or(slice.len());
                    &slice[..nul]
                }
                StringPad::NullPad => {
                    let mut end = slice.len();
                    while end > 0 && slice[end - 1] == 0 {
                        end -= 1;
                    }
                    &slice[..end]
                }
                StringPad::SpacePad => {
                    let mut end = slice.len();
                    while end > 0 && (slice[end - 1] == b' ' || slice[end - 1] == 0) {
                        end -= 1;
                    }
                    &slice[..end]
                }
            };
            Ok(String::from_utf8_lossy(trimmed).trim().to_string())
        }
        Datatype::VLenString => {
            let mut cur = Cursor::new(raw);
            let _seq_len = cur.read_u32_le()? as usize;
            let gcol_addr = cur.read_offset(sb.offset_size)?;
            let obj_idx = cur.read_u32_le()? as u16;
            if gcol_addr == UNDEF_ADDR {
                return Ok(String::new());
            }
            read_gcol_string(reader, sb, gcol_addr, obj_idx)
        }
        _ => Err(format!("Dataset is not a string datatype: {dtype:?}")),
    }
}

fn read_gcol_string(
    reader: &FileReader,
    sb: &Superblock,
    gcol_addr: u64,
    target_idx: u16,
) -> Result<String, String> {
    let hdr = reader.read_exact_at(gcol_addr, 8 + sb.length_size as usize)?;
    let mut hc = Cursor::new(&hdr);
    if hc.read_bytes(4)? != b"GCOL" {
        return Err(format!("Invalid GCOL signature at {gcol_addr:#x}"));
    }
    hc.skip(4)?; // version + reserved
    let coll_size = hc.read_length(sb.length_size)? as usize;
    let body = reader.read_exact_at(gcol_addr, coll_size)?;
    let mut cur = Cursor::new(&body);
    cur.skip(8 + sb.length_size as usize)?;
    while cur.remaining() >= 8 + sb.length_size as usize {
        let idx = cur.read_u16_le()?;
        let _refcnt = cur.read_u16_le()?;
        cur.skip(4)?; // reserved
        let obj_size = cur.read_length(sb.length_size)? as usize;
        if idx == 0 {
            break;
        }
        let data = cur.read_bytes(obj_size)?;
        if idx == target_idx {
            let nul = data.iter().position(|&b| b == 0).unwrap_or(data.len());
            return Ok(String::from_utf8_lossy(&data[..nul]).trim().to_string());
        }
        let pad = (8 - (obj_size % 8)) % 8;
        if cur.remaining() >= pad {
            cur.skip(pad)?;
        }
    }
    Err(format!("GCOL object index {target_idx} not found at {gcol_addr:#x}"))
}
