"""Shared test setup.

pytest runs this file first. It makes the "app" package importable and
gives every test a ready-to-use API client.
"""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Adds the backend folder to Python's import path so "import app" works.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: E402


# A test client that starts the app (and loads the model) like a real server.
@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


# A valid customer used as the starting point in many tests.
@pytest.fixture
def sample_customer():
    return {
        "operator": "Jio",
        "circle": "Kerala",
        "tenure_months": 24,
        "avg_recharge_amount": 299,
        "recharge_frequency_per_month": 1.0,
        "days_since_last_recharge": 20,
        "data_usage_gb_per_month": 12.5,
        "call_minutes_per_month": 450,
        "sms_per_month": 30,
        "call_drop_rate_pct": 1.5,
        "signal_strength_dbm": -85,
        "internet_speed_mbps": 18,
        "inactive_days_last_30": 3,
        "usage_change_pct": 0,
    }
