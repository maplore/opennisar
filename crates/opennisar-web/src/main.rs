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
            "get_rapid_events"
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
                    { "name": "list_aois", "description": "List configured OpenNISAR pilot AOIs with live granule totals.", "inputSchema": { "type": "object", "properties": {} } },
                    { "name": "get_catalog_summary", "description": "Summarize indexed NASA/ISRO NISAR granules by AOI, band, and product.", "inputSchema": { "type": "object", "properties": { "aoi_id": { "type": "string" } } } },
                    { "name": "get_zonal_stats", "description": "Retrieve neighbourhood-scale zonal statistics with full CRID/maturity provenance.", "inputSchema": { "type": "object", "properties": { "aoi_id": { "type": "string" } } } },
                    { "name": "get_granule_provenance", "description": "Inspect exact NASA/ISRO granule metadata, CRID, track, direction, and maturity.", "inputSchema": { "type": "object", "properties": { "aoi_id": { "type": "string" }, "limit": { "type": "integer" } } } },
                    { "name": "get_rapid_events", "description": "List active USGS PAGER orange/red ONR-RAPID earthquake event triggers.", "inputSchema": { "type": "object", "properties": {} } }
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
        .route("/.well-known/mcp.json", get(well_known_mcp))
        .route("/mcp", post(mcp_endpoint))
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
