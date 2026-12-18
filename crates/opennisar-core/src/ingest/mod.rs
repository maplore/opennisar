use crate::auth::EarthdataToken;
use crate::error::{OpenNisarError, Result};
use crate::provenance::GranuleRecord;
use futures_util::StreamExt;
use std::path::{Path, PathBuf};
use std::time::Duration;
use tokio::io::AsyncWriteExt;
use tokio::process::Command;
use tracing::{info, warn};
use url::Url;

/// RAII guard that removes an ephemeral downloaded granule from `/scratch` on drop.
pub struct TempGranuleGuard(pub PathBuf);

impl Drop for TempGranuleGuard {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.0);
    }
}

/// Resolve an ASF Earthdata download URL to its signed CloudFront/S3 CDN URL,
/// sending `Authorization: Bearer` ONLY to Earthdata hosts and stripping it across
/// CDN redirects, with exponential-backoff retry on transient 502/503/504 responses.
pub async fn resolve_signed_cdn_url(
    url: &str,
    token: &EarthdataToken,
    max_attempts: u32,
) -> Result<String> {
    let no_redirect = reqwest::Client::builder()
        .redirect(reqwest::redirect::Policy::none())
        .user_agent("opennisar/0.1")
        .timeout(Duration::from_secs(30))
        .build()?;

    let mut last_status = 502u16;
    for attempt in 1..=max_attempts {
        let mut cur = url.to_string();
        let mut retry_needed = false;

        for _hop in 0..6 {
            let parsed = Url::parse(&cur)
                .map_err(|e| OpenNisarError::Subset(format!("invalid URL {cur}: {e}")))?;
            let host = parsed.host_str().unwrap_or_default();
            if !host.contains("earthdata") {
                return Ok(cur);
            }

            let resp = no_redirect
                .get(&cur)
                .header(reqwest::header::AUTHORIZATION, token.bearer_header_value())
                .send()
                .await?;
            let status = resp.status().as_u16();
            if status == 401 || status == 403 {
                return Err(OpenNisarError::AuthRejected { status });
            }
            if matches!(status, 301 | 302 | 303 | 307 | 308) {
                if let Some(loc) = resp
                    .headers()
                    .get(reqwest::header::LOCATION)
                    .and_then(|v| v.to_str().ok())
                {
                    let next = parsed
                        .join(loc)
                        .map_err(|e| OpenNisarError::Subset(format!("bad redirect {loc}: {e}")))?;
                    cur = next.to_string();
                    continue;
                }
            }
            if matches!(status, 500 | 502 | 503 | 504) {
                last_status = status;
                retry_needed = true;
                break;
            }
            if resp.status().is_success() {
                return Ok(cur);
            }
            return Err(OpenNisarError::Subset(format!(
                "unexpected HTTP {status} resolving {cur}"
            )));
        }

        if retry_needed && attempt < max_attempts {
            let backoff = Duration::from_secs(2u64.pow(attempt.min(4)));
            warn!(attempt, status = last_status, ?backoff, "Transient ASF egress error; retrying");
            tokio::time::sleep(backoff).await;
            continue;
        }
        if retry_needed {
            return Err(OpenNisarError::TransientUpstream {
                status: last_status,
                attempts: attempt,
                url: url.to_string(),
            });
        }
    }

    Err(OpenNisarError::TransientUpstream {
        status: last_status,
        attempts: max_attempts,
        url: url.to_string(),
    })
}

/// Subset a single HDF5 subdataset to `bbox = [min_lon, min_lat, max_lon, max_lat]` on its
/// native grid and write a Cloud-Optimized GeoTIFF (COG) with embedded provenance metadata.
///
/// Strategy: tries remote `/vsicurl/` windowed read first; if that fails or is unavailable,
/// automatically falls back to streaming download into `scratch_dir`, local subset, and
/// immediate deletion via `TempGranuleGuard`.
pub async fn subset_dataset_to_cog(
    granule: &GranuleRecord,
    hdf5_subdataset_path: &str,
    bbox: [f64; 4],
    out_cog: &Path,
    scratch_dir: &Path,
    token: &EarthdataToken,
) -> Result<()> {
    let dl_url = granule.download_url.as_deref().ok_or_else(|| {
        OpenNisarError::Subset(format!("granule {} has no HTTPS download_url", granule.granule_id))
    })?;

    if let Some(parent) = out_cog.parent() {
        tokio::fs::create_dir_all(parent).await?;
    }
    tokio::fs::create_dir_all(scratch_dir).await?;

    let signed_url = resolve_signed_cdn_url(dl_url, token, 3).await?;
    let vsi_src = format!("HDF5:\"/vsicurl/{signed_url}\":/{hdf5_subdataset_path}");

    if run_gdal_subset(&vsi_src, bbox, out_cog, granule).await.is_ok() {
        info!(granule = %granule.granule_id, out = %out_cog.display(), "Subsetted via /vsicurl/ COG");
        return Ok(());
    }

    warn!(granule = %granule.granule_id, "Remote /vsicurl/ subset failed; falling back to download -> subset -> delete");
    let tmp_path = scratch_dir.join(format!("{}.h5", granule.granule_id));
    let _guard = TempGranuleGuard(tmp_path.clone());

    let client = reqwest::Client::builder()
        .user_agent("opennisar/0.1")
        .timeout(Duration::from_secs(600))
        .build()?;
    let resp = client.get(&signed_url).send().await?;
    if !resp.status().is_success() {
        return Err(OpenNisarError::Subset(format!(
            "CDN download failed with HTTP {} for {}",
            resp.status().as_u16(),
            granule.granule_id
        )));
    }
    let mut file = tokio::fs::File::create(&tmp_path).await?;
    let mut stream = resp.bytes_stream();
    while let Some(chunk) = stream.next().await {
        let bytes = chunk?;
        file.write_all(&bytes).await?;
    }
    file.flush().await?;
    drop(file);

    let local_src = format!("HDF5:\"{}\":/{hdf5_subdataset_path}", tmp_path.display());
    run_gdal_subset(&local_src, bbox, out_cog, granule).await?;
    info!(granule = %granule.granule_id, out = %out_cog.display(), "Subsetted via download-subset-delete COG");
    Ok(())
}

async fn run_gdal_subset(
    src_dataset: &str,
    bbox: [f64; 4],
    out_cog: &Path,
    g: &GranuleRecord,
) -> Result<()> {
    let [min_lon, min_lat, max_lon, max_lat] = bbox;
    let status = Command::new("gdal_translate")
        .args([
            "-of",
            "COG",
            "-co",
            "COMPRESS=ZSTD",
            "-co",
            "BIGTIFF=IF_SAFER",
            "-projwin",
            &min_lon.to_string(),
            &max_lat.to_string(),
            &max_lon.to_string(),
            &min_lat.to_string(),
            "-projwin_srs",
            "EPSG:4326",
            "-mo",
            &format!("OPENNISAR_GRANULE_ID={}", g.granule_id),
            "-mo",
            &format!("OPENNISAR_BAND={}", g.band.as_str()),
            "-mo",
            &format!("OPENNISAR_PRODUCT={}", g.product.as_str()),
            "-mo",
            &format!("OPENNISAR_TRACK={}", g.track),
            "-mo",
            &format!("OPENNISAR_DIRECTION={}", g.direction.as_str()),
            "-mo",
            &format!("OPENNISAR_CRID={}", g.crid),
            "-mo",
            &format!("OPENNISAR_MATURITY={}", g.maturity.as_str()),
            "-mo",
            &format!("OPENNISAR_PROC_TYPE={}", g.proc_type),
            src_dataset,
            out_cog.to_str().unwrap_or("out.tif"),
        ])
        .output()
        .await?;

    if !status.status.success() {
        let err = String::from_utf8_lossy(&status.stderr);
        return Err(OpenNisarError::Subset(format!(
            "gdal_translate failed: {}",
            err.trim()
        )));
    }
    Ok(())
}
