"""Model monitoring endpoints: data drift and performance on labelled outcomes."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.api.dependencies import get_service, read_csv_upload
from app.monitoring import metrics
from app.services.model_service import InputError, ModelService

router = APIRouter(tags=["monitoring"])

DRIFT_NOTE = ("Drift means incoming data looks different from the training data. "
              "It does not prove the model got worse; that needs labelled outcomes (POST /api/monitoring/outcomes).")


# GET /api/drift: PSI of the live window of recently scored customers vs training data.
@router.get("/drift")
def drift_status(service: ModelService = Depends(get_service)):
    report = service.update_live_drift()
    metrics.publish_drift(report)
    return {**report, "note": DRIFT_NOTE}


# POST /api/drift/check: PSI for an uploaded CSV (e.g. the tariff-hike data). Does not change live metrics.
@router.post("/drift/check")
async def drift_check(file: UploadFile = File(...), service: ModelService = Depends(get_service)):
    frame = await read_csv_upload(file)
    try:
        return {**service.drift_check(frame), "note": DRIFT_NOTE}
    except InputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


# POST /api/monitoring/outcomes: CSV with inputs AND the real "churned" outcome.
# Measures how well the production model did and publishes the result to Prometheus.
@router.post("/monitoring/outcomes")
async def outcomes(file: UploadFile = File(...), service: ModelService = Depends(get_service)):
    frame = await read_csv_upload(file)
    try:
        report = service.evaluate_outcomes(frame)
    except InputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    metrics.publish_performance(report)
    return report


@router.get("/monitoring/performance")
def latest_performance(service: ModelService = Depends(get_service)):
    return service.latest_performance or {"message": "No labelled outcomes uploaded yet."}
