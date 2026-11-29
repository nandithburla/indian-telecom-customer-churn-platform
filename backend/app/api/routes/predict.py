"""Prediction endpoints: one customer, and bulk CSV upload."""

import io
import json

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse

from app.api.dependencies import get_service, read_csv_upload
from app.monitoring import metrics
from app.schemas.customer import CustomerInput, OptionsResponse, PredictionResponse
from app.services.model_service import InputError, ModelService

router = APIRouter(tags=["prediction"])


# POST /api/predict: probability, risk level, segment, revenue at risk,
# SHAP explanation and retention recommendations for one customer.
@router.post("/predict", response_model=PredictionResponse)
def predict(customer: CustomerInput, service: ModelService = Depends(get_service)):
    try:
        result = service.predict_one(customer.model_dump())
    except InputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    metrics.record_predictions([(result["churn_probability"], result["risk_level"], result["revenue_at_risk"])],
                               [customer.operator], [customer.circle], "single")
    metrics.publish_drift(service.latest_drift)
    return result


# POST /api/predict/bulk: scores every row of an uploaded CSV.
# ?output=json (default) returns a summary + rows; ?output=csv returns a downloadable file.
@router.post("/predict/bulk")
async def predict_bulk(file: UploadFile = File(..., description="CSV with the customer input columns"),
                       output: str = Query("json", pattern="^(json|csv)$"),
                       service: ModelService = Depends(get_service)):
    frame = await read_csv_upload(file)
    try:
        result = service.predict_bulk(frame)
    except InputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    metrics.BULK_ROWS.inc(len(result))
    metrics.record_predictions(zip(result["churn_probability"], result["risk_level"], result["revenue_at_risk"]),
                               frame["operator"], frame["circle"], "bulk")
    metrics.publish_drift(service.latest_drift)

    if output == "csv":
        buffer = io.StringIO()
        result.to_csv(buffer, index=False)
        return StreamingResponse(iter([buffer.getvalue()]), media_type="text/csv",
                                 headers={"Content-Disposition": 'attachment; filename="churn_predictions.csv"'})
    return {
        "summary": {
            "rows": int(len(result)),
            "risk_distribution": {level: int((result["risk_level"] == level).sum()) for level in ["Low", "Medium", "High"]},
            "predicted_churners": int(result["predicted_churn"].sum()),
            "revenue_at_risk_total": round(float(result["revenue_at_risk"].sum()), 0),
            "avg_churn_probability": round(float(result["churn_probability"].mean()), 4),
        },
        "rows": json.loads(result.to_json(orient="records")),
        "model_version": service.version,
    }


# GET /api/options: valid operators, circles and plan types for dropdowns.
@router.get("/options", response_model=OptionsResponse)
def options(service: ModelService = Depends(get_service)):
    return service.options()
