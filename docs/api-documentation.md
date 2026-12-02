# API Documentation

Base URL: `/api` (through the frontend's Nginx, or `http://localhost:8000/api` directly).
Interactive Swagger documentation: **`/docs`** on the backend (e.g. http://localhost:8000/docs).

All responses are JSON unless stated. Errors use FastAPI's format `{"detail": ...}`:

| Status | Meaning |
|---|---|
| 200 | OK |
| 404 | Customer not found |
| 413 | Upload too large (over 10 MB or 25,000 rows) |
| 415 | Upload is not a `.csv` file |
| 422 | Invalid input (wrong type, out of range, unknown operator/circle/plan, missing columns) |
| 503 | Model not loaded yet (also returned by the readiness probe) |

## Health

| Method | Path | Description |
|---|---|---|
| GET | `/api/health/live` | Liveness: the process is running |
| GET | `/api/health/ready` | Readiness: the model is loaded. Returns `model_version` |

## Prediction

### POST `/api/predict`

Body: one customer. All fields from the [dataset documentation](dataset-documentation.md) inputs.
`customer_id`, `signal_strength_dbm`, `internet_speed_mbps` and `complaints_last_90d` may be `null`.

```json
{
  "customer_id": "DEMO-1", "operator": "Jio", "circle": "Kerala", "plan_type": "balanced",
  "tenure_months": 24, "arpu": 340, "avg_recharge_amount": 349, "recharge_frequency_per_month": 1,
  "days_since_last_recharge": 20, "recharge_amount_change_pct": 0, "recharge_frequency_change_pct": 0,
  "data_usage_gb_per_month": 12, "call_minutes_per_month": 450, "sms_per_month": 25, "usage_change_pct": 0,
  "days_since_last_usage": 1, "call_drop_rate_pct": 1.5, "signal_strength_dbm": -85, "internet_speed_mbps": 18,
  "complaints_last_90d": 0, "customer_service_calls_90d": 1, "inactive_days_last_30": 2,
  "has_secondary_sim": 0, "tariff_hike_exposure_pct": 0
}
```

Response (actual output of model `2.0.0-local` for the body above, lists shortened):

```json
{
  "customer_id": "DEMO-1",
  "churn_probability": 0.0729,
  "risk_level": "Low",
  "predicted_churn": false,
  "segment": "Heavy data users",
  "revenue_at_risk": 297.61,
  "explanation": {
    "output_space": "log-odds",
    "top_factors": [{"feature": "days_since_last_recharge", "value": 20, "contribution": -0.1719, "effect": "decreases risk"}],
    "increasing": [...], "decreasing": [...],
    "note": "Contributions show how each feature moved THIS prediction according to the model. They explain the model's reasoning, not proven causes of churn."
  },
  "recommendations": [{"action": "No special action. Keep regular engagement.",
                       "reason": "No single factor stands out for this customer.", "priority": "Low",
                       "contact": "No contact needed", "based_on": "No single clear reason"}],
  "model_version": "2.0.0-local"
}
```

### POST `/api/predict/bulk`

`multipart/form-data` with a `file` field (CSV with the input columns, optional `customer_id`).

- `?output=json` (default): `{"summary": {...}, "rows": [...], "model_version": ...}`
- `?output=csv`: a downloadable `churn_predictions.csv`

Each row contains `customer_id, churn_probability, risk_level, predicted_churn, segment,
revenue_at_risk, top_risk_factors, recommended_action`. Limits: 10 MB and 25,000 rows. The file
is processed in memory and never written to disk. Uploaded customers also feed the live drift window (exact repeats of a customer already in it are skipped).

### GET `/api/options`
Valid `operators`, `circles` and `plan_types` (taken from the trained model).

## Customers (scored customer base)

| Method | Path | Description |
|---|---|---|
| GET | `/api/customers?risk=High&operator=Jio&circle=Kerala&reason=Late%20recharge&limit=25&offset=0` | Customers sorted by revenue at risk, with main reason, first action and evidence (all filters optional) |
| GET | `/api/customers/{customer_id}` | Input features + actual (simulated) outcome |
| GET | `/api/explain/{customer_id}` | Prediction + SHAP explanation + recommendations for that customer |

## Analytics (pre-computed at training time from the scored base)

| Method | Path | Contents |
|---|---|---|
| GET | `/api/analytics/overview` | KPIs, risk distribution, probability histogram, activity status, operators |
| GET | `/api/analytics/operators` | Per operator: customers, churn rate, avg probability, high risk, revenue at risk |
| GET | `/api/analytics/circles` | Circle-wise and state-wise churn |
| GET | `/api/analytics/retention?circle=Kerala&risk=High` | Main reasons and typical first actions for a region and risk level, compared with the rest of India (unknown circle → 404) |
| GET | `/api/analytics/segments` | K-Means profiles, chosen k and silhouette scores |
| GET | `/api/analytics/revenue-risk` | Formula, total, by risk/operator/segment, top 25 customers |
| GET | `/api/analytics/behaviour` | Churn by recharge, usage, network and complaint ranges, plus plan types |
| GET | `/api/analytics/tariff-impact` | Normal period vs tariff hike, with drift summary |

## Model

| Method | Path | Contents |
|---|---|---|
| GET | `/api/model-info` | Version, algorithm, dataset fingerprint, thresholds, test metrics, quality gate |
| GET | `/api/model-metrics` | Validation and test metrics, ROC/PR curve points, classification report, all 18 candidates, feature importance |
| GET | `/api/model-history` | Training runs, promotion decisions and rollbacks |

## Monitoring

| Method | Path | Description |
|---|---|---|
| GET | `/api/drift` | PSI of the live window (last 1,000 customers scored by this pod) vs training data |
| POST | `/api/drift/check` | PSI for an uploaded CSV (does not change live metrics) |
| POST | `/api/monitoring/outcomes` | CSV with inputs **and** `churned`: measures real model quality, flags degradation (PR-AUC drop > 0.05) |
| GET | `/api/monitoring/performance` | Latest outcome evaluation |
| GET | `/metrics` | Prometheus metrics (not under `/api`) |

### Prometheus metrics

| Metric | Type | Labels |
|---|---|---|
| `http_requests_total` | counter | method, route, status |
| `http_request_duration_seconds` | histogram | method, route |
| `churn_predictions_total` | counter | risk_level, operator, circle, source (single/bulk/lookup) |
| `churn_probability` | histogram | – |
| `churn_revenue_at_risk_rupees_total` | counter | – |
| `churn_model_info` | gauge (=1) | model_version, model_type |
| `churn_feature_drift_psi` | gauge | feature |
| `churn_drift_max_psi`, `churn_drift_window_rows` | gauge | – |
| `churn_model_live_metric` | gauge | metric (after outcomes are uploaded) |
| `churn_model_training_metric` | gauge | metric |
| `churn_bulk_rows_total` | counter | – |

## Logging

The API writes one JSON line per request (method, route template, status, duration). Request
bodies and customer data are never logged.
