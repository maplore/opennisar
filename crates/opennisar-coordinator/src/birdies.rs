#![allow(dead_code)]
//! Blind Birdie injection & domain trust-weight calibration for ONR-COORDINATOR.
//!
//! Inspired by SETI@home's ~3,000 blind injected signals: every Node, Scout, and Reader
//! queue mixes known historical/synthetic Birdies to measure sensitivity, score agent
//! loadouts identically to humans, and detect model drift on upgrades.

use serde::{Deserialize, Serialize};

pub const MIN_TRUST_WEIGHT: f64 = 0.10;
pub const MAX_TRUST_WEIGHT: f64 = 1.00;
pub const DEFAULT_TRUST_WEIGHT: f64 = 0.50;

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct BirdieOutcome {
    pub correct: bool,
    pub previous_weight: f64,
    pub new_weight: f64,
    pub birdie_correct: u32,
    pub birdie_total: u32,
}

/// Update an actor's (human reader, node, or LLM scout loadout) domain trust weight
/// using a Laplace-smoothed Bayesian accuracy estimator bounded to `[0.10, 1.00]`.
pub fn update_birdie_trust_weight(
    birdie_correct: u32,
    birdie_total: u32,
    predicted_anomaly: bool,
    expected_anomaly: bool,
) -> BirdieOutcome {
    let prev = smoothed_trust(birdie_correct, birdie_total);
    let correct = predicted_anomaly == expected_anomaly;
    let new_correct = birdie_correct.saturating_add(u32::from(correct));
    let new_total = birdie_total.saturating_add(1);
    let new_weight = smoothed_trust(new_correct, new_total);
    BirdieOutcome {
        correct,
        previous_weight: prev,
        new_weight,
        birdie_correct: new_correct,
        birdie_total: new_total,
    }
}

/// Laplace-smoothed accuracy `(correct + 2) / (total + 4)` clamped to `[0.10, 1.00]`.
/// Starts at `0.50` for new actors and converges smoothly toward true Birdie accuracy.
#[inline]
pub fn smoothed_trust(correct: u32, total: u32) -> f64 {
    let c = correct.min(total) as f64;
    let t = total as f64;
    ((c + 2.0) / (t + 4.0)).clamp(MIN_TRUST_WEIGHT, MAX_TRUST_WEIGHT)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn trust_weight_rewards_accuracy_and_penalizes_false_alarms() {
        assert!((smoothed_trust(0, 0) - DEFAULT_TRUST_WEIGHT).abs() < 1e-9);
        let good = update_birdie_trust_weight(8, 10, true, true);
        assert!(good.correct);
        assert!(good.new_weight > good.previous_weight);
        assert!(good.new_weight <= MAX_TRUST_WEIGHT);

        let bad = update_birdie_trust_weight(0, 10, true, false);
        assert!(!bad.correct);
        assert!(bad.new_weight < bad.previous_weight);
        assert!(bad.new_weight >= MIN_TRUST_WEIGHT);
    }
}
