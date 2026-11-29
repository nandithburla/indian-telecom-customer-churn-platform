"""Prometheus metrics exposed by the API at /metrics.

Prometheus visits /metrics every 15 seconds and stores these numbers.
Grafana draws the Application and ML dashboards from them, and alert rules use them.
"""

import logging
import time

from fastapi import Request
from prometheus_client import Counter, Gauge, Histogram

logger = logging.getLogger("churn_api.requests")

# ---------- Application metrics ----------

# Counts every HTTP request, split by method, route and status code.
HTTP_REQUESTS = Counter("http_requests_total", "Total HTTP requests", ["method", "route", "status"])

# How long each request takes, so slow endpoints are visible.
HTTP_LATENCY = Histogram("http_request_duration_seconds", "HTTP request duration in seconds", ["method", "route"],
                         buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10])

# ---------- ML metrics ----------

# Predictions by risk level, operator and circle ("source" = single form or bulk CSV).
PREDICTIONS = Counter("churn_predictions_total", "Total churn predictions",
                      ["risk_level", "operator", "circle", "source"])

# Distribution of predicted churn probabilities (0 to 1).
CHURN_PROBABILITY = Histogram("churn_probability", "Predicted churn probability",
                              buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0])

# Total expected revenue at risk of all scored customers (Rs).
REVENUE_AT_RISK = Counter("churn_revenue_at_risk_rupees_total", "Sum of revenue at risk of scored customers")

# Always 1. The labels tell Grafana which model version is running.
MODEL_INFO = Gauge("churn_model_info", "Currently loaded model", ["model_version", "model_type"])

# PSI per feature for the live window of recent customers (0 = no shift).
FEATURE_DRIFT = Gauge("churn_feature_drift_psi", "Population Stability Index per feature", ["feature"])
DRIFT_MAX = Gauge("churn_drift_max_psi", "Largest PSI over all monitored features")
DRIFT_WINDOW_ROWS = Gauge("churn_drift_window_rows", "Customers in the live drift window")

# Model quality measured on labelled outcomes (only set after outcomes are uploaded).
LIVE_PERFORMANCE = Gauge("churn_model_live_metric", "Model metric on the latest labelled outcomes", ["metric"])
TRAINING_PERFORMANCE = Gauge("churn_model_training_metric", "Model metric on the test split at training time", ["metric"])

BULK_ROWS = Counter("churn_bulk_rows_total", "Customers scored through bulk CSV upload")


def record_predictions(results, operators, circles, source: str) -> None:
    for (probability, risk, revenue), operator, circle in zip(results, operators, circles):
        PREDICTIONS.labels(risk, operator, circle, source).inc()
        CHURN_PROBABILITY.observe(probability)
        REVENUE_AT_RISK.inc(revenue)


def publish_drift(report: dict | None) -> None:
    if not report or not report.get("enough_data"):
        return
    for item in report["features"]:
        FEATURE_DRIFT.labels(item["feature"]).set(item["psi"])
    DRIFT_MAX.set(report["max_psi"])
    DRIFT_WINDOW_ROWS.set(report["rows"])


def publish_performance(report: dict) -> None:
    for metric, value in report["current"].items():
        LIVE_PERFORMANCE.labels(metric).set(value)


# Middleware: runs around every request to record its count and duration,
# and writes one structured log line (no request body, so no customer data).
async def track_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration = time.perf_counter() - start

    # The route template (e.g. /api/explain/{customer_id}) keeps the number of
    # metric series small, whatever IDs people request.
    route = request.scope.get("route")
    route_path = route.path if route else "unmatched"
    # Routes are registered under the /api prefix; make sure the label shows the full path.
    if route and request.url.path.startswith("/api") and not route_path.startswith("/api"):
        route_path = "/api" + route_path
    HTTP_REQUESTS.labels(request.method, route_path, str(response.status_code)).inc()
    HTTP_LATENCY.labels(request.method, route_path).observe(duration)
    if route_path != "/metrics":
        logger.info("request", extra={"method": request.method, "route": route_path,
                                      "status": response.status_code, "duration_ms": round(duration * 1000, 1)})
    return response
