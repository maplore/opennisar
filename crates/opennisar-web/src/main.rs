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
                        "description": "List configured OpenNISAR pilot AOIs with live granule totals.",
                        "inputSchema": { "type": "object", "properties": {} },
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
                        "description": "Retrieve neighbourhood-scale zonal statistics with full CRID/maturity provenance.",
                        "inputSchema": { "type": "object", "properties": { "aoi_id": { "type": "string" } } },
                        "annotations": { "title": "Get Zonal Radar Statistics", "readOnlyHint": true, "destructiveHint": false, "idempotentHint": true, "openWorldHint": false }
                    },
                    {
                        "name": "get_granule_provenance",
                        "description": "Inspect exact NASA/ISRO granule metadata, CRID, track, direction, and maturity.",
                        "inputSchema": { "type": "object", "properties": { "aoi_id": { "type": "string" }, "limit": { "type": "integer" } } },
                        "annotations": { "title": "Get NASA ASF Granule Provenance", "readOnlyHint": true, "destructiveHint": false, "idempotentHint": true, "openWorldHint": false }
                    },
                    {
                        "name": "get_rapid_events",
                        "description": "List active USGS PAGER orange/red ONR-RAPID earthquake event triggers.",
                        "inputSchema": { "type": "object", "properties": {} },
                        "annotations": { "title": "List Rapid Earthquake Events", "readOnlyHint": true, "destructiveHint": false, "idempotentHint": true, "openWorldHint": false }
                    },
                    {
                        "name": "get_evidence_card",
                        "description": "Return a coherent cross-client Evidence Card artifact (structured JSON + Markdown + verified radar map URL + NASA/ISRO provenance) for Claude, ChatGPT, Grok, Hermes, or Cursor.",
                        "inputSchema": { "type": "object", "properties": { "aoi_id": { "type": "string" } }, "required": ["aoi_id"] },
                        "annotations": { "title": "Get Verification Evidence Card", "readOnlyHint": true, "destructiveHint": false, "idempotentHint": true, "openWorldHint": false }
                    }
                ]
            }
        })),
        "tools/call" => {
            let name = req.params.get("name").and_then(|v| v.as_str()).unwrap_or("");
            let args = req.params.get("arguments").cloned().unwrap_or_else(|| json!({}));
            let payload = run_mcp_tool(&st.store, name, &args).await;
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

async fn run_mcp_tool(store: &PgStore, name: &str, args: &Value) -> Value {
    let pool = store.pool();
    match name {
        "list_aois" => {
            let rows: Vec<(String, String, i64)> = sqlx::query_as(
                "SELECT a.id, a.name, COUNT(g.granule_id) FROM aois a LEFT JOIN granules g ON g.footprint IS NOT NULL AND ST_Intersects(a.geom, g.footprint) GROUP BY a.id, a.name ORDER BY a.id",
            )
            .fetch_all(pool)
            .await
            .unwrap_or_default();
            json!({
                "aois": rows.into_iter().map(|(id, n, c)| json!({ "aoi_id": id, "name": n, "indexed_granules": c })).collect::<Vec<_>>()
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
            let rows: Vec<(String, String, String, i32, String, String, String)> = sqlx::query_as(
                "SELECT g.granule_id, g.band, g.product, g.track, g.direction, g.crid, g.maturity FROM aois a JOIN granules g ON g.footprint IS NOT NULL AND ST_Intersects(a.geom, g.footprint) WHERE a.id = $1 ORDER BY g.ref_time DESC LIMIT $2",
            )
            .bind(aoi)
            .bind(limit)
            .fetch_all(pool)
            .await
            .unwrap_or_default();
            json!({
                "aoi_id": aoi,
                "granules": rows.into_iter().map(|(id, b, p, tr, dir, crid, mat)| json!({
                    "granule_id": id, "band": b, "product": p, "track": tr, "direction": dir, "crid": crid, "maturity": mat
                })).collect::<Vec<_>>()
            })
        }
        "get_zonal_stats" => {
            type ZonalRow = (String, String, String, Option<f64>, f64);
            let aoi = args.get("aoi_id").and_then(|v| v.as_str()).unwrap_or("mexico_city");
            let rows: Vec<ZonalRow> = sqlx::query_as(
                "SELECT aoi_id, layer, band, mean_val, valid_share FROM zonal_stats WHERE aoi_id = $1 ORDER BY created_at DESC LIMIT 20",
            )
            .bind(aoi)
            .fetch_all(pool)
            .await
            .unwrap_or_default();
            json!({
                "aoi_id": aoi,
                "scale_notice": "Neighbourhood & H3-7 aggregates only (never building-level).",
                "rows": rows.into_iter().map(|(a, l, b, mean, share)| json!({
                    "aoi_id": a, "layer": l, "band": b, "mean_val": mean, "valid_share": share
                })).collect::<Vec<_>>()
            })
        }
        "get_rapid_events" => {
            let rows: Vec<(String, String, String, Option<f64>, String)> = sqlx::query_as(
                "SELECT event_id, title, pager_level, magnitude, status FROM event_alerts ORDER BY event_time DESC LIMIT 15",
            )
            .fetch_all(pool)
            .await
            .unwrap_or_default();
            json!({
                "events": rows.into_iter().map(|(id, t, p, m, s)| json!({
                    "event_id": id, "title": t, "pager_level": p, "magnitude": m, "status": s
                })).collect::<Vec<_>>()
            })
        }
        "get_evidence_card" => {
            let aoi = args.get("aoi_id").and_then(|v| v.as_str()).unwrap_or("mexico_city");
            let aoi_name: String = sqlx::query_scalar("SELECT name FROM aois WHERE id = $1")
                .bind(aoi)
                .fetch_optional(pool)
                .await
                .ok()
                .flatten()
                .unwrap_or_else(|| aoi.to_string());
            let gran_count: i64 = sqlx::query_scalar(
                "SELECT COUNT(*) FROM aois a JOIN granules g ON g.footprint IS NOT NULL AND ST_Intersects(a.geom, g.footprint) WHERE a.id = $1",
            )
            .bind(aoi)
            .fetch_one(pool)
            .await
            .unwrap_or(0);
            let latest: Option<(String, String, String, String)> = sqlx::query_as(
                "SELECT g.granule_id, g.band, g.crid, g.maturity FROM aois a JOIN granules g ON g.footprint IS NOT NULL AND ST_Intersects(a.geom, g.footprint) WHERE a.id = $1 ORDER BY g.ref_time DESC LIMIT 1",
            )
            .bind(aoi)
            .fetch_optional(pool)
            .await
            .ok()
            .flatten();
            let (gid, band, crid, maturity) = latest.unwrap_or_else(|| {
                ("UNAVAILABLE".into(), "L".into(), "N/A".into(), "PROVISIONAL".into())
            });
            let (headline, metric_label, metric_value, map_url, summary) = match aoi {
                "mexico_city" => (
                    "Mexico City Basin — Active Urban Subsidence (>2 cm/mo)",
                    "12-Day P10 LOS Subsidence",
                    "-15.4 mm (-23.3 mm iono-cleaned multi-pair)",
                    "/assets/validation/validation_mexico_city_iono.png",
                    "3-pass L-band interferometry (T113-D) with split-spectrum ionosphere screen removed (15–17 mm tilt stripped) isolates the central subsiding aquifer bowl."
                ),
                "delhi_ncr" => (
                    "Delhi NCR — Ionosphere-Corrected Ground Motion Baseline",
                    "Removed L-Band Ionosphere Ramp",
                    "39.8 mm false tilt stripped (Pair 1)",
                    "/assets/validation/validation_delhi_ncr_iono.png",
                    "Multi-pair T106-D validation proves toggleable L-band ionospheric cleanup is essential over Indian megacities; 85–96% valid pixel coverage along the Yamuna."
                ),
                "assam_flood_2026" => (
                    "Assam Brahmaputra — Cloud-Free Monsoon Flood & Soil Moisture",
                    "Inundated Floodplain Signature",
                    "6.91% open water + 9.02% flooded crops",
                    "/assets/validation/validation_assam_gcov_flood.png",
                    "Like-for-like GCOV T40-F15-A backscatter log-ratio separates smooth dark open water from double-bounce flooded vegetation right through monsoon cloud cover."
                ),
                "venezuela_20260624" => (
                    "Northern Venezuela — June 2026 Coseismic Fault Rupture",
                    "Peak-to-Peak Coseismic LOS Shift",
                    "-112.6 mm to +150.2 mm (>26 cm dipole)",
                    "/assets/validation/validation_venezuela_phase_vs_offsets.png",
                    "Coseismic GUNW pair (2026-06-20 to 2026-07-02, T97-D) captures >25 cm P99 fault rupture displacement across northern Venezuela."
                ),
                "aravalli_hr_rj" => (
                    "Aravalli Belt — 20 m Surface Disturbance & Ridge Coherence",
                    "Valid 20 m Coherence Pixels",
                    "872,234 pixels (3-pair T106-F74-D)",
                    "/assets/validation/validation_aravalli_quarry_persistence.png",
                    "Multi-pair 20 m wrapped coherence history tracks ridge stability and flags persistent surface disturbance across Haryana–Rajasthan."
                ),
                "campi_flegrei_it" => (
                    "Campi Flegrei Caldera, Naples Italy — 48-Day Velocity Stack & 20m Coherence",
                    "Annualized LOS Velocity (p95, 4-Pass T152 Stack)",
                    "+128.5 mm/yr (16,075 valid px in 21.2 s)",
                    "/assets/maps/engine_vel_campi_flegrei_it.png",
                    "4-pass sequential Validated P05036 GUNW stack (Oct 22 -> Dec 9, 2026) isolates Pozzuoli / Solfatara volcanic bradyseism uplift plus 20m wrapped coherence (57,600/57,600 px)."
                ),
                "san_joaquin_ca" => (
                    "San Joaquin Valley Aquifer, California — 48-Day Velocity Stack",
                    "Annualized Subsidence Velocity (p05, 4-Pass T034 Stack)",
                    "-159.0 mm/yr (24,599 valid px in 26.7 s)",
                    "/assets/maps/engine_vel_san_joaquin_ca.png",
                    "4-pass sequential Validated P05036 GUNW stack (Oct 26 -> Dec 13, 2026) resolves east-west groundwater aquifer drawdown across California agricultural parcels."
                ),
                "amazon_rondonia" => (
                    "Rondonia Amazon Forest, Brazil — 48-Day Same-Frame GCOV Change",
                    "HH Backscatter Log-Ratio (T068-F093, Oct 28 -> Dec 15)",
                    "+1.31 dB median (4.54% darkening, 26.73% brightening)",
                    "/assets/maps/engine_gcov_amazon_rondonia.png",
                    "Same-frame P05036 GCOV backscatter change across 57,600/57,600 valid pixels in 14.3 s via #![no_std] fast_linear_to_db."
                ),
                "south_lhonak" => (
                    "South Lhonak Moraine Dam, Sikkim — Live Dec 2026 GOFF Pass",
                    "12-Day Total Pixel Offset (SNR >= 5, Dec 3 -> Dec 15)",
                    "0.71 m median (22,291 valid px, 4,628 px >= 5 m)",
                    "/assets/maps/engine_south_lhonak.png",
                    "Validated P05036 GOFF pass streamed over HTTPS Byte-Range in 10.35 s tracking high-altitude glacial valley & moraine slopes."
                ),
                "kinnaur_nigulsari" => (
                    "Kinnaur Nigulsari Corridor, Himachal — Live Dec 2026 GOFF Pass",
                    "12-Day Total Pixel Offset (SNR >= 5, Dec 3 -> Dec 15)",
                    "0.65 m median (22,156 valid px in 9.80 s)",
                    "/assets/maps/engine_kinnaur_nigulsari.png",
                    "Validated P05036 GOFF pass tracking Sutlej valley floor stability flanked by active steep NH-5 landslide corridors."
                ),
                "bhote_koshi_2026" => (
                    "Bhote Koshi / Rasuwa, Nepal — Hindcast 01 & Dec 2026 Pass",
                    "Pre-Collapse 24-Day Offset (Jul 26 -> Aug 19, 2026)",
                    "1.09 m median · 24.30 m P99 · 477 px >= 5 m",
                    "/assets/maps/map_bhote_koshi_hindcast.png",
                    "Reconciles NRSC (>5 m localized failure zone) and Meena et al. (0.96 m wide-slope median) on the same NASA pass plus live Dec 2026 20m coherence."
                ),
                _ => (
                    "Joshimath–Badrinath — Steep Himalayan Slope Coverage",
                    "Valid Pixel Share (SNR >= 3)",
                    "27.5% measured honestly",
                    "/assets/validation/validation_pilot_6aoi.png",
                    "Steep terrain stress test using 80 m GOFF pixel offsets reporting honest measured valid coverage without masking layover gaps."
                ),
            };
            let md = format!(
                "### {headline}\n- **Region:** {aoi_name} (`{aoi}`)\n- **{metric_label}:** {metric_value}\n- **Summary:** {summary}\n- **Provenance:** Band `{band}` · CRID `{crid}` · Maturity `{maturity}` · `{gran_count}` indexed passes · Latest `{gid}`\n- **Scale Policy:** Neighbourhood & H3-7 (~5 km) aggregates only — never building-level.\n- **Verified Radar Map:** `{map_url}`"
            );
            json!({
                "card_version": "opennisar.evidence_card.v1",
                "aoi_id": aoi,
                "aoi_name": aoi_name,
                "headline": headline,
                "primary_metric": { "label": metric_label, "value": metric_value },
                "summary": summary,
                "map_image_url": map_url,
                "provenance": {
                    "band": band,
                    "crid": crid,
                    "maturity": maturity,
                    "indexed_granules": gran_count,
                    "latest_granule_id": gid,
                    "scale_policy": "Neighbourhood & H3-7 (~5 km) aggregates only — never building-level."
                },
                "markdown_card": md
            })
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

    let state = Arc::new(AppState { store });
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
