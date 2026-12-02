"""API tests for prediction, explanation, analytics, model and health endpoints."""

import pytest


def test_live(client):
    assert client.get("/api/health/live").status_code == 200


def test_ready_reports_model_version(client):
    body = client.get("/api/health/ready").json()
    assert body["status"] == "ready" and body["model_version"]


def test_predict_returns_full_result(client, sample_customer):
    response = client.post("/api/predict", json=sample_customer)
    assert response.status_code == 200
    body = response.json()
    assert 0 <= body["churn_probability"] <= 1
    assert body["risk_level"] in {"Low", "Medium", "High"}
    assert body["segment"]
    assert body["revenue_at_risk"] >= 0
    assert body["explanation"]["top_factors"]
    assert "not proven causes" in body["explanation"]["note"]
    assert body["recommendations"]
    assert body["customer_id"] == "TEST-1"


def test_prediction_is_consistent(client, sample_customer):
    first = client.post("/api/predict", json=sample_customer).json()
    second = client.post("/api/predict", json=sample_customer).json()
    assert first["churn_probability"] == second["churn_probability"]
    assert first["explanation"]["top_factors"] == second["explanation"]["top_factors"]


def test_risky_customer_scores_higher(client, sample_customer):
    risky = {**sample_customer, "days_since_last_recharge": 70, "inactive_days_last_30": 22, "usage_change_pct": -60,
             "recharge_amount_change_pct": -40, "call_drop_rate_pct": 8, "complaints_last_90d": 3,
             "has_secondary_sim": 1, "days_since_last_usage": 15, "tenure_months": 3}
    safe = client.post("/api/predict", json=sample_customer).json()
    high = client.post("/api/predict", json=risky).json()
    assert high["churn_probability"] > safe["churn_probability"]
    assert high["risk_level"] == "High"
    assert high["explanation"]["increasing"]


def test_revenue_at_risk_follows_formula(client, sample_customer):
    body = client.post("/api/predict", json=sample_customer).json()
    expected = sample_customer["arpu"] * 12 * body["churn_probability"]
    assert body["revenue_at_risk"] == pytest.approx(expected, rel=1e-3)


def test_missing_network_readings_are_allowed(client, sample_customer):
    customer = {**sample_customer, "signal_strength_dbm": None, "internet_speed_mbps": None, "complaints_last_90d": None}
    assert client.post("/api/predict", json=customer).status_code == 200


@pytest.mark.parametrize("change", [
    {"operator": "FakeTel"},
    {"plan_type": "unlimited"},
    {"call_drop_rate_pct": 150},
    {"inactive_days_last_30": 31},
    {"has_secondary_sim": 2},
    {"arpu": "lots"},
])
def test_invalid_input_is_rejected(client, sample_customer, change):
    assert client.post("/api/predict", json={**sample_customer, **change}).status_code == 422


def test_missing_field_is_rejected(client, sample_customer):
    sample_customer.pop("circle")
    assert client.post("/api/predict", json=sample_customer).status_code == 422


def test_explain_existing_customer(client):
    customer_id = client.get("/api/customers?risk=High&limit=1").json()["customers"][0]["customer_id"]
    body = client.get(f"/api/explain/{customer_id}").json()
    assert body["customer"]["customer_id"] == customer_id
    assert body["risk_level"] == "High"
    assert "actual_outcome" in body and body["recommendations"]


def test_explain_unknown_customer_is_404(client):
    assert client.get("/api/explain/DOES-NOT-EXIST").status_code == 404


def test_customer_list_filters_by_risk(client):
    body = client.get("/api/customers?risk=High&limit=10").json()
    assert body["total"] > 0
    assert all(c["risk_level"] == "High" for c in body["customers"])
    values = [c["revenue_at_risk"] for c in body["customers"]]
    assert values == sorted(values, reverse=True)


def test_options(client):
    body = client.get("/api/options").json()
    assert "Jio" in body["operators"] and len(body["circles"]) == 22 and "budget" in body["plan_types"]


@pytest.mark.parametrize("path,key", [
    ("/api/analytics/overview", "total_customers"),
    ("/api/analytics/circles", "states"),
    ("/api/analytics/segments", "profiles"),
    ("/api/analytics/revenue-risk", "top_customers"),
    ("/api/analytics/behaviour", "network"),
    ("/api/analytics/tariff-impact", "drift"),
    ("/api/analytics/retention", "reasons"),
])
def test_analytics_endpoints(client, path, key):
    response = client.get(path)
    assert response.status_code == 200 and key in response.json()


def test_analytics_numbers_are_consistent(client):
    overview = client.get("/api/analytics/overview").json()
    assert sum(overview["risk_distribution"].values()) == overview["total_customers"]
    operators = client.get("/api/analytics/operators").json()
    assert sum(o["customers"] for o in operators) == overview["total_customers"]


def test_model_info(client):
    body = client.get("/api/model-info").json()
    assert body["model_version"]
    assert body["dataset"]["simulated"] is True
    assert body["quality_gate"]["passed"] is True
    assert body["thresholds"]["medium"] < body["thresholds"]["high"]


def test_model_metrics_compare_three_algorithms(client):
    body = client.get("/api/model-metrics").json()
    assert {c["model"] for c in body["comparison"]} == {"logistic_regression", "random_forest", "xgboost"}
    assert body["feature_importance"] and body["test_curves"]["roc"]


def test_model_history(client):
    events = client.get("/api/model-history").json()["events"]
    assert any(e["event"] == "promotion_decision" for e in events)


def test_metrics_endpoint(client, sample_customer):
    client.post("/api/predict", json=sample_customer)
    text = client.get("/metrics").text
    for name in ("churn_predictions_total", "http_requests_total", "churn_model_info", "churn_model_training_metric"):
        assert name in text
    assert 'route="/api/predict"' in text


# ---------- region filter and retention reasons ----------

def test_customers_can_be_filtered_by_region_and_reason(client):
    body = client.get("/api/customers", params={"circle": "Jammu & Kashmir", "reason": "Network problems", "limit": 20}).json()
    assert body["total"] > 0
    assert all(c["circle"] == "Jammu & Kashmir" and c["main_reason"] == "Network problems" for c in body["customers"])


def test_region_retention_compares_with_rest_of_india(client):
    body = client.get("/api/analytics/retention", params={"circle": "Kerala", "risk": "High"}).json()
    assert sum(r["customers"] for r in body["reasons"]) == body["customers"] > 0
    assert body["network"]["network_status"] in ("worse", "average", "better")
    assert client.get("/api/analytics/retention", params={"circle": "Atlantis"}).status_code == 404


# The list and the detail page must agree, and high-risk customers must not all get the same advice.
def test_first_action_matches_detail_and_varies(client):
    customers = client.get("/api/customers?risk=High&limit=50").json()["customers"]
    detail = client.get(f"/api/explain/{customers[0]['customer_id']}").json()["recommendations"][0]
    assert detail["action"] == customers[0]["first_action"] and detail["reason"] == customers[0]["evidence"]
    assert detail["contact"]
    assert len({c["first_action"] for c in customers}) >= 5
