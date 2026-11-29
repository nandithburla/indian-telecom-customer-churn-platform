"""Model information endpoint."""

from fastapi import APIRouter, Depends

from app.api.dependencies import get_predictor
from app.schemas.customer import ModelInfoResponse
from app.services.predictor import ChurnPredictor

router = APIRouter(tags=["model"])


# GET /api/model-info — shows which model version is running and its test metrics.
# Useful to confirm that a new deployment really contains the new model.
@router.get("/model-info", response_model=ModelInfoResponse)
def model_info(predictor: ChurnPredictor = Depends(get_predictor)):
    return predictor.metadata
