"""Loading, validating, cleaning and splitting the dataset.

Every step returns information about what it did, so the training report can show
exactly how the data was prepared (rows removed, missing values, outliers...).
"""

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from ml.features import (
    CATEGORICAL_FEATURES, CIRCLES, ID_COLUMN, INPUT_FEATURES, LABEL_SOURCE_COLUMNS,
    NUMERIC_FEATURES, OPERATORS, PLAN_TYPES, TARGET,
)

# Valid values for each categorical column.
ALLOWED_CATEGORIES = {"operator": OPERATORS, "circle": CIRCLES, "plan_type": PLAN_TYPES}

# Physically sensible ranges for numeric columns (used for validation, not clipping).
VALID_RANGES = {
    "tenure_months": (0, 600),
    "arpu": (0, 20000),
    "avg_recharge_amount": (0, 10000),
    "recharge_frequency_per_month": (0, 31),
    "days_since_last_recharge": (0, 365),
    "recharge_amount_change_pct": (-100, 1000),
    "recharge_frequency_change_pct": (-100, 1000),
    "data_usage_gb_per_month": (0, 2000),
    "call_minutes_per_month": (0, 50000),
    "sms_per_month": (0, 10000),
    "usage_change_pct": (-100, 1000),
    "days_since_last_usage": (0, 365),
    "call_drop_rate_pct": (0, 100),
    "signal_strength_dbm": (-140, -30),
    "internet_speed_mbps": (0, 1000),
    "complaints_last_90d": (0, 100),
    "customer_service_calls_90d": (0, 300),
    "inactive_days_last_30": (0, 30),
    "has_secondary_sim": (0, 1),
    "tariff_hike_exposure_pct": (0, 100),
}


# Checks columns, categories and value ranges. Returns a list of problems (empty = valid).
def validate(df: pd.DataFrame, require_target: bool = True) -> list[str]:
    problems = []
    required = INPUT_FEATURES + ([TARGET] if require_target else [])
    missing_columns = [c for c in required if c not in df.columns]
    if missing_columns:
        return [f"Missing columns: {', '.join(missing_columns)}"]

    for column, allowed in ALLOWED_CATEGORIES.items():
        unknown = set(df[column].dropna().unique()) - set(allowed)
        if unknown:
            problems.append(f"{column} has unknown values: {sorted(unknown)[:5]}")
    for column, (low, high) in VALID_RANGES.items():
        values = pd.to_numeric(df[column], errors="coerce")
        bad = ((values < low) | (values > high)).sum()
        if bad:
            problems.append(f"{column} has {int(bad)} values outside [{low}, {high}]")
    if require_target and not set(df[TARGET].dropna().unique()) <= {0, 1}:
        problems.append(f"{TARGET} must contain only 0 and 1")
    return problems


# Counts IQR outliers per numeric column (reported, not removed: they are genuine heavy users).
def outlier_report(df: pd.DataFrame) -> dict:
    report = {}
    for column in NUMERIC_FEATURES:
        values = df[column].dropna()
        q1, q3 = values.quantile([0.25, 0.75])
        iqr = q3 - q1
        count = int(((values < q1 - 3 * iqr) | (values > q3 + 3 * iqr)).sum())
        if count:
            report[column] = count
    return report


# Loads the CSV, validates it, removes duplicates and reports data quality.
def load_and_clean(path) -> tuple[pd.DataFrame, dict]:
    df = pd.read_csv(path)
    problems = validate(df)
    if problems:
        raise ValueError("Dataset validation failed: " + "; ".join(problems))

    rows_before = len(df)
    df = df.drop_duplicates()
    # The same customer ID twice (with different values) would also be a duplicate record.
    df = df.drop_duplicates(subset=[ID_COLUMN], keep="first").reset_index(drop=True)

    quality = {
        "rows_loaded": rows_before,
        "duplicates_removed": rows_before - len(df),
        "rows_after_cleaning": len(df),
        "missing_values": {c: int(n) for c, n in df[INPUT_FEATURES].isna().sum().items() if n},
        "outliers_iqr_3x": outlier_report(df),
        "churn_rate": round(float(df[TARGET].mean()), 4),
        "class_counts": {str(k): int(v) for k, v in df[TARGET].value_counts().sort_index().items()},
    }
    return df, quality


# Splits into train (60%), validation (20%) and test (20%), keeping the churn rate equal.
# Validation is for choosing the model and thresholds; test is used ONCE for the final report.
def split(df: pd.DataFrame, seed: int = 42):
    X = df[INPUT_FEATURES]
    y = df[TARGET].astype(int)
    X_train, X_temp, y_train, y_temp = train_test_split(X, y, test_size=0.4, stratify=y, random_state=seed)
    X_val, X_test, y_val, y_test = train_test_split(X_temp, y_temp, test_size=0.5, stratify=y_temp, random_state=seed)
    return X_train, X_val, X_test, y_train, y_val, y_test


# Guards against data leakage: no future/label columns or IDs may be model inputs.
def assert_no_leakage(feature_columns) -> None:
    forbidden = set(LABEL_SOURCE_COLUMNS) | {TARGET, ID_COLUMN}
    leaked = forbidden & set(feature_columns)
    if leaked:
        raise ValueError(f"Data leakage: these columns must not be features: {sorted(leaked)}")


# Converts a probability array to the integer 0/1 predictions for a threshold.
def to_labels(probabilities: np.ndarray, threshold: float) -> np.ndarray:
    return (probabilities >= threshold).astype(int)


__all__ = ["validate", "load_and_clean", "split", "assert_no_leakage", "to_labels",
           "ALLOWED_CATEGORIES", "VALID_RANGES", "CATEGORICAL_FEATURES"]
