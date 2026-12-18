//! Phase 7: Event Mode (`ONR-RAPID`)
//!
//! - Polls USGS Earthquake GeoJSON feed for PAGER `orange` or `red` alerts.
//! - Tracks Urgent Response (`UR`, ~6 h latency, deleted after 30 days) ingestion & archival.
//! - Automatically marks `UR` products/runs superseded when Standard (`PR`) lands.

use crate::error::Result;
use chrono::{DateTime, TimeZone, Utc};
use serde::{Deserialize, Serialize};

pub const USGS_SIGNIFICANT_MONTH_FEED: &str =
    "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/significant_month.geojson";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub enum PagerAlert {
    Orange,
    Red,
}

impl PagerAlert {
    pub fn as_str(&self) -> &'static str {
        match self {
            PagerAlert::Orange => "orange",
            PagerAlert::Red => "red",
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct UsgsEvent {
    pub event_id: String,
    pub title: String,
    pub pager: PagerAlert,
    pub magnitude: f64,
    pub event_time: DateTime<Utc>,
    pub lon: f64,
    pub lat: f64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub enum EventLifecycle {
    Detected,
    UrArchived { ur_granule_id: String },
    PrSuperseded { ur_granule_id: String, pr_granule_id: String },
}

impl EventLifecycle {
    pub fn on_ur_archived(ur_granule_id: String) -> Self {
        Self::UrArchived { ur_granule_id }
    }

    pub fn supersede_with_pr(self, pr_granule_id: String) -> Self {
        match self {
            Self::UrArchived { ur_granule_id } | Self::PrSuperseded { ur_granule_id, .. } => {
                Self::PrSuperseded {
                    ur_granule_id,
                    pr_granule_id,
                }
            }
            Self::Detected => Self::PrSuperseded {
                ur_granule_id: "none".into(),
                pr_granule_id,
            },
        }
    }
}

#[derive(Deserialize)]
struct UsgsFeed {
    features: Vec<UsgsFeature>,
}

#[derive(Deserialize)]
struct UsgsFeature {
    id: String,
    properties: UsgsProps,
    geometry: UsgsGeom,
}

#[derive(Deserialize)]
struct UsgsProps {
    title: Option<String>,
    alert: Option<String>,
    mag: Option<f64>,
    time: Option<i64>,
}

#[derive(Deserialize)]
struct UsgsGeom {
    coordinates: Vec<f64>,
}

/// Parse USGS GeoJSON and retain only PAGER `orange` or `red` events.
pub fn parse_usgs_pager_alerts(geojson_str: &str) -> Vec<UsgsEvent> {
    let Ok(feed) = serde_json::from_str::<UsgsFeed>(geojson_str) else {
        return Vec::new();
    };
    let mut out = Vec::new();
    for f in feed.features {
        let pager = match f.properties.alert.as_deref() {
            Some("orange") => PagerAlert::Orange,
            Some("red") => PagerAlert::Red,
            _ => continue,
        };
        if f.geometry.coordinates.len() < 2 {
            continue;
        }
        let ms = f.properties.time.unwrap_or(0);
        let event_time = Utc
            .timestamp_millis_opt(ms)
            .single()
            .unwrap_or_else(Utc::now);
        out.push(UsgsEvent {
            event_id: f.id,
            title: f.properties.title.unwrap_or_default(),
            pager,
            magnitude: f.properties.mag.unwrap_or(0.0),
            event_time,
            lon: f.geometry.coordinates[0],
            lat: f.geometry.coordinates[1],
        });
    }
    out
}

pub async fn poll_usgs_pager_alerts(client: &reqwest::Client) -> Result<Vec<UsgsEvent>> {
    let text = client.get(USGS_SIGNIFICANT_MONTH_FEED).send().await?.text().await?;
    Ok(parse_usgs_pager_alerts(&text))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pager_filter_and_ur_to_pr_supersession() {
        let sample = r#"{
            "features": [
                {"id":"ev_green","properties":{"title":"Small","alert":"green","mag":5.2,"time":1782259200000},"geometry":{"coordinates":[-63.1,10.5,10]}},
                {"id":"ev_orange","properties":{"title":"Northern Venezuela M6.8","alert":"orange","mag":6.8,"time":1782259200000},"geometry":{"coordinates":[-63.1,10.5,12]}},
                {"id":"ev_red","properties":{"title":"Major Quake","alert":"red","mag":7.5,"time":1782259200000},"geometry":{"coordinates":[79.5,30.5,10]}}
            ]
        }"#;
        let alerts = parse_usgs_pager_alerts(sample);
        assert_eq!(alerts.len(), 2);
        assert_eq!(alerts[0].pager, PagerAlert::Orange);
        assert_eq!(alerts[1].pager, PagerAlert::Red);

        let st = EventLifecycle::on_ur_archived("NISAR_L2_UR_GUNW_...".into())
            .supersede_with_pr("NISAR_L2_PR_GUNW_...".into());
        assert!(matches!(st, EventLifecycle::PrSuperseded { .. }));
    }
}
