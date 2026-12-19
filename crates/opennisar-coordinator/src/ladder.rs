#![allow(dead_code)]
//! 5-Stage Verification Ladder (`Flag -> Candidate -> Corroborated -> Confirmed -> Acted On`),
//! non-transferable ladder scoring, and 12-day Cycle Headline Metric.

use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum LadderStage {
    Queued,
    Flagged,
    Candidate,
    Corroborated,
    Confirmed,
    ActedOn,
    Rejected,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ScoutVerdict {
    KillFalsePositive,
    PromoteCandidate,
    Uncertain,
}

/// Evaluate Mixture-of-Scouts (MoA) falsification results:
/// If >= 2 independent Scouts kill a flag as a false positive (ionosphere, RFI, seasonal),
/// reject it cleanly; otherwise if >= 2 promote (or 1 promotes in degraded single-scout mode),
/// advance `Flagged -> Candidate`.
pub fn evaluate_scout_moa(verdicts: &[ScoutVerdict]) -> LadderStage {
    if verdicts.is_empty() {
        return LadderStage::Flagged;
    }
    let kills = verdicts
        .iter()
        .filter(|&&v| v == ScoutVerdict::KillFalsePositive)
        .count();
    let promotes = verdicts
        .iter()
        .filter(|&&v| v == ScoutVerdict::PromoteCandidate)
        .count();
    if kills >= 2 || (kills >= 1 && promotes == 0 && verdicts.len() >= 2) {
        LadderStage::Rejected
    } else if promotes >= 2 || (verdicts.len() == 1 && promotes == 1) {
        LadderStage::Candidate
    } else {
        LadderStage::Flagged
    }
}

/// Evaluate weighted independent human Reader votes (`(confirmed, trust_weight)`).
/// Requires at least 3 independent readers and weighted confirmation >= 65%.
pub fn evaluate_reader_corroboration(votes: &[(bool, f64)]) -> LadderStage {
    if votes.len() < 3 {
        return LadderStage::Candidate;
    }
    let mut yes_w = 0.0f64;
    let mut total_w = 0.0f64;
    for &(confirmed, w) in votes {
        let safe_w = if w.is_finite() {
            w.clamp(0.10, 1.0)
        } else {
            0.10
        };
        total_w += safe_w;
        if confirmed {
            yes_w += safe_w;
        }
    }
    if total_w <= 0.0 {
        return LadderStage::Candidate;
    }
    let ratio = yes_w / total_w;
    if ratio >= 0.65 {
        LadderStage::Corroborated
    } else if ratio <= 0.35 {
        LadderStage::Rejected
    } else {
        LadderStage::Candidate
    }
}

/// Compute the public 12-day Cycle Headline Metric: percentage of mission land area read.
#[inline]
pub fn share_land_read_pct(land_area_km2_read: f64, land_area_km2_total: f64) -> f64 {
    if !land_area_km2_read.is_finite()
        || !land_area_km2_total.is_finite()
        || land_area_km2_total <= 0.0
        || land_area_km2_read <= 0.0
    {
        return 0.0;
    }
    ((land_area_km2_read / land_area_km2_total) * 100.0).clamp(0.0, 100.0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn scout_moa_kills_false_positives_and_promotes_real_candidates() {
        assert_eq!(
            evaluate_scout_moa(&[
                ScoutVerdict::KillFalsePositive,
                ScoutVerdict::KillFalsePositive,
                ScoutVerdict::PromoteCandidate
            ]),
            LadderStage::Rejected
        );
        assert_eq!(
            evaluate_scout_moa(&[
                ScoutVerdict::PromoteCandidate,
                ScoutVerdict::PromoteCandidate,
                ScoutVerdict::Uncertain
            ]),
            LadderStage::Candidate
        );
    }

    #[test]
    fn reader_corroboration_uses_birdie_trust_weights() {
        // Two high-trust readers + one moderate confirm -> Corroborated
        assert_eq!(
            evaluate_reader_corroboration(&[(true, 0.9), (true, 0.85), (false, 0.25)]),
            LadderStage::Corroborated
        );
        // Low-trust noisy voters cannot override high-trust rejections
        assert_eq!(
            evaluate_reader_corroboration(&[(false, 0.95), (false, 0.90), (true, 0.20)]),
            LadderStage::Rejected
        );
    }

    #[test]
    fn headline_metric_is_bounded() {
        assert!((share_land_read_pct(150_000.0, 600_000.0) - 25.0).abs() < 1e-9);
        assert_eq!(share_land_read_pct(f64::NAN, 600_000.0), 0.0);
        assert_eq!(share_land_read_pct(900_000.0, 600_000.0), 100.0);
    }
}
