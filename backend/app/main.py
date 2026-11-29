"""Creates the FastAPI application and connects all its parts.

Start locally from the backend folder:
    uvicorn app.main:app --reload
API documentation (Swagger): http://localhost:8000/docs
"""

import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.core.config import PROJECT_ROOT, settings
from app.core.logging import configure_logging

# The shared "ml" package lives in the project root. In Docker it is on PYTHONPATH;
# when running locally from the backend folder, the project root is added here.
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.api.routes import analytics, customers, health, model, monitoring, predict  # noqa: E402
from app.monitoring import metrics  # noqa: E402
from app.services.model_service import ModelService  # noqa: E402

configure_logging(settings.log_level)
logger = logging.getLogger("churn_api")


# Runs once when the server starts: loads the model and all artifacts into memory.
# If loading fails, the app still starts but reports "not ready", so Kubernetes
# keeps traffic away and the logs show the reason.
@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        service = ModelService(settings.model_dir, settings.revenue_horizon_months,
                               settings.drift_window_size, settings.drift_update_every)
        app.state.service = service
        metrics.MODEL_INFO.labels(service.version, service.metadata["model_type"]).set(1)
        for name in ("roc_auc", "pr_auc", "recall", "precision"):
            metrics.TRAINING_PERFORMANCE.labels(name).set(service.metadata["metrics"][name])
        logger.info("model loaded", extra={"model_version": service.version, "algorithm": service.metadata["algorithm"]})
    except Exception:
        app.state.service = None
        logger.exception("could not load model", extra={"model_dir": str(settings.model_dir)})
    yield


app = FastAPI(
    title=settings.app_name,
    description="Predicts prepaid customer churn, explains it with SHAP, recommends retention actions, "
                "estimates revenue at risk and monitors data drift. Trained on SIMULATED data.",
    version="2.0.0",
    lifespan=lifespan,
)

# Allows the React dev server (a different port) to call this API from the browser.
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                   allow_methods=["GET", "POST"], allow_headers=["*"])

# Records request count, duration and a structured log line for every request.
app.middleware("http")(metrics.track_requests)

# All business endpoints live under /api.
for router in (health.router, predict.router, customers.router, analytics.router, model.router, monitoring.router):
    app.include_router(router, prefix="/api")


# GET /metrics: Prometheus reads all metrics from here in its text format.
@app.get("/metrics", include_in_schema=False)
def prometheus_metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
