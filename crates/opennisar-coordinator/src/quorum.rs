//! 3-Node Quorum Consensus Engine for OpenNISAR (`ONR-NODE` -> `ONR-PULSE`).
//!
//! Each H3 Work Unit is dispatched to 3 independent contributor nodes.
//! Only when >= 2 independent nodes agree within tight physical tolerances
//! (`±1.5 mm` displacement, `±1.0 dB` backscatter, `±0.08` coherence, `±0.10 m` offsets,
//! `±0.03 m3/m3` soil moisture) does the result promote for visual verification / Planetary Pulse.

use serde::{Deserialize, Serialize};
use std::collections::HashSet;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct NodeSubmission {
    pub node_id: String,
    pub guild: Option<String>,
    pub layer: String,
    pub metric_value: f64,
    pub anomaly_flagged: bool,
    pub valid_share: f64,
    pub submitted_at_unix: i64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub enum QuorumDecision {
    Pending {
        distinct_nodes: usize,
        required: usize,
    },
    Agreed {
        consensus_value: f64,
        anomaly_flagged: bool,
        first_finder_node: String,
        agreeing_nodes: Vec<String>,
        tolerance: f64,
    },
    Disagreed {
        distinct_nodes: usize,
        spread: f64,
        tolerance: f64,
    },
}

pub fn tolerance_for_layer(layer: &str) -> f64 {
    match layer {
        "displacement" => 1.5,   // ±1.5 mm
        "backscatter" => 1.0,    // ±1.0 dB
        "coherence" => 0.08,     // ±0.08 coherence
        "offsets" => 0.10,       // ±0.10 m
        "soil_moisture" => 0.03, // ±0.03 m3/m3
        _ => 1.0,
    }
}

/// Evaluate all submissions for a Work Unit and determine 2-of-3 physical consensus.
/// Deduplicates by `node_id` so one node cannot vote twice.
pub fn evaluate_quorum(
    submissions: &[NodeSubmission],
    quorum_required: usize,
    quorum_target: usize,
) -> QuorumDecision {
    let mut seen = HashSet::new();
    let mut unique: Vec<&NodeSubmission> = Vec::new();
    for s in submissions {
        if s.metric_value.is_finite() && seen.insert(s.node_id.clone()) {
            unique.push(s);
        }
    }
    if unique.len() < quorum_required {
        return QuorumDecision::Pending {
            distinct_nodes: unique.len(),
            required: quorum_required,
        };
    }

    let tol = tolerance_for_layer(&unique[0].layer);

    // Find largest cluster of nodes within `tol` of each other
    let mut best_cluster: Vec<&NodeSubmission> = Vec::new();
    for anchor in &unique {
        let cluster: Vec<&NodeSubmission> = unique
            .iter()
            .copied()
            .filter(|cand| (cand.metric_value - anchor.metric_value).abs() <= tol)
            .collect();
        if cluster.len() > best_cluster.len() {
            best_cluster = cluster;
        }
    }

    if best_cluster.len() >= quorum_required {
        best_cluster.sort_by_key(|s| s.submitted_at_unix);
        let first_finder_node = best_cluster[0].node_id.clone();
        let consensus_value =
            best_cluster.iter().map(|s| s.metric_value).sum::<f64>() / best_cluster.len() as f64;
        let anomaly_votes = best_cluster.iter().filter(|s| s.anomaly_flagged).count();
        let anomaly_flagged = anomaly_votes * 2 >= best_cluster.len();
        let agreeing_nodes = best_cluster.iter().map(|s| s.node_id.clone()).collect();
        return QuorumDecision::Agreed {
            consensus_value,
            anomaly_flagged,
            first_finder_node,
            agreeing_nodes,
            tolerance: tol,
        };
    }

    if unique.len() >= quorum_target {
        let min_v = unique
            .iter()
            .map(|s| s.metric_value)
            .fold(f64::INFINITY, f64::min);
        let max_v = unique
            .iter()
            .map(|s| s.metric_value)
            .fold(f64::NEG_INFINITY, f64::max);
        QuorumDecision::Disagreed {
            distinct_nodes: unique.len(),
            spread: max_v - min_v,
            tolerance: tol,
        }
    } else {
        QuorumDecision::Pending {
            distinct_nodes: unique.len(),
            required: quorum_required,
        }
    }
}

/// Map an OpenNISAR scientific layer to its Planetary Pulse sub-index.
pub fn layer_to_pulse_subindex(layer: &str) -> &'static str {
    match layer {
        "displacement" | "offsets" => "geohazard_crust",
        "backscatter" | "soil_moisture" => "cryosphere_water",
        "coherence" => "humanity_infrastructure",
        _ => "biosphere_canopy",
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn mk(node: &str, val: f64, anom: bool, ts: i64) -> NodeSubmission {
        NodeSubmission {
            node_id: node.into(),
            guild: Some("himalayan-watch".into()),
            layer: "displacement".into(),
            metric_value: val,
            anomaly_flagged: anom,
            valid_share: 0.88,
            submitted_at_unix: ts,
        }
    }

    #[test]
    fn two_of_three_agreement_commits_and_credits_earliest_first_finder() {
        // Node A (ts=100) and Node C (ts=120) agree within ±1.5 mm; Node B is rogue outlier
        let subs = vec![
            mk("node_b", 45.0, false, 90),
            mk("node_c", -22.4, true, 120),
            mk("node_a", -23.0, true, 100),
        ];
        match evaluate_quorum(&subs, 2, 3) {
            QuorumDecision::Agreed {
                consensus_value,
                anomaly_flagged,
                first_finder_node,
                agreeing_nodes,
                ..
            } => {
                assert_eq!(first_finder_node, "node_a");
                assert_eq!(agreeing_nodes.len(), 2);
                assert!(anomaly_flagged);
                assert!((consensus_value - (-22.7)).abs() < 1e-6);
            }
            other => panic!("expected Agreed, got {other:?}"),
        }
    }

    #[test]
    fn duplicate_node_cannot_self_quorum_and_three_way_disagreement_rejects() {
        let dup = vec![mk("node_a", -20.0, true, 10), mk("node_a", -20.0, true, 20)];
        assert!(matches!(
            evaluate_quorum(&dup, 2, 3),
            QuorumDecision::Pending { distinct_nodes: 1, required: 2 }
        ));

        let bad = vec![
            mk("node_a", -20.0, true, 10),
            mk("node_b", 0.0, false, 20),
            mk("node_c", 25.0, true, 30),
        ];
        assert!(matches!(
            evaluate_quorum(&bad, 2, 3),
            QuorumDecision::Disagreed { distinct_nodes: 3, .. }
        ));
    }
}
