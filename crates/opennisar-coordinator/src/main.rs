//! Stage C: OpenNISAR Distributed Compute Coordinator & Planetary Pulse API (`ONR-NODE` / `ONR-PULSE`).
//!
//! - Dispatches ~5 km H3 Work Units from PostGIS `work_units` to idle `ONR-NODE` clients.
//! - Enforces 3-node quorum consensus (2-of-3 physical agreement) before promoting findings.
//! - Exposes visual verification queue (`GET /api/v1/verify/next`, `POST /api/v1/verify/vote`)
//!   and the live open Planetary Pulse Index (`GET /api/v1/pulse`).

mod birdies;
mod ladder;
mod quorum;

use anyhow::{Context, Result};
use axum::extract::State;
use axum::http::StatusCode;
use axum::routing::{get, post};
use axum::{Json, Router};
use chrono::Utc;
use clap::Parser;
use opennisar_core::db::PgStore;
use quorum::{evaluate_quorum, layer_to_pulse_subindex, NodeSubmission, QuorumDecision};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::net::SocketAddr;
use std::sync::Arc;
use tokio::sync::Mutex;
use tower_http::cors::{Any, CorsLayer};
use tracing::info;

#[derive(Parser)]
#[command(name = "opennisar-coordinator", version, about = "ONR-NODE H3 Work-Unit Coordinator & ONR-PULSE API")]
struct Args {
    #[arg(long, env = "OPENNISAR_COORD_BIND", default_value = "127.0.0.1:8961")]
    bind: SocketAddr,

    #[arg(long, env = "DATABASE_URL")]
    database_url: String,
}

struct AppState {
    store: PgStore,
    /// In-memory submission buffer per work_unit_id prior to quorum commit in PostGIS.
    submissions: Mutex<HashMap<String, Vec<NodeSubmission>>>,
}

#[derive(Deserialize)]
struct EnqueueWorkUnitReq {
    work_unit_id: String,
    h3_index: String,
    aoi_id: Option<String>,
    layer: String,
    band: String,
    granule_ids: Vec<String>,
    patch_url: Option<String>,
}

#[derive(Deserialize)]
struct SubmitReq {
    work_unit_id: String,
    node_id: String,
    guild: Option<String>,
    layer: String,
    metric_value: f64,
    anomaly_flagged: bool,
    valid_share: f64,
}

#[derive(Deserialize)]
struct VerifyVoteReq {
    work_unit_id: String,
    confirmed: bool,
    note: Option<String>,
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

async fn healthz() -> Json<Value> {
    Json(json!({ "status": "ok", "service": "onr-coordinator", "version": env!("CARGO_PKG_VERSION") }))
}

async fn enqueue_work_unit(
    State(st): State<Arc<AppState>>,
    Json(req): Json<EnqueueWorkUnitReq>,
) -> (StatusCode, Json<Value>) {
    let res = sqlx::query(
        r#"
        INSERT INTO work_units (work_unit_id, h3_index, aoi_id, layer, band, granule_ids, patch_url, status)
        VALUES ($1, $2, $3, $4, $5, $6, $7, 'queued')
        ON CONFLICT (work_unit_id) DO NOTHING
        "#,
    )
    .bind(&req.work_unit_id)
    .bind(&req.h3_index)
    .bind(&req.aoi_id)
    .bind(&req.layer)
    .bind(&req.band)
    .bind(&req.granule_ids)
    .bind(&req.patch_url)
    .execute(st.store.pool())
    .await;

    match res {
        Ok(_) => (
            StatusCode::CREATED,
            Json(json!({ "work_unit_id": req.work_unit_id, "status": "queued" })),
        ),
        Err(e) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(json!({ "error": e.to_string() })),
        ),
    }
}

async fn lease_work_unit(State(st): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let row = sqlx::query_as::<_, WorkUnitRow>(
        r#"
        SELECT work_unit_id, h3_index, aoi_id, layer, band, granule_ids, patch_url, status, committed_json
        FROM work_units
        WHERE status = 'queued'
        ORDER BY created_at ASC
        LIMIT 1
        "#,
    )
    .fetch_optional(st.store.pool())
    .await;

    match row {
        Ok(Some(wu)) => (StatusCode::OK, Json(json!({ "work_unit": wu }))),
        Ok(None) => (StatusCode::OK, Json(json!({ "work_unit": null }))),
        Err(e) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(json!({ "error": e.to_string() })),
        ),
    }
}

async fn submit_result(
    State(st): State<Arc<AppState>>,
    Json(req): Json<SubmitReq>,
) -> (StatusCode, Json<Value>) {
    let sub = NodeSubmission {
        node_id: req.node_id,
        guild: req.guild,
        layer: req.layer.clone(),
        metric_value: req.metric_value,
        anomaly_flagged: req.anomaly_flagged,
        valid_share: req.valid_share,
        submitted_at_unix: Utc::now().timestamp(),
    };

    let decision = {
        let mut guard = st.submissions.lock().await;
        let list = guard.entry(req.work_unit_id.clone()).or_default();
        list.push(sub);
        evaluate_quorum(list, 2, 3)
    };

    match &decision {
        QuorumDecision::Agreed {
            consensus_value,
            anomaly_flagged,
            first_finder_node,
            agreeing_nodes,
            tolerance,
        } => {
            let next_status = if *anomaly_flagged { "verifying" } else { "committed" };
            let payload = json!({
                "consensus_value": consensus_value,
                "anomaly_flagged": anomaly_flagged,
                "first_finder_node": first_finder_node,
                "agreeing_nodes": agreeing_nodes,
                "tolerance": tolerance,
                "pulse_subindex": layer_to_pulse_subindex(&req.layer),
                "human_verified": !*anomaly_flagged
            });
            let _ = sqlx::query(
                "UPDATE work_units SET status = $2, committed_json = $3, committed_at = NOW() WHERE work_unit_id = $1",
            )
            .bind(&req.work_unit_id)
            .bind(next_status)
            .bind(&payload)
            .execute(st.store.pool())
            .await;
        }
        QuorumDecision::Disagreed { .. } => {
            let _ = sqlx::query("UPDATE work_units SET status = 'rejected' WHERE work_unit_id = $1")
                .bind(&req.work_unit_id)
                .execute(st.store.pool())
                .await;
        }
        QuorumDecision::Pending { .. } => {}
    }

    (
        StatusCode::OK,
        Json(json!({ "work_unit_id": req.work_unit_id, "decision": decision })),
    )
}

async fn next_verification_card(State(st): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let row = sqlx::query_as::<_, WorkUnitRow>(
        r#"
        SELECT work_unit_id, h3_index, aoi_id, layer, band, granule_ids, patch_url, status, committed_json
        FROM work_units
        WHERE status = 'verifying'
        ORDER BY committed_at ASC
        LIMIT 1
        "#,
    )
    .fetch_optional(st.store.pool())
    .await;

    match row {
        Ok(Some(wu)) => (StatusCode::OK, Json(json!({ "card": wu }))),
        Ok(None) => (StatusCode::OK, Json(json!({ "card": null }))),
        Err(e) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(json!({ "error": e.to_string() })),
        ),
    }
}

async fn submit_verification_vote(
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

async fn planetary_pulse_index(State(st): State<Arc<AppState>>) -> (StatusCode, Json<Value>) {
    let rows = sqlx::query_as::<_, WorkUnitRow>(
        r#"
        SELECT work_unit_id, h3_index, aoi_id, layer, band, granule_ids, patch_url, status, committed_json
        FROM work_units
        WHERE status = 'committed'
        ORDER BY committed_at DESC
        LIMIT 500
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
                *subindices.entry(layer_to_pulse_subindex(&wu.layer)).or_insert(0) += 1;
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

#[tokio::main]
async fn main() -> Result<()> {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| "opennisar_coordinator=info,tower_http=info".into()),
        )
        .init();

    let args = Args::parse();
    let store = PgStore::connect(&args.database_url)
        .await
        .context("Failed to connect to PostgreSQL/PostGIS")?;

    let state = Arc::new(AppState {
        store,
        submissions: Mutex::new(HashMap::new()),
    });

    let cors = CorsLayer::new()
        .allow_origin(Any)
        .allow_methods(Any)
        .allow_headers(Any);

    let app = Router::new()
        .route("/healthz", get(healthz))
        .route("/api/v1/work-units/enqueue", post(enqueue_work_unit))
        .route("/api/v1/work-units/lease", post(lease_work_unit))
        .route("/api/v1/work-units/submit", post(submit_result))
        .route("/api/v1/verify/next", get(next_verification_card))
        .route("/api/v1/verify/vote", post(submit_verification_vote))
        .route("/api/v1/pulse", get(planetary_pulse_index))
        .layer(cors)
        .with_state(state);

    info!(bind = %args.bind, "Starting ONR-COORDINATOR & ONR-PULSE API");
    let listener = tokio::net::TcpListener::bind(args.bind).await?;
    axum::serve(listener, app)
        .with_graceful_shutdown(async {
            let _ = tokio::signal::ctrl_c().await;
        })
        .await?;
    Ok(())
}
