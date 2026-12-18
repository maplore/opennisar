use crate::error::{OpenNisarError, Result};
use base64::engine::general_purpose::URL_SAFE_NO_PAD;
use base64::Engine;
use chrono::{DateTime, TimeZone, Utc};
use serde::Deserialize;
use std::fmt;
use std::path::Path;

/// Earthdata bearer token wrapper. Redacts the raw secret in `Debug` so
/// credentials are never accidentally printed or logged.
#[derive(Clone)]
pub struct EarthdataToken {
    raw: String,
    pub uid: String,
    pub expires_at: DateTime<Utc>,
}

impl fmt::Debug for EarthdataToken {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("EarthdataToken")
            .field("uid", &self.uid)
            .field("expires_at", &self.expires_at)
            .field("raw", &"<REDACTED>")
            .finish()
    }
}

#[derive(Deserialize)]
struct JwtClaims {
    #[serde(default)]
    uid: Option<String>,
    #[serde(default)]
    sub: Option<String>,
    exp: i64,
}

impl EarthdataToken {
    pub fn load(env_file: Option<&Path>) -> Result<Self> {
        let raw = std::env::var("EARTHDATA_TOKEN")
            .ok()
            .map(|v| v.trim().to_string())
            .filter(|v| !v.is_empty())
            .or_else(|| env_file.and_then(|p| read_env_key(p, "EARTHDATA_TOKEN")));

        let Some(token_str) = raw else {
            return Err(OpenNisarError::TokenMissing);
        };
        Self::parse_and_validate(&token_str, Utc::now())
    }

    pub fn parse_and_validate(raw: &str, now: DateTime<Utc>) -> Result<Self> {
        let parts: Vec<&str> = raw.trim().split('.').collect();
        if parts.len() != 3 {
            return Err(OpenNisarError::TokenMalformed(
                "expected 3 dot-separated JWT segments".into(),
            ));
        }
        let payload_bytes = URL_SAFE_NO_PAD
            .decode(parts[1])
            .map_err(|e| OpenNisarError::TokenMalformed(format!("invalid base64url payload: {e}")))?;
        let claims: JwtClaims = serde_json::from_slice(&payload_bytes)
            .map_err(|e| OpenNisarError::TokenMalformed(format!("invalid JWT JSON payload: {e}")))?;
        let expires_at = Utc
            .timestamp_opt(claims.exp, 0)
            .single()
            .ok_or_else(|| OpenNisarError::TokenMalformed("invalid exp timestamp".into()))?;
        if expires_at <= now {
            return Err(OpenNisarError::TokenExpired { expired_at: expires_at, now });
        }
        let uid = claims
            .uid
            .or(claims.sub)
            .unwrap_or_else(|| "unknown".to_string());
        Ok(Self {
            raw: raw.trim().to_string(),
            uid,
            expires_at,
        })
    }

    pub fn bearer_header_value(&self) -> String {
        format!("Bearer {}", self.raw)
    }

    pub fn days_remaining(&self, now: DateTime<Utc>) -> f64 {
        (self.expires_at - now).num_seconds() as f64 / 86_400.0
    }

    pub async fn verify_live(&self, client: &reqwest::Client) -> Result<()> {
        let resp = client
            .get("https://cmr.earthdata.nasa.gov/search/granules.json?short_name=NISAR_L2_GUNW_V1&page_size=1")
            .header(reqwest::header::AUTHORIZATION, self.bearer_header_value())
            .send()
            .await?;
        let status = resp.status().as_u16();
        if status == 401 || status == 403 {
            return Err(OpenNisarError::AuthRejected { status });
        }
        if !resp.status().is_success() {
            return Err(OpenNisarError::TransientUpstream {
                status,
                attempts: 1,
                url: "https://cmr.earthdata.nasa.gov/search/granules.json".into(),
            });
        }
        Ok(())
    }
}

pub fn read_env_key(path: &Path, key: &str) -> Option<String> {
    let text = std::fs::read_to_string(path).ok()?;
    for line in text.lines() {
        let trimmed = line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            continue;
        }
        if let Some((k, v)) = trimmed.split_once('=') {
            if k.trim() == key {
                let val = v.trim().trim_matches('"').trim_matches('\'').to_string();
                if !val.is_empty() {
                    return Some(val);
                }
            }
        }
    }
    None
}
