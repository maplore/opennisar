//! Safe positional file & HTTP-Range random-access readers + bounds-checked binary cursor (zero `unsafe`).

use std::collections::HashMap;
use std::fs::File;
use std::path::Path;
use std::sync::{Arc, Mutex};

pub const UNDEF_ADDR: u64 = u64::MAX;
pub const MAX_META_READ: usize = 64 * 1024 * 1024; // 64 MiB defensive cap

/// Pluggable thread-safe random-access byte source (local `pread`/`seek_read` or HTTP Range).
pub trait RandomAccessRead: Send + Sync {
    fn len(&self) -> u64;
    fn is_empty(&self) -> bool {
        self.len() == 0
    }
    fn read_exact_at(&self, offset: u64, count: usize) -> Result<Vec<u8>, String>;
}

/// Cross-platform positional local file reader (`pread` on Unix, `seek_read` on Windows).
pub struct LocalFileReader {
    file: File,
    len: u64,
}

impl LocalFileReader {
    pub fn open(path: &Path) -> Result<Self, String> {
        let file = File::open(path)
            .map_err(|e| format!("Failed to open HDF5 file {}: {e}", path.display()))?;
        let len = file
            .metadata()
            .map_err(|e| format!("Failed to stat {}: {e}", path.display()))?
            .len();
        Ok(Self { file, len })
    }

    fn read_into_at(&self, mut offset: u64, mut buf: &mut [u8]) -> Result<(), String> {
        while !buf.is_empty() {
            let n = self.read_partial_at(offset, buf)?;
            if n == 0 {
                return Err(format!("Unexpected EOF reading HDF5 at offset {offset}"));
            }
            offset = offset
                .checked_add(n as u64)
                .ok_or_else(|| "HDF5 read offset overflow".to_string())?;
            buf = &mut buf[n..];
        }
        Ok(())
    }

    #[cfg(unix)]
    fn read_partial_at(&self, offset: u64, buf: &mut [u8]) -> Result<usize, String> {
        use std::os::unix::fs::FileExt;
        self.file
            .read_at(buf, offset)
            .map_err(|e| format!("HDF5 read_at({offset}) failed: {e}"))
    }

    #[cfg(windows)]
    fn read_partial_at(&self, offset: u64, buf: &mut [u8]) -> Result<usize, String> {
        use std::os::windows::fs::FileExt;
        self.file
            .seek_read(buf, offset)
            .map_err(|e| format!("HDF5 seek_read({offset}) failed: {e}"))
    }
}

impl RandomAccessRead for LocalFileReader {
    #[inline]
    fn len(&self) -> u64 {
        self.len
    }

    fn read_exact_at(&self, offset: u64, count: usize) -> Result<Vec<u8>, String> {
        if count == 0 {
            return Ok(Vec::new());
        }
        if count > MAX_META_READ {
            return Err("HDF5 read size exceeds defensive limit".to_string());
        }
        let end = offset
            .checked_add(count as u64)
            .ok_or_else(|| "HDF5 file offset overflow".to_string())?;
        if end > self.len {
            return Err("HDF5 truncated read".to_string());
        }
        let mut buf = vec![0u8; count];
        self.read_into_at(offset, &mut buf)?;
        Ok(buf)
    }
}

/// HTTP-Range random-access reader for streaming 512x512 HDF5 chunks directly from
/// ASF CloudFront or Regional Hub S3/R2 caches without downloading multi-GB granules.
///
/// Uses a small 64 KiB page cache for metadata headers/B-trees (coalescing dozens of small
/// header reads into 1–2 Range requests) and direct Range reads for large compressed chunks.
pub struct HttpRangeReader {
    resolved_url: String,
    len: u64,
    page_cache: Mutex<HashMap<u64, Vec<u8>>>,
}

const HTTP_PAGE_SIZE: u64 = 64 * 1024;
const HTTP_MAX_CACHED_PAGES: usize = 64; // 4 MiB metadata page cache cap

impl HttpRangeReader {
    /// Resolve ASF 303 redirect (stripping `Authorization` on the signed CloudFront hop)
    /// and probe `Content-Length` via HTTP `HEAD`.
    pub async fn open(url: &str, bearer_token: Option<&str>) -> Result<Self, String> {
        let no_redir = reqwest::Client::builder()
            .redirect(reqwest::redirect::Policy::none())
            .build()
            .map_err(|e| format!("HTTP client init failed: {e}"))?;

        // Use GET Range: bytes=0-0 so ASF issues a GET-signed CloudFront URL (not a HEAD-signed one!)
        let mut req = no_redir
            .get(url)
            .header(reqwest::header::RANGE, "bytes=0-0");
        if let Some(tok) = bearer_token {
            req = req.bearer_auth(tok);
        }
        let resp = req
            .send()
            .await
            .map_err(|e| format!("HTTP Range probe failed: {e}"))?;

        let (final_url, final_resp) = if resp.status().is_redirection() {
            let loc = resp
                .headers()
                .get(reqwest::header::LOCATION)
                .and_then(|v| v.to_str().ok())
                .ok_or_else(|| "Redirect missing Location header".to_string())?
                .to_string();
            // Strip Authorization on CDN/CloudFront hop!
            let cdn_resp = no_redir
                .get(&loc)
                .header(reqwest::header::RANGE, "bytes=0-0")
                .send()
                .await
                .map_err(|e| format!("CDN Range probe failed: {e}"))?;
            (loc, cdn_resp)
        } else {
            (url.to_string(), resp)
        };

        if !final_resp.status().is_success() {
            return Err(format!(
                "HTTP Range probe returned status {}",
                final_resp.status()
            ));
        }
        let len = final_resp
            .headers()
            .get(reqwest::header::CONTENT_RANGE)
            .and_then(|v| v.to_str().ok())
            .and_then(|cr| cr.rsplit('/').next())
            .and_then(|s| s.parse::<u64>().ok())
            .or_else(|| {
                final_resp
                    .headers()
                    .get(reqwest::header::CONTENT_LENGTH)
                    .and_then(|v| v.to_str().ok())
                    .and_then(|s| s.parse::<u64>().ok())
            })
            .ok_or_else(|| "Remote HDF5 server missing Content-Range / Content-Length".to_string())?;

        Ok(Self {
            resolved_url: final_url,
            len,
            page_cache: Mutex::new(HashMap::new()),
        })
    }

    fn fetch_range_blocking(&self, start: u64, end_inclusive: u64) -> Result<Vec<u8>, String> {
        let url = self.resolved_url.clone();
        let range_hdr = format!("bytes={start}-{end_inclusive}");
        let fut = async move {
            let client = reqwest::Client::new();
            let resp = client
                .get(&url)
                .header(reqwest::header::RANGE, range_hdr)
                .send()
                .await
                .map_err(|e| format!("HTTP Range GET failed: {e}"))?;
            if !resp.status().is_success() {
                return Err(format!("HTTP Range GET status {}", resp.status()));
            }
            resp.bytes()
                .await
                .map(|b| b.to_vec())
                .map_err(|e| format!("HTTP Range body read failed: {e}"))
        };
        if let Ok(handle) = tokio::runtime::Handle::try_current() {
            tokio::task::block_in_place(|| handle.block_on(fut))
        } else {
            let rt = tokio::runtime::Builder::new_current_thread()
                .enable_all()
                .build()
                .map_err(|e| format!("Tokio runtime init failed: {e}"))?;
            rt.block_on(fut)
        }
    }
}

impl RandomAccessRead for HttpRangeReader {
    #[inline]
    fn len(&self) -> u64 {
        self.len
    }

    fn read_exact_at(&self, offset: u64, count: usize) -> Result<Vec<u8>, String> {
        if count == 0 {
            return Ok(Vec::new());
        }
        if count > MAX_META_READ {
            return Err("HTTP Range read size exceeds defensive limit".to_string());
        }
        let end = offset
            .checked_add(count as u64)
            .ok_or_else(|| "HTTP Range offset overflow".to_string())?;
        if end > self.len {
            return Err("HTTP Range truncated read".to_string());
        }
        // Large reads (compressed 512x512 chunks) go straight to a single exact Range GET
        if count as u64 > HTTP_PAGE_SIZE / 2 {
            let bytes = self.fetch_range_blocking(offset, end - 1)?;
            if bytes.len() < count {
                return Err("Short HTTP Range response".to_string());
            }
            return Ok(bytes[..count].to_vec());
        }
        // Small metadata reads coalesce through the 64 KiB page cache
        let mut out = Vec::with_capacity(count);
        let mut cur = offset;
        while cur < end {
            let page_idx = cur / HTTP_PAGE_SIZE;
            let page_start = page_idx * HTTP_PAGE_SIZE;
            let page_end = (page_start + HTTP_PAGE_SIZE).min(self.len);
            let page = {
                let hit = self
                    .page_cache
                    .lock()
                    .ok()
                    .and_then(|c| c.get(&page_idx).cloned());
                if let Some(p) = hit {
                    p
                } else {
                    let fetched = self.fetch_range_blocking(page_start, page_end - 1)?;
                    if let Ok(mut c) = self.page_cache.lock() {
                        if c.len() >= HTTP_MAX_CACHED_PAGES {
                            c.clear();
                        }
                        c.insert(page_idx, fetched.clone());
                    }
                    fetched
                }
            };
            let local_off = (cur - page_start) as usize;
            let take = ((end - cur) as usize).min(page.len().saturating_sub(local_off));
            if take == 0 {
                return Err("Short HTTP Range page".to_string());
            }
            out.extend_from_slice(&page[local_off..local_off + take]);
            cur += take as u64;
        }
        Ok(out)
    }
}

/// Unified safe file/HTTP reader wrapper used throughout `hdf5_pure`.
pub struct FileReader {
    inner: Arc<dyn RandomAccessRead>,
}

impl FileReader {
    pub fn open(path: &Path) -> Result<Self, String> {
        Ok(Self {
            inner: Arc::new(LocalFileReader::open(path)?),
        })
    }

    pub fn from_source(src: Arc<dyn RandomAccessRead>) -> Self {
        Self { inner: src }
    }

    #[inline]
    pub fn len(&self) -> u64 {
        self.inner.len()
    }

    #[inline]
    pub fn is_empty(&self) -> bool {
        self.inner.is_empty()
    }

    #[inline]
    pub fn read_exact_at(&self, offset: u64, count: usize) -> Result<Vec<u8>, String> {
        self.inner.read_exact_at(offset, count)
    }
}

/// Bounds-checked immutable byte cursor with zero panics.
#[derive(Clone, Copy)]
pub struct Cursor<'a> {
    data: &'a [u8],
    pos: usize,
}

impl<'a> Cursor<'a> {
    #[inline]
    pub fn new(data: &'a [u8]) -> Self {
        Self { data, pos: 0 }
    }

    #[inline]
    pub fn pos(&self) -> usize {
        self.pos
    }

    #[inline]
    pub fn remaining(&self) -> usize {
        self.data.len().saturating_sub(self.pos)
    }

    #[inline]
    pub fn skip(&mut self, n: usize) -> Result<(), String> {
        let next = self
            .pos
            .checked_add(n)
            .ok_or_else(|| "Cursor skip overflow".to_string())?;
        if next > self.data.len() {
            return Err("Cursor EOF on skip".to_string());
        }
        self.pos = next;
        Ok(())
    }

    #[inline]
    pub fn read_bytes(&mut self, n: usize) -> Result<&'a [u8], String> {
        let next = self
            .pos
            .checked_add(n)
            .ok_or_else(|| "Cursor read overflow".to_string())?;
        let slice = self
            .data
            .get(self.pos..next)
            .ok_or_else(|| "Cursor EOF on read_bytes".to_string())?;
        self.pos = next;
        Ok(slice)
    }

    #[inline]
    pub fn read_u8(&mut self) -> Result<u8, String> {
        Ok(self.read_bytes(1)?[0])
    }

    #[inline]
    pub fn read_u16_le(&mut self) -> Result<u16, String> {
        let b = self.read_bytes(2)?;
        Ok(u16::from_le_bytes([b[0], b[1]]))
    }

    #[inline]
    pub fn read_u32_le(&mut self) -> Result<u32, String> {
        let b = self.read_bytes(4)?;
        Ok(u32::from_le_bytes([b[0], b[1], b[2], b[3]]))
    }

    #[inline]
    pub fn read_u64_le(&mut self) -> Result<u64, String> {
        let b = self.read_bytes(8)?;
        Ok(u64::from_le_bytes([
            b[0], b[1], b[2], b[3], b[4], b[5], b[6], b[7],
        ]))
    }

    #[inline]
    pub fn read_uint_le(&mut self, width: usize) -> Result<u64, String> {
        if width == 0 || width > 8 {
            return Err("Unsupported HDF5 integer width".to_string());
        }
        let b = self.read_bytes(width)?;
        let mut out = 0u64;
        for (i, &byte) in b.iter().enumerate() {
            out |= (byte as u64) << (i * 8);
        }
        Ok(out)
    }

    #[inline]
    pub fn read_offset(&mut self, offset_size: u8) -> Result<u64, String> {
        let w = offset_size as usize;
        let v = self.read_uint_le(w)?;
        let undef_mask = if w == 8 { u64::MAX } else { (1u64 << (w * 8)) - 1 };
        if v == undef_mask {
            Ok(UNDEF_ADDR)
        } else {
            Ok(v)
        }
    }

    #[inline]
    pub fn read_length(&mut self, length_size: u8) -> Result<u64, String> {
        self.read_uint_le(length_size as usize)
    }
}
