"""Data drift detection with the Population Stability Index (PSI).

PSI compares how a feature is distributed in NEW data with how it was distributed in
the TRAINING data:
    PSI = sum over bins of (new% - train%) * ln(new% / train%)
Common reading:  < 0.10 stable  |  0.10 - 0.25 moderate shift  |  > 0.25 significant shift

Drift means "the input data looks different". It does NOT prove the model got worse.
That can only be measured once the real outcomes (labels) are known.

Run from the project root to compare the tariff-hike data with the training reference:
    python -m ml.monitoring.drift --current data/telecom_customers_tariff_hike.csv
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from ml.features import CATEGORICAL_FEATURES, INPUT_FEATURES, NUMERIC_FEATURES, add_engineered_features

STABLE, MODERATE = 0.10, 0.25
BINS = 10
EPSILON = 1e-4          # avoids log(0) when a bin is empty

# Features monitored for drift: all numeric inputs + engineered features + categories.
MONITORED_NUMERIC = NUMERIC_FEATURES + ["recharge_delay_ratio", "network_issue_score", "activity_ratio"]


def status(psi: float) -> str:
    if psi < STABLE:
        return "stable"
    return "moderate" if psi < MODERATE else "significant"


# Saves bin edges and bin shares from the TRAINING data (the reference).
# Numeric features use decile edges, so each training bin holds ~10% of customers.
def build_reference_profile(train_df: pd.DataFrame) -> dict:
    frame = add_engineered_features(train_df[INPUT_FEATURES])
    profile = {"numeric": {}, "categorical": {}, "rows": int(len(frame))}
    for column in MONITORED_NUMERIC:
        values = frame[column].dropna().to_numpy(dtype=float)
        edges = _make_edges(values)
        counts = _bin_counts(values, edges)
        profile["numeric"][column] = {"edges": edges.tolist(), "shares": (counts / counts.sum()).tolist()}
    for column in CATEGORICAL_FEATURES:
        shares = frame[column].value_counts(normalize=True)
        profile["categorical"][column] = {str(k): float(v) for k, v in shares.items()}
    return profile


# Bin edges from training values. Normally deciles. If one value is very common
# (e.g. 90% of customers had no tariff increase = 0), that value gets its own bin and
# the remaining values are split into quantile bins; otherwise deciles would collapse
# into a single bin and PSI could never detect a change.
def _make_edges(values: np.ndarray) -> np.ndarray:
    edges = np.unique(np.quantile(values, np.linspace(0, 1, BINS + 1)))
    if len(edges) > BINS // 2:
        return edges
    low = values.min()
    rest = values[values > low]
    inner = np.quantile(rest, np.linspace(0, 1, 6)) if len(rest) else np.array([low + 1])
    return np.unique(np.concatenate([[low, low + 1e-9], inner]))


def _bin_counts(values: np.ndarray, edges) -> np.ndarray:
    # Values outside the training range go into the first/last bin.
    inner = np.asarray(edges, dtype=float)[1:-1]
    indexes = np.searchsorted(inner, values, side="right")
    return np.bincount(indexes, minlength=len(edges) - 1).astype(float)


def _psi(expected: np.ndarray, actual: np.ndarray) -> float:
    expected = np.clip(expected, EPSILON, None)
    actual = np.clip(actual, EPSILON, None)
    return float(np.sum((actual - expected) * np.log(actual / expected)))


# Compares new data with the reference. Returns PSI and status per feature,
# sorted with the most shifted features first.
def compare(reference: dict, current_df: pd.DataFrame, min_rows: int = 50) -> dict:
    frame = add_engineered_features(current_df[INPUT_FEATURES])
    if len(frame) < min_rows:
        return {"rows": int(len(frame)), "enough_data": False, "features": [],
                "message": f"Need at least {min_rows} rows to measure drift reliably."}

    results = []
    for column, ref in reference["numeric"].items():
        values = frame[column].dropna().to_numpy(dtype=float)
        if not len(values):
            continue
        counts = _bin_counts(values, ref["edges"])
        results.append((column, _psi(np.array(ref["shares"]), counts / counts.sum())))
    for column, ref_shares in reference["categorical"].items():
        shares = frame[column].value_counts(normalize=True)
        categories = sorted(set(ref_shares) | set(shares.index))
        expected = np.array([ref_shares.get(c, 0.0) for c in categories])
        actual = np.array([float(shares.get(c, 0.0)) for c in categories])
        results.append((column, _psi(expected, actual)))

    features = sorted(({"feature": f, "psi": round(p, 4), "status": status(p)} for f, p in results),
                      key=lambda r: -r["psi"])
    worst = features[0]["psi"] if features else 0.0
    return {
        "rows": int(len(frame)),
        "enough_data": True,
        "overall_status": status(worst),
        "max_psi": round(worst, 4),
        "drifted_features": [f["feature"] for f in features if f["status"] != "stable"],
        "features": features,
        "thresholds": {"stable_below": STABLE, "significant_from": MODERATE},
    }


def main():
    parser = argparse.ArgumentParser(description="Measure data drift against the training reference.")
    parser.add_argument("--reference", default="models/reference_profile.json")
    parser.add_argument("--current", required=True, help="CSV file with new customer data")
    args = parser.parse_args()
    reference = json.loads(Path(args.reference).read_text())
    report = compare(reference, pd.read_csv(args.current))
    print(f"Overall: {report['overall_status']} (max PSI {report['max_psi']}) on {report['rows']} rows")
    for item in report["features"][:12]:
        print(f"  {item['feature']:32} PSI {item['psi']:.4f}  {item['status']}")


if __name__ == "__main__":
    main()
