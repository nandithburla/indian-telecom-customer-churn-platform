"""End-to-end training, quality gate, SHAP, promotion and rollback on a small dataset."""

import json
import subprocess
import sys
from pathlib import Path

import joblib
import pandas as pd
import pytest

from ml.explain import ChurnExplainer
from ml.features import INPUT_FEATURES

ROOT = Path(__file__).resolve().parents[2]

# The small test dataset (3,000 rows) gives noisier scores than the full 20,000 rows,
# so these mechanics tests use a slightly lower recall gate. The production gate is unchanged.
SMALL_DATA_GATE = ["--min-recall", "0.5"]


def run(*args, env=None):
    import os
    return subprocess.run([sys.executable, "-m", *args], cwd=ROOT, capture_output=True, text=True,
                          env={**os.environ, **(env or {})})


@pytest.fixture(scope="module")
def trained(tmp_path_factory, small_dataset, small_tariff_dataset):
    folder = tmp_path_factory.mktemp("training")
    data, tariff, models = folder / "data.csv", folder / "tariff.csv", folder / "models"
    small_dataset.to_csv(data, index=False)
    small_tariff_dataset.to_csv(tariff, index=False)
    result = run("ml.training.train", "--data", str(data), "--tariff-data", str(tariff),
                 "--model-dir", str(models), "--reports-dir", str(folder / "reports"), "--no-figures",
                 *SMALL_DATA_GATE, env={"MODEL_VERSION": "test-v1"})
    return {"result": result, "models": models, "data": data, "tariff": tariff, "folder": folder}


def test_training_succeeds_and_compares_18_candidates(trained):
    assert trained["result"].returncode == 0, trained["result"].stdout + trained["result"].stderr
    meta = json.loads((trained["models"] / "registry" / "test-v1" / "model_metadata.json").read_text())
    assert meta["selection"]["candidates_compared"] == 18
    assert {c["model"] for c in meta["comparison"]} == {"logistic_regression", "random_forest", "xgboost"}
    assert meta["quality_gate"]["passed"] is True
    assert meta["thresholds"]["medium"] < meta["thresholds"]["high"]
    assert meta["dataset"]["simulated"] is True


def test_quality_gate_rejects_weak_model(trained):
    result = run("ml.training.train", "--data", str(trained["data"]), "--tariff-data", str(trained["tariff"]),
                 "--model-dir", str(trained["folder"] / "gate"), "--no-figures", "--min-roc-auc", "0.99",
                 env={"MODEL_VERSION": "too-strict"})
    assert result.returncode == 1
    assert "QUALITY GATE FAILED" in result.stdout


def test_promotion_then_comparison_and_rollback(trained):
    models = trained["models"]
    first = run("ml.training.promote", "--version", "test-v1", "--model-dir", str(models))
    assert "PROMOTED" in first.stdout and (models / "churn_model.joblib").exists()

    # A second candidate trained on the same data is equally good -> promoted after comparison.
    second = run("ml.training.train", "--data", str(trained["data"]), "--tariff-data", str(trained["tariff"]),
                 "--model-dir", str(models), "--no-figures", *SMALL_DATA_GATE, env={"MODEL_VERSION": "test-v2"})
    assert second.returncode == 0
    decision = run("ml.training.promote", "--version", "test-v2", "--model-dir", str(models))
    assert "PROMOTED" in decision.stdout
    promotion = json.loads((models / "registry" / "test-v2" / "promotion.json").read_text())
    assert promotion["production_version"] == "test-v1"
    assert "candidate" in promotion and "production" in promotion

    rollback = run("ml.training.promote", "--rollback", "test-v1", "--model-dir", str(models))
    assert rollback.returncode == 0
    assert json.loads((models / "model_metadata.json").read_text())["model_version"] == "test-v1"
    history = json.loads((models / "evaluation_history.json").read_text())
    assert [h["event"] for h in history][-1] == "rollback"


def test_rejects_failed_candidate(trained):
    folder = trained["folder"] / "gate"
    result = run("ml.training.promote", "--version", "too-strict", "--model-dir", str(folder), "--fail-on-reject")
    assert result.returncode == 1 and "quality gate" in result.stdout


def test_shap_contributions_explain_the_prediction(trained):
    version_dir = trained["models"] / "registry" / "test-v1"
    pipeline = joblib.load(version_dir / "churn_model.joblib")
    background = pd.read_csv(version_dir / "background.csv")
    customer = pd.read_csv(trained["data"]).head(1)[INPUT_FEATURES]
    explanation = ChurnExplainer(pipeline, background).explain_one(customer)
    assert explanation["top_factors"]
    names = {item["feature"] for item in explanation["all_contributions"]}
    assert "operator" in names and "network_issue_score" in names   # one-hot columns are merged back
    signs = {item["effect"] for item in explanation["all_contributions"]}
    assert signs <= {"increases risk", "decreases risk"}
