"""Prediction endpoints."""

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import get_predictor
from app.monitoring.metrics import CHURN_PROBABILITY, PREDICTIONS
from app.schemas.customer import CustomerInput, OptionsResponse, PredictionResponse
from app.services.predictor import ChurnPredictor, InvalidCategoryError

router = APIRouter(tags=["prediction"])


# POST /api/predict — returns churn probability and risk level for one customer.
@router.post("/predict", response_model=PredictionResponse)
def predict(customer: CustomerInput, predictor: ChurnPredictor = Depends(get_predictor)):
    try:
        result = predictor.predict(customer.model_dump())
    except InvalidCategoryError as error:
        # Unknown operator or circle is the client's mistake, so we return 422.
        raise HTTPException(status_code=422, detail=str(error))

    # Records the prediction so Grafana can show risk distribution by operator and circle.
    PREDICTIONS.labels(result["risk_level"], customer.operator, customer.circle).inc()
    CHURN_PROBABILITY.observe(result["churn_probability"])
    return result


# GET /api/options — gives the frontend the valid operators and circles for dropdowns.
@router.get("/options", response_model=OptionsResponse)
def options(predictor: ChurnPredictor = Depends(get_predictor)):
    return {
        "operators": predictor.categories["operator"],
        "circles": predictor.categories["circle"],
    }
