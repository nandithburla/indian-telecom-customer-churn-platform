"""Single source of truth for the features the model uses.

Both the training script and the backend API import from here, so the
model and the API can never disagree about which columns exist.
"""

# Text columns. They are one-hot encoded before training.
CATEGORICAL_FEATURES = [
    "operator",
    "circle",
]

# Number columns. They are scaled before training.
NUMERIC_FEATURES = [
    "tenure_months",
    "avg_recharge_amount",
    "recharge_frequency_per_month",
    "days_since_last_recharge",
    "data_usage_gb_per_month",
    "call_minutes_per_month",
    "sms_per_month",
    "call_drop_rate_pct",
    "signal_strength_dbm",
    "internet_speed_mbps",
    "inactive_days_last_30",
    "usage_change_pct",
]

# All model input columns, in a fixed order.
ALL_FEATURES = CATEGORICAL_FEATURES + NUMERIC_FEATURES

# Column the model learns to predict (1 = churned, 0 = stayed).
TARGET = "churned"

# Operators included in the simulation.
OPERATORS = ["Jio", "Airtel", "Vi", "BSNL"]

# The 22 Indian telecom circles (licensed service areas).
CIRCLES = [
    "Andhra Pradesh", "Assam", "Bihar", "Delhi", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jammu & Kashmir", "Karnataka", "Kerala", "Kolkata",
    "Madhya Pradesh", "Maharashtra", "Mumbai", "North East", "Odisha",
    "Punjab", "Rajasthan", "Tamil Nadu", "UP East", "UP West", "West Bengal",
]
