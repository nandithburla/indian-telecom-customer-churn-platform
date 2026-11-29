"""Creates the FastAPI application and connects all its parts.

Start locally from the backend folder:
    uvicorn app.main:app --reload
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.api.routes import health, model_info, predict
from app.core.config import settings
from app.monitoring.metrics import MODEL_INFO, track_requests
from app.services.predictor import ChurnPredictor

logger = logging.getLogger("churn_api")


# Runs once when the server starts: loads the model into memory.
# If loading fails, the app still starts but reports "not ready",
# so Kubernetes keeps traffic away instead of the pod crash-looping silently.
@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        app.state.predictor = ChurnPredictor(
            settings.model_path,
            settings.model_metadata_path,
            settings.risk_medium_threshold,
            settings.risk_high_threshold,
        )
        MODEL_INFO.labels(
            app.state.predictor.version, app.state.predictor.metadata["model_type"]
        ).set(1)
        logger.info("Loaded model version %s", app.state.predictor.version)
    except Exception:
        app.state.predictor = None
        logger.exception("Could not load model from %s", settings.model_path)
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)

# Allows the React dev server (a different port) to call this API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Records request count and duration for every request.
app.middleware("http")(track_requests)

# All business endpoints live under /api.
app.include_router(health.router, prefix="/api")
app.include_router(predict.router, prefix="/api")
app.include_router(model_info.router, prefix="/api")

# GET /metrics — Prometheus reads all metrics from here in its text format.
@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
