"""Generates a SIMULATED Indian prepaid telecom customer dataset.

IMPORTANT: Every row is made up by this script. None of it is real
Jio, Airtel, Vi or BSNL customer data.

This is the basic Stage 1 version. It exists so the full pipeline
(training -> API -> Docker -> Kubernetes) can be built and tested.
Stage 2 will add realistic noise, missing values and a tariff-hike dataset.

Run from the project root:
    python -m ml.data_generation.generate_dataset --rows 5000 --seed 42
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from ml.features import CIRCLES, OPERATORS


# Turns any number into a probability between 0 and 1.
def sigmoid(x):
    return 1 / (1 + np.exp(-x))


# Creates the customer features. Each column uses a simple distribution
# with limits so values stay in a believable range.
def generate_customers(rows, rng):
    # Operators and circles are picked with equal chance in Stage 1.
    # Stage 2 will use verified TRAI market shares instead.
    operator = rng.choice(OPERATORS, size=rows)
    circle = rng.choice(CIRCLES, size=rows)

    # How long the customer has used this operator (1 to 120 months).
    tenure_months = rng.integers(1, 121, size=rows)

    # Average recharge in rupees. A gamma curve gives many small and a few large recharges.
    avg_recharge_amount = np.clip(rng.gamma(4.0, 75.0, size=rows), 99, 1200).round(0)

    # How many times per month the customer recharges.
    recharge_frequency_per_month = rng.uniform(0.3, 3.0, size=rows).round(2)

    # Days since the last recharge (0 to 90).
    days_since_last_recharge = rng.integers(0, 91, size=rows)

    # Monthly usage.
    data_usage_gb_per_month = np.clip(rng.gamma(2.0, 6.0, size=rows), 0, 100).round(2)
    call_minutes_per_month = np.clip(rng.gamma(2.0, 250.0, size=rows), 0, 3000).round(0)
    sms_per_month = rng.poisson(30, size=rows)

    # Network quality. Kept the same for all operators in Stage 1
    # so we do not build any operator assumption into the data.
    call_drop_rate_pct = np.clip(rng.gamma(1.5, 1.2, size=rows), 0, 20).round(2)
    signal_strength_dbm = np.clip(rng.normal(-85, 10, size=rows), -120, -50).round(1)
    internet_speed_mbps = np.clip(rng.gamma(2.0, 10.0, size=rows), 0.5, 100).round(2)

    # Inactive days rise when the last recharge was long ago, plus random variation.
    inactive_days_last_30 = np.clip(
        (days_since_last_recharge / 3 + rng.normal(0, 4, size=rows)).round(0), 0, 30
    ).astype(int)

    # Change in usage compared with the previous period (negative = using less).
    usage_change_pct = np.clip(rng.normal(0, 20, size=rows), -100, 100).round(1)

    return pd.DataFrame({
        "customer_id": [f"SIM-{i:06d}" for i in range(1, rows + 1)],
        "operator": operator,
        "circle": circle,
        "tenure_months": tenure_months,
        "avg_recharge_amount": avg_recharge_amount,
        "recharge_frequency_per_month": recharge_frequency_per_month,
        "days_since_last_recharge": days_since_last_recharge,
        "data_usage_gb_per_month": data_usage_gb_per_month,
        "call_minutes_per_month": call_minutes_per_month,
        "sms_per_month": sms_per_month,
        "call_drop_rate_pct": call_drop_rate_pct,
        "signal_strength_dbm": signal_strength_dbm,
        "internet_speed_mbps": internet_speed_mbps,
        "inactive_days_last_30": inactive_days_last_30,
        "usage_change_pct": usage_change_pct,
    })


# Decides who churned. Each factor below raises or lowers a hidden
# "risk score". Random noise is added so the label is never perfectly
# predictable, which is closer to real behaviour.
def assign_churn(df, rng):
    risk = (
        -1.6
        + 0.035 * (df["days_since_last_recharge"] - 30)   # long recharge gap -> more risk
        + 0.25 * (df["call_drop_rate_pct"] - 2)           # more call drops -> more risk
        + 0.05 * df["inactive_days_last_30"]              # inactive SIM -> more risk
        - 0.02 * df["usage_change_pct"]                   # falling usage -> more risk
        - 0.01 * (df["tenure_months"] - 24)               # loyal customers -> less risk
        - 0.03 * (df["internet_speed_mbps"] - 15)         # slow internet -> more risk
        + 0.03 * (-85 - df["signal_strength_dbm"])        # weak signal -> more risk
        + rng.normal(0, 0.8, size=len(df))                # unexplained behaviour
    )

    # Converts the risk score to a probability, then draws the actual outcome.
    churn_probability = sigmoid(risk)
    df["churned"] = (rng.random(len(df)) < churn_probability).astype(int)
    return df


# Reads command-line options, builds the dataset and saves it as CSV.
def main():
    parser = argparse.ArgumentParser(description="Generate a simulated telecom churn dataset.")
    parser.add_argument("--rows", type=int, default=5000, help="Number of customers to generate")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducible data")
    parser.add_argument("--output", default="data/telecom_customers.csv", help="Where to save the CSV")
    args = parser.parse_args()

    # A fixed seed means the same command always produces the same dataset.
    rng = np.random.default_rng(args.seed)

    df = generate_customers(args.rows, rng)
    df = assign_churn(df, rng)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)

    print(f"Saved {len(df)} simulated customers to {output_path}")
    print(f"Churn rate: {df['churned'].mean():.1%}")


if __name__ == "__main__":
    main()
