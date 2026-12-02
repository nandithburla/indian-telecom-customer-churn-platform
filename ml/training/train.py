"""Trains, compares and evaluates the churn models, then saves a CANDIDATE version.

Steps:
 1. Load, validate and clean the data (duplicates removed, data quality recorded).
 2. Split 60/20/20 into train / validation / test (stratified).
 3. EDA charts.
 4. Train 18 candidates: 3 algorithms x 3 imbalance strategies x 2 settings.
    SMOTE is applied ONLY to the training split, after preprocessing.
 5. Pick the best candidate on the VALIDATION split (PR-AUC, then calibration).
 6. Choose the decision threshold and Low/Medium/High thresholds on VALIDATION.
 7. Evaluate ONCE on the TEST split and check the quality gate.
 8. SHAP importance, segmentation, analytics, drift reference.
 9. Save everything to models/registry/<version>/ (a candidate, not yet in production).

Promotion to production is a separate, controlled step:
    python -m ml.training.promote --version <version>

Run from the project root:
    python -m ml.training.train
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
import sklearn
import xgboost
from imblearn.over_sampling import SMOTE
from sklearn.pipeline import Pipeline

from ml import analytics, business, evaluation, reporting, retention, segmentation
from ml.data_prep import assert_no_leakage, load_and_clean, split
from ml.explain import ChurnExplainer
from ml.features import CATEGORICAL_FEATURES, CIRCLES, INPUT_FEATURES, OPERATORS, PLAN_TYPES, TARGET, FeatureEngineer
from ml.monitoring import drift
from ml.pipeline import assemble, build_preprocessor, candidate_models
from ml.registry import append_history, now_iso, registry_dir

# Quality gate: minimum scores on the TEST split. Random guessing would give
# ROC-AUC 0.50 and PR-AUC ~0.18 (the churn rate), so these require real skill.
DEFAULT_GATE = {"min_roc_auc": 0.72, "min_pr_auc": 0.40, "min_recall": 0.60}

# Candidates whose validation PR-AUC is within this margin of the best are treated
# as equally good; among them the best-calibrated one (lowest Brier score) wins,
# because revenue-at-risk uses the probabilities directly.
SELECTION_TOLERANCE = 0.005


def file_fingerprint(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


# Trains one candidate. For SMOTE, preprocessing is fitted on the training data,
# SMOTE creates synthetic churners from the TRAINING rows only, then the model is fitted.
# The saved pipeline never contains SMOTE, so prediction works on real customers only.
def train_candidate(model, scale_numeric, imbalance, X_train, y_train, seed):
    preprocessor = build_preprocessor(scale_numeric)
    if imbalance != "smote":
        return assemble(preprocessor, model).fit(X_train, y_train)
    features = FeatureEngineer()
    X_prepared = preprocessor.fit_transform(features.transform(X_train))
    X_resampled, y_resampled = SMOTE(random_state=seed).fit_resample(X_prepared, y_train)
    model.fit(X_resampled, y_resampled)
    return Pipeline([("features", features), ("preprocess", preprocessor), ("model", model)])


def compare_candidates(X_train, y_train, X_val, y_val, seed):
    positive_weight = float((y_train == 0).sum() / (y_train == 1).sum())
    results = []
    for imbalance in ["none", "class_weight", "smote"]:
        weight = positive_weight if imbalance == "class_weight" else None
        for family, params, scale, model in candidate_models(weight):
            pipeline = train_candidate(model, scale, imbalance, X_train, y_train, seed)
            probabilities = pipeline.predict_proba(X_val)[:, 1]
            threshold = evaluation.best_f1_threshold(y_val, probabilities)
            metrics = evaluation.compute_metrics(y_val, probabilities, threshold)
            label = ", ".join(f"{k}={v}" for k, v in params.items())
            results.append({"model": family, "imbalance": imbalance, "params": params, "params_label": label,
                            "validation": metrics, "pipeline": pipeline, "val_probabilities": probabilities})
            print(f"  {family:20} {imbalance:12} {label:14} PR-AUC {metrics['pr_auc']:.4f} "
                  f"ROC-AUC {metrics['roc_auc']:.4f} F1 {metrics['f1']:.4f} Brier {metrics['brier']:.4f}")
    return results


def select_best(results) -> dict:
    best_pr = max(r["validation"]["pr_auc"] for r in results)
    close = [r for r in results if r["validation"]["pr_auc"] >= best_pr - SELECTION_TOLERANCE]
    return min(close, key=lambda r: r["validation"]["brier"])


def check_gate(metrics: dict, gate: dict) -> list[str]:
    failures = []
    if metrics["roc_auc"] < gate["min_roc_auc"]:
        failures.append(f"ROC-AUC {metrics['roc_auc']} < {gate['min_roc_auc']}")
    if metrics["pr_auc"] < gate["min_pr_auc"]:
        failures.append(f"PR-AUC {metrics['pr_auc']} < {gate['min_pr_auc']}")
    if metrics["recall"] < gate["min_recall"]:
        failures.append(f"Recall {metrics['recall']} < {gate['min_recall']}")
    return failures


# Scores a whole dataset: probability, risk level, segment and revenue at risk.
def score_customers(df, pipeline, thresholds, segmenter, segment_names, horizon):
    scored = df.copy()
    scored["churn_probability"] = pipeline.predict_proba(df[INPUT_FEATURES])[:, 1].round(4)
    scored["risk_level"] = [evaluation.risk_level(p, thresholds) for p in scored["churn_probability"]]
    scored["segment"] = segmentation.assign(segmenter, segment_names, df).values
    scored["revenue_at_risk"] = [business.revenue_at_risk(a, p, horizon)
                                 for a, p in zip(scored["arpu"], scored["churn_probability"])]
    return scored


def main():
    parser = argparse.ArgumentParser(description="Train and compare churn models.")
    parser.add_argument("--data", default="data/telecom_customers.csv")
    parser.add_argument("--tariff-data", default="data/telecom_customers_tariff_hike.csv")
    parser.add_argument("--model-dir", default="models")
    parser.add_argument("--reports-dir", default="reports")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-figures", action="store_true", help="Skip chart generation (faster, used in CI)")
    parser.add_argument("--min-roc-auc", type=float, default=DEFAULT_GATE["min_roc_auc"])
    parser.add_argument("--min-pr-auc", type=float, default=DEFAULT_GATE["min_pr_auc"])
    parser.add_argument("--min-recall", type=float, default=DEFAULT_GATE["min_recall"])
    args = parser.parse_args()
    gate = {"min_roc_auc": args.min_roc_auc, "min_pr_auc": args.min_pr_auc, "min_recall": args.min_recall}
    horizon = int(os.getenv("REVENUE_HORIZON_MONTHS", business.DEFAULT_REVENUE_HORIZON_MONTHS))
    figures_dir = Path(args.reports_dir) / "figures"

    print("1-2. Loading, cleaning and splitting data")
    df, quality = load_and_clean(args.data)
    assert_no_leakage(INPUT_FEATURES)
    X_train, X_val, X_test, y_train, y_val, y_test = split(df, args.seed)
    split_sizes = {"train": len(X_train), "validation": len(X_val), "test": len(X_test)}
    print(f"   {quality['rows_after_cleaning']} rows after removing {quality['duplicates_removed']} duplicates; "
          f"split {split_sizes}; churn rate {quality['churn_rate']:.1%}")

    eda_files = [] if args.no_figures else reporting.eda_figures(df, figures_dir)

    print("4. Training and comparing candidates (validation split)")
    results = compare_candidates(X_train, y_train, X_val, y_val, args.seed)
    best = select_best(results)
    pipeline = best["pipeline"]
    print(f"5. Selected: {best['model']} / {best['imbalance']} / {best['params_label']}")

    print("6-7. Thresholds from validation, final evaluation on test")
    val_probabilities = best["val_probabilities"]
    decision_threshold = evaluation.best_f1_threshold(y_val, val_probabilities)
    thresholds = evaluation.risk_thresholds(y_val, val_probabilities)
    test_probabilities = pipeline.predict_proba(X_test)[:, 1]
    test_metrics = evaluation.compute_metrics(y_test, test_probabilities, decision_threshold)
    gate_failures = check_gate(test_metrics, gate)
    print(f"   Test: {json.dumps({k: v for k, v in test_metrics.items() if k != 'confusion_matrix'})}")
    print(f"   Risk thresholds: medium {thresholds['medium']}, high {thresholds['high']}")

    print("8. SHAP, segmentation, analytics and drift reference")
    background = X_train.sample(200, random_state=args.seed)
    explainer = ChurnExplainer(pipeline, background)
    importance = explainer.global_importance(X_test.sample(min(1000, len(X_test)), random_state=args.seed))
    segmenter, segment_names, segment_scores, chosen_k = segmentation.fit_segments(df, args.seed)
    scored = score_customers(df, pipeline, thresholds, segmenter, segment_names, horizon)
    network = retention.network_by_circle(df)
    scored = retention.add_retention_columns(scored, explainer.shap_frame(df[INPUT_FEATURES]), network)
    segment_profiles = segmentation.profile(df, scored["segment"], TARGET)
    reference = drift.build_reference_profile(X_train)

    tariff_df, _ = load_and_clean(args.tariff_data)
    tariff_scored = score_customers(tariff_df, pipeline, thresholds, segmenter, segment_names, horizon)
    tariff_section = analytics.tariff_impact(scored, tariff_df, tariff_scored["churn_probability"],
                                             tariff_scored["risk_level"], drift.compare(reference, tariff_df))
    analytics_data = analytics.build_all(scored, decision_threshold, horizon, segment_profiles,
                                         segment_scores, chosen_k, tariff_section)
    analytics_data["network_by_circle"] = network

    version = os.getenv("MODEL_VERSION") or datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    comparison = [{k: v for k, v in r.items() if k not in ("pipeline", "val_probabilities")} for r in results]
    metadata = {
        "model_version": version,
        "model_type": type(pipeline.named_steps["model"]).__name__,
        "algorithm": best["model"],
        "imbalance_strategy": best["imbalance"],
        "hyperparameters": {k: (v if isinstance(v, (int, float, str, bool, type(None))) else str(v))
                            for k, v in pipeline.named_steps["model"].get_params().items()},
        "trained_at": now_iso(),
        "library_versions": {"scikit-learn": sklearn.__version__, "xgboost": xgboost.__version__, "shap": shap.__version__},
        "features": INPUT_FEATURES,
        "categories": {"operator": OPERATORS, "circle": CIRCLES, "plan_type": PLAN_TYPES},
        "dataset": {"path": args.data, "fingerprint": file_fingerprint(args.data), "simulated": True,
                    "quality": quality, "split": split_sizes, "seed": args.seed},
        "selection": {"criterion": f"highest validation PR-AUC; within {SELECTION_TOLERANCE} of the best, "
                                   "lowest Brier score (best calibrated)",
                      "candidates_compared": len(results)},
        "thresholds": {"decision": round(decision_threshold, 4), **thresholds},
        "validation_metrics": best["validation"],
        "metrics": test_metrics,
        "test_curves": evaluation.curve_points(y_test, test_probabilities),
        "classification_report": evaluation.text_report(y_test, test_probabilities, decision_threshold),
        "comparison": comparison,
        "feature_importance": importance,
        "segment_names": {str(k): v for k, v in segment_names.items()},
        "revenue_horizon_months": horizon,
        "quality_gate": {**gate, "passed": not gate_failures, "failures": gate_failures},
    }

    out = registry_dir(args.model_dir, version)
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, out / "churn_model.joblib")
    joblib.dump(segmenter, out / "segmenter.joblib")
    (out / "model_metadata.json").write_text(json.dumps(metadata, indent=2, default=str))
    (out / "reference_profile.json").write_text(json.dumps(reference))
    (out / "analytics.json").write_text(json.dumps(analytics_data, indent=2, default=str))
    keep = ["customer_id"] + INPUT_FEATURES + [TARGET, "activity_status", "churn_probability",
                                               "risk_level", "segment", "revenue_at_risk",
                                               "main_reason", "first_action", "evidence", "other_reasons"]
    scored[keep].to_csv(out / "customer_base.csv.gz", index=False, compression="gzip")
    background.to_csv(out / "background.csv", index=False)
    # Fixed labelled evaluation set: lets promote.py compare candidate and production fairly.
    X_test.assign(**{TARGET: y_test.values}).to_csv(out / "eval_set.csv", index=False)

    if not args.no_figures:
        figure_files = reporting.evaluation_figures(comparison, metadata["test_curves"],
                                                    test_metrics["confusion_matrix"], importance, figures_dir)
        Path(args.reports_dir, "training_summary.json").write_text(json.dumps(
            {k: metadata[k] for k in ("model_version", "algorithm", "imbalance_strategy", "selection", "thresholds",
                                      "validation_metrics", "metrics", "quality_gate", "dataset")}
            | {"comparison": [{k: c[k] for k in ("model", "imbalance", "params_label", "validation")} for c in comparison],
               "feature_importance": importance[:15], "segments": analytics_data["segments"],
               "figures": eda_files + figure_files}, indent=2, default=str))

    append_history(args.model_dir, {"event": "trained", "version": version, "algorithm": best["model"],
                                    "test_metrics": {k: test_metrics[k] for k in ("roc_auc", "pr_auc", "recall", "precision", "f1")},
                                    "quality_gate_passed": not gate_failures})
    print(f"9. Saved candidate version {version} to {out}")

    if gate_failures:
        print("QUALITY GATE FAILED:", "; ".join(gate_failures))
        sys.exit(1)
    print(f"Quality gate passed. Promote with: python -m ml.training.promote --version {version}")


if __name__ == "__main__":
    main()
