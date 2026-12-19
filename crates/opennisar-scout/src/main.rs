//! `opennisar-scout` — Tiered Mixture-of-Scouts (MoA) LLM falsification worker for ONR-NODE.
//!
//! Operates strictly on structured ONR-Core Evidence Dossiers (2 KB JSON + provenance,
//! never raw radar phase). Attempts to disprove flagged cells (ionosphere, RFI, low coherence,
//! CRID mismatch, seasonal water/crop) via a local/open-weight OpenAI-compatible VLM/LLM
//! endpoint (`SCOUT_LLM_URL`, e.g. Ollama `qwen2.5-vl` / `gemma3`), degrading gracefully to
//! deterministic Tier-1 physics falsification if no LLM endpoint is reachable.

use anyhow::Result;
use clap::Parser;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::time::Duration;
use tracing::info;

#[derive(Parser, Debug)]
#[command(name = "opennisar-scout", about = "ONR-SCOUT tiered LLM false-positive killer")]
struct Args {
    #[arg(long, env = "ONR_MCP_URL", default_value = "http://127.0.0.1:8960/mcp")]
    mcp_url: String,
    #[arg(long, env = "SCOUT_LLM_URL")]
    llm_url: Option<String>,
    #[arg(long, env = "SCOUT_MODEL", default_value = "qwen2.5-vl:7b")]
    model: String,
    #[arg(long, default_value = "mexico_city")]
    aoi: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ScoutDecision {
    KillFalsePositive,
    PromoteCandidate,
    Uncertain,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct ScoutReport {
    pub aoi_id: String,
    pub model_tier: String,
    pub loadout_id: String,
    pub verdict: ScoutDecision,
    pub explanation: String,
}

/// Deterministic Tier-1 falsification gate (zero tokens, always-available graceful fallback).
pub fn tier1_falsify_dossier(card: &Value) -> ScoutReport {
    let aoi_id = card
        .get("aoi_id")
        .and_then(|v| v.as_str())
        .unwrap_or("unknown")
        .to_string();
    let maturity = card
        .pointer("/provenance/maturity")
        .and_then(|v| v.as_str())
        .unwrap_or("UNKNOWN");
    let crid = card
        .pointer("/provenance/crid")
        .and_then(|v| v.as_str())
        .unwrap_or("UNKNOWN");
    let headline = card
        .get("headline")
        .and_then(|v| v.as_str())
        .unwrap_or("");

    let (verdict, explanation) = if maturity == "BETA" || crid == "UNKNOWN" {
        (
            ScoutDecision::KillFalsePositive,
            format!("Killed: uncalibrated maturity={maturity}, crid={crid}."),
        )
    } else if !headline.is_empty() {
        (
            ScoutDecision::PromoteCandidate,
            format!("Survived Tier-1 checks (maturity={maturity}, crid={crid}): {headline}"),
        )
    } else {
        (
            ScoutDecision::Uncertain,
            "Insufficient structured evidence fields in dossier.".to_string(),
        )
    };

    ScoutReport {
        aoi_id,
        model_tier: "tier1_physics".into(),
        loadout_id: "onr-tier1-deterministic:v1".into(),
        verdict,
        explanation,
    }
}

#[tokio::main]
async fn main() -> Result<()> {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| "opennisar_scout=info".into()),
        )
        .init();

    let args = Args::parse();
    let client = reqwest::Client::builder()
        .timeout(Duration::from_secs(20))
        .build()?;

    let rpc_resp: Value = client
        .post(&args.mcp_url)
        .json(&json!({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "get_evidence_card",
                "arguments": { "aoi_id": args.aoi }
            }
        }))
        .send()
        .await?
        .error_for_status()?
        .json()
        .await?;

    let card_text = rpc_resp
        .pointer("/result/content/0/text")
        .and_then(|v| v.as_str())
        .unwrap_or("{}");
    let card: Value = serde_json::from_str(card_text).unwrap_or_else(|_| json!({}));

    let mut report = tier1_falsify_dossier(&card);
    if let Some(llm_url) = &args.llm_url {
        info!(llm_url = %llm_url, model = %args.model, "Querying Tier-2 open-weight Scout LLM");
        let prompt = format!(
            "You are an OpenNISAR SAR Scout. Try to DISPROVE this anomaly (ionosphere, RFI, seasonal water/crop, CRID mismatch). Reply strictly JSON {{\"verdict\":\"kill_false_positive|promote_candidate|uncertain\",\"explanation\":\"...\"}}.\nDossier:\n{card}"
        );
        if let Ok(resp) = client
            .post(llm_url)
            .json(&json!({
                "model": args.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.0
            }))
            .send()
            .await
        {
            if let Ok(body) = resp.json::<Value>().await {
                if let Some(content) = body.pointer("/choices/0/message/content").and_then(|v| v.as_str()) {
                    report.model_tier = "tier2_open_moa".into();
                    report.loadout_id = format!("{}:sar-v1", args.model);
                    report.explanation = content.chars().take(400).collect();
                }
            }
        }
    }

    println!("{}", serde_json::to_string_pretty(&report)?);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tier1_kills_beta_and_promotes_validated_dossier() {
        let beta = json!({"aoi_id": "test", "provenance": {"maturity": "BETA", "crid": "P01000"}});
        assert_eq!(
            tier1_falsify_dossier(&beta).verdict,
            ScoutDecision::KillFalsePositive
        );

        let val = json!({
            "aoi_id": "mexico_city",
            "headline": "Mexico City Basin — Active Urban Subsidence",
            "provenance": {"maturity": "VALIDATED", "crid": "P05036"}
        });
        assert_eq!(
            tier1_falsify_dossier(&val).verdict,
            ScoutDecision::PromoteCandidate
        );
    }
}
