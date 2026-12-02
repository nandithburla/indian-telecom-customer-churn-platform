"""Request and response shapes for the API.

Pydantic checks every incoming value (type and range) before it reaches the model.
Bad input gets a clear 422 error instead of a wrong prediction. The ranges match
ml/data_prep.py VALID_RANGES. Operator, circle and plan type are checked against
the values the model was trained on (see ModelService).
"""

from typing import Literal

from pydantic import BaseModel, Field


# Customer details for one prediction. Network readings and complaints may be
# missing (like gaps in real measurements); the model fills them in.
class CustomerInput(BaseModel):
    customer_id: str | None = Field(None, max_length=64, description="Optional, returned unchanged")
    operator: str = Field(..., examples=["Jio"])
    circle: str = Field(..., examples=["Kerala"])
    plan_type: str = Field(..., examples=["balanced"])
    tenure_months: int = Field(..., ge=0, le=600)
    arpu: float = Field(..., ge=0, le=20000, description="Average monthly revenue (Rs)")
    avg_recharge_amount: float = Field(..., ge=0, le=10000)
    recharge_frequency_per_month: float = Field(..., ge=0, le=31)
    days_since_last_recharge: int = Field(..., ge=0, le=365)
    recharge_amount_change_pct: float = Field(..., ge=-100, le=1000)
    recharge_frequency_change_pct: float = Field(..., ge=-100, le=1000)
    data_usage_gb_per_month: float = Field(..., ge=0, le=2000)
    call_minutes_per_month: float = Field(..., ge=0, le=50000)
    sms_per_month: int = Field(..., ge=0, le=10000)
    usage_change_pct: float = Field(..., ge=-100, le=1000)
    days_since_last_usage: int = Field(..., ge=0, le=365)
    call_drop_rate_pct: float = Field(..., ge=0, le=100)
    signal_strength_dbm: float | None = Field(None, ge=-140, le=-30)
    internet_speed_mbps: float | None = Field(None, ge=0, le=1000)
    complaints_last_90d: int | None = Field(None, ge=0, le=100)
    customer_service_calls_90d: int = Field(..., ge=0, le=300)
    inactive_days_last_30: int = Field(..., ge=0, le=30)
    has_secondary_sim: Literal[0, 1]
    tariff_hike_exposure_pct: float = Field(0, ge=0, le=100)


class Factor(BaseModel):
    feature: str
    value: float | int | str | None
    contribution: float
    effect: str


class Recommendation(BaseModel):
    action: str
    reason: str
    priority: str
    contact: str | None = None      # how to reach the customer (depends on risk level and spend)
    based_on: str | None = None     # the reason behind the action (see ml/retention.py)


class Explanation(BaseModel):
    output_space: str
    top_factors: list[Factor]
    increasing: list[Factor]
    decreasing: list[Factor]
    note: str


# Full result of one prediction.
class PredictionResponse(BaseModel):
    customer_id: str | None
    churn_probability: float
    risk_level: Literal["Low", "Medium", "High"]
    predicted_churn: bool
    segment: str
    revenue_at_risk: float
    explanation: Explanation
    recommendations: list[Recommendation]
    model_version: str


# Allowed dropdown values for the frontend form.
class OptionsResponse(BaseModel):
    operators: list[str]
    circles: list[str]
    plan_types: list[str]
