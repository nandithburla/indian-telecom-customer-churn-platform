"""Telecom analytics computed from the scored customer base.

Training scores every customer in the dataset with the selected model, then this module
summarises the results (by operator, circle, state, segment, behaviour...). The API serves
these summaries, so every dashboard number comes from real calculations, never from
hard-coded values in the frontend.
"""

import numpy as np
import pandas as pd

from ml.features import TARGET, add_engineered_features

# Most telecom circles match one state; a few are cities or split states.
CIRCLE_TO_STATE = {
    "Andhra Pradesh": "Andhra Pradesh & Telangana", "Assam": "Assam", "Bihar": "Bihar & Jharkhand",
    "Delhi": "Delhi NCR", "Gujarat": "Gujarat", "Haryana": "Haryana",
    "Himachal Pradesh": "Himachal Pradesh", "Jammu & Kashmir": "Jammu & Kashmir",
    "Karnataka": "Karnataka", "Kerala": "Kerala", "Kolkata": "West Bengal",
    "Madhya Pradesh": "Madhya Pradesh & Chhattisgarh", "Maharashtra": "Maharashtra & Goa",
    "Mumbai": "Maharashtra & Goa", "North East": "North-Eastern states", "Odisha": "Odisha",
    "Punjab": "Punjab", "Rajasthan": "Rajasthan", "Tamil Nadu": "Tamil Nadu",
    "UP East": "Uttar Pradesh", "UP West": "Uttar Pradesh & Uttarakhand", "West Bengal": "West Bengal",
}


def _group_summary(df: pd.DataFrame, column: str) -> list[dict]:
    rows = []
    for name, group in df.groupby(column, observed=True):
        rows.append({
            column: str(name),
            "customers": int(len(group)),
            "churn_rate": round(float(group[TARGET].mean()), 4),
            "avg_churn_probability": round(float(group["churn_probability"].mean()), 4),
            "high_risk_customers": int((group["risk_level"] == "High").sum()),
            "revenue_at_risk": round(float(group["revenue_at_risk"].sum()), 0),
            "avg_arpu": round(float(group["arpu"].mean()), 1),
        })
    return sorted(rows, key=lambda r: -r["churn_rate"])


# Churn rate in value ranges ("buckets") of one feature, e.g. days since last recharge.
def _bucket_summary(df: pd.DataFrame, column: str, edges: list, labels: list[str]) -> list[dict]:
    buckets = pd.cut(df[column], bins=edges, labels=labels, include_lowest=True, right=False)
    rows = []
    for label in labels:
        group = df[buckets == label]
        rows.append({"bucket": label, "customers": int(len(group)),
                     "churn_rate": round(float(group[TARGET].mean()), 4) if len(group) else None,
                     "avg_churn_probability": round(float(group["churn_probability"].mean()), 4) if len(group) else None})
    return rows


def overview(scored: pd.DataFrame, decision_threshold: float) -> dict:
    histogram, edges = np.histogram(scored["churn_probability"], bins=10, range=(0, 1))
    return {
        "total_customers": int(len(scored)),
        "churned_customers": int(scored[TARGET].sum()),
        "churn_rate": round(float(scored[TARGET].mean()), 4),
        "predicted_churners": int((scored["churn_probability"] >= decision_threshold).sum()),
        "risk_distribution": {level: int((scored["risk_level"] == level).sum()) for level in ["Low", "Medium", "High"]},
        "high_risk_customers": int((scored["risk_level"] == "High").sum()),
        "revenue_at_risk_total": round(float(scored["revenue_at_risk"].sum()), 0),
        "monthly_revenue_total": round(float(scored["arpu"].sum()), 0),
        "avg_churn_probability": round(float(scored["churn_probability"].mean()), 4),
        "probability_histogram": [{"range": f"{edges[i]:.1f}-{edges[i + 1]:.1f}", "customers": int(histogram[i])}
                                  for i in range(len(histogram))],
        "activity_status": {str(k): int(v) for k, v in scored["activity_status"].value_counts().items()}
        if "activity_status" in scored else {},
    }


def behaviour(scored: pd.DataFrame) -> dict:
    df = add_engineered_features(scored).assign(
        churn_probability=scored["churn_probability"].values, **{TARGET: scored[TARGET].values})
    inf = np.inf
    return {
        "recharge": {
            "days_since_last_recharge": _bucket_summary(df, "days_since_last_recharge", [0, 15, 30, 45, 60, inf],
                                                        ["0-14 days", "15-29 days", "30-44 days", "45-59 days", "60+ days"]),
            "recharge_delay_ratio": _bucket_summary(df, "recharge_delay_ratio", [0, 0.5, 1, 1.5, 2, inf],
                                                    ["early (<0.5x)", "on time (0.5-1x)", "late (1-1.5x)", "very late (1.5-2x)", "2x+ late"]),
            "recharge_amount_change_pct": _bucket_summary(df, "recharge_amount_change_pct", [-inf, -20, -5, 5, 20, inf],
                                                          ["fell >20%", "fell 5-20%", "stable", "rose 5-20%", "rose >20%"]),
        },
        "usage": {
            "usage_change_pct": _bucket_summary(df, "usage_change_pct", [-inf, -30, -10, 10, 30, inf],
                                                ["fell >30%", "fell 10-30%", "stable", "rose 10-30%", "rose >30%"]),
            "days_since_last_usage": _bucket_summary(df, "days_since_last_usage", [0, 2, 7, 14, inf],
                                                     ["0-1 days", "2-6 days", "7-13 days", "14+ days"]),
        },
        "network": {
            "network_issue_score": _bucket_summary(df, "network_issue_score", [0, 0.01, 1, 2, inf],
                                                   ["no issues", "minor", "moderate", "severe"]),
            "call_drop_rate_pct": _bucket_summary(df, "call_drop_rate_pct", [0, 2, 4, 6, inf],
                                                  ["<2%", "2-4%", "4-6%", "6%+"]),
        },
        "complaints": {
            "complaints_last_90d": _bucket_summary(df, "complaints_last_90d", [0, 1, 2, 3, inf], ["0", "1", "2", "3+"]),
            "customer_service_calls_90d": _bucket_summary(df, "customer_service_calls_90d", [0, 1, 3, 5, inf],
                                                          ["0", "1-2", "3-4", "5+"]),
        },
    }


def revenue_risk(scored: pd.DataFrame, horizon_months: int, top: int = 25) -> dict:
    by_level = {level: round(float(scored.loc[scored["risk_level"] == level, "revenue_at_risk"].sum()), 0)
                for level in ["Low", "Medium", "High"]}
    top_customers = scored.nlargest(top, "revenue_at_risk")[
        ["customer_id", "operator", "circle", "arpu", "churn_probability", "risk_level", "segment", "revenue_at_risk"]]
    return {
        "formula": "Monthly ARPU x Expected Remaining Months x Churn Probability",
        "horizon_months": horizon_months,
        "note": "Expected exposure for planning, not guaranteed lost revenue.",
        "total": round(float(scored["revenue_at_risk"].sum()), 0),
        "by_risk_level": by_level,
        "by_operator": _group_summary(scored, "operator"),
        "by_segment": _group_summary(scored, "segment"),
        "top_customers": top_customers.round({"arpu": 1, "churn_probability": 4, "revenue_at_risk": 0}).to_dict("records"),
    }


def tariff_impact(baseline: pd.DataFrame, tariff: pd.DataFrame, tariff_scored_probability: np.ndarray,
                  tariff_risk: pd.Series, drift_report: dict) -> dict:
    def stats(df, probability, risk):
        return {
            "customers": int(len(df)),
            "churn_rate": round(float(df[TARGET].mean()), 4),
            "avg_recharge_amount": round(float(df["avg_recharge_amount"].mean()), 1),
            "avg_arpu": round(float(df["arpu"].mean()), 1),
            "avg_days_since_last_recharge": round(float(df["days_since_last_recharge"].mean()), 1),
            "avg_tariff_exposure_pct": round(float(df["tariff_hike_exposure_pct"].mean()), 1),
            "avg_predicted_probability": round(float(np.mean(probability)), 4),
            "high_risk_share": round(float((risk == "High").mean()), 4),
        }
    return {
        "note": "Tariff-hike data is a simulated scenario, used to show behaviour change and drift.",
        "baseline": stats(baseline, baseline["churn_probability"], baseline["risk_level"]),
        "tariff_hike": stats(tariff, tariff_scored_probability, tariff_risk),
        "drift": {k: drift_report[k] for k in ("overall_status", "max_psi", "drifted_features")},
        "top_drifted_features": drift_report["features"][:8],
    }


def build_all(scored, decision_threshold, horizon_months, segment_profiles, segment_scores, chosen_k, tariff_section):
    scored = scored.assign(state=scored["circle"].map(CIRCLE_TO_STATE))
    return {
        "overview": overview(scored, decision_threshold),
        "operators": _group_summary(scored, "operator"),
        "circles": _group_summary(scored, "circle"),
        "states": _group_summary(scored, "state"),
        "plan_types": _group_summary(scored, "plan_type"),
        "segments": {"chosen_k": chosen_k, "silhouette_by_k": segment_scores, "profiles": segment_profiles},
        "behaviour": behaviour(scored),
        "revenue_risk": revenue_risk(scored, horizon_months),
        "tariff_impact": tariff_section,
    }
