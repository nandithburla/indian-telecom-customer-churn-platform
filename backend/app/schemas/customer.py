"""Request and response shapes for the API.

Pydantic checks every incoming value (type and range) before it reaches
the model. Bad input gets a clear 422 error instead of a wrong prediction.
"""

from typing import Literal

from pydantic import BaseModel, Field


# Customer details the frontend sends for one prediction.
# The ge/le limits match the ranges used when the data was generated.
class CustomerInput(BaseModel):
    operator: str = Field(..., examples=["Jio"])
    circle: str = Field(..., examples=["Kerala"])
    tenure_months: int = Field(..., ge=0, le=360)
    avg_recharge_amount: float = Field(..., ge=0, le=5000, description="Rupees")
    recharge_frequency_per_month: float = Field(..., ge=0, le=31)
    days_since_last_recharge: int = Field(..., ge=0, le=365)
    data_usage_gb_per_month: float = Field(..., ge=0, le=1000)
    call_minutes_per_month: float = Field(..., ge=0, le=50000)
    sms_per_month: int = Field(..., ge=0, le=10000)
    call_drop_rate_pct: float = Field(..., ge=0, le=100)
    signal_strength_dbm: float = Field(..., ge=-140, le=-30)
    internet_speed_mbps: float = Field(..., ge=0, le=1000)
    inactive_days_last_30: int = Field(..., ge=0, le=30)
    usage_change_pct: float = Field(..., ge=-100, le=1000)


# What the API returns after a prediction.
class PredictionResponse(BaseModel):
    churn_probability: float
    risk_level: Literal["Low", "Medium", "High"]
    model_version: str


# Details about the model currently loaded in the API.
class ModelInfoResponse(BaseModel):
    model_version: str
    model_type: str
    trained_at: str
    features: list[str]
    metrics: dict
    dataset: dict


# Allowed dropdown values for the frontend form.
class OptionsResponse(BaseModel):
    operators: list[str]
    circles: list[str]
