"""API tests. They run in CI on every push, before any Docker image is built."""


# The liveness probe must always answer.
def test_live(client):
    response = client.get("/api/health/live")
    assert response.status_code == 200


# The readiness probe must report ready once the model is loaded.
def test_ready(client):
    response = client.get("/api/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


# A valid customer gets a probability between 0 and 1 and a valid risk label.
def test_predict_valid_customer(client, sample_customer):
    response = client.post("/api/predict", json=sample_customer)
    assert response.status_code == 200
    body = response.json()
    assert 0 <= body["churn_probability"] <= 1
    assert body["risk_level"] in {"Low", "Medium", "High"}
    assert body["model_version"]


# A clearly risky customer should score higher than a clearly safe one.
# This is a basic sanity check that the model learned sensible patterns.
def test_risky_customer_scores_higher(client, sample_customer):
    safe = {**sample_customer, "days_since_last_recharge": 2, "inactive_days_last_30": 0,
            "call_drop_rate_pct": 0.5, "usage_change_pct": 20, "tenure_months": 80}
    risky = {**sample_customer, "days_since_last_recharge": 85, "inactive_days_last_30": 28,
             "call_drop_rate_pct": 9, "usage_change_pct": -60, "tenure_months": 2}
    safe_score = client.post("/api/predict", json=safe).json()["churn_probability"]
    risky_score = client.post("/api/predict", json=risky).json()["churn_probability"]
    assert risky_score > safe_score


# Unknown operator is rejected with 422 instead of giving a misleading prediction.
def test_predict_unknown_operator(client, sample_customer):
    response = client.post("/api/predict", json={**sample_customer, "operator": "FakeTel"})
    assert response.status_code == 422


# Out-of-range values are rejected by Pydantic validation.
def test_predict_out_of_range_value(client, sample_customer):
    response = client.post("/api/predict", json={**sample_customer, "call_drop_rate_pct": 150})
    assert response.status_code == 422


# Missing fields are rejected.
def test_predict_missing_field(client, sample_customer):
    sample_customer.pop("circle")
    response = client.post("/api/predict", json=sample_customer)
    assert response.status_code == 422


# model-info reports the version and marks the dataset as simulated.
def test_model_info(client):
    response = client.get("/api/model-info")
    assert response.status_code == 200
    body = response.json()
    assert body["model_version"]
    assert body["dataset"]["simulated"] is True


# options returns the dropdown values for the frontend.
def test_options(client):
    body = client.get("/api/options").json()
    assert "Jio" in body["operators"]
    assert len(body["circles"]) == 22


# /metrics exposes our custom Prometheus metrics.
def test_metrics_endpoint(client, sample_customer):
    client.post("/api/predict", json=sample_customer)
    text = client.get("/metrics").text
    assert "churn_predictions_total" in text
    assert "http_requests_total" in text
    assert "churn_model_info" in text
