use crate::error::{OpenNisarError, Result};
use chrono::{DateTime, NaiveDateTime, Utc};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
use std::fmt;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Band {
    L,
    S,
}

impl Band {
    pub fn as_str(&self) -> &'static str {
        match self {
            Band::L => "L",
            Band::S => "S",
        }
    }

    pub fn parse_str(s: &str) -> Result<Self> {
        match s.trim().to_ascii_uppercase().as_str() {
            "L" | "LSAR" | "L-SAR" => Ok(Band::L),
            "S" | "SSAR" | "S-SAR" => Ok(Band::S),
            other => Err(OpenNisarError::Config(format!("Unknown radar band: {other}"))),
        }
    }
}

impl fmt::Display for Band {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.as_str())
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Product {
    RSLC,
    GSLC,
    GCOV,
    RIFG,
    RUNW,
    GUNW,
    ROFF,
    GOFF,
    SME2,
    VSSM,
}

impl Product {
    pub fn as_str(&self) -> &'static str {
        match self {
            Product::RSLC => "RSLC",
            Product::GSLC => "GSLC",
            Product::GCOV => "GCOV",
            Product::RIFG => "RIFG",
            Product::RUNW => "RUNW",
            Product::GUNW => "GUNW",
            Product::ROFF => "ROFF",
            Product::GOFF => "GOFF",
            Product::SME2 => "SME2",
            Product::VSSM => "VSSM",
        }
    }

    pub fn parse_str(s: &str) -> Result<Self> {
        match s.trim().to_ascii_uppercase().as_str() {
            "RSLC" => Ok(Product::RSLC),
            "GSLC" => Ok(Product::GSLC),
            "GCOV" => Ok(Product::GCOV),
            "RIFG" => Ok(Product::RIFG),
            "RUNW" => Ok(Product::RUNW),
            "GUNW" => Ok(Product::GUNW),
            "ROFF" => Ok(Product::ROFF),
            "GOFF" => Ok(Product::GOFF),
            "SME2" => Ok(Product::SME2),
            "VSSM" => Ok(Product::VSSM),
            other => Err(OpenNisarError::InvalidFilename(format!(
                "Unsupported product type: {other}"
            ))),
        }
    }
}

impl fmt::Display for Product {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.as_str())
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Direction {
    A,
    D,
}

impl Direction {
    pub fn as_str(&self) -> &'static str {
        match self {
            Direction::A => "A",
            Direction::D => "D",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Maturity {
    BETA,
    PROVISIONAL,
    VALIDATED,
}

impl Maturity {
    pub fn as_str(&self) -> &'static str {
        match self {
            Maturity::BETA => "BETA",
            Maturity::PROVISIONAL => "PROVISIONAL",
            Maturity::VALIDATED => "VALIDATED",
        }
    }

    pub fn from_collection_short_name(short_name: &str) -> Self {
        let up = short_name.to_ascii_uppercase();
        if up.contains("BETA") {
            Maturity::BETA
        } else if up.contains("PROVISIONAL") {
            Maturity::PROVISIONAL
        } else {
            Maturity::VALIDATED
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ParsedGranuleName {
    pub granule_id: String,
    pub band: Band,
    pub proc_type: String,
    pub product: Product,
    pub cycle: Option<i32>,
    pub track: i32,
    pub direction: Direction,
    pub frame: Option<i32>,
    pub bandwidth_mode: Option<String>,
    pub polarization: Option<String>,
    pub ref_time: DateTime<Utc>,
    pub sec_time: Option<DateTime<Utc>>,
    pub crid: String,
}

#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct LikeKey {
    pub band: Band,
    pub product: Product,
    pub track: i32,
    pub direction: Direction,
    pub frame: Option<i32>,
    pub bandwidth_mode: Option<String>,
    pub polarization: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct GranuleRecord {
    pub granule_id: String,
    pub source: String,
    pub band: Band,
    pub product: Product,
    pub proc_type: String,
    pub maturity: Maturity,
    pub crid: String,
    pub cycle: Option<i32>,
    pub track: i32,
    pub direction: Direction,
    pub frame: Option<i32>,
    pub bandwidth_mode: Option<String>,
    pub polarization: Option<String>,
    pub ref_time: DateTime<Utc>,
    pub sec_time: Option<DateTime<Utc>>,
    pub download_url: Option<String>,
    pub s3_url: Option<String>,
    pub size_bytes: Option<i64>,
    pub footprint_wkt: Option<String>,
    pub raw_meta: serde_json::Value,
}

impl GranuleRecord {
    pub fn like_key(&self) -> LikeKey {
        LikeKey {
            band: self.band,
            product: self.product,
            track: self.track,
            direction: self.direction,
            frame: self.frame,
            bandwidth_mode: self.bandwidth_mode.clone(),
            polarization: self.polarization.clone(),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SeriesProvenance {
    pub band: Band,
    pub date_start: DateTime<Utc>,
    pub date_end: DateTime<Utc>,
    pub crids: Vec<String>,
    pub maturities: Vec<String>,
    pub proc_types: Vec<String>,
    pub bandwidth_modes: Vec<String>,
    pub mixed_crid_flag: bool,
    pub mixed_mode_flag: bool,
    pub provisional_flag: bool,
    pub flags: Vec<String>,
}

impl SeriesProvenance {
    pub fn from_granules(granules: &[GranuleRecord]) -> Result<Self> {
        if granules.is_empty() {
            return Err(OpenNisarError::EmptySeries);
        }
        let bands: BTreeSet<Band> = granules.iter().map(|g| g.band).collect();
        if bands.len() > 1 {
            return Err(OpenNisarError::MixedBandSeries(
                bands.into_iter().map(|b| b.as_str().to_string()).collect(),
            ));
        }
        let band = *bands.iter().next().expect("non-empty");

        let mut date_start = granules[0].ref_time;
        let mut date_end = granules[0].sec_time.unwrap_or(granules[0].ref_time);
        let mut crids = BTreeSet::new();
        let mut maturities = BTreeSet::new();
        let mut proc_types = BTreeSet::new();
        let mut bandwidth_modes = BTreeSet::new();

        for g in granules {
            if g.ref_time < date_start {
                date_start = g.ref_time;
            }
            let g_end = g.sec_time.unwrap_or(g.ref_time);
            if g_end > date_end {
                date_end = g_end;
            }
            crids.insert(g.crid.clone());
            maturities.insert(g.maturity.as_str().to_string());
            proc_types.insert(g.proc_type.clone());
            if let Some(bw) = &g.bandwidth_mode {
                bandwidth_modes.insert(bw.clone());
            }
        }

        let mixed_crid_flag = crids.len() > 1;
        let mixed_mode_flag = bandwidth_modes.len() > 1;
        let provisional_flag = granules
            .iter()
            .any(|g| g.maturity != Maturity::VALIDATED || g.product == Product::SME2);

        let mut flags = Vec::new();
        if mixed_crid_flag {
            flags.push("MIXED_CRID".to_string());
        }
        if mixed_mode_flag {
            flags.push("MIXED_MODE".to_string());
        }
        if provisional_flag {
            flags.push("PROVISIONAL".to_string());
        }

        Ok(Self {
            band,
            date_start,
            date_end,
            crids: crids.into_iter().collect(),
            maturities: maturities.into_iter().collect(),
            proc_types: proc_types.into_iter().collect(),
            bandwidth_modes: bandwidth_modes.into_iter().collect(),
            mixed_crid_flag,
            mixed_mode_flag,
            provisional_flag,
            flags,
        })
    }
}

fn parse_compact_utc(s: &str) -> Option<DateTime<Utc>> {
    if s.len() != 15 || !s.contains('T') {
        return None;
    }
    let ndt = NaiveDateTime::parse_from_str(s, "%Y%m%dT%H%M%S").ok()?;
    Some(DateTime::from_naive_utc_and_offset(ndt, Utc))
}

pub fn parse_nisar_filename(name: &str) -> Result<ParsedGranuleName> {
    let stem = name
        .rsplit('/')
        .next()
        .unwrap_or(name)
        .trim_end_matches(".h5").trim_end_matches(".met").trim_end_matches(".jpg");
    let parts: Vec<&str> = stem.split('_').collect();
    if parts.len() < 14 || parts[0] != "NISAR" {
        return Err(OpenNisarError::InvalidFilename(name.to_string()));
    }

    let band = match parts[1].chars().next() {
        Some('L') => Band::L,
        Some('S') => Band::S,
        _ => {
            return Err(OpenNisarError::InvalidFilename(format!(
                "unrecognized band/level token {} in {name}",
                parts[1]
            )))
        }
    };
    let proc_type = parts[2].to_string();
    let product = Product::parse_str(parts[3])?;
    let cycle = parts[4].parse::<i32>().ok();
    let track = parts[5]
        .parse::<i32>()
        .map_err(|_| OpenNisarError::InvalidFilename(format!("bad track in {name}")))?;
    let direction = match parts[6] {
        "A" => Direction::A,
        "D" => Direction::D,
        other => {
            return Err(OpenNisarError::InvalidFilename(format!(
                "bad direction {other} in {name}"
            )))
        }
    };
    let frame = parts[7].parse::<i32>().ok();

    let (bandwidth_mode, polarization) = match product {
        Product::GUNW | Product::GOFF | Product::RIFG | Product::RUNW | Product::ROFF => (
            parts.get(9).map(|s| (*s).to_string()),
            parts.get(10).map(|s| (*s).to_string()),
        ),
        Product::GCOV | Product::SME2 | Product::RSLC | Product::GSLC | Product::VSSM => (
            parts.get(8).map(|s| (*s).to_string()),
            parts.get(9).map(|s| (*s).to_string()),
        ),
    };

    let timestamps: Vec<DateTime<Utc>> = parts.iter().filter_map(|p| parse_compact_utc(p)).collect();
    if timestamps.is_empty() {
        return Err(OpenNisarError::InvalidFilename(format!(
            "no UTC timestamps in {name}"
        )));
    }
    let ref_time = timestamps[0];
    let sec_time = match product {
        Product::GUNW | Product::GOFF | Product::RIFG | Product::RUNW | Product::ROFF if timestamps.len() >= 3 => Some(timestamps[2]),
        _ => None,
    };

    let crid = parts
        .iter()
        .find(|p| {
            p.len() == 6
                && matches!(p.as_bytes()[0], b'P' | b'T' | b'D' | b'R')
                && p[1..].chars().all(|c| c.is_ascii_digit())
        })
        .map(|s| (*s).to_string())
        .unwrap_or_else(|| "UNKNOWN".to_string());

    Ok(ParsedGranuleName {
        granule_id: stem.to_string(),
        band,
        proc_type,
        product,
        cycle,
        track,
        direction,
        frame,
        bandwidth_mode,
        polarization,
        ref_time,
        sec_time,
        crid,
    })
}
