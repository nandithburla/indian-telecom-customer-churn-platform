"""Trains the Stage 1 baseline churn model and saves it for the API.

Steps:
1. Load the dataset.
2. Split it into training and test sets.
3. Build a preprocessing + model pipeline.
4. Evaluate on the test set.
5. Check a quality gate (stop if the model is not good enough).
6. Save the model and its metadata.

Run from the project root:
    python -m ml.training.train
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.features import (
    ALL_FEATURES,
    CATEGORICAL_FEATURES,
    CIRCLES,
    NUMERIC_FEATURES,
    OPERATORS,
    TARGET,
)


# Builds one pipeline that does preprocessing AND prediction.
# Saving them together means the API applies exactly the same
# preprocessing that was used during training.
def build_pipeline():
    preprocessor = ColumnTransformer([
        # Turns text columns into 0/1 columns. Unknown values are ignored instead of crashing.
        ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        # Puts number columns on the same scale so no feature dominates just by its size.
        ("numeric", StandardScaler(), NUMERIC_FEATURES),
    ])

    # Logistic Regression is a simple, explainable baseline.
    # class_weight="balanced" gives churners more weight because they are the minority.
    model = LogisticRegression(class_weight="balanced", max_iter=1000)

    return Pipeline([("preprocess", preprocessor), ("model", model)])


# Calculates the evaluation metrics on the test set.
# We look at several metrics, not just accuracy, because churn data is imbalanced.
def evaluate(pipeline, X_test, y_test):
    probabilities = pipeline.predict_proba(X_test)[:, 1]
    predictions = (probabilities >= 0.5).astype(int)

    tn, fp, fn, tp = confusion_matrix(y_test, predictions).ravel()
    return {
        "accuracy": round(accuracy_score(y_test, predictions), 4),
        "precision": round(precision_score(y_test, predictions), 4),
        "recall": round(recall_score(y_test, predictions), 4),
        "f1": round(f1_score(y_test, predictions), 4),
        "roc_auc": round(roc_auc_score(y_test, probabilities), 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


# Returns a list of reasons the model failed the quality gate (empty list = passed).
def check_quality_gate(metrics, min_roc_auc, min_recall):
    failures = []
    if metrics["roc_auc"] < min_roc_auc:
        failures.append(f"ROC-AUC {metrics['roc_auc']} is below {min_roc_auc}")
    if metrics["recall"] < min_recall:
        failures.append(f"Recall {metrics['recall']} is below {min_recall}")
    return failures


def main():
    parser = argparse.ArgumentParser(description="Train the churn model.")
    parser.add_argument("--data", default="data/telecom_customers.csv")
    parser.add_argument("--model-dir", default="models")
    # Minimum scores the model must reach before it can be deployed.
    parser.add_argument("--min-roc-auc", type=float, default=0.70)
    parser.add_argument("--min-recall", type=float, default=0.60)
    args = parser.parse_args()

    df = pd.read_csv(args.data)
    X = df[ALL_FEATURES]
    y = df[TARGET]

    # 80% for training, 20% for testing. stratify keeps the same churn rate in both parts.
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42
    )

    pipeline = build_pipeline()
    pipeline.fit(X_train, y_train)

    metrics = evaluate(pipeline, X_test, y_test)
    print("Test metrics:", json.dumps(metrics, indent=2))

    # Stops here with an error if the model is not good enough.
    # In CI this fails the pipeline, so a weak model is never deployed.
    failures = check_quality_gate(metrics, args.min_roc_auc, args.min_recall)
    if failures:
        print("QUALITY GATE FAILED:")
        for reason in failures:
            print(" -", reason)
        sys.exit(1)
    print("Quality gate passed.")

    # The version comes from CI (the Git commit) or falls back to a local label.
    model_version = os.getenv("MODEL_VERSION", "0.1.0-local")

    # Metadata travels with the model so the API can report what it is running.
    metadata = {
        "model_version": model_version,
        "model_type": "LogisticRegression",
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "features": ALL_FEATURES,
        # Allowed text values, so the API can reject unknown operators or circles.
        "categories": {"operator": OPERATORS, "circle": CIRCLES},
        "training_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "dataset": {"path": args.data, "simulated": True},
        "metrics": metrics,
        "quality_gate": {"min_roc_auc": args.min_roc_auc, "min_recall": args.min_recall},
    }

    model_dir = Path(args.model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, model_dir / "churn_model.joblib")
    (model_dir / "model_metadata.json").write_text(json.dumps(metadata, indent=2))
    print(f"Saved model version {model_version} to {model_dir}")


if __name__ == "__main__":
    main()
