"""Model information endpoints: version, metrics, comparison and history."""

from fastapi import APIRouter, Depends

from app.api.dependencies import get_service
from app.services.model_service import ModelService

router = APIRouter(tags=["model"])


# GET /api/model-info: which model version is running, its test metrics and thresholds.
# Used by CI/CD to confirm a new deployment really serves the new model.
@router.get("/model-info")
def model_info(service: ModelService = Depends(get_service)):
    return service.model_info()


# GET /api/model-metrics: validation/test metrics, curves, comparison of all candidates,
# confusion matrix and SHAP feature importance.
@router.get("/model-metrics")
def model_metrics(service: ModelService = Depends(get_service)):
    return service.model_metrics()


# GET /api/model-history: training runs, promotion decisions and rollbacks.
@router.get("/model-history")
def model_history(service: ModelService = Depends(get_service)):
    return {"production_version": service.version, "events": service.history}
