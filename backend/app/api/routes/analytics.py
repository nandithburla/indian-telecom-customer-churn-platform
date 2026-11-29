"""Analytics endpoints. Data is pre-computed at training time from the scored customer base."""

from fastapi import APIRouter, Depends

from app.api.dependencies import get_service
from app.services.model_service import ModelService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview")
def overview(service: ModelService = Depends(get_service)):
    return {**service.analytics["overview"], "model_version": service.version,
            "operators": service.analytics["operators"]}


@router.get("/operators")
def operators(service: ModelService = Depends(get_service)):
    return service.analytics["operators"]


# Circle-wise and state-wise churn (most circles are a state; a few are cities).
@router.get("/circles")
def circles(service: ModelService = Depends(get_service)):
    return {"circles": service.analytics["circles"], "states": service.analytics["states"]}


@router.get("/segments")
def segments(service: ModelService = Depends(get_service)):
    return service.analytics["segments"]


@router.get("/revenue-risk")
def revenue_risk(service: ModelService = Depends(get_service)):
    return service.analytics["revenue_risk"]


# Recharge, usage, network quality and complaint analysis.
@router.get("/behaviour")
def behaviour(service: ModelService = Depends(get_service)):
    return {**service.analytics["behaviour"], "plan_types": service.analytics["plan_types"]}


@router.get("/tariff-impact")
def tariff_impact(service: ModelService = Depends(get_service)):
    return service.analytics["tariff_impact"]
