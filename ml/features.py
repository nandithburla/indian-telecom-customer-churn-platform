"""Single source of truth for the dataset columns and the feature engineering.

Training, the API and the tests all import from here, so the model and the API
can never disagree about which columns exist or how engineered features are made.
"""

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

# Text columns. They are one-hot encoded before training.
CATEGORICAL_FEATURES = [
    "operator",
    "circle",
    "plan_type",
]

# Number columns that a user (or a CSV file) provides for each customer.
NUMERIC_FEATURES = [
    "tenure_months",
    "arpu",                          # average monthly revenue from the customer (Rs)
    "avg_recharge_amount",
    "recharge_frequency_per_month",
    "days_since_last_recharge",
    "recharge_amount_change_pct",    # last month's recharge vs the previous two months
    "recharge_frequency_change_pct", # last month's number of recharges vs the previous two months
    "data_usage_gb_per_month",
    "call_minutes_per_month",
    "sms_per_month",
    "usage_change_pct",              # last month's usage vs the previous two months
    "days_since_last_usage",
    "call_drop_rate_pct",
    "signal_strength_dbm",
    "internet_speed_mbps",
    "complaints_last_90d",
    "customer_service_calls_90d",    # all contacts with customer care (complaints are a subset)
    "inactive_days_last_30",
    "has_secondary_sim",             # 1 = customer also uses another operator's SIM
    "tariff_hike_exposure_pct",      # % price increase of the customer's plan in the last 90 days
]

# All raw input columns, in a fixed order.
INPUT_FEATURES = CATEGORICAL_FEATURES + NUMERIC_FEATURES

# Features calculated from the raw inputs inside the model pipeline (see FeatureEngineer).
ENGINEERED_FEATURES = [
    "recharge_delay_ratio",
    "network_issue_score",
    "activity_ratio",
]

# Column the model learns to predict (1 = churned, 0 = stayed).
TARGET = "churned"

# Columns that describe what happened AFTER the observation window.
# They are used only to create the label, so they must NEVER be model inputs
# (using them would be data leakage: the model would see the answer).
#   activity_status: active / partially_inactive / inactive_60_days / ported_out
#   porting_status:  1 if the number was ported out to another operator (MNP)
LABEL_SOURCE_COLUMNS = [
    "days_without_recharge_next_60",
    "days_without_usage_next_60",
    "activity_status",
    "porting_status",
]

# Identifier column. Useful for joining results, useless (and risky) as a feature.
ID_COLUMN = "customer_id"

OPERATORS = ["Jio", "Airtel", "Vi", "BSNL"]

PLAN_TYPES = ["data_heavy", "balanced", "voice_heavy", "budget"]

# The 22 Indian telecom circles (licensed service areas).
CIRCLES = [
    "Andhra Pradesh", "Assam", "Bihar", "Delhi", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jammu & Kashmir", "Karnataka", "Kerala", "Kolkata",
    "Madhya Pradesh", "Maharashtra", "Mumbai", "North East", "Odisha",
    "Punjab", "Rajasthan", "Tamil Nadu", "UP East", "UP West", "West Bengal",
]


# Calculates the engineered features from raw columns. Used by FeatureEngineer
# and by the analytics code, so the formulas exist in exactly one place.
def add_engineered_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()

    # How late the customer is compared with their own usual recharge rhythm.
    # Example: recharges every 30 days and last recharge was 60 days ago -> 2.0.
    usual_gap_days = 30 / out["recharge_frequency_per_month"].clip(lower=0.1)
    out["recharge_delay_ratio"] = (out["days_since_last_recharge"] / usual_gap_days).round(3)

    # One number for "how bad is the network for this customer" (0 = no problems).
    # Each part is 0 when quality is fine and grows as quality gets worse.
    # Missing measurements count as "no evidence of a problem".
    drops = (out["call_drop_rate_pct"].fillna(0) - 2).clip(lower=0) / 3
    weak_signal = (-95 - out["signal_strength_dbm"].fillna(-85)).clip(lower=0) / 10
    slow_data = (8 - out["internet_speed_mbps"].fillna(20)).clip(lower=0) / 4
    out["network_issue_score"] = (drops + weak_signal + slow_data).round(3)

    # Share of the last 30 days on which the SIM was active (1.0 = active every day).
    out["activity_ratio"] = (1 - out["inactive_days_last_30"] / 30).round(3)
    return out


# scikit-learn step that adds the engineered features inside the model pipeline.
# Because it is part of the saved pipeline, the API applies exactly the same
# calculation as training did, with no extra code in the backend.
class FeatureEngineer(BaseEstimator, TransformerMixin):
    def fit(self, X, y=None):
        return self

    def transform(self, X):
        return add_engineered_features(pd.DataFrame(X)[INPUT_FEATURES])

    # Lets scikit-learn report the output column names (used for SHAP labels).
    def get_feature_names_out(self, input_features=None):
        return np.array(INPUT_FEATURES + ENGINEERED_FEATURES, dtype=object)
