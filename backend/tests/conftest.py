"""Shared test setup.

pytest runs this file first. It makes the "app" and "ml" packages importable and gives
every test a ready-to-use API client. The trained production model must exist in models/
(run ml.data_generation, ml.training.train and ml.training.promote first; CI does this).
"""

import io
import logging
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND.parent))

from app.main import app  # noqa: E402
from ml.data_generation.generate_dataset import generate  # noqa: E402
from ml.features import INPUT_FEATURES  # noqa: E402


# A test client that starts the app (and loads the model) like a real server.
@pytest.fixture(scope="session")
def client():
    logging.getLogger("churn_api.requests").setLevel(logging.WARNING)
    with TestClient(app) as test_client:
        yield test_client


# A valid, fairly safe customer used as the starting point in many tests.
@pytest.fixture
def sample_customer():
    return {
        "customer_id": "TEST-1", "operator": "Jio", "circle": "Kerala", "plan_type": "balanced",
        "tenure_months": 30, "arpu": 340.0, "avg_recharge_amount": 349.0, "recharge_frequency_per_month": 1.0,
        "days_since_last_recharge": 12, "recharge_amount_change_pct": 0.0, "recharge_frequency_change_pct": 0.0,
        "data_usage_gb_per_month": 14.0, "call_minutes_per_month": 450.0, "sms_per_month": 25,
        "usage_change_pct": 2.0, "days_since_last_usage": 0, "call_drop_rate_pct": 1.2, "signal_strength_dbm": -82.0,
        "internet_speed_mbps": 22.0, "complaints_last_90d": 0, "customer_service_calls_90d": 1,
        "inactive_days_last_30": 1, "has_secondary_sim": 0, "tariff_hike_exposure_pct": 0.0,
    }


# Small generated CSV files (as bytes) for upload tests.
def csv_bytes(rows: int, seed: int, scenario: str = "baseline", with_target: bool = False) -> bytes:
    frame = generate(rows=rows, seed=seed, scenario=scenario)
    columns = ["customer_id"] + INPUT_FEATURES + (["churned"] if with_target else [])
    buffer = io.StringIO()
    frame[columns].to_csv(buffer, index=False)
    return buffer.getvalue().encode()
