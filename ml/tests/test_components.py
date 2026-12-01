"""Tests for drift detection, evaluation helpers and business rules."""

import numpy as np

from ml import business, evaluation
from ml.monitoring import drift


def test_drift_same_data_is_stable(small_dataset):
    reference = drift.build_reference_profile(small_dataset)
    report = drift.compare(reference, small_dataset)
    assert report["overall_status"] == "stable"
    assert report["max_psi"] < 0.01


def test_drift_detects_tariff_shift(small_dataset, small_tariff_dataset):
    reference = drift.build_reference_profile(small_dataset)
    report = drift.compare(reference, small_tariff_dataset)
    assert report["overall_status"] == "significant"
    assert report["features"][0]["feature"] == "tariff_hike_exposure_pct"


def test_drift_needs_enough_rows(small_dataset):
    reference = drift.build_reference_profile(small_dataset)
    report = drift.compare(reference, small_dataset.head(10))
    assert report["enough_data"] is False


def test_psi_status_bands():
    assert drift.status(0.05) == "stable"
    assert drift.status(0.15) == "moderate"
    assert drift.status(0.4) == "significant"


def test_risk_thresholds_are_ordered_and_meet_targets():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 2000)
    probabilities = np.clip(0.3 * y + rng.uniform(0, 0.7, 2000), 0, 1)
    t = evaluation.risk_thresholds(y, probabilities)
    assert t["medium"] < t["high"]
    flagged = probabilities >= t["medium"]
    assert (flagged & (y == 1)).sum() / (y == 1).sum() >= evaluation.MEDIUM_RISK_RECALL_TARGET
    assert evaluation.risk_level(t["high"], t) == "High"
    assert evaluation.risk_level(t["medium"], t) == "Medium"
    assert evaluation.risk_level(0.0, t) == "Low"


def test_metrics_include_pr_auc_and_confusion():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.1, 0.6, 0.4, 0.9])
    m = evaluation.compute_metrics(y, p, 0.5)
    assert m["confusion_matrix"] == {"tn": 1, "fp": 1, "fn": 1, "tp": 1}
    assert 0 < m["pr_auc"] <= 1


def test_revenue_at_risk_formula():
    assert business.revenue_at_risk(300, 0.5, 12) == 1800.0
    assert business.revenue_at_risk(None, 0.5) == 0.0


def test_recommendations_follow_risk_factors():
    values = {"network_issue_score": 2.5, "call_drop_rate_pct": 6, "complaints_last_90d": 0,
              "recharge_delay_ratio": 0.5, "days_since_last_recharge": 10, "usage_change_pct": 0,
              "activity_ratio": 1.0, "recharge_amount_change_pct": 0, "has_secondary_sim": 0}
    factors = [{"feature": "network_issue_score", "contribution": 0.8}]
    actions = business.recommend(values, factors, "Medium", 300)
    assert actions[0]["action"] == "Network complaint follow-up"
    urgent = business.recommend(values, factors, "High", 900)
    assert urgent[0]["priority"] == "Urgent"


def test_low_risk_without_factors_gets_no_special_action():
    values = {"network_issue_score": 0, "call_drop_rate_pct": 1, "complaints_last_90d": 0,
              "recharge_delay_ratio": 0.5, "days_since_last_recharge": 5, "usage_change_pct": 5,
              "activity_ratio": 1.0, "recharge_amount_change_pct": 0, "has_secondary_sim": 0}
    actions = business.recommend(values, [], "Low", 200)
    assert len(actions) == 1 and actions[0]["priority"] == "Low"


# A late AND long-overdue customer gets the specific reminder-with-offer, not also the plain reminder.
def test_plain_reminder_is_dropped_when_offer_reminder_is_given():
    values = {"network_issue_score": 0, "call_drop_rate_pct": 1, "complaints_last_90d": 0,
              "recharge_delay_ratio": 3.0, "days_since_last_recharge": 80, "usage_change_pct": 0,
              "activity_ratio": 1.0, "recharge_amount_change_pct": 0, "has_secondary_sim": 0}
    actions = [a["action"] for a in business.recommend(values, [], "High", 300)]
    assert "Send a recharge reminder with a suitable plan offer" in actions
    assert "Send a recharge reminder" not in actions
