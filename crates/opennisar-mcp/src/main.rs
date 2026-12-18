//! ONR-MCP: Streamable-HTTP MCP Server for OpenNISAR
//!
//! Exposes verified neighbourhood/H3-scale NISAR radar intelligence over standard
//! JSON-RPC 2.0 Streamable-HTTP (`POST /mcp`) plus `GET /.well-known/mcp.json`
//! discovery manifest (modeled on Counterfoil's public/private provenance pattern).

use anyhow::{Context, Result};
use axum::extract::State;
use axum::http::StatusCode;
use axum::routing::{get, post};
use axum::{Json, Router};
use clap::Parser;
use opennisar_core::db::PgStore;
use opennisar_core::events::poll_usgs_pager_alerts;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::net::SocketAddr;
use std::sync::Arc;
use tower_http::cors::{Any, CorsLayer};
use tracing::info;

const MCP_PROTOCOL_VERSION: &str = "2025-03-26";

#[derive(Parser)]
#[command(name = "opennisar-mcp", version, about = "ONR-MCP Streamable-HTTP MCP server")]
struct Args {
    #[arg(long, env = "OPENNISAR_MCP_BIND", default_value = "127.0.0.1:8960")]
    bind: SocketAddr,

    #[arg(long, env = "DATABASE_URL")]
    database_url: String,

    #[arg(long, env = "OPENNISAR_PUBLIC_URL", default_value = "https://opennisar.org")]
    public_url: String,
}

struct AppState {
    store: PgStore,
    http: reqwest::Client,
    public_url: String,
}

#[derive(Deserialize)]
struct JsonRpcReq {
    #[allow(dead_code)]
    jsonrpc: Option<String>,
    #[serde(default)]
    id: Option<Value>,
    method: String,
    #[serde(default)]
    params: Value,
}

#[derive(Serialize)]
struct JsonRpcResp {
    jsonrpc: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    id: Option<Value>,
    #[serde(skip_serializing_if = "Option::is_none")]
    result: Option<Value>,
    #[serde(skip_serializing_if = "Option::is_none")]
    error: Option<Value>,
}

impl JsonRpcResp {
    fn ok(id: Option<Value>, result: Value) -> Self {
        Self {
            jsonrpc: "2.0",
            id,
            result: Some(result),
            error: None,
        }
    }

    fn err(id: Option<Value>, code: i32, message: impl Into<String>) -> Self {
        Self {
            jsonrpc: "2.0",
            id,
            result: None,
            error: Some(json!({ "code": code, "message": message.into() })),
        }
    }
}

async fn healthz(State(st): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    match sqlx::query_scalar::<_, i32>("SELECT 1")
        .fetch_one(st.store.pool())
        .await
    {
        Ok(_) => (
            StatusCode::OK,
            Json(json!({ "status": "ok", "service": "onr-mcp", "version": env!("CARGO_PKG_VERSION") })),
        ),
        Err(e) => (
            StatusCode::SERVICE_UNAVAILABLE,
            Json(json!({ "status": "degraded", "error": e.to_string() })),
        ),
    }
}

async fn well_known_mcp(State(st): State<Arc<AppState>>) -> Json<Value> {
    let base = st.public_url.trim_end_matches('/');
    Json(json!({
        "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
        "name": "org.opennisar/radar",
        "title": "OpenNISAR (ONR-MCP): NASA–ISRO L-Band & S-Band Radar Intelligence",
        "description": "Verified neighbourhood- and H3-scale ground displacement, coherence change, pixel offsets, backscatter change, and provisional soil moisture with full NASA–ISRO granule provenance.",
        "websiteUrl": format!("{base}/mcp"),
        "version": env!("CARGO_PKG_VERSION"),
        "remotes": [
            {
                "type": "streamable-http",
                "url": format!("{base}/mcp")
            }
        ]
    }))
}

fn tool_definitions() -> Value {
    json!({
        "tools": [
            {
                "name": "list_aois",
                "description": "List all configured OpenNISAR Areas of Interest (AOIs) with WGS84 bounding boxes, fixed reference regions, and indexed granule counts.",
                "inputSchema": { "type": "object", "properties": {}, "additionalProperties": false }
            },
            {
                "name": "get_catalog_summary",
                "description": "Return indexed NASA–ISRO NISAR granule counts grouped by product (GUNW, GOFF, GCOV, SME2), maturity (VALIDATED, PROVISIONAL, BETA), track, and orbit direction for an AOI.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "aoi": { "type": "string", "description": "AOI id (e.g. mexico_city, delhi_ncr, joshimath_badrinath, aravalli_hr_rj, venezuela_20260624, assam_flood_2026)" }
                    },
                    "required": ["aoi"]
                }
            },
            {
                "name": "get_zonal_stats",
                "description": "Query neighbourhood/polygon-scale zonal statistics (mean, median, p10, p90, std, uncertainty, valid_share, provenance flags) for an AOI, layer, and radar band. Never returns building-level values.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "aoi": { "type": "string" },
                        "layer": { "type": "string", "enum": ["displacement", "coherence", "offsets", "backscatter", "soil_moisture"] },
                        "band": { "type": "string", "enum": ["L", "S"], "default": "L" },
                        "limit": { "type": "integer", "default": 50, "minimum": 1, "maximum": 200 }
                    },
                    "required": ["aoi", "layer"]
                }
            },
            {
                "name": "get_granule_provenance",
                "description": "Fetch full immutable provenance metadata for a specific NISAR granule ID (band, product, proc_type, maturity, CRID, track, direction, bandwidth mode, polarization, timestamps).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "granule_id": { "type": "string" }
                    },
                    "required": ["granule_id"]
                }
            },
            {
                "name": "get_rapid_events",
                "description": "ONR-RAPID: Return live USGS PAGER orange/red earthquake alerts (past 30 days) eligible for 6-hour Urgent Response (UR) NISAR processing.",
                "inputSchema": { "type": "object", "properties": {}, "additionalProperties": false }
            }
        ]
    })
}

async fn handle_mcp(
    State(st): State<Arc<AppState>>,
    Json(req): Json<JsonRpcReq>,
) -> Json<JsonRpcResp> {
    match req.method.as_str() {
        "initialize" => Json(JsonRpcResp::ok(
            req.id,
            json!({
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": { "tools": { "listChanged": false } },
                "serverInfo": {
                    "name": "opennisar-mcp",
                    "version": env!("CARGO_PKG_VERSION")
                }
            }),
        )),
        "notifications/initialized" => Json(JsonRpcResp::ok(req.id, json!({}))),
        "tools/list" => Json(JsonRpcResp::ok(req.id, tool_definitions())),
        "tools/call" => {
            let name = req
                .params
                .get("name")
                .and_then(|v| v.as_str())
                .unwrap_or_default();
            let args = req.params.get("arguments").cloned().unwrap_or_else(|| json!({}));
            match dispatch_tool(&st, name, &args).await {
                Ok(payload) => Json(JsonRpcResp::ok(
                    req.id,
                    json!({
                        "content": [{ "type": "text", "text": serde_json::to_string_pretty(&payload).unwrap_or_default() }],
                        "structuredContent": payload,
                        "isError": false
                    }),
                )),
                Err(msg) => Json(JsonRpcResp::ok(
                    req.id,
                    json!({
                        "content": [{ "type": "text", "text": msg }],
                        "isError": true
                    }),
                )),
            }
        }
        other => Json(JsonRpcResp::err(
            req.id,
            -32601,
            format!("Method not found: {other}"),
        )),
    }
}

#[derive(sqlx::FromRow, Serialize)]
struct AoiRow {
    id: String,
    name: String,
    description: String,
    ref_lon: Option<f64>,
    ref_lat: Option<f64>,
    granule_count: i64,
}

#[derive(sqlx::FromRow, Serialize)]
struct ZonalRow {
    polygon_id: String,
    layer: String,
    band: String,
    track: Option<i32>,
    direction: Option<String>,
    date_start: chrono::DateTime<chrono::Utc>,
    date_end: chrono::DateTime<chrono::Utc>,
    crid: String,
    maturity: String,
    proc_type: String,
    metric_name: String,
    mean_val: Option<f64>,
    median_val: Option<f64>,
    p10_val: Option<f64>,
    p90_val: Option<f64>,
    std_val: Option<f64>,
    uncertainty: Option<f64>,
    valid_share: f64,
    flags: Vec<String>,
}

#[derive(sqlx::FromRow, Serialize)]
struct GranuleRow {
    granule_id: String,
    source: String,
    band: String,
    product: String,
    proc_type: String,
    maturity: String,
    crid: String,
    track: i32,
    direction: String,
    frame: Option<i32>,
    bandwidth_mode: Option<String>,
    polarization: Option<String>,
    ref_time: chrono::DateTime<chrono::Utc>,
    sec_time: Option<chrono::DateTime<chrono::Utc>>,
    size_bytes: Option<i64>,
}

async fn dispatch_tool(st: &AppState, name: &str, args: &Value) -> std::result::Result<Value, String> {
    match name {
        "list_aois" => {
            let rows = sqlx::query_as::<_, AoiRow>(
                r#"
                SELECT a.id, a.name, a.description, a.ref_lon, a.ref_lat,
                       COUNT(g.granule_id)::bigint AS granule_count
                FROM aois a
                LEFT JOIN granules g ON g.footprint IS NOT NULL AND ST_Intersects(g.footprint, a.geom)
                GROUP BY a.id, a.name, a.description, a.ref_lon, a.ref_lat
                ORDER BY a.id
                "#,
            )
            .fetch_all(st.store.pool())
            .await
            .map_err(|e| format!("DB error: {e}"))?;
            Ok(json!({ "aois": rows, "scale_notice": "Neighbourhood and H3-hex scale only." }))
        }
        "get_catalog_summary" => {
            let aoi = args
                .get("aoi")
                .and_then(|v| v.as_str())
                .ok_or_else(|| "Missing required argument: aoi".to_string())?;
            let rows = st
                .store
                .catalog_summary_for_aoi(aoi)
                .await
                .map_err(|e| format!("DB error: {e}"))?;
            let items: Vec<Value> = rows
                .into_iter()
                .map(|r| {
                    json!({
                        "product": r.product,
                        "maturity": r.maturity,
                        "track": r.track,
                        "direction": r.direction,
                        "count": r.count
                    })
                })
                .collect();
            Ok(json!({ "aoi": aoi, "summary": items }))
        }
        "get_zonal_stats" => {
            let aoi = args
                .get("aoi")
                .and_then(|v| v.as_str())
                .ok_or_else(|| "Missing required argument: aoi".to_string())?;
            let layer = args
                .get("layer")
                .and_then(|v| v.as_str())
                .ok_or_else(|| "Missing required argument: layer".to_string())?;
            let band = args.get("band").and_then(|v| v.as_str()).unwrap_or("L");
            let limit = args
                .get("limit")
                .and_then(|v| v.as_i64())
                .unwrap_or(50)
                .clamp(1, 200);
            let rows = sqlx::query_as::<_, ZonalRow>(
                r#"
                SELECT polygon_id, layer, band, track, direction, date_start, date_end,
                       crid, maturity, proc_type, metric_name,
                       mean_val, median_val, p10_val, p90_val, std_val, uncertainty,
                       valid_share, flags
                FROM zonal_stats
                WHERE aoi_id = $1 AND layer = $2 AND band = $3
                ORDER BY date_end DESC
                LIMIT $4
                "#,
            )
            .bind(aoi)
            .bind(layer)
            .bind(band)
            .bind(limit)
            .fetch_all(st.store.pool())
            .await
            .map_err(|e| format!("DB error: {e}"))?;
            Ok(json!({
                "aoi": aoi,
                "layer": layer,
                "band": band,
                "rows": rows,
                "scale_notice": "Neighbourhood/polygon aggregates only; building-level values are never emitted."
            }))
        }
        "get_granule_provenance" => {
            let gid = args
                .get("granule_id")
                .and_then(|v| v.as_str())
                .ok_or_else(|| "Missing required argument: granule_id".to_string())?;
            let row = sqlx::query_as::<_, GranuleRow>(
                r#"
                SELECT granule_id, source, band, product, proc_type, maturity, crid,
                       track, direction, frame, bandwidth_mode, polarization,
                       ref_time, sec_time, size_bytes
                FROM granules
                WHERE granule_id = $1
                "#,
            )
            .bind(gid)
            .fetch_optional(st.store.pool())
            .await
            .map_err(|e| format!("DB error: {e}"))?;
            match row {
                Some(r) => Ok(json!({ "granule": r })),
                None => Err(format!("Granule not found in catalog: {gid}")),
            }
        }
        "get_rapid_events" => {
            let events = poll_usgs_pager_alerts(&st.http)
                .await
                .map_err(|e| format!("USGS poll failed: {e}"))?;
            Ok(json!({ "pager_min": "orange", "events": events }))
        }
        other => Err(format!("Unknown MCP tool: {other}")),
    }
}

#[tokio::main]
async fn main() -> Result<()> {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| "opennisar_mcp=info,tower_http=info".into()),
        )
        .init();

    let args = Args::parse();
    let store = PgStore::connect(&args.database_url)
        .await
        .context("Failed to connect to PostgreSQL/PostGIS")?;
    let http = reqwest::Client::builder()
        .user_agent("opennisar-mcp/0.1")
        .build()?;

    let state = Arc::new(AppState {
        store,
        http,
        public_url: args.public_url,
    });

    let cors = CorsLayer::new()
        .allow_origin(Any)
        .allow_methods(Any)
        .allow_headers(Any);

    let app = Router::new()
        .route("/healthz", get(healthz))
        .route("/.well-known/mcp.json", get(well_known_mcp))
        .route("/mcp", post(handle_mcp))
        .layer(cors)
        .with_state(state);

    info!(bind = %args.bind, "Starting ONR-MCP Streamable-HTTP server");
    let listener = tokio::net::TcpListener::bind(args.bind).await?;
    axum::serve(listener, app)
        .with_graceful_shutdown(async {
            let _ = tokio::signal::ctrl_c().await;
        })
        .await?;
    Ok(())
}
