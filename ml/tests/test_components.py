"""Tests for drift detection, evaluation helpers and business rules."""

import numpy as np
import pandas as pd

from ml import business, evaluation, retention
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


# A customer with no warning signs; the tests below change only what they need.
CALM = {"circle": "Kerala", "plan_type": "balanced", "network_issue_score": 0, "call_drop_rate_pct": 1,
        "signal_strength_dbm": -80, "internet_speed_mbps": 25, "complaints_last_90d": 0, "customer_service_calls_90d": 0,
        "recharge_delay_ratio": 0.5, "recharge_frequency_per_month": 1, "days_since_last_recharge": 10,
        "usage_change_pct": 0, "inactive_days_last_30": 0, "recharge_amount_change_pct": 0,
        "recharge_frequency_change_pct": 0, "has_secondary_sim": 0, "tenure_months": 30, "tariff_hike_exposure_pct": 0}


def test_strongest_confirmed_reason_comes_first():
    values = {**CALM, "days_since_last_recharge": 80, "usage_change_pct": -40}
    late_first = retention.recommend(values, {"days_since_last_recharge": 0.9, "usage_change_pct": 0.3}, "High", 300)
    usage_first = retention.recommend(values, {"days_since_last_recharge": 0.3, "usage_change_pct": 0.9}, "High", 300)
    assert [a["based_on"] for a in late_first] == ["Late recharge", "Usage dropping"]
    assert [a["based_on"] for a in usage_first] == ["Usage dropping", "Late recharge"]
    assert "80 days" in late_first[0]["reason"]


# SHAP alone is not enough: a customer with a good network is never offered a network fix.
def test_reason_must_be_confirmed_by_the_customers_values():
    assert retention.recommend(CALM, {"signal_strength_dbm": 0.9}, "High", 300)[0]["based_on"] == retention.NO_REASON


def test_contact_depends_on_risk_level_and_spend():
    values, shap = {**CALM, "days_since_last_recharge": 80}, {"days_since_last_recharge": 0.9}
    contacts = [retention.recommend(values, shap, risk, arpu)[0]
                for risk, arpu in [("High", 900), ("High", 200), ("Medium", 900), ("Low", 900)]]
    assert [c["priority"] for c in contacts] == ["Urgent", "High", "Medium", "Low"]
    assert len({c["contact"] for c in contacts}) == 4


def test_same_offer_is_not_suggested_twice():
    values = {**CALM, "inactive_days_last_30": 10, "usage_change_pct": -30, "days_since_last_recharge": 60}
    shap = {"inactive_days_last_30": 0.9, "usage_change_pct": 0.5, "days_since_last_recharge": 0.3}
    actions = [a["action"] for a in retention.recommend(values, shap, "High", 300)]
    assert sum("bonus data" in a for a in actions) == 1 and len(actions) == 2


def test_network_action_depends_on_the_region():
    values, shap = {**CALM, "call_drop_rate_pct": 8}, {"call_drop_rate_pct": 0.9}
    bad = retention.recommend(values, shap, "High", 300, {"network_status": "worse"})[0]["action"]
    good = retention.recommend(values, shap, "High", 300, {"network_status": "better"})[0]["action"]
    assert bad == "Escalate call drops in Kerala to the network team"
    assert good.startswith("Check this customer's own call drops")


def test_low_risk_without_reason_gets_no_special_action():
    actions = retention.recommend(CALM, {}, "Low", 200)
    assert len(actions) == 1 and actions[0]["priority"] == "Low" and "No special action" in actions[0]["action"]


# A region difference is "clear" only with enough customers; one odd customer must not count.
def test_region_summary_marks_only_clear_differences():
    def block(circle, reasons):
        return pd.DataFrame({"circle": circle, "risk_level": "High", "main_reason": reasons,
                             "first_action": "x", "revenue_at_risk": 1.0})
    customers = pd.concat([block("A", ["Network problems"] * 60 + ["Late recharge"] * 39 + ["Complaints"]),
                           block("B", ["Network problems"] * 100 + ["Late recharge"] * 900)])
    flags = {r["reason"]: r["clear_difference"] for r in retention.region_summary(customers, "A", "High")["reasons"]}
    assert flags == {"Network problems": True, "Late recharge": True, "Complaints": False}
