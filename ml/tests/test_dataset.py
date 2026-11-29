"""Dataset generation, validation, cleaning and leakage tests."""

import numpy as np
import pandas as pd

from ml.data_generation.generate_dataset import generate
from ml.data_prep import assert_no_leakage, load_and_clean, split, validate
from ml.features import INPUT_FEATURES, LABEL_SOURCE_COLUMNS, TARGET, add_engineered_features


def test_same_seed_gives_identical_data():
    a = generate(rows=500, seed=3, scenario="baseline")
    b = generate(rows=500, seed=3, scenario="baseline")
    pd.testing.assert_frame_equal(a, b)


def test_churn_label_follows_the_project_rule(small_dataset):
    df = small_dataset
    inactive_60 = (df["days_without_recharge_next_60"] >= 60) & (df["days_without_usage_next_60"] >= 60)
    expected = (inactive_60 | (df["porting_status"] == 1)).astype(int)
    assert (df[TARGET] == expected).all()


def test_partial_inactivity_is_not_churn(small_dataset):
    partial = small_dataset[small_dataset["activity_status"] == "partially_inactive"]
    assert len(partial) > 0
    assert (partial[TARGET] == 0).all()


def test_churn_rate_is_realistic_not_trivial(small_dataset):
    rate = small_dataset[TARGET].mean()
    assert 0.08 < rate < 0.35


def test_generated_data_passes_validation(small_dataset):
    assert validate(small_dataset) == []


def test_validation_catches_bad_values(small_dataset):
    bad = small_dataset.head(20).copy()
    bad.loc[bad.index[0], "operator"] = "FakeTel"
    bad.loc[bad.index[1], "inactive_days_last_30"] = 45
    problems = validate(bad)
    assert any("operator" in p for p in problems)
    assert any("inactive_days_last_30" in p for p in problems)


def test_validation_reports_missing_columns(small_dataset):
    assert "Missing columns" in validate(small_dataset.drop(columns=["arpu"]))[0]


def test_cleaning_removes_duplicates(small_dataset, tmp_path):
    path = tmp_path / "data.csv"
    small_dataset.to_csv(path, index=False)
    cleaned, quality = load_and_clean(path)
    assert quality["duplicates_removed"] > 0
    assert cleaned.duplicated().sum() == 0
    assert cleaned["customer_id"].is_unique


def test_split_is_stratified_and_disjoint(small_dataset):
    df = small_dataset.drop_duplicates(subset=["customer_id"])
    X_train, X_val, X_test, y_train, y_val, y_test = split(df)
    assert len(set(X_train.index) & set(X_test.index)) == 0
    assert len(set(X_val.index) & set(X_test.index)) == 0
    assert abs(y_train.mean() - y_test.mean()) < 0.02


def test_no_label_columns_are_features():
    assert_no_leakage(INPUT_FEATURES)
    assert not set(LABEL_SOURCE_COLUMNS) & set(INPUT_FEATURES)
    try:
        assert_no_leakage(INPUT_FEATURES + ["porting_status"])
        raise AssertionError("leakage was not detected")
    except ValueError:
        pass


def test_engineered_features():
    row = pd.DataFrame([{c: 0 for c in INPUT_FEATURES}])
    row = row.assign(recharge_frequency_per_month=1.0, days_since_last_recharge=60, call_drop_rate_pct=5.0,
                     signal_strength_dbm=-105.0, internet_speed_mbps=4.0, inactive_days_last_30=15)
    out = add_engineered_features(row).iloc[0]
    assert out["recharge_delay_ratio"] == 2.0                 # 60 days late vs a 30-day habit
    assert np.isclose(out["network_issue_score"], 1 + 1 + 1)  # drops (5-2)/3, signal 10/10, speed 4/4
    assert out["activity_ratio"] == 0.5


def test_tariff_scenario_shifts_prices(small_dataset, small_tariff_dataset):
    assert small_tariff_dataset["tariff_hike_exposure_pct"].mean() > small_dataset["tariff_hike_exposure_pct"].mean() + 5
    assert small_tariff_dataset["avg_recharge_amount"].mean() > small_dataset["avg_recharge_amount"].mean()
