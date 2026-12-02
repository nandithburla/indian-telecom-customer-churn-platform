"""Customer lookup and explanation endpoints for customers in the scored customer base."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.dependencies import get_service
from app.monitoring import metrics
from app.services.model_service import ModelService

router = APIRouter(tags=["customers"])


# GET /api/customers: a page of customers, highest revenue at risk first.
@router.get("/customers")
def list_customers(risk: Literal["Low", "Medium", "High"] | None = None, operator: str | None = None,
                   circle: str | None = None, reason: str | None = None,
                   limit: int = Query(25, ge=1, le=200), offset: int = Query(0, ge=0),
                   service: ModelService = Depends(get_service)):
    return service.list_customers(risk, operator, circle, reason, limit, offset)


@router.get("/customers/{customer_id}")
def get_customer(customer_id: str, service: ModelService = Depends(get_service)):
    try:
        return service.get_customer(customer_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")


# GET /api/explain/{customer_id}: prediction + SHAP explanation + recommendations
# for a customer from the customer base.
@router.get("/explain/{customer_id}")
def explain(customer_id: str, service: ModelService = Depends(get_service)):
    try:
        result = service.explain_customer(customer_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")
    metrics.record_predictions([(result["churn_probability"], result["risk_level"], result["revenue_at_risk"])],
                               [result["customer"]["operator"]], [result["customer"]["circle"]], "lookup")
    return result
