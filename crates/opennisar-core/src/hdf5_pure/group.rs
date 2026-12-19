//! HDF5 Group traversal: v1 Symbol Table, v2 Compact Links, and v2 Dense Links
//! (Fractal Heap `FRHP` + B-tree v2 `BTHD` type 5). Zero `unsafe`.

use super::ohdr::{read_object_header, MSG_LINK, MSG_LINK_INFO, MSG_SYMBOL_TABLE};
use super::reader::{Cursor, FileReader, UNDEF_ADDR};
use super::superblock::Superblock;
use std::collections::HashMap;

const MAX_DEPTH: usize = 32;
const MAX_NODES: usize = 4096;

/// Resolve a `/`-delimited HDF5 path starting from `sb.root_oh_addr` to its target Object Header address.
pub fn resolve_path(reader: &FileReader, sb: &Superblock, path: &str) -> Result<Option<u64>, String> {
    let mut cur = sb.root_oh_addr;
    let parts: Vec<&str> = path.split('/').filter(|s| !s.is_empty()).collect();
    if parts.len() > MAX_DEPTH {
        return Err(format!("HDF5 path depth {} exceeds limit", parts.len()));
    }
    for seg in parts {
        let children = list_group_links(reader, sb, cur)?;
        match children.get(seg) {
            Some(&addr) => cur = addr,
            None => return Ok(None),
        }
    }
    Ok(Some(cur))
}

/// List all hard links `(name -> object_header_addr)` of a group object header.
pub fn list_group_links(
    reader: &FileReader,
    sb: &Superblock,
    group_oh_addr: u64,
) -> Result<HashMap<String, u64>, String> {
    let msgs = read_object_header(reader, sb, group_oh_addr)?;
    let mut links = HashMap::new();

    for msg in &msgs {
        match msg.msg_type {
            MSG_SYMBOL_TABLE => {
                let mut cur = Cursor::new(&msg.data);
                let btree_addr = cur.read_offset(sb.offset_size)?;
                let heap_addr = cur.read_offset(sb.offset_size)?;
                if btree_addr != UNDEF_ADDR && heap_addr != UNDEF_ADDR {
                    read_v1_symbol_table(reader, sb, btree_addr, heap_addr, &mut links)?;
                }
            }
            MSG_LINK => {
                if let Some((name, target)) = parse_link_message(&msg.data, sb)? {
                    links.insert(name, target);
                }
            }
            MSG_LINK_INFO => {
                let mut cur = Cursor::new(&msg.data);
                let _ver = cur.read_u8()?;
                let flags = cur.read_u8()?;
                if (flags & 0x01) != 0 {
                    cur.skip(8)?; // max creation index
                }
                let fh_addr = cur.read_offset(sb.offset_size)?;
                let bt2_name_addr = cur.read_offset(sb.offset_size)?;
                if fh_addr != UNDEF_ADDR && bt2_name_addr != UNDEF_ADDR {
                    read_v2_dense_links(reader, sb, fh_addr, bt2_name_addr, &mut links)?;
                }
            }
            _ => {}
        }
    }
    Ok(links)
}

fn read_v1_symbol_table(
    reader: &FileReader,
    sb: &Superblock,
    btree_addr: u64,
    heap_addr: u64,
    out: &mut HashMap<String, u64>,
) -> Result<(), String> {
    // Parse local heap header (`HEAP`)
    let hdr_len = 8usize + (sb.length_size as usize) * 2 + (sb.offset_size as usize);
    let hraw = reader.read_exact_at(heap_addr, hdr_len)?;
    let mut hc = Cursor::new(&hraw);
    if hc.read_bytes(4)? != b"HEAP" {
        return Err(format!("Invalid local heap signature at {heap_addr:#x}"));
    }
    hc.skip(4)?; // version + reserved
    let data_seg_size = hc.read_length(sb.length_size)? as usize;
    let _free_off = hc.read_length(sb.length_size)?;
    let data_addr = hc.read_offset(sb.offset_size)?;
    let heap_data = reader.read_exact_at(data_addr, data_seg_size)?;

    let mut stack = vec![btree_addr];
    let mut visited = 0usize;
    let osz = sb.offset_size as usize;
    let lsz = sb.length_size as usize;

    while let Some(node_addr) = stack.pop() {
        visited += 1;
        if visited > MAX_NODES {
            return Err("B-tree v1 group traversal exceeded node limit".to_string());
        }
        let nhdr = reader.read_exact_at(node_addr, 8 + osz * 2)?;
        let mut nc = Cursor::new(&nhdr);
        if nc.read_bytes(4)? != b"TREE" {
            return Err(format!("Invalid B-tree v1 signature at {node_addr:#x}"));
        }
        let ntype = nc.read_u8()?;
        let nlevel = nc.read_u8()?;
        let entries = nc.read_u16_le()? as usize;
        if ntype != 0 {
            return Err(format!("Expected group B-tree v1 type 0, got {ntype}"));
        }
        let _left = nc.read_offset(sb.offset_size)?;
        let _right = nc.read_offset(sb.offset_size)?;

        // Each entry has key (length_size) + child_ptr (offset_size), plus trailing final key
        let body_len = entries
            .checked_mul(lsz + osz)
            .and_then(|v| v.checked_add(lsz))
            .ok_or("B-tree v1 body overflow")?;
        let body = reader.read_exact_at(
            node_addr
                .checked_add((8 + osz * 2) as u64)
                .ok_or("B-tree v1 offset overflow")?,
            body_len,
        )?;
        let mut bc = Cursor::new(&body);
        for _ in 0..entries {
            let _key = bc.read_length(sb.length_size)?;
            let child = bc.read_offset(sb.offset_size)?;
            if nlevel > 0 {
                stack.push(child);
            } else {
                read_snod(reader, sb, child, &heap_data, out)?;
            }
        }
    }
    Ok(())
}

fn read_snod(
    reader: &FileReader,
    sb: &Superblock,
    snod_addr: u64,
    heap_data: &[u8],
    out: &mut HashMap<String, u64>,
) -> Result<(), String> {
    let hdr = reader.read_exact_at(snod_addr, 8)?;
    let mut hc = Cursor::new(&hdr);
    if hc.read_bytes(4)? != b"SNOD" {
        return Err(format!("Invalid SNOD signature at {snod_addr:#x}"));
    }
    hc.skip(2)?; // version + reserved
    let n_syms = hc.read_u16_le()? as usize;
    let osz = sb.offset_size as usize;
    // Symbol Table Entry size = 2*offset_size + 4(cache_type) + 4(reserved) + 16(scratch) = 2*osz + 24
    let entry_sz = osz * 2 + 24;
    let body_len = n_syms
        .checked_mul(entry_sz)
        .ok_or("SNOD entry count overflow")?;
    let body = reader.read_exact_at(
        snod_addr.checked_add(8).ok_or("SNOD offset overflow")?,
        body_len,
    )?;
    let mut bc = Cursor::new(&body);
    for _ in 0..n_syms {
        let name_off = bc.read_offset(sb.offset_size)? as usize;
        let oh_addr = bc.read_offset(sb.offset_size)?;
        bc.skip(24)?;
        if name_off < heap_data.len() {
            let tail = &heap_data[name_off..];
            let nul = tail.iter().position(|&b| b == 0).unwrap_or(tail.len());
            if let Ok(name) = std::str::from_utf8(&tail[..nul]) {
                out.insert(name.to_string(), oh_addr);
            }
        }
    }
    Ok(())
}

/// Parse an HDF5 v2 Link Message (`0x06`), returning `Some((name, target_oh_addr))` for hard links.
pub fn parse_link_message(data: &[u8], sb: &Superblock) -> Result<Option<(String, u64)>, String> {
    let mut cur = Cursor::new(data);
    let ver = cur.read_u8()?;
    if ver != 1 {
        return Err(format!("Unsupported link message version {ver}"));
    }
    let flags = cur.read_u8()?;
    let link_type = if (flags & 0x08) != 0 {
        cur.read_u8()?
    } else {
        0 // hard link
    };
    if (flags & 0x04) != 0 {
        cur.skip(8)?; // creation order
    }
    if (flags & 0x10) != 0 {
        cur.skip(1)?; // charset
    }
    let name_len_width = 1usize << (flags & 0x03);
    let name_len = cur.read_uint_le(name_len_width)? as usize;
    let name_bytes = cur.read_bytes(name_len)?;
    let name = std::str::from_utf8(name_bytes)
        .map_err(|_| "Invalid UTF-8 in HDF5 link name".to_string())?
        .to_string();

    if link_type == 0 {
        let oh_addr = cur.read_offset(sb.offset_size)?;
        Ok(Some((name, oh_addr)))
    } else {
        Ok(None)
    }
}

// ---------------------------------------------------------------------------
// v2 Dense Groups: Fractal Heap (`FRHP`) + B-tree v2 (`BTHD` type 5)
// ---------------------------------------------------------------------------

struct FractalHeap {
    heap_id_len: usize,
    io_filter_len: usize,
    flags: u8,
    max_managed_obj_size: u32,
    starting_block_size: u64,
    max_direct_block_size: u64,
    table_width: u16,
    max_heap_size_bits: u16,
    starting_rows: u16,
    root_block_addr: u64,
    current_rows: u16,
    off_bytes: usize,
    len_bytes: usize,
}

impl FractalHeap {
    fn read(reader: &FileReader, sb: &Superblock, addr: u64) -> Result<Self, String> {
        // FRHP header is ~146 bytes for 8-byte offsets/lengths
        let raw = reader.read_exact_at(addr, 256.min((reader.len().saturating_sub(addr)) as usize))?;
        let mut cur = Cursor::new(&raw);
        if cur.read_bytes(4)? != b"FRHP" {
            return Err(format!("Invalid Fractal Heap signature at {addr:#x}"));
        }
        let ver = cur.read_u8()?;
        if ver != 0 {
            return Err(format!("Unsupported FRHP version {ver}"));
        }
        let heap_id_len = cur.read_u16_le()? as usize;
        let io_filter_len = cur.read_u16_le()? as usize;
        let flags = cur.read_u8()?;
        let max_managed_obj_size = cur.read_u32_le()?;
        let _next_huge_id = cur.read_length(sb.length_size)?;
        let _huge_bt2_addr = cur.read_offset(sb.offset_size)?;
        let _free_managed = cur.read_length(sb.length_size)?;
        let _free_mgr_addr = cur.read_offset(sb.offset_size)?;
        let _managed_space = cur.read_length(sb.length_size)?;
        let _alloc_managed = cur.read_length(sb.length_size)?;
        let _dblock_iter = cur.read_length(sb.length_size)?;
        let _num_managed_objs = cur.read_length(sb.length_size)?;
        let _huge_size = cur.read_length(sb.length_size)?;
        let _num_huge = cur.read_length(sb.length_size)?;
        let _tiny_size = cur.read_length(sb.length_size)?;
        let _num_tiny = cur.read_length(sb.length_size)?;
        let table_width = cur.read_u16_le()?;
        let starting_block_size = cur.read_length(sb.length_size)?;
        let max_direct_block_size = cur.read_length(sb.length_size)?;
        let max_heap_size_bits = cur.read_u16_le()?;
        let starting_rows = cur.read_u16_le()?;
        let root_block_addr = cur.read_offset(sb.offset_size)?;
        let current_rows = cur.read_u16_le()?;

        if io_filter_len != 0 {
            return Err("Filtered Fractal Heap blocks are not supported".to_string());
        }
        let off_bytes = (max_heap_size_bits as usize).div_ceil(8);
        let max_len_bits = (max_direct_block_size.min(max_managed_obj_size as u64) as usize)
            .checked_next_power_of_two()
            .map(|v| v.trailing_zeros() as usize)
            .unwrap_or(16)
            .max(8);
        let len_bytes = max_len_bits
            .div_ceil(8)
            .min(heap_id_len.saturating_sub(1 + off_bytes));

        Ok(Self {
            heap_id_len,
            io_filter_len,
            flags,
            max_managed_obj_size,
            starting_block_size,
            max_direct_block_size,
            table_width,
            max_heap_size_bits,
            starting_rows,
            root_block_addr,
            current_rows,
            off_bytes,
            len_bytes,
        })
    }

    fn read_managed_object(
        &self,
        reader: &FileReader,
        sb: &Superblock,
        heap_id: &[u8],
    ) -> Result<Vec<u8>, String> {
        let _ = (self.heap_id_len, self.io_filter_len, self.max_managed_obj_size, self.starting_rows, self.max_heap_size_bits);
        if heap_id.len() < 1 + self.off_bytes + self.len_bytes {
            return Err("Truncated fractal heap ID".to_string());
        }
        let id_type = (heap_id[0] >> 4) & 0x03;
        if id_type != 0 {
            return Err(format!("Unsupported fractal heap ID type {id_type}"));
        }
        let mut hc = Cursor::new(&heap_id[1..]);
        let obj_off = hc.read_uint_le(self.off_bytes)?;
        let obj_len = hc.read_uint_le(self.len_bytes)? as usize;

        if self.current_rows == 0 {
            // Root block is a single direct block (`FHDB`)
            return self.read_from_direct_block(
                reader,
                self.root_block_addr,
                self.starting_block_size,
                obj_off,
                obj_len,
            );
        }
        // Root block is an indirect block (`FHIB`)
        self.read_from_indirect_block(
            reader,
            sb,
            self.root_block_addr,
            self.current_rows as usize,
            obj_off,
            obj_len,
        )
    }

    fn read_from_direct_block(
        &self,
        reader: &FileReader,
        dblock_addr: u64,
        dblock_size: u64,
        local_off: u64,
        obj_len: usize,
    ) -> Result<Vec<u8>, String> {
        let _ = (self.flags, dblock_size);
        let sig = reader.read_exact_at(dblock_addr, 4)?;
        if sig.as_slice() != b"FHDB" {
            return Err(format!("Invalid FHDB signature at {dblock_addr:#x}"));
        }
        let file_off = dblock_addr
            .checked_add(local_off)
            .ok_or("FHDB object offset overflow")?;
        reader.read_exact_at(file_off, obj_len)
    }

    fn read_from_indirect_block(
        &self,
        reader: &FileReader,
        sb: &Superblock,
        iblock_addr: u64,
        nrows: usize,
        mut target_off: u64,
        obj_len: usize,
    ) -> Result<Vec<u8>, String> {
        let hdr_len = 5 + sb.offset_size as usize + self.off_bytes;
        let hdr = reader.read_exact_at(iblock_addr, hdr_len)?;
        if &hdr[..4] != b"FHIB" {
            return Err(format!("Invalid FHIB signature at {iblock_addr:#x}"));
        }
        let entries_off = iblock_addr
            .checked_add(hdr_len as u64)
            .ok_or("FHIB offset overflow")?;
        let tw = self.table_width as usize;
        let max_dblock_rows = {
            let mut r = 0usize;
            let mut bsz = self.starting_block_size;
            while bsz <= self.max_direct_block_size && r < nrows {
                r += 1;
                if r >= 2 {
                    bsz = bsz.saturating_mul(2);
                }
            }
            r
        };

        for row in 0..nrows {
            let block_sz = if row < 2 {
                self.starting_block_size
            } else {
                self.starting_block_size.saturating_mul(1u64 << (row - 1))
            };
            let row_span = block_sz.saturating_mul(tw as u64);
            if target_off < row_span {
                let col = (target_off / block_sz) as usize;
                let inner_off = target_off % block_sz;
                let entry_idx = row * tw + col;
                let entry_file_off = entries_off
                    .checked_add((entry_idx * sb.offset_size as usize) as u64)
                    .ok_or("FHIB entry offset overflow")?;
                let raw_ptr = reader.read_exact_at(entry_file_off, sb.offset_size as usize)?;
                let mut pc = Cursor::new(&raw_ptr);
                let child_addr = pc.read_offset(sb.offset_size)?;
                if child_addr == UNDEF_ADDR {
                    return Err("Unallocated FHIB child block".to_string());
                }
                if row < max_dblock_rows {
                    return self.read_from_direct_block(
                        reader, child_addr, block_sz, inner_off, obj_len,
                    );
                } else {
                    let sub_rows = (block_sz / self.starting_block_size)
                        .trailing_zeros() as usize;
                    return self.read_from_indirect_block(
                        reader,
                        sb,
                        child_addr,
                        sub_rows.max(1),
                        inner_off,
                        obj_len,
                    );
                }
            }
            target_off -= row_span;
        }
        Err("Fractal heap offset out of indirect block range".to_string())
    }
}

fn read_v2_dense_links(
    reader: &FileReader,
    sb: &Superblock,
    fh_addr: u64,
    bt2_addr: u64,
    out: &mut HashMap<String, u64>,
) -> Result<(), String> {
    let fh = FractalHeap::read(reader, sb, fh_addr)?;
    // Parse B-tree v2 header (`BTHD`)
    let bthd_len = 16 + sb.offset_size as usize + 2 + sb.length_size as usize + 4;
    let raw = reader.read_exact_at(bt2_addr, bthd_len)?;
    let mut cur = Cursor::new(&raw);
    if cur.read_bytes(4)? != b"BTHD" {
        return Err(format!("Invalid BTHD signature at {bt2_addr:#x}"));
    }
    let _ver = cur.read_u8()?;
    let btype = cur.read_u8()?;
    if btype != 5 {
        return Err(format!("Expected B-tree v2 type 5 (link name), got {btype}"));
    }
    let node_size = cur.read_u32_le()? as usize;
    let rec_size = cur.read_u16_le()? as usize;
    let depth = cur.read_u16_le()?;
    let _split_pct = cur.read_u8()?;
    let _merge_pct = cur.read_u8()?;
    let root_addr = cur.read_offset(sb.offset_size)?;
    let root_nrec = cur.read_u16_le()? as usize;
    let _total_rec = cur.read_length(sb.length_size)?;

    if root_addr == UNDEF_ADDR || root_nrec == 0 {
        return Ok(());
    }

    // Collect all type-5 records (4-byte name_hash + 7-byte heap_id = 11 bytes)
    let mut records = Vec::new();
    collect_bt2_records(
        reader,
        sb,
        root_addr,
        depth,
        root_nrec,
        node_size,
        rec_size,
        &mut records,
    )?;

    for rec in records {
        if rec.len() >= 11 {
            let heap_id = &rec[4..11];
            let link_msg = fh.read_managed_object(reader, sb, heap_id)?;
            if let Some((name, target)) = parse_link_message(&link_msg, sb)? {
                out.insert(name, target);
            }
        }
    }
    Ok(())
}

/// Generic B-tree v2 leaf/internal record collector (used by both dense groups and chunk index type 10/11).
#[allow(clippy::too_many_arguments)]
pub fn collect_bt2_records(
    reader: &FileReader,
    sb: &Superblock,
    node_addr: u64,
    depth: u16,
    n_rec: usize,
    node_size: usize,
    rec_size: usize,
    out: &mut Vec<Vec<u8>>,
) -> Result<(), String> {
    let raw = reader.read_exact_at(node_addr, node_size)?;
    let mut cur = Cursor::new(&raw);
    let sig = cur.read_bytes(4)?;
    let _ver = cur.read_u8()?;
    let _btype = cur.read_u8()?;

    if depth == 0 {
        if sig != b"BTLF" {
            return Err(format!("Expected BTLF at {node_addr:#x}"));
        }
        for _ in 0..n_rec {
            out.push(cur.read_bytes(rec_size)?.to_vec());
        }
        Ok(())
    } else {
        if sig != b"BTIN" {
            return Err(format!("Expected BTIN at {node_addr:#x}"));
        }
        for _ in 0..n_rec {
            out.push(cur.read_bytes(rec_size)?.to_vec());
        }
        // After n_rec records come (n_rec + 1) child node pointers.
        // Determine max records / child metadata widths from node_size & depth.
        let child_rec_width = bytes_needed(node_size as u64);
        let total_rec_width = if depth > 1 { 4usize } else { 0usize };
        let mut children = Vec::with_capacity(n_rec + 1);
        for _ in 0..=n_rec {
            let c_addr = cur.read_offset(sb.offset_size)?;
            let c_nrec = cur.read_uint_le(child_rec_width)? as usize;
            if total_rec_width > 0 {
                let _c_tot = cur.read_uint_le(total_rec_width)?;
            }
            children.push((c_addr, c_nrec));
        }
        for (c_addr, c_nrec) in children {
            if c_addr != UNDEF_ADDR && c_nrec > 0 {
                collect_bt2_records(
                    reader,
                    sb,
                    c_addr,
                    depth - 1,
                    c_nrec,
                    node_size,
                    rec_size,
                    out,
                )?;
            }
        }
        Ok(())
    }
}

fn bytes_needed(max_val: u64) -> usize {
    if max_val <= 0xFF {
        1
    } else if max_val <= 0xFFFF {
        2
    } else if max_val <= 0xFFFF_FFFF {
        4
    } else {
        8
    }
}
