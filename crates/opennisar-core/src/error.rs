use chrono::{DateTime, Utc};
use thiserror::Error;

#[derive(Debug, Error)]
pub enum OpenNisarError {
    #[error("EARTHDATA_TOKEN is missing. Set EARTHDATA_TOKEN in the environment or in an external .env file.")]
    TokenMissing,

    #[error("EARTHDATA_TOKEN is malformed: {0}")]
    TokenMalformed(String),

    #[error("EARTHDATA_TOKEN expired at {expired_at} (now: {now}). Generate a fresh Earthdata Login bearer token before running.")]
    TokenExpired {
        expired_at: DateTime<Utc>,
        now: DateTime<Utc>,
    },

    #[error("Earthdata/ASF rejected bearer authentication (HTTP {status}). Token may be revoked or expired.")]
    AuthRejected { status: u16 },

    #[error("Upstream service returned transient HTTP {status} after {attempts} attempts: {url}")]
    TransientUpstream {
        status: u16,
        attempts: u32,
        url: String,
    },

    #[error("Invalid NISAR granule filename: {0}")]
    InvalidFilename(String),

    #[error("Refusing to mix radar bands in one time series (found bands: {0:?}). Keep L-band and S-band strictly separate.")]
    MixedBandSeries(Vec<String>),

    #[error("Empty granule series — cannot compute provenance or time series")]
    EmptySeries,

    #[error("Configuration error: {0}")]
    Config(String),

    #[error("Subsetting / GDAL error: {0}")]
    Subset(String),

    #[cfg(feature = "db")]
    #[error("Database error: {0}")]
    Db(#[from] sqlx::Error),

    #[error("HTTP error: {0}")]
    Http(#[from] reqwest::Error),

    #[error("I/O error: {0}")]
    Io(#[from] std::io::Error),
}

pub type Result<T> = std::result::Result<T, OpenNisarError>;
