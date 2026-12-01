"""Bulk CSV prediction, drift and labelled-outcome monitoring tests."""

from app.core.config import settings
from conftest import csv_bytes


def upload(client, path, content, name="customers.csv"):
    return client.post(path, files={"file": (name, content, "text/csv")})


def test_bulk_prediction_json(client):
    response = upload(client, "/api/predict/bulk", csv_bytes(200, seed=21))
    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["rows"] == len(body["rows"]) > 190
    row = body["rows"][0]
    for key in ("customer_id", "churn_probability", "risk_level", "segment", "revenue_at_risk",
                "top_risk_factors", "recommended_action"):
        assert key in row


def test_bulk_prediction_csv_download(client):
    response = upload(client, "/api/predict/bulk?output=csv", csv_bytes(50, seed=22))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert response.text.splitlines()[0].startswith("customer_id,churn_probability,risk_level")


def test_bulk_matches_single_prediction(client, sample_customer):
    header = ",".join(k for k in sample_customer)
    values = ",".join("" if v is None else str(v) for v in sample_customer.values())
    bulk = upload(client, "/api/predict/bulk", f"{header}\n{values}\n".encode()).json()["rows"][0]
    single = client.post("/api/predict", json=sample_customer).json()
    assert bulk["churn_probability"] == single["churn_probability"]
    assert bulk["risk_level"] == single["risk_level"]


def test_bulk_rejects_wrong_file_type(client):
    assert upload(client, "/api/predict/bulk", b"a,b\n1,2\n", name="data.txt").status_code == 415


def test_bulk_rejects_missing_columns(client):
    response = upload(client, "/api/predict/bulk", b"operator,circle\nJio,Kerala\n")
    assert response.status_code == 422 and "Missing columns" in response.json()["detail"]


def test_bulk_rejects_empty_file(client):
    assert upload(client, "/api/predict/bulk", b"").status_code == 422


def test_bulk_rejects_unknown_category(client):
    content = csv_bytes(20, seed=23).decode().replace("Jio", "FakeTel").encode()
    response = upload(client, "/api/predict/bulk", content)
    assert response.status_code == 422 and "FakeTel" in response.json()["detail"]


def test_bulk_rejects_too_many_rows(client, monkeypatch):
    monkeypatch.setattr(settings, "max_bulk_rows", 10)
    assert upload(client, "/api/predict/bulk", csv_bytes(30, seed=24)).status_code == 413


# Scoring the SAME customer many times (e.g. a load test) must not fill the drift
# window with copies; only distinct customers count.
def test_drift_window_ignores_repeated_customer(client, sample_customer):
    service = client.app.state.service
    repeated = {**sample_customer, "arpu": 337.77}       # a value no other test uses
    before = len(service._window)
    for _ in range(30):
        assert client.post("/api/predict", json=repeated).status_code == 200
    assert len(service._window) == min(before + 1, service._window_size)
    assert len(service._window) == len(service._window_keys)


# Normal, varied customers from the training population must NOT look like drift.
def test_live_drift_stable_for_normal_customers(client):
    service = client.app.state.service
    service._window.clear()
    service._window_keys.clear()
    upload(client, "/api/predict/bulk", csv_bytes(1200, seed=27))
    body = client.get("/api/drift").json()
    assert body["enough_data"] is True
    assert body["overall_status"] == "stable", body["features"][:3]


def test_live_drift_detects_tariff_hike_data(client):
    upload(client, "/api/predict/bulk", csv_bytes(1200, seed=25, scenario="tariff_hike"))
    body = client.get("/api/drift").json()
    assert body["enough_data"] is True
    assert body["overall_status"] == "significant"
    assert "tariff_hike_exposure_pct" in body["drifted_features"]
    assert "does not prove" in body["note"]
    assert "churn_drift_max_psi" in client.get("/metrics").text


def test_drift_check_on_uploaded_file(client):
    body = upload(client, "/api/drift/check", csv_bytes(500, seed=26)).json()
    assert body["source"] == "uploaded file" and body["overall_status"] in {"stable", "moderate"}


def test_outcome_monitoring(client):
    body = upload(client, "/api/monitoring/outcomes", csv_bytes(800, seed=27, with_target=True)).json()
    assert set(body["current"]) >= {"roc_auc", "pr_auc", "recall", "precision"}
    assert "degraded" in body
    assert client.get("/api/monitoring/performance").json()["rows"] == body["rows"]
    assert 'churn_model_live_metric{metric="pr_auc"}' in client.get("/metrics").text


def test_outcomes_require_label_column(client):
    assert upload(client, "/api/monitoring/outcomes", csv_bytes(50, seed=28)).status_code == 422
