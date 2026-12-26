//! Unified `opennisar.org` Web, API & Streamable-HTTP MCP Gateway.
//!
//! Serves:
//! - All 7 canonical `opennisar.org` routes (`/`, `/pulse`, `/node`, `/mission`, `/mcp`, `/rapid`, `/pro`)
//! - Static frontend (`/static/*`) and 3D/cinema brand assets (`/assets/*`)
//! - Live PostGIS telemetry & `ONR-PULSE` / `ONR-NODE` / `ONR-RAPID` REST APIs (`/api/v1/*`)
//! - Live Streamable-HTTP `ONR-MCP` endpoint (`GET /.well-known/mcp.json`, `POST /mcp`)

use anyhow::{Context, Result};
use axum::extract::State;
use axum::http::StatusCode;
use axum::routing::{get, post};
use axum::{Json, Router};
use clap::Parser;
use opennisar_core::db::PgStore;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::net::SocketAddr;
use std::path::PathBuf;
use std::sync::Arc;
use tower_http::cors::{Any, CorsLayer};
use tower_http::services::{ServeDir, ServeFile};
use tracing::info;

#[derive(Parser)]
#[command(name = "opennisar-web", version, about = "OpenNISAR Unified Web, API & MCP Server")]
struct Args {
    #[arg(long, env = "OPENNISAR_WEB_BIND", default_value = "0.0.0.0:8960")]
    bind: SocketAddr,

    #[arg(long, env = "DATABASE_URL")]
    database_url: String,

    #[arg(long, env = "OPENNISAR_WEB_DIR", default_value = "/workspace/web")]
    web_dir: PathBuf,

    #[arg(long, env = "OPENNISAR_ASSETS_DIR", default_value = "/assets")]
    assets_dir: PathBuf,
}

struct AppState {
    store: PgStore,
    assets_dir: PathBuf,
}

#[derive(sqlx::FromRow, Serialize)]
struct AoiSummaryRow {
    aoi_id: String,
    name: String,
    purpose: String,
    band_scope: String,
    gunw_count: i64,
    gcov_count: i64,
    goff_count: i64,
    sme2_count: i64,
    total_granules: i64,
}

#[derive(sqlx::FromRow, Serialize)]
struct WorkUnitRow {
    work_unit_id: String,
    h3_index: String,
    aoi_id: Option<String>,
    layer: String,
    band: String,
    granule_ids: Vec<String>,
    patch_url: Option<String>,
    status: String,
    committed_json: Option<Value>,
}

#[derive(sqlx::FromRow, Serialize)]
struct EventAlertRow {
    event_id: String,
    title: String,
    pager_level: String,
    magnitude: Option<f64>,
    occurred_at: chrono::DateTime<chrono::Utc>,
    status: String,
}

#[derive(Deserialize)]
struct StreamLiveQuery {
    lat: f64,
    lon: f64,
}

#[derive(Deserialize)]
struct VerifyVoteReq {
    work_unit_id: String,
    confirmed: bool,
    note: Option<String>,
}

#[derive(Deserialize)]
struct JsonRpcRequest {
    #[allow(dead_code)]
    jsonrpc: String,
    id: Option<Value>,
    method: String,
    #[serde(default)]
    params: Value,
}


async fn api_stream_live(
    axum::extract::Query(q): axum::extract::Query<StreamLiveQuery>,
) -> (StatusCode, Json<Value>) {
    if !q.lat.is_finite() || !q.lon.is_finite() || q.lat.abs() > 80.0 || q.lon.abs() > 180.0 {
        return (
            StatusCode::BAD_REQUEST,
            Json(json!({ "ok": false, "error": "Invalid lat/lon coordinates" })),
        );
    }
    let lat_s = format!("{:.3}", q.lat);
    let lon_s = format!("{:.3}", q.lon);
    let out = tokio::process::Command::new("python3")
        .args(["/scratch/stream_live_point.py", "--lat", &lat_s, "--lon", &lon_s])
        .output()
        .await;
    match out {
        Ok(o) if o.status.success() => {
            let txt = String::from_utf8_lossy(&o.stdout);
            match serde_json::from_str::<Value>(txt.trim()) {
                Ok(v) => (StatusCode::OK, Json(v)),
                Err(e) => (
                    StatusCode::INTERNAL_SERVER_ERROR,
                    Json(json!({ "ok": false, "error": format!("Parse error: {e}") })),
                ),
            }
        }
        Ok(o) => (
            StatusCode::BAD_GATEWAY,
            Json(json!({ "ok": false, "error": String::from_utf8_lossy(&o.stderr).to_string() })),
        ),
        Err(e) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(json!({ "ok": false, "error": format!("Stream spawn failed: {e}") })),
        ),
    }
}

async fn healthz(State(st): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let ok = sqlx::query_scalar::<_, i32>("SELECT 1")
        .fetch_one(st.store.pool())
        .await
        .is_ok();
    let code = if ok {
        StatusCode::OK
    } else {
        StatusCode::SERVICE_UNAVAILABLE
    };
    (
        code,
        Json(json!({
            "status": if ok { "ok" } else { "degraded" },
            "service": "opennisar-web",
            "version": env!("CARGO_PKG_VERSION"),
            "postgis": ok
        })),
    )
}

async fn api_overview(State(st): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let pool = st.store.pool();
    let aois: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM aois")
        .fetch_one(pool)
        .await
        .unwrap_or(0);
    let granules: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM granules")
        .fetch_one(pool)
        .await
        .unwrap_or(0);
    let runs: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM runs")
        .fetch_one(pool)
        .await
        .unwrap_or(0);
    let committed_cells: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM work_units WHERE status = 'committed'")
            .fetch_one(pool)
            .await
            .unwrap_or(0);
    let verifying_cells: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM work_units WHERE status = 'verifying'")
            .fetch_one(pool)
            .await
            .unwrap_or(0);
    let rapid_events: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM event_alerts")
        .fetch_one(pool)
        .await
        .unwrap_or(0);

    let prod_rows: Vec<(String, i64)> = sqlx::query_as(
        "SELECT product, COUNT(*) FROM granules GROUP BY product ORDER BY product",
    )
    .fetch_all(pool)
    .await
    .unwrap_or_default();
    let mut by_product = serde_json::Map::new();
    for (p, c) in prod_rows {
        by_product.insert(p, json!(c));
    }

    (
        StatusCode::OK,
        Json(json!({
            "aois_count": aois,
            "granules_count": granules,
            "runs_count": runs,
            "committed_cells": committed_cells,
            "verifying_cells": verifying_cells,
            "rapid_events_count": rapid_events,
            "granules_by_product": by_product,
            "scale_policy": "Neighbourhood & H3-7 (~5 km) aggregates only. Never building-level."
        })),
    )
}

async fn api_aois(State(st): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let rows = sqlx::query_as::<_, AoiSummaryRow>(
        r#"
        SELECT
            a.id AS aoi_id,
            a.name,
            COALESCE(NULLIF(a.description, ''), a.config_json->>'purpose', 'Geophysical validation pilot') AS purpose,
            COALESCE(a.config_json->>'band_scope', 'L') AS band_scope,
            COUNT(g.granule_id) FILTER (WHERE g.product = 'GUNW') AS gunw_count,
            COUNT(g.granule_id) FILTER (WHERE g.product = 'GCOV') AS gcov_count,
            COUNT(g.granule_id) FILTER (WHERE g.product = 'GOFF') AS goff_count,
            COUNT(g.granule_id) FILTER (WHERE g.product = 'SME2') AS sme2_count,
            COUNT(g.granule_id) AS total_granules
        FROM aois a
        LEFT JOIN granules g ON g.footprint IS NOT NULL AND ST_Intersects(a.geom, g.footprint)
        GROUP BY a.id, a.name, a.description, a.config_json
        ORDER BY total_granules DESC, a.id ASC
        "#,
    )
    .fetch_all(st.store.pool())
    .await;

    match rows {
        Ok(list) => (StatusCode::OK, Json(json!({ "aois": list }))),
        Err(e) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(json!({ "error": e.to_string() })),
        ),
    }
}

fn layer_to_subindex(layer: &str) -> &'static str {
    match layer {
        "displacement" | "pixel_offsets" => "geohazard_crust",
        "soil_moisture" => "cryosphere_water",
        "backscatter_change" => "biosphere_canopy",
        "coherence_change" => "humanity_infrastructure",
        _ => "geohazard_crust",
    }
}

async fn api_pulse(State(st): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let rows = sqlx::query_as::<_, WorkUnitRow>(
        r#"
        SELECT work_unit_id, h3_index, aoi_id, layer, band, granule_ids, patch_url, status, committed_json
        FROM work_units
        WHERE status = 'committed'
        ORDER BY committed_at DESC NULLS LAST
        LIMIT 250
        "#,
    )
    .fetch_all(st.store.pool())
    .await;

    match rows {
        Ok(list) => {
            let mut subindices: HashMap<&str, usize> = HashMap::from([
                ("geohazard_crust", 0),
                ("cryosphere_water", 0),
                ("biosphere_canopy", 0),
                ("humanity_infrastructure", 0),
            ]);
            for wu in &list {
                *subindices.entry(layer_to_subindex(&wu.layer)).or_insert(0) += 1;
            }
            (
                StatusCode::OK,
                Json(json!({
                    "index": "ONR-PULSE",
                    "committed_work_units": list.len(),
                    "subindices": subindices,
                    "recent_cells": list.into_iter().take(25).collect::<Vec<_>>()
                })),
            )
        }
        Err(e) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(json!({ "error": e.to_string() })),
        ),
    }
}

async fn api_verify_next(State(st): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let row = sqlx::query_as::<_, WorkUnitRow>(
        r#"
        SELECT work_unit_id, h3_index, aoi_id, layer, band, granule_ids, patch_url, status, committed_json
        FROM work_units
        WHERE status = 'verifying'
        ORDER BY committed_at ASC NULLS LAST
        LIMIT 1
        "#,
    )
    .fetch_optional(st.store.pool())
    .await;

    match row {
        Ok(card) => (StatusCode::OK, Json(json!({ "card": card }))),
        Err(e) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(json!({ "error": e.to_string() })),
        ),
    }
}

async fn api_verify_vote(
    State(st): State<Arc<AppState>>,
    Json(req): Json<VerifyVoteReq>,
) -> (StatusCode, Json<Value>) {
    let next_status = if req.confirmed { "committed" } else { "rejected" };
    let patch = json!({ "human_verified": req.confirmed, "verification_note": req.note });
    let res = sqlx::query(
        r#"
        UPDATE work_units
        SET status = $2,
            committed_json = COALESCE(committed_json, '{}'::jsonb) || $3::jsonb
        WHERE work_unit_id = $1
        "#,
    )
    .bind(&req.work_unit_id)
    .bind(next_status)
    .bind(&patch)
    .execute(st.store.pool())
    .await;

    match res {
        Ok(_) => (
            StatusCode::OK,
            Json(json!({ "work_unit_id": req.work_unit_id, "status": next_status })),
        ),
        Err(e) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(json!({ "error": e.to_string() })),
        ),
    }
}


async fn api_cycle_current(State(st): State<Arc<AppState>>) -> Json<Value> {
    let row = sqlx::query_as::<_, (String, i32, f64, f64, String)>(
        "SELECT cycle_id, cycle_number, land_area_km2_read, land_area_km2_total, status FROM cycles ORDER BY cycle_number DESC LIMIT 1",
    )
    .fetch_optional(st.store.pool())
    .await
    .ok()
    .flatten();
    let birdies: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM birdies WHERE active = TRUE")
        .fetch_one(st.store.pool())
        .await
        .unwrap_or(0);
    let candidates: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM work_units WHERE ladder_stage = 'candidate' OR status = 'verifying'")
        .fetch_one(st.store.pool())
        .await
        .unwrap_or(0);
    let confirmed: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM work_units WHERE ladder_stage IN ('confirmed', 'acted_on') OR status = 'committed'")
        .fetch_one(st.store.pool())
        .await
        .unwrap_or(0);

    let (cycle_id, cycle_number, read_km2, total_km2, status) =
        row.unwrap_or_else(|| ("2026-C01".into(), 1, 21.65, 600000.0, "active".into()));
    let share_pct = if total_km2 > 0.0 {
        ((read_km2 / total_km2) * 100.0).clamp(0.0, 100.0)
    } else {
        0.0
    };
    Json(json!({
        "cycle_id": cycle_id,
        "cycle_number": cycle_number,
        "status": status,
        "land_area_km2_read": read_km2,
        "land_area_km2_total": total_km2,
        "share_land_read_pct": share_pct,
        "active_birdies": birdies,
        "ladder": {
            "candidate": candidates,
            "confirmed": confirmed
        }
    }))
}

async fn api_missions(State(st): State<Arc<AppState>>) -> Json<Value> {
    let rows = sqlx::query_as::<_, (String, String, String, String, Option<String>)>(
        "SELECT mission_id, title, mission_type, domain, named_recipient FROM missions WHERE active = TRUE ORDER BY created_at ASC",
    )
    .fetch_all(st.store.pool())
    .await
    .unwrap_or_default();
    let items: Vec<Value> = rows
        .into_iter()
        .map(|(id, title, mtype, domain, rec)| {
            json!({
                "mission_id": id,
                "title": title,
                "mission_type": mtype,
                "domain": domain,
                "named_recipient": rec
            })
        })
        .collect();
    Json(json!({ "missions": items }))
}

async fn api_events(State(st): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let rows = sqlx::query_as::<_, EventAlertRow>(
        r#"
        SELECT event_id, title, pager_level, magnitude, event_time AS occurred_at, status
        FROM event_alerts
        ORDER BY event_time DESC
        LIMIT 30
        "#,
    )
    .fetch_all(st.store.pool())
    .await;

    match rows {
        Ok(list) => (StatusCode::OK, Json(json!({ "events": list }))),
        Err(e) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(json!({ "error": e.to_string() })),
        ),
    }
}

async fn well_known_mcp() -> Json<Value> {
    Json(json!({
        "name": "OpenNISAR MCP (ONR-MCP)",
        "description": "Read-only neighbourhood-scale NASA-ISRO NISAR L-band & S-band geophysical provenance and zonal telemetry.",
        "endpoint": "/mcp",
        "transport": "streamable-http",
        "version": env!("CARGO_PKG_VERSION"),
        "tools": [
            "list_aois",
            "get_catalog_summary",
            "get_zonal_stats",
            "get_granule_provenance",
            "get_rapid_events",
            "get_evidence_card"
        ]
    }))
}


async fn mcp_server_card() -> Json<Value> {
    Json(json!({
        "serverId": "org.opennisar/radar",
        "name": "OpenNISAR Radar MCP (ONR-MCP)",
        "version": env!("CARGO_PKG_VERSION"),
        "description": "Open NASA-ISRO NISAR dual-band L+S radar observatory: neighbourhood-scale ground motion, flood extent, surface change, soil moisture, and 6-hour disaster telemetry.",
        "transport": "streamable-http",
        "endpoint": "/mcp",
        "auth": { "type": "none", "proBearerOptional": true },
        "docsUrl": "/pro",
        "scalePolicy": "Neighbourhood & H3-7 (~5 km) aggregates only — never building-level.",
        "tools": [
            "list_aois",
            "get_catalog_summary",
            "get_zonal_stats",
            "get_granule_provenance",
            "get_rapid_events",
            "get_evidence_card"
        ]
    }))
}

async fn mcp_endpoint(
    State(st): State<Arc<AppState>>,
    Json(req): Json<JsonRpcRequest>,
) -> Json<Value> {
    let id = req.id.clone().unwrap_or(json!(1));
    match req.method.as_str() {
        "initialize" => Json(json!({
            "jsonrpc": "2.0",
            "id": id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": { "name": "opennisar-mcp", "version": env!("CARGO_PKG_VERSION") },
                "capabilities": { "tools": {} }
            }
        })),
        "tools/list" => Json(json!({
            "jsonrpc": "2.0",
            "id": id,
            "result": {
                "tools": [
                    {
                        "name": "list_aois",
                        "description": "List all 12 deep-validated pilot AOIs plus all 101 monitored Himalayan Watch and Pulse corridors with live granule totals and optional scope filter (all, pilot, watch, pulse).",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "scope": { "type": "string", "enum": ["all", "pilot", "watch", "pulse"], "description": "Filter corridors by scope (default: all)." }
                            }
                        },
                        "annotations": { "title": "List Monitored Corridors", "readOnlyHint": true, "destructiveHint": false, "idempotentHint": true, "openWorldHint": false }
                    },
                    {
                        "name": "get_catalog_summary",
                        "description": "Summarize indexed NASA/ISRO NISAR granules by AOI, band, and product.",
                        "inputSchema": { "type": "object", "properties": { "aoi_id": { "type": "string" } } },
                        "annotations": { "title": "Get Corridor Catalog Summary", "readOnlyHint": true, "destructiveHint": false, "idempotentHint": true, "openWorldHint": false }
                    },
                    {
                        "name": "get_zonal_stats",
                        "description": "Retrieve fully labelled neighbourhood-scale zonal statistics (track, direction, dates, units, statistic, uncertainty, CRID, maturity, coverage flags).",
                        "inputSchema": { "type": "object", "properties": { "aoi_id": { "type": "string" } } },
                        "annotations": { "title": "Get Zonal Radar Statistics", "readOnlyHint": true, "destructiveHint": false, "idempotentHint": true, "openWorldHint": false }
                    },
                    {
                        "name": "get_granule_provenance",
                        "description": "Inspect exact NASA/ISRO granule metadata, CRID, track, frame, direction, acquisition dates, and maturity.",
                        "inputSchema": { "type": "object", "properties": { "aoi_id": { "type": "string" }, "limit": { "type": "integer" } } },
                        "annotations": { "title": "Get NASA ASF Granule Provenance", "readOnlyHint": true, "destructiveHint": false, "idempotentHint": true, "openWorldHint": false }
                    },
                    {
                        "name": "get_rapid_events",
                        "description": "List active multi-source disaster, volcano, seismic swarm, and curated regulatory/court triggers (USGS PAGER, INGV FDSNWS, USGS Volcano HANS, GDACS, and AOI regulatory/court bulletins).",
                        "inputSchema": { "type": "object", "properties": { "aoi_id": { "type": "string", "description": "Optional AOI filter." } } },
                        "annotations": { "title": "List Multi-Source Hazard & Regulatory Triggers", "readOnlyHint": true, "destructiveHint": false, "idempotentHint": true, "openWorldHint": false }
                    },
                    {
                        "name": "get_evidence_card",
                        "description": "Return a structured opennisar.evidence_card.v2 artifact (units, statistic, uncertainty, dates, track/frame, reference area, sign convention, noise floor, corrections, absolute map/STAC/COG URLs, and consistent Markdown) for any of the 12 pilot AOIs or 101 monitored corridors.",
                        "inputSchema": { "type": "object", "properties": { "aoi_id": { "type": "string" } }, "required": ["aoi_id"] },
                        "annotations": { "title": "Get Verification Evidence Card", "readOnlyHint": true, "destructiveHint": false, "idempotentHint": true, "openWorldHint": false }
                    }
                ]
            }
        })),
        "tools/call" => {
            let name = req.params.get("name").and_then(|v| v.as_str()).unwrap_or("");
            let args = req.params.get("arguments").cloned().unwrap_or_else(|| json!({}));
            let payload = run_mcp_tool(&st, name, &args).await;
            Json(json!({
                "jsonrpc": "2.0",
                "id": id,
                "result": {
                    "isError": payload.get("error").is_some(),
                    "content": [{ "type": "text", "text": serde_json::to_string_pretty(&payload).unwrap_or_default() }]
                }
            }))
        }
        other => Json(json!({
            "jsonrpc": "2.0",
            "id": id,
            "error": { "code": -32601, "message": format!("Method not found: {other}") }
        })),
    }
}

async fn run_mcp_tool(st: &AppState, name: &str, args: &Value) -> Value {
    let pool = st.store.pool();
    match name {
        "list_aois" => {
            let scope = args.get("scope").and_then(|v| v.as_str()).unwrap_or("all");
            let pilot_rows: Vec<(String, String, i64)> = sqlx::query_as(
                "SELECT a.id, a.name, COUNT(g.granule_id) FROM aois a LEFT JOIN granules g ON g.footprint IS NOT NULL AND ST_Intersects(a.geom, g.footprint) GROUP BY a.id, a.name ORDER BY a.id",
            )
            .fetch_all(pool)
            .await
            .unwrap_or_default();

            let mut pilot_aois = Vec::with_capacity(pilot_rows.len());
            let mut pilot_ids = std::collections::HashSet::new();
            for (id, n, c) in pilot_rows {
                pilot_ids.insert(id.clone());
                pilot_aois.push(json!({
                    "aoi_id": id,
                    "name": n,
                    "scope": "pilot",
                    "indexed_granules": c,
                    "stac_item_url": format!("https://opennisar.org/assets/stac/items/{id}.json"),
                }));
            }

            let cat_path = st.assets_dir.join("layers/catalog.json");
            let mut watch_corridors = Vec::new();
            let mut pulse_corridors = Vec::new();
            if let Ok(raw) = std::fs::read_to_string(&cat_path) {
                if let Ok(cat) = serde_json::from_str::<Value>(&raw) {
                    if let Some(scenes) = cat.get("scenes").and_then(|v| v.as_array()) {
                        for sc in scenes {
                            let sid = sc.get("id").and_then(|v| v.as_str()).unwrap_or("").to_string();
                            if sid.is_empty() {
                                continue;
                            }
                            let prod = sc.get("product").and_then(|v| v.as_str()).unwrap_or("Archive");
                            let is_watch = prod == "Watch";
                            let entry = json!({
                                "aoi_id": sid,
                                "name": sc.get("title").and_then(|v| v.as_str()).unwrap_or(&sid),
                                "region": sc.get("region").and_then(|v| v.as_str()).unwrap_or(""),
                                "scope": if is_watch { "watch" } else { "pulse" },
                                "category": sc.get("category").and_then(|v| v.as_str()).unwrap_or(""),
                                "crid": sc.get("crid").and_then(|v| v.as_str()).unwrap_or("P05036"),
                                "maturity": sc.get("maturity").and_then(|v| v.as_str()).unwrap_or("VALIDATED"),
                                "hero_stat": sc.get("hero_stat").and_then(|v| v.as_str()).unwrap_or(""),
                                "bbox": sc.get("bbox"),
                                "stac_item_url": format!("https://opennisar.org/assets/stac/items/{sid}.json"),
                            });
                            if is_watch {
                                watch_corridors.push(entry);
                            } else {
                                pulse_corridors.push(entry);
                            }
                        }
                    }
                }
            }

            let mut aois = Vec::new();
            match scope {
                "pilot" => aois.extend(pilot_aois.clone()),
                "watch" => aois.extend(watch_corridors.clone()),
                "pulse" => aois.extend(pulse_corridors.clone()),
                _ => {
                    aois.extend(pilot_aois.clone());
                    for c in watch_corridors.iter().chain(pulse_corridors.iter()) {
                        if let Some(id) = c.get("aoi_id").and_then(|v| v.as_str()) {
                            if !pilot_ids.contains(id) {
                                aois.push(c.clone());
                            }
                        }
                    }
                }
            }

            json!({
                "scope": scope,
                "counts": {
                    "pilot_aois": pilot_aois.len(),
                    "himalayan_watch_corridors": watch_corridors.len(),
                    "global_pulse_corridors": pulse_corridors.len(),
                    "total_monitored_places": watch_corridors.len() + pulse_corridors.len(),
                    "returned": aois.len()
                },
                "aois": aois
            })
        }
        "get_catalog_summary" => {
            let aoi = args.get("aoi_id").and_then(|v| v.as_str());
            let rows: Vec<(String, String, String, String, i64)> = if let Some(a) = aoi {
                sqlx::query_as(
                    "SELECT a.id, g.band, g.product, g.maturity, COUNT(*) FROM aois a JOIN granules g ON g.footprint IS NOT NULL AND ST_Intersects(a.geom, g.footprint) WHERE a.id = $1 GROUP BY a.id, g.band, g.product, g.maturity ORDER BY g.product, g.maturity",
                )
                .bind(a)
                .fetch_all(pool)
                .await
                .unwrap_or_default()
            } else {
                sqlx::query_as(
                    "SELECT a.id, g.band, g.product, g.maturity, COUNT(*) FROM aois a JOIN granules g ON g.footprint IS NOT NULL AND ST_Intersects(a.geom, g.footprint) GROUP BY a.id, g.band, g.product, g.maturity ORDER BY a.id, g.product",
                )
                .fetch_all(pool)
                .await
                .unwrap_or_default()
            };
            json!({
                "summary": rows.into_iter().map(|(a, b, p, m, c)| json!({
                    "aoi_id": a, "band": b, "product": p, "maturity": m, "count": c
                })).collect::<Vec<_>>()
            })
        }
        "get_granule_provenance" => {
            let aoi = args.get("aoi_id").and_then(|v| v.as_str()).unwrap_or("delhi_ncr");
            let limit = args.get("limit").and_then(|v| v.as_i64()).unwrap_or(8).clamp(1, 25);
            type GranRow = (String, String, String, i32, Option<i32>, String, String, String, String, Option<String>);
            let rows: Vec<GranRow> = sqlx::query_as(
                "SELECT g.granule_id, g.band, g.product, g.track, g.frame, g.direction, g.crid, g.maturity, to_char(g.ref_time AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"'), to_char(g.sec_time AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"') FROM aois a JOIN granules g ON g.footprint IS NOT NULL AND ST_Intersects(a.geom, g.footprint) WHERE a.id = $1 ORDER BY g.ref_time DESC LIMIT $2",
            )
            .bind(aoi)
            .bind(limit)
            .fetch_all(pool)
            .await
            .unwrap_or_default();
            json!({
                "aoi_id": aoi,
                "granules": rows.into_iter().map(|(id, b, p, tr, fr, dir, crid, mat, rt, st_)| json!({
                    "granule_id": id, "band": b, "product": p, "track": tr, "frame": fr, "direction": dir, "crid": crid, "maturity": mat, "ref_time_utc": rt, "sec_time_utc": st_
                })).collect::<Vec<_>>()
            })
        }
        "get_zonal_stats" => {
            #[derive(sqlx::FromRow, Serialize)]
            struct ZonalStatRow {
                aoi_id: String,
                polygon_id: String,
                layer: String,
                band: String,
                track: Option<i32>,
                direction: Option<String>,
                date_start: String,
                date_end: String,
                crid: String,
                maturity: String,
                metric_name: String,
                mean_val: Option<f64>,
                median_val: Option<f64>,
                p10_val: Option<f64>,
                p90_val: Option<f64>,
                std_val: Option<f64>,
                uncertainty: Option<f64>,
                valid_px: i32,
                total_px: i32,
                valid_share: f64,
                flags: Vec<String>,
            }
            let aoi = args.get("aoi_id").and_then(|v| v.as_str()).unwrap_or("mexico_city");
            let rows: Vec<ZonalStatRow> = sqlx::query_as(
                "SELECT aoi_id, polygon_id, layer, band, track, direction, \
                 to_char(date_start AT TIME ZONE 'UTC', 'YYYY-MM-DD') AS date_start, \
                 to_char(date_end AT TIME ZONE 'UTC', 'YYYY-MM-DD') AS date_end, \
                 crid, maturity, metric_name, mean_val, median_val, p10_val, p90_val, std_val, uncertainty, \
                 valid_px, total_px, valid_share, flags \
                 FROM zonal_stats WHERE aoi_id = $1 ORDER BY id ASC LIMIT 25",
            )
            .bind(aoi)
            .fetch_all(pool)
            .await
            .unwrap_or_default();

            if rows.is_empty() {
                json!({
                    "aoi_id": aoi,
                    "status": "not_computed",
                    "scale_notice": "Neighbourhood & H3-7 (~5 km) aggregates only (never building-level).",
                    "message": "No PostGIS zonal_stats rows computed yet for this corridor; inspect get_evidence_card for live corridor metrics.",
                    "rows": []
                })
            } else {
                json!({
                    "aoi_id": aoi,
                    "status": "ok",
                    "scale_notice": "Neighbourhood & H3-7 (~5 km) aggregates only (never building-level).",
                    "rows": rows
                })
            }
        }
        "get_rapid_events" => {
            let aoi_filter = args.get("aoi_id").and_then(|v| v.as_str());
            let pg_rows: Vec<(String, String, f64, String, String)> = sqlx::query_as(
                "SELECT event_id, title, magnitude, pager_alert, status FROM event_alerts ORDER BY event_time DESC LIMIT 12",
            )
            .fetch_all(pool)
            .await
            .unwrap_or_default();

            let mut events: Vec<Value> = pg_rows.into_iter().map(|(id, t, m, p, s_)| json!({
                "event_id": id,
                "source_feed": "USGS PAGER (PostGIS)",
                "category": "earthquake_pager",
                "title": t,
                "magnitude": m,
                "severity": p,
                "status": s_,
                "matched_aoi_ids": []
            })).collect();

            let mut feeds_active = vec!["USGS PAGER Orange/Red (PostGIS event_alerts)".to_string()];
            let trig_path = st.assets_dir.join("mcp/triggers.json");
            if let Ok(raw) = std::fs::read_to_string(&trig_path) {
                if let Ok(doc) = serde_json::from_str::<Value>(&raw) {
                    if let Some(fa) = doc.get("feeds_active").and_then(|v| v.as_array()) {
                        feeds_active = fa.iter().filter_map(|x| x.as_str().map(String::from)).collect();
                    }
                    if let Some(arr) = doc.get("triggers").and_then(|v| v.as_array()) {
                        for item in arr {
                            if let Some(af) = aoi_filter {
                                let matched = item.get("matched_aoi_ids").and_then(|v| v.as_array())
                                    .map(|m| m.iter().any(|x| x.as_str() == Some(af)))
                                    .unwrap_or(false);
                                if !matched {
                                    continue;
                                }
                            }
                            events.push(item.clone());
                        }
                    }
                }
            }

            json!({
                "feeds_active": feeds_active,
                "count": events.len(),
                "events": events
            })
        }
        "get_evidence_card" => {
            let aoi = args.get("aoi_id").and_then(|v| v.as_str()).unwrap_or("bhote_koshi_2026");
            let cards_path = st.assets_dir.join("mcp/evidence_cards.json");
            let mut card_opt: Option<Value> = None;
            if let Ok(raw) = std::fs::read_to_string(&cards_path) {
                if let Ok(map) = serde_json::from_str::<Value>(&raw) {
                    if let Some(found) = map.get(aoi) {
                        card_opt = Some(found.clone());
                    }
                }
            }

            if let Some(mut card) = card_opt {
                // Merge live PostGIS granule count & zonal stats count so provenance never drifts
                let gran_count: i64 = sqlx::query_scalar(
                    "SELECT COUNT(*) FROM aois a JOIN granules g ON g.footprint IS NOT NULL AND ST_Intersects(a.geom, g.footprint) WHERE a.id = $1",
                )
                .bind(aoi)
                .fetch_one(pool)
                .await
                .unwrap_or(0);
                let zonal_count: i64 = sqlx::query_scalar(
                    "SELECT COUNT(*) FROM zonal_stats WHERE aoi_id = $1",
                )
                .bind(aoi)
                .fetch_one(pool)
                .await
                .unwrap_or(0);
                if let Some(prov) = card.get_mut("provenance").and_then(|v| v.as_object_mut()) {
                    if gran_count > 0 {
                        prov.insert("indexed_granules".into(), json!(gran_count));
                    }
                    prov.insert("zonal_stats_rows".into(), json!(zonal_count));
                }
                card
            } else {
                json!({
                    "error": format!("Unknown aoi_id '{aoi}'. Call list_aois to browse all 12 pilot AOIs and 101 monitored corridors.")
                })
            }
        }
        _ => json!({ "error": format!("Unknown MCP tool: {name}") }),
    }
}

#[tokio::main]
async fn main() -> Result<()> {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| "opennisar_web=info,tower_http=info".into()),
        )
        .init();

    let args = Args::parse();
    let store = PgStore::connect(&args.database_url)
        .await
        .context("Failed to connect to PostgreSQL/PostGIS")?;

    let state = Arc::new(AppState { store, assets_dir: args.assets_dir.clone() });
    let index_html = args.web_dir.join("index.html");
    let robots_txt = args.web_dir.join("robots.txt");
    let sitemap_xml = args.web_dir.join("sitemap.xml");
    let llms_txt = args.web_dir.join("llms.txt");
    let llms_full_txt = args.web_dir.join("llms-full.txt");

    let cors = CorsLayer::new()
        .allow_origin(Any)
        .allow_methods(Any)
        .allow_headers(Any);

    let app = Router::new()
        .route("/healthz", get(healthz))
        .route("/api/v1/overview", get(api_overview))
        .route("/api/v1/aois", get(api_aois))
        .route("/api/v1/pulse", get(api_pulse))
        .route("/api/v1/verify/next", get(api_verify_next))
        .route("/api/v1/verify/vote", post(api_verify_vote))
        .route("/api/v1/events", get(api_events))
        .route("/api/v1/cycles/current", get(api_cycle_current))
        .route("/api/v1/missions", get(api_missions))
        .route("/api/v1/stream-live", get(api_stream_live))
        .route("/robots.txt", axum::routing::get_service(ServeFile::new(&robots_txt)))
        .route("/sitemap.xml", axum::routing::get_service(ServeFile::new(&sitemap_xml)))
        .route("/llms.txt", axum::routing::get_service(ServeFile::new(&llms_txt)))
        .route("/llms-full.txt", axum::routing::get_service(ServeFile::new(&llms_full_txt)))
        .route("/.well-known/mcp.json", get(well_known_mcp))
        .route("/mcp/server-card", get(mcp_server_card))
        .route("/mcp", axum::routing::get_service(ServeFile::new(&index_html)).post(mcp_endpoint))
        .nest_service("/static", ServeDir::new(&args.web_dir))
        .nest_service("/assets", ServeDir::new(&args.assets_dir))
        .fallback_service(ServeFile::new(&index_html))
        .layer(cors)
        .with_state(state);

    info!(bind = %args.bind, web_dir = %args.web_dir.display(), assets_dir = %args.assets_dir.display(), "Starting opennisar.org unified web & MCP gateway");
    let listener = tokio::net::TcpListener::bind(args.bind).await?;
    axum::serve(listener, app)
        .with_graceful_shutdown(async {
            let _ = tokio::signal::ctrl_c().await;
        })
        .await?;
    Ok(())
}
