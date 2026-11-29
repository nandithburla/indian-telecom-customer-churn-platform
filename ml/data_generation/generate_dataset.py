"""Generates a SIMULATED Indian prepaid telecom customer dataset (version 2).

IMPORTANT: every row is made up by this script. None of it is real Jio, Airtel,
Vi or BSNL customer data, and operator/circle effects are random, not real-world.

How the simulation works (short version, details in docs/dataset-documentation.md):
1. Each customer gets a profile (operator, circle, plan type, tenure).
2. A HIDDEN "disengagement tendency" is drawn. The model never sees it directly,
   only its side effects (longer recharge gaps, falling usage...), like in real life.
3. The customer's 3-month observation features are generated.
4. Their next 60 days are simulated (recharge and usage activity).
5. The churn label is applied with a clear PROJECT RULE:
     churned = 1 if (no recharge AND no usage for the full next 60 days)
               OR the customer ported out to another operator (MNP).
   This rule is our own assumption for the project, not an official definition.

Run from the project root:
    python -m ml.data_generation.generate_dataset
    python -m ml.data_generation.generate_dataset --scenario tariff_hike
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from ml.features import CIRCLES, INPUT_FEATURES, LABEL_SOURCE_COLUMNS, OPERATORS, PLAN_TYPES, TARGET

# Default output file for each scenario.
DEFAULT_OUTPUTS = {
    "baseline": "data/telecom_customers.csv",
    "tariff_hike": "data/telecom_customers_tariff_hike.csv",
}

# Different default seeds, so the tariff-hike data is a new sample of customers,
# not the same customers with numbers changed.
DEFAULT_SEEDS = {"baseline": 42, "tariff_hike": 4242}


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


# Random but FIXED network-quality effects per circle and operator.
# They always come from seed 7 (independent of the dataset seed), so every
# dataset shares the same "geography". They are arbitrary simulation values and
# say nothing about the real network quality of any operator or circle.
def network_effects():
    rng = np.random.default_rng(7)
    circle_effect = dict(zip(CIRCLES, rng.normal(0, 0.7, len(CIRCLES))))
    operator_effect = dict(zip(OPERATORS, rng.normal(0, 0.4, len(OPERATORS))))
    return circle_effect, operator_effect


# Builds the observation-window features for every customer.
def generate_customers(rows, rng, scenario):
    circle_effect, operator_effect = network_effects()
    tariff = scenario == "tariff_hike"

    operator = rng.choice(OPERATORS, size=rows)
    circle = rng.choice(CIRCLES, size=rows)
    plan_type = rng.choice(PLAN_TYPES, size=rows, p=[0.35, 0.35, 0.15, 0.15])
    tenure_months = np.clip(rng.gamma(1.6, 18, rows), 1, 180).round().astype(int)

    # Typical recharge size per plan type (Rs), with person-to-person variation.
    base_recharge = pd.Series(plan_type).map(
        {"budget": 160, "voice_heavy": 260, "balanced": 340, "data_heavy": 460}).to_numpy()
    avg_recharge_amount = np.clip(rng.normal(base_recharge, base_recharge * 0.28), 99, 1999)
    recharge_frequency = np.clip(rng.gamma(4, 0.27, rows), 0.3, 3.0)

    # Tariff-hike scenario: the same plans cost more and people recharge a bit less often.
    if tariff:
        avg_recharge_amount = np.clip(avg_recharge_amount * rng.normal(1.18, 0.04, rows), 99, 2499)
        recharge_frequency = np.clip(recharge_frequency * 0.93, 0.3, 3.0)

    arpu = avg_recharge_amount * recharge_frequency * rng.normal(1.0, 0.08, rows)

    # Network quality: circle + operator effect + local variation (higher = worse).
    bad_network = (pd.Series(circle).map(circle_effect).to_numpy()
                   + pd.Series(operator).map(operator_effect).to_numpy()
                   + rng.normal(0, 1.0, rows))
    call_drop_rate_pct = np.clip(0.9 + 0.9 * np.maximum(bad_network, 0) + rng.gamma(1.5, 0.6, rows), 0, 25)
    signal_strength_dbm = np.clip(-83 - 6 * bad_network + rng.normal(0, 7, rows), -120, -50)
    internet_speed_mbps = np.clip(np.exp(rng.normal(np.log(20) - 0.35 * bad_network, 0.45)), 0.5, 150)
    complaints_last_90d = rng.poisson(0.25 + 0.45 * np.maximum(bad_network, 0))

    # Hidden disengagement tendency. Budget users are more price-sensitive,
    # which matters most after a tariff hike.
    hidden = rng.normal(0, 1, rows)
    if tariff:
        hidden = hidden + np.where(np.isin(plan_type, ["budget", "voice_heavy"]), 0.35, 0.1)

    # Usage depends on plan type; disengaging customers use less.
    data_mean = pd.Series(plan_type).map({"budget": 3, "voice_heavy": 4, "balanced": 12, "data_heavy": 26}).to_numpy()
    data_usage = np.clip(rng.gamma(2.2, data_mean / 2.2) * np.exp(-0.15 * np.maximum(hidden, 0)), 0, 300)
    call_mean = pd.Series(plan_type).map({"budget": 220, "voice_heavy": 900, "balanced": 480, "data_heavy": 300}).to_numpy()
    call_minutes = np.clip(rng.gamma(2.5, call_mean / 2.5), 0, 6000)
    sms = rng.poisson(np.clip(25 - 4 * hidden, 2, None))

    usual_gap = 30 / recharge_frequency
    days_since_last_recharge = np.clip(
        rng.gamma(2.0, usual_gap / 2.4) + 14 * np.maximum(hidden, 0) * rng.uniform(0, 1, rows)
        + (4 if tariff else 0), 0, 120)
    inactive_days_last_30 = rng.binomial(30, sigmoid(-2.4 + 0.9 * hidden))
    usage_change_pct = np.clip(rng.normal(-2 - 11 * hidden, 18), -100, 200)
    recharge_amount_change_pct = np.clip(rng.normal(-6 * hidden + (12 if tariff else 0), 15), -100, 200)
    recharge_frequency_change_pct = np.clip(rng.normal(-7 * hidden - (6 if tariff else 0), 20), -100, 200)
    # Days since the SIM was last used: mostly small, larger for inactive customers.
    days_since_last_usage = np.clip(
        rng.exponential(1.5, rows) + inactive_days_last_30 * rng.uniform(0.2, 0.8, rows), 0, 90).round()
    secondary_prob = 0.32 + 0.12 * (bad_network > 1) + (0.05 if tariff else 0)
    has_secondary_sim = (rng.random(rows) < secondary_prob).astype(int)
    # Customer-care contacts: complaints plus general queries (plan questions, recharge help).
    customer_service_calls_90d = complaints_last_90d + rng.poisson(0.6 + 0.2 * np.maximum(hidden, 0))
    # Price increase of the customer's own plan in the last 90 days (%).
    # Normal period: only ~10% of plans were revised. Tariff hike: most plans went up 10-25%.
    exposed = rng.random(rows) < (0.85 if tariff else 0.10)
    tariff_hike_exposure_pct = np.where(
        exposed, rng.uniform(10, 25, rows) if tariff else rng.uniform(3, 12, rows), 0).round(1)

    df = pd.DataFrame({
        "customer_id": [f"{'TH' if tariff else 'SIM'}-{i:06d}" for i in range(1, rows + 1)],
        "operator": operator,
        "circle": circle,
        "plan_type": plan_type,
        "tenure_months": tenure_months,
        "arpu": arpu.round(2),
        "avg_recharge_amount": avg_recharge_amount.round(0),
        "recharge_frequency_per_month": recharge_frequency.round(2),
        "days_since_last_recharge": days_since_last_recharge.round().astype(int),
        "recharge_amount_change_pct": recharge_amount_change_pct.round(1),
        "recharge_frequency_change_pct": recharge_frequency_change_pct.round(1),
        "data_usage_gb_per_month": data_usage.round(2),
        "call_minutes_per_month": call_minutes.round(0),
        "sms_per_month": sms,
        "usage_change_pct": usage_change_pct.round(1),
        "days_since_last_usage": days_since_last_usage.astype(int),
        "call_drop_rate_pct": call_drop_rate_pct.round(2),
        "signal_strength_dbm": signal_strength_dbm.round(1),
        "internet_speed_mbps": internet_speed_mbps.round(2),
        "complaints_last_90d": complaints_last_90d,
        "customer_service_calls_90d": customer_service_calls_90d,
        "inactive_days_last_30": inactive_days_last_30,
        "has_secondary_sim": has_secondary_sim,
        "tariff_hike_exposure_pct": tariff_hike_exposure_pct,
    })
    return df, hidden, bad_network


# Simulates the next 60 days and applies the project churn rule.
def simulate_outcome(df, hidden, bad_network, rng, scenario):
    rows = len(df)
    tariff = scenario == "tariff_hike"

    # Probability that the customer disengages in the next 60 days.
    # Visible features AND the hidden tendency both matter, plus random noise,
    # so the label can never be predicted perfectly from the features.
    risk = (
        -2.55
        + 0.85 * hidden
        + 0.022 * (df["days_since_last_recharge"] - 20)
        + 0.055 * df["inactive_days_last_30"]
        - 0.011 * df["usage_change_pct"]
        - 0.009 * df["recharge_amount_change_pct"]
        + 0.16 * df["call_drop_rate_pct"]
        + 0.22 * df["complaints_last_90d"]
        - 0.02 * (df["internet_speed_mbps"].clip(upper=40) - 15)
        + 0.35 * df["has_secondary_sim"]
        + 0.35 * (df["has_secondary_sim"] * (bad_network > 1))     # dual-SIM users switch when network is bad
        - 0.012 * df["tenure_months"].clip(upper=60)
        + 0.2 * (df["plan_type"] == "budget")
        + 0.03 * df["tariff_hike_exposure_pct"] * (df["plan_type"].isin(["budget", "voice_heavy"]))
        + 0.02 * df["days_since_last_usage"]
        + rng.normal(0, 0.6, rows)
    )
    disengages = rng.random(rows) < sigmoid(risk)

    # Next-60-day activity. Fully disengaged customers stop completely;
    # some disengaging customers only slow down (they do NOT meet the churn rule).
    stops_fully = disengages & (rng.random(rows) < 0.82)
    slows_down = disengages & ~stops_fully
    usual_gap = 30 / df["recharge_frequency_per_month"]

    no_recharge = np.minimum(60, rng.gamma(2, usual_gap / 2)).round()
    no_usage = np.minimum(60, rng.exponential(2.5, rows)).round()
    no_recharge = np.where(slows_down, rng.integers(30, 60, rows), no_recharge)
    no_usage = np.where(slows_down, rng.integers(15, 55, rows), no_usage)
    # A small share of engaged customers also go silent (lost phone, moved away...).
    silent = ~disengages & (rng.random(rows) < 0.01)
    no_recharge = np.where(stops_fully | silent, 60, no_recharge).astype(int)
    no_usage = np.where(stops_fully | silent, 60, no_usage).astype(int)

    # Some disengaging customers port their number to another operator (MNP).
    # Bad network makes porting more likely than simply abandoning the SIM.
    port_prob = 0.2 + 0.25 * (bad_network > 1)
    ported_out = disengages & (rng.random(rows) < port_prob)

    # The project churn rule.
    inactive_60 = (no_recharge >= 60) & (no_usage >= 60)
    churned = (inactive_60 | ported_out).astype(int)

    # Activity status keeps PARTIAL inactivity separate from confirmed churn:
    # "partially_inactive" customers slowed down a lot but do NOT meet the churn rule.
    # (Based on usage only: many healthy customers simply recharge rarely.)
    partially_inactive = ~inactive_60 & ~ported_out & (no_usage >= 15)
    df["days_without_recharge_next_60"] = no_recharge
    df["days_without_usage_next_60"] = no_usage
    df["activity_status"] = np.select(
        [ported_out, inactive_60, partially_inactive],
        ["ported_out", "inactive_60_days", "partially_inactive"], "active")
    df["porting_status"] = ported_out.astype(int)
    df[TARGET] = churned
    return df


# Adds the data problems that real data has, so cleaning code has real work to do.
def add_data_quality_issues(df, rng):
    rows = len(df)
    # Measurement gaps: some network readings and complaint counts are missing.
    for column, share in [("signal_strength_dbm", 0.025), ("internet_speed_mbps", 0.02), ("complaints_last_90d", 0.01)]:
        df.loc[rng.random(rows) < share, column] = np.nan
    # A few extreme data users (hotspot / shared device) as genuine outliers.
    heavy = rng.random(rows) < 0.003
    df.loc[heavy, "data_usage_gb_per_month"] = (df.loc[heavy, "data_usage_gb_per_month"] * 8).clip(upper=900)
    # A few duplicated records, as happens when systems export the same row twice.
    duplicates = df.sample(frac=0.004, random_state=int(rng.integers(0, 1_000_000)))
    return pd.concat([df, duplicates], ignore_index=True)


def generate(rows, seed, scenario):
    rng = np.random.default_rng(seed)
    df, hidden, bad_network = generate_customers(rows, rng, scenario)
    df = simulate_outcome(df, hidden, bad_network, rng, scenario)
    df = add_data_quality_issues(df, rng)
    # Fixed column order: id, inputs, label-source columns, label.
    return df[["customer_id"] + INPUT_FEATURES + LABEL_SOURCE_COLUMNS + [TARGET]]


def main():
    parser = argparse.ArgumentParser(description="Generate a simulated Indian prepaid telecom churn dataset.")
    parser.add_argument("--scenario", choices=list(DEFAULT_OUTPUTS), default="baseline")
    parser.add_argument("--rows", type=int, default=20000, help="Number of customers (before duplicates)")
    parser.add_argument("--seed", type=int, default=None, help="Random seed (default depends on scenario)")
    parser.add_argument("--output", default=None, help="Where to save the CSV")
    args = parser.parse_args()

    seed = args.seed if args.seed is not None else DEFAULT_SEEDS[args.scenario]
    output_path = Path(args.output or DEFAULT_OUTPUTS[args.scenario])
    df = generate(args.rows, seed, args.scenario)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)

    print(f"Saved {len(df)} rows ({args.scenario}, seed {seed}) to {output_path}")
    print(f"Churn rate: {df[TARGET].mean():.1%} | activity status: {df['activity_status'].value_counts().to_dict()}")
    print(f"Missing values: {int(df.isna().sum().sum())} | duplicate rows: {int(df.duplicated().sum())}")


if __name__ == "__main__":
    main()
