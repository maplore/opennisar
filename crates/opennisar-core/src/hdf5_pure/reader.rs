//! Safe positional file reader and bounds-checked binary cursor (zero `unsafe`).

use std::fs::File;
use std::path::Path;

pub const UNDEF_ADDR: u64 = u64::MAX;
pub const MAX_META_READ: usize = 64 * 1024 * 1024; // 64 MiB defensive cap

/// Cross-platform positional file reader (`pread` on Unix, `seek_read` on Windows).
/// Allows concurrent worker threads to read chunks without serializing on a single seek cursor.
pub struct FileReader {
    file: File,
    len: u64,
}

impl FileReader {
    pub fn open(path: &Path) -> Result<Self, String> {
        let file = File::open(path)
            .map_err(|e| format!("Failed to open HDF5 file {}: {e}", path.display()))?;
        let len = file
            .metadata()
            .map_err(|e| format!("Failed to stat {}: {e}", path.display()))?
            .len();
        Ok(Self { file, len })
    }

    #[inline]
    pub fn len(&self) -> u64 {
        self.len
    }

    #[inline]
    pub fn is_empty(&self) -> bool {
        self.len == 0
    }

    /// Read exactly `count` bytes starting at `offset`.
    pub fn read_exact_at(&self, offset: u64, count: usize) -> Result<Vec<u8>, String> {
        if count == 0 {
            return Ok(Vec::new());
        }
        if count > MAX_META_READ {
            return Err(format!(
                "HDF5 read size {count} exceeds defensive limit {MAX_META_READ}"
            ));
        }
        let end = offset
            .checked_add(count as u64)
            .ok_or_else(|| "HDF5 file offset overflow".to_string())?;
        if end > self.len {
            return Err(format!(
                "HDF5 truncated read: offset={offset}, len={count}, file_len={}",
                self.len
            ));
        }
        let mut buf = vec![0u8; count];
        self.read_into_at(offset, &mut buf)?;
        Ok(buf)
    }

    pub fn read_into_at(&self, mut offset: u64, mut buf: &mut [u8]) -> Result<(), String> {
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

    /// Read an unsigned little-endian integer of `width` bytes (`1..=8`).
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

    /// Read an HDF5 file offset of `offset_size` bytes, normalizing all-ones to `UNDEF_ADDR`.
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
