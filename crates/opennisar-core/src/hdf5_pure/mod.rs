//! 100% Safe Pure-Rust HDF5 Read-Only Hyperslab Reader (`#![forbid(unsafe_code)]`).
//!
//! Implements the exact 7-method `Hdf5Handle` surface with positional `read_at`/`seek_read` I/O,
//! bounded per-handle LRU chunk cache (`<= 4 MiB`), and pure-Rust `zlib-rs` deflate + byte-unshuffle.

pub mod chunks;
pub mod group;
pub mod ohdr;
pub mod reader;
pub mod isro_v121;
pub mod superblock;

use chunks::{
    compute_hyperslab_plan, decode_chunk_filters, decode_f32_elem, decode_f64_elem,
    decode_i32_elem, decode_string_scalar, query_2d_chunks,
};
use group::resolve_path;
use ohdr::{
    parse_data_layout, parse_dataspace, parse_datatype, parse_fill_value, parse_filter_pipeline,
    read_object_header, DataLayout, Datatype, Filter, MSG_DATASPACE, MSG_DATATYPE, MSG_DATA_LAYOUT,
    MSG_FILL_VALUE, MSG_FILL_VALUE_OLD, MSG_FILTER_PIPELINE,
};
use reader::{FileReader, HttpRangeReader, UNDEF_ADDR};
use std::collections::{HashMap, VecDeque};
use std::path::Path;
use std::sync::{Arc, Mutex, RwLock};
use superblock::{read_superblock, Superblock};

/// Maximum per-handle decompressed chunk cache memory (2 MiB, keeps 8-thread RSS <= 50 MB).
const MAX_CHUNK_CACHE_BYTES: usize = 2 * 1024 * 1024;

#[derive(Clone, Debug)]
struct DatasetMeta {
    dims: Vec<u64>,
    dtype: Datatype,
    layout: DataLayout,
    filters: Vec<Filter>,
    fill_value: Option<Vec<u8>>,
}

/// Bounded byte-budget LRU cache for decompressed HDF5 chunks (`<= 4 MiB`).
#[derive(Default)]
struct BoundedChunkCache {
    map: HashMap<(u64, u64, u64), Arc<Vec<u8>>>, // (dataset_oh_addr, chunk_r, chunk_c)
    order: VecDeque<(u64, u64, u64)>,
    total_bytes: usize,
}

impl BoundedChunkCache {
    fn get(&mut self, key: (u64, u64, u64)) -> Option<Arc<Vec<u8>>> {
        let val = self.map.get(&key)?.clone();
        if let Some(pos) = self.order.iter().position(|k| *k == key) {
            self.order.remove(pos);
            self.order.push_back(key);
        }
        Some(val)
    }

    fn insert(&mut self, key: (u64, u64, u64), data: Arc<Vec<u8>>) {
        let sz = data.len();
        if sz > MAX_CHUNK_CACHE_BYTES {
            return;
        }
        if let Some(prev) = self.map.remove(&key) {
            self.total_bytes = self.total_bytes.saturating_sub(prev.len());
            if let Some(pos) = self.order.iter().position(|k| *k == key) {
                self.order.remove(pos);
            }
        }
        while self.total_bytes + sz > MAX_CHUNK_CACHE_BYTES {
            if let Some(old_key) = self.order.pop_front() {
                if let Some(old_val) = self.map.remove(&old_key) {
                    self.total_bytes = self.total_bytes.saturating_sub(old_val.len());
                }
            } else {
                break;
            }
        }
        self.total_bytes += sz;
        self.map.insert(key, data);
        self.order.push_back(key);
    }
}

/// Thread-safe, zero-FFI pure-Rust HDF5 file handle.
pub struct PureHdf5Handle {
    reader: FileReader,
    sb: Superblock,
    path_cache: RwLock<HashMap<String, Option<u64>>>,
    dataset_cache: RwLock<HashMap<u64, Arc<DatasetMeta>>>,
    chunk_cache: Mutex<BoundedChunkCache>,
}

impl PureHdf5Handle {
    pub fn open(path: &Path) -> Result<Self, String> {
        let reader = FileReader::open(path)?;
        Self::from_reader(reader)
    }

    /// Open a remote HDF5 granule over HTTP Range (resolves ASF 303 -> CloudFront without downloading the full GB file).
    pub async fn open_http(url: &str, bearer_token: Option<&str>) -> Result<Self, String> {
        let http = HttpRangeReader::open(url, bearer_token).await?;
        let reader = FileReader::from_source(Arc::new(http));
        Self::from_reader(reader)
    }

    fn from_reader(reader: FileReader) -> Result<Self, String> {
        let sb = read_superblock(&reader)?;
        Ok(Self {
            reader,
            sb,
            path_cache: RwLock::new(HashMap::new()),
            dataset_cache: RwLock::new(HashMap::new()),
            chunk_cache: Mutex::new(BoundedChunkCache::default()),
        })
    }

    fn resolve_cached(&self, path: &str) -> Result<Option<u64>, String> {
        if let Ok(guard) = self.path_cache.read() {
            if let Some(&cached) = guard.get(path) {
                return Ok(cached);
            }
        }
        let resolved = resolve_path(&self.reader, &self.sb, path)?;
        if let Ok(mut guard) = self.path_cache.write() {
            guard.insert(path.to_string(), resolved);
        }
        Ok(resolved)
    }

    fn dataset_meta(&self, path: &str) -> Result<(u64, Arc<DatasetMeta>), String> {
        let oh_addr = self
            .resolve_cached(path)?
            .ok_or_else(|| format!("HDF5 dataset not found: {path}"))?;
        if let Ok(guard) = self.dataset_cache.read() {
            if let Some(meta) = guard.get(&oh_addr) {
                return Ok((oh_addr, meta.clone()));
            }
        }
        let msgs = read_object_header(&self.reader, &self.sb, oh_addr)?;
        let mut dims = None;
        let mut dtype = None;
        let mut layout = None;
        let mut filters = Vec::new();
        let mut fill_value = None;

        for msg in &msgs {
            match msg.msg_type {
                MSG_DATASPACE => dims = Some(parse_dataspace(&msg.data, &self.sb)?.dims),
                MSG_DATATYPE => dtype = Some(parse_datatype(&msg.data)?),
                MSG_DATA_LAYOUT => layout = Some(parse_data_layout(&msg.data, &self.sb)?),
                MSG_FILTER_PIPELINE => filters = parse_filter_pipeline(&msg.data)?,
                MSG_FILL_VALUE => {
                    if let Some(fv) = parse_fill_value(&msg.data) {
                        fill_value = Some(fv);
                    }
                }
                MSG_FILL_VALUE_OLD if fill_value.is_none() && msg.data.len() >= 4 => {
                        let sz = u32::from_le_bytes([
                            msg.data[0],
                            msg.data[1],
                            msg.data[2],
                            msg.data[3],
                        ]) as usize;
                        if sz > 0 && msg.data.len() >= 4 + sz {
                            fill_value = Some(msg.data[4..4 + sz].to_vec());
                        }
                }
                _ => {}
            }
        }

        let meta = Arc::new(DatasetMeta {
            dims: dims.ok_or_else(|| format!("Dataset {path} missing dataspace"))?,
            dtype: dtype.ok_or_else(|| format!("Dataset {path} missing datatype"))?,
            layout: layout.ok_or_else(|| format!("Dataset {path} missing layout"))?,
            filters,
            fill_value,
        });
        if let Ok(mut guard) = self.dataset_cache.write() {
            guard.insert(oh_addr, meta.clone());
        }
        Ok((oh_addr, meta))
    }

    fn read_flat_raw(&self, meta: &DatasetMeta, path: &str) -> Result<Vec<u8>, String> {
        match &meta.layout {
            DataLayout::Compact(bytes) => Ok(bytes.clone()),
            DataLayout::Contiguous { addr, size } => {
                if *addr == UNDEF_ADDR {
                    let sz = usize::try_from(*size).map_err(|_| "Contiguous size overflow")?;
                    return Ok(self.fill_bytes(meta, sz));
                }
                let sz = usize::try_from(*size).map_err(|_| "Contiguous size overflow")?;
                self.reader.read_exact_at(*addr, sz)
            }
            DataLayout::Chunked { .. } => {
                Err(format!("Dataset {path} is chunked; use 2D hyperslab reader"))
            }
        }
    }

    fn fill_bytes(&self, meta: &DatasetMeta, total_bytes: usize) -> Vec<u8> {
        let mut out = vec![0u8; total_bytes];
        if let Some(fv) = &meta.fill_value {
            if !fv.is_empty() && total_bytes.is_multiple_of(fv.len()) {
                for chunk in out.chunks_exact_mut(fv.len()) {
                    chunk.copy_from_slice(fv);
                }
            }
        }
        out
    }

    // -----------------------------------------------------------------------
    // Exact 7-Method Hdf5Handle Public Surface
    // -----------------------------------------------------------------------

    pub fn exists(&self, path: &str) -> bool {
        self.resolve_cached(path).ok().flatten().is_some()
    }

    pub fn dims(&self, path: &str) -> Result<Vec<u64>, String> {
        let (_, meta) = self.dataset_meta(path)?;
        Ok(meta.dims.clone())
    }

    pub fn read_f64_1d(&self, path: &str) -> Result<Vec<f64>, String> {
        let (_, meta) = self.dataset_meta(path)?;
        let n_elems: u64 = meta.dims.iter().try_fold(1u64, |acc, &d| acc.checked_mul(d))
            .ok_or_else(|| format!("1D element count overflow for {path}"))?;
        let n = usize::try_from(n_elems).map_err(|_| "1D count exceeds usize")?;
        let esz = meta.dtype.elem_size();
        let raw = self.read_flat_raw(&meta, path)?;
        let needed = n.checked_mul(esz).ok_or("1D byte length overflow")?;
        if raw.len() < needed {
            return Err(format!("Short 1D dataset {path}: got {} < {needed}", raw.len()));
        }
        let mut out = Vec::with_capacity(n);
        for i in 0..n {
            out.push(decode_f64_elem(&raw[i * esz..(i + 1) * esz], &meta.dtype)?);
        }
        Ok(out)
    }

    pub fn read_i32_scalar(&self, path: &str) -> Result<i32, String> {
        let (_, meta) = self.dataset_meta(path)?;
        let raw = self.read_flat_raw(&meta, path)?;
        decode_i32_elem(&raw, &meta.dtype)
    }

    pub fn read_f64_scalar(&self, path: &str) -> Result<f64, String> {
        let (_, meta) = self.dataset_meta(path)?;
        let raw = self.read_flat_raw(&meta, path)?;
        decode_f64_elem(&raw, &meta.dtype)
    }

    pub fn read_string_scalar(&self, path: &str) -> Result<String, String> {
        let (_, meta) = self.dataset_meta(path)?;
        let raw = self.read_flat_raw(&meta, path)?;
        decode_string_scalar(&self.reader, &self.sb, &raw, &meta.dtype)
    }

    #[allow(clippy::too_many_arguments)]
    pub fn read_f32_hyperslab_2d(
        &self,
        path: &str,
        row0: u64,
        col0: u64,
        rows: u64,
        cols: u64,
        step_r: u64,
        step_c: u64,
    ) -> Result<Vec<f32>, String> {
        let (oh_addr, meta) = self.dataset_meta(path)?;
        if meta.dims.len() != 2 {
            return Err(format!(
                "Expected 2D dataset for {path}, got ndims={}",
                meta.dims.len()
            ));
        }
        let dim_r = meta.dims[0];
        let dim_c = meta.dims[1];
        let esz = meta.dtype.elem_size();

        match &meta.layout {
            DataLayout::Contiguous { addr, .. } => {
                let plan = compute_hyperslab_plan(
                    dim_r, dim_c, dim_r, dim_c, row0, col0, rows, cols, step_r, step_c,
                )?;
                let mut out = vec![f32::NAN; plan.total_elems];
                if *addr == UNDEF_ADDR {
                    let fill_val = self.fill_as_f32(&meta);
                    out.fill(fill_val);
                    return Ok(out);
                }
                let row_bytes = dim_c
                    .checked_mul(esz as u64)
                    .ok_or("Contiguous row bytes overflow")?;
                let span_bytes = (plan.max_c - plan.col0 + 1)
                    .checked_mul(esz as u64)
                    .ok_or("Contiguous span overflow")?;
                let span_usize = usize::try_from(span_bytes).map_err(|_| "Span > usize")?;
                for r_i in 0..plan.rows {
                    let src_r = plan.row0 + r_i * plan.step_r;
                    let file_off = addr
                        .checked_add(src_r.checked_mul(row_bytes).ok_or("Row offset overflow")?)
                        .and_then(|v| v.checked_add(plan.col0 * esz as u64))
                        .ok_or("Contiguous offset overflow")?;
                    let line = self.reader.read_exact_at(file_off, span_usize)?;
                    for c_i in 0..plan.cols {
                        let off = (c_i * plan.step_c) as usize * esz;
                        out[(r_i * plan.cols + c_i) as usize] =
                            decode_f32_elem(&line[off..off + esz], &meta.dtype)?;
                    }
                }
                Ok(out)
            }
            DataLayout::Compact(raw) => {
                let plan = compute_hyperslab_plan(
                    dim_r, dim_c, dim_r, dim_c, row0, col0, rows, cols, step_r, step_c,
                )?;
                let mut out = vec![f32::NAN; plan.total_elems];
                for r_i in 0..plan.rows {
                    let src_r = plan.row0 + r_i * plan.step_r;
                    for c_i in 0..plan.cols {
                        let src_c = plan.col0 + c_i * plan.step_c;
                        let off = (src_r * dim_c + src_c) as usize * esz;
                        out[(r_i * plan.cols + c_i) as usize] =
                            decode_f32_elem(&raw[off..off + esz], &meta.dtype)?;
                    }
                }
                Ok(out)
            }
            DataLayout::Chunked { chunk_dims, index } => {
                if chunk_dims.len() != 2 {
                    return Err(format!("Expected 2D chunks for {path}"));
                }
                let cr_sz = chunk_dims[0];
                let cc_sz = chunk_dims[1];
                let plan = compute_hyperslab_plan(
                    dim_r, dim_c, cr_sz, cc_sz, row0, col0, rows, cols, step_r, step_c,
                )?;
                let expected_chunk_bytes = usize::try_from(
                    cr_sz
                        .checked_mul(cc_sz)
                        .and_then(|v| v.checked_mul(esz as u64))
                        .ok_or("Chunk size overflow")?,
                )
                .map_err(|_| "Chunk size > usize")?;

                // Only query the exact B-tree/index chunks intersecting [chunk_r_start..=chunk_r_end] x [chunk_c_start..=chunk_c_end]
                let chunk_map = query_2d_chunks(
                    &self.reader,
                    &self.sb,
                    index,
                    [dim_r, dim_c],
                    [cr_sz, cc_sz],
                    esz,
                    plan.chunk_r_start,
                    plan.chunk_r_end,
                    plan.chunk_c_start,
                    plan.chunk_c_end,
                )?;

                let fill_f32 = self.fill_as_f32(&meta);
                let mut out = vec![fill_f32; plan.total_elems];

                // Group requested output row indices by chunk_r, and col indices by chunk_c,
                // so EVERY intersecting chunk is decompressed AT MOST ONCE!
                let mut rows_by_cr: HashMap<u64, Vec<(u64, usize)>> = HashMap::new();
                for r_i in 0..plan.rows {
                    let src_r = plan.row0 + r_i * plan.step_r;
                    rows_by_cr
                        .entry(src_r / cr_sz)
                        .or_default()
                        .push((r_i, (src_r % cr_sz) as usize));
                }
                let mut cols_by_cc: HashMap<u64, Vec<(u64, usize)>> = HashMap::new();
                for c_i in 0..plan.cols {
                    let src_c = plan.col0 + c_i * plan.step_c;
                    cols_by_cc
                        .entry(src_c / cc_sz)
                        .or_default()
                        .push((c_i, (src_c % cc_sz) as usize));
                }

                let cc_sz_usize = cc_sz as usize;
                for (&cr_idx, r_list) in &rows_by_cr {
                    for (&cc_idx, c_list) in &cols_by_cc {
                        let Some(&entry) = chunk_map.get(&(cr_idx, cc_idx)) else {
                            // Unallocated chunk -> already filled with dataset fill value
                            continue;
                        };
                        let cache_key = (oh_addr, cr_idx, cc_idx);
                        let decompressed = {
                            let cached = self
                                .chunk_cache
                                .lock()
                                .ok()
                                .and_then(|mut c| c.get(cache_key));
                            if let Some(hit) = cached {
                                hit
                            } else {
                                let raw_sz = usize::try_from(entry.size)
                                    .map_err(|_| "Chunk raw size > usize")?;
                                let raw_bytes = self.reader.read_exact_at(entry.addr, raw_sz)?;
                                let dec = decode_chunk_filters(
                                    &raw_bytes,
                                    &meta.filters,
                                    entry.filter_mask,
                                    expected_chunk_bytes,
                                )?;
                                if dec.len() < expected_chunk_bytes {
                                    return Err(format!(
                                        "Decompressed chunk ({cr_idx},{cc_idx}) too short: {} < {expected_chunk_bytes}",
                                        dec.len()
                                    ));
                                }
                                let arc = Arc::new(dec);
                                if let Ok(mut c) = self.chunk_cache.lock() {
                                    c.insert(cache_key, arc.clone());
                                }
                                arc
                            }
                        };

                        for &(r_i, local_r) in r_list {
                            let dst_row_off = (r_i * plan.cols) as usize;
                            let src_row_off = local_r * cc_sz_usize;
                            for &(c_i, local_c) in c_list {
                                let byte_off = (src_row_off + local_c) * esz;
                                out[dst_row_off + c_i as usize] = decode_f32_elem(
                                    &decompressed[byte_off..byte_off + esz],
                                    &meta.dtype,
                                )?;
                            }
                        }
                    }
                }
                Ok(out)
            }
        }
    }

    fn fill_as_f32(&self, meta: &DatasetMeta) -> f32 {
        if let Some(fv) = &meta.fill_value {
            if let Ok(v) = decode_f32_elem(fv, &meta.dtype) {
                return v;
            }
        }
        0.0
    }
}

#[cfg(test)]
mod adversarial_tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn write_temp(tag: &str, bytes: &[u8]) -> std::path::PathBuf {
        let ns = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let p = std::env::temp_dir().join(format!("nisar_adv_{tag}_{ns}.h5"));
        std::fs::write(&p, bytes).unwrap();
        p
    }

    #[test]
    fn malformed_and_truncated_h5_files_return_err_without_panic() {
        let cases: &[(&str, &[u8])] = &[
            ("empty", b""),
            ("short", b"\x89HDF\r\n"),
            ("bad_ver", b"\x89HDF\r\n\x1a\n\x09\x08\x08\x00"),
            (
                "v2_truncated",
                b"\x89HDF\r\n\x1a\n\x02\x08\x08\x00\x00\x00\x00\x00",
            ),
            (
                "v2_bad_root",
                b"\x89HDF\r\n\x1a\n\x02\x08\x08\x00\x00\x00\x00\x00\x00\x00\x00\x00\xff\xff\xff\xff\xff\xff\xff\xff\x30\x00\x00\x00\x00\x00\x00\x00\xff\xff\xff\xff\xff\xff\xff\xff\x00\x00\x00\x00",
            ),
        ];
        for (name, bytes) in cases {
            let p = write_temp(name, bytes);
            assert!(
                PureHdf5Handle::open(&p).is_err(),
                "expected Err for adversarial case {name}"
            );
            let _ = std::fs::remove_file(&p);
        }
    }

    #[test]
    fn unshuffle_roundtrip_and_edge_cases() {
        // 3 f32 values shuffled into 4 byte-planes
        let orig = [1u8, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];
        let shuffled = [1u8, 5, 9, 2, 6, 10, 3, 7, 11, 4, 8, 12];
        assert_eq!(chunks::unshuffle_bytes(&shuffled, 4), orig);
        assert_eq!(chunks::unshuffle_bytes(&[], 4), Vec::<u8>::new());
        assert_eq!(chunks::unshuffle_bytes(&[7, 8], 4), vec![7, 8]);
    }
}

#[cfg(kani)]
mod kani_proofs {
    use super::chunks::{compute_hyperslab_plan, unshuffle_bytes, MAX_HYPERSLAB_ELEMS};
    use super::ohdr::{parse_v1_messages, parse_v2_messages};
    use super::superblock::parse_superblock_bytes;

    #[kani::proof]
    #[kani::unwind(10)]
    fn prove_parse_superblock_bytes_no_panic() {
        let buf: [u8; 64] = kani::any();
        let len: usize = kani::any();
        kani::assume(len <= buf.len());
        let _ = parse_superblock_bytes(&buf[..len]);
    }

    #[kani::proof]
    #[kani::unwind(10)]
    fn prove_parse_ohdr_messages_no_panic() {
        let buf: [u8; 24] = kani::any();
        let len: usize = kani::any();
        kani::assume(len <= buf.len());
        let track: bool = kani::any();
        let _ = parse_v1_messages(&buf[..len]);
        let _ = parse_v2_messages(&buf[..len], track);
    }

    #[kani::proof]
    fn prove_compute_hyperslab_plan_safe() {
        let dim_r: u64 = kani::any();
        let dim_c: u64 = kani::any();
        let chunk_r: u64 = kani::any();
        let chunk_c: u64 = kani::any();
        let row0: u64 = kani::any();
        let col0: u64 = kani::any();
        let rows: u64 = kani::any();
        let cols: u64 = kani::any();
        let step_r: u64 = kani::any();
        let step_c: u64 = kani::any();

        if let Ok(plan) = compute_hyperslab_plan(
            dim_r, dim_c, chunk_r, chunk_c, row0, col0, rows, cols, step_r, step_c,
        ) {
            assert!(plan.max_r < dim_r);
            assert!(plan.max_c < dim_c);
            assert!(plan.chunk_r_start <= plan.chunk_r_end);
            assert!(plan.chunk_c_start <= plan.chunk_c_end);
            assert!(plan.total_elems <= MAX_HYPERSLAB_ELEMS);
            assert!(plan.step_r >= 1 && plan.step_c >= 1);
        }
    }

    #[kani::proof]
    #[kani::unwind(10)]
    fn prove_unshuffle_bytes_no_panic_and_len() {
        let buf: [u8; 16] = kani::any();
        let len: usize = kani::any();
        let elem_bytes: usize = kani::any();
        kani::assume(len <= buf.len());
        kani::assume(elem_bytes <= 8);
        let out = unshuffle_bytes(&buf[..len], elem_bytes);
        assert_eq!(out.len(), len);
    }
}
