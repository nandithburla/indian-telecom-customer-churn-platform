"""Shared helpers that routes can ask FastAPI to provide."""

from fastapi import HTTPException, Request

from app.services.predictor import ChurnPredictor


# Gives a route the loaded model. If the model failed to load at startup,
# the route returns 503 (service unavailable) instead of crashing.
def get_predictor(request: Request) -> ChurnPredictor:
    predictor = getattr(request.app.state, "predictor", None)
    if predictor is None:
        raise HTTPException(status_code=503, detail="Model is not loaded")
    return predictor
