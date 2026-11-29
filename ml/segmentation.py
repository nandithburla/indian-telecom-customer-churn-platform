"""Customer segmentation with K-Means clustering.

Segments group customers by BEHAVIOUR (spend, usage, recharges, network, activity),
not by churn. Names are given only after checking each cluster's profile, and the
silhouette score shows how well separated the clusters really are.
"""

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.features import add_engineered_features

# Behaviour columns used for clustering (log-scaled where values are very skewed).
SEGMENT_FEATURES = [
    "arpu", "data_usage_gb_per_month", "call_minutes_per_month", "recharge_frequency_per_month",
    "network_issue_score", "activity_ratio", "tenure_months",
]
LOG_FEATURES = ["arpu", "data_usage_gb_per_month", "call_minutes_per_month", "tenure_months"]


def _segment_matrix(df: pd.DataFrame) -> pd.DataFrame:
    frame = add_engineered_features(df)[SEGMENT_FEATURES].copy()
    frame = frame.fillna(frame.median())
    for column in LOG_FEATURES:
        frame[column] = np.log1p(frame[column].clip(lower=0))
    return frame


# Tries k = 3..6 clusters and keeps the k with the best silhouette score.
def fit_segments(df: pd.DataFrame, seed: int = 42):
    matrix = _segment_matrix(df)
    sample = matrix.sample(min(5000, len(matrix)), random_state=seed)
    scores = {}
    for k in range(3, 7):
        model = Pipeline([("scale", StandardScaler()), ("kmeans", KMeans(n_clusters=k, n_init=10, random_state=seed))])
        labels = model.fit_predict(sample)
        scores[k] = round(float(silhouette_score(model.named_steps["scale"].transform(sample), labels)), 4)
    best_k = max(scores, key=scores.get)
    model = Pipeline([("scale", StandardScaler()), ("kmeans", KMeans(n_clusters=best_k, n_init=10, random_state=seed))])
    model.fit(matrix)
    names = _name_clusters(model, matrix)
    return model, names, scores, best_k


# Names clusters from their centre profiles (in standardised units).
# Each business label goes to the cluster that shows the trait most strongly,
# and only if the trait is clearly above/below average (|z| >= 0.5).
def _name_clusters(model, matrix: pd.DataFrame) -> dict[int, str]:
    centres = pd.DataFrame(model.named_steps["kmeans"].cluster_centers_, columns=SEGMENT_FEATURES)
    traits = [
        ("High-value customers", "arpu", 1),
        ("Network-problem customers", "network_issue_score", 1),
        ("Low-engagement customers", "activity_ratio", -1),
        ("Frequent rechargers", "recharge_frequency_per_month", 1),
        ("Heavy data users", "data_usage_gb_per_month", 1),
        ("Voice-focused customers", "call_minutes_per_month", 1),
        ("New customers", "tenure_months", -1),
    ]
    names, used = {}, set()
    for label, column, sign in traits:
        candidates = centres[column] * sign
        for cluster in candidates.sort_values(ascending=False).index:
            if cluster not in used and candidates[cluster] >= 0.5:
                names[int(cluster)] = label
                used.add(cluster)
                break
    for cluster in centres.index:
        names.setdefault(int(cluster), "Regular customers")
    return names


def assign(model, names: dict, df: pd.DataFrame) -> pd.Series:
    labels = model.predict(_segment_matrix(df))
    return pd.Series([names[int(c)] for c in labels], index=df.index, name="segment")


# Profile table: size, churn rate and average behaviour per segment.
def profile(df: pd.DataFrame, segments: pd.Series, target: str) -> list[dict]:
    frame = add_engineered_features(df).assign(segment=segments.values)
    rows = []
    for name, group in frame.groupby("segment"):
        rows.append({
            "segment": name,
            "customers": int(len(group)),
            "share": round(len(group) / len(frame), 4),
            "churn_rate": round(float(group[target].mean()), 4) if target in group else None,
            "avg_arpu": round(float(group["arpu"].mean()), 1),
            "avg_data_gb": round(float(group["data_usage_gb_per_month"].mean()), 1),
            "avg_call_minutes": round(float(group["call_minutes_per_month"].mean()), 0),
            "avg_network_issue_score": round(float(group["network_issue_score"].mean()), 2),
            "avg_activity_ratio": round(float(group["activity_ratio"].mean()), 2),
            "avg_tenure_months": round(float(group["tenure_months"].mean()), 1),
        })
    return sorted(rows, key=lambda r: -r["customers"])
