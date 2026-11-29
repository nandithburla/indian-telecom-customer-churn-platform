"""Prometheus metrics exposed by the API at /metrics.

Prometheus visits /metrics every few seconds and stores these numbers.
Grafana then draws dashboards from them.
"""

import time

from fastapi import Request
from prometheus_client import Counter, Gauge, Histogram

# --- Application metrics (Dashboard 2) ---

# Counts every HTTP request, split by method, route and status code.
HTTP_REQUESTS = Counter(
    "http_requests_total", "Total HTTP requests", ["method", "route", "status"]
)

# Measures how long each request takes, so we can see slow endpoints.
HTTP_LATENCY = Histogram(
    "http_request_duration_seconds", "HTTP request duration in seconds", ["method", "route"]
)

# --- ML model metrics (Dashboard 3) ---

# Counts predictions by risk level, operator and circle.
PREDICTIONS = Counter(
    "churn_predictions_total", "Total churn predictions",
    ["risk_level", "operator", "circle"],
)

# Distribution of predicted churn probabilities (0 to 1).
CHURN_PROBABILITY = Histogram(
    "churn_probability", "Predicted churn probability",
    buckets=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
)

# Always 1. The labels tell Grafana which model version is running.
MODEL_INFO = Gauge(
    "churn_model_info", "Currently loaded model", ["model_version", "model_type"]
)


# Middleware: runs around every request to record its count and duration.
async def track_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration = time.perf_counter() - start

    # Uses the route template (e.g. /api/predict) instead of the raw URL,
    # so random URLs cannot create thousands of separate metric series.
    route = request.scope.get("route")
    route_path = route.path if route else "unmatched"

    HTTP_REQUESTS.labels(request.method, route_path, str(response.status_code)).inc()
    HTTP_LATENCY.labels(request.method, route_path).observe(duration)
    return response
