"""Controlled promotion of a candidate model to production (and rollback).

A trained model is NEVER put into production automatically. This script:
 1. Rejects the candidate if it failed the absolute quality gate.
 2. If a production model exists, scores BOTH models on the candidate's fixed,
    labelled evaluation set (data neither model was trained on).
 3. Promotes only if the candidate is not worse than production:
      candidate PR-AUC >= production PR-AUC - tolerance
    and the candidate still meets the minimum recall.
 4. Records the decision in models/evaluation_history.json.
The previous production version stays in models/registry/ for rollback.

Examples (from the project root):
    python -m ml.training.promote --version 2.0.0-local
    python -m ml.training.promote --rollback 1.9.0-local
"""

import argparse
import json
import sys
from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import average_precision_score, recall_score

from ml.features import INPUT_FEATURES, TARGET
from ml.registry import append_history, install_version, production_metadata, registry_dir

TOLERANCE = 0.005


# PR-AUC and recall of one saved model on the evaluation set (using that model's own threshold).
def score_model(model_path: Path, threshold: float, eval_set: pd.DataFrame) -> dict:
    pipeline = joblib.load(model_path)
    probabilities = pipeline.predict_proba(eval_set[INPUT_FEATURES])[:, 1]
    return {"pr_auc": round(float(average_precision_score(eval_set[TARGET], probabilities)), 4),
            "recall": round(float(recall_score(eval_set[TARGET], probabilities >= threshold)), 4)}


def decide(model_dir: Path, version: str, tolerance: float) -> dict:
    candidate_dir = registry_dir(model_dir, version)
    candidate = json.loads((candidate_dir / "model_metadata.json").read_text())
    gate = candidate["quality_gate"]
    if not gate["passed"]:
        return {"promote": False, "reason": "Candidate failed the quality gate: " + "; ".join(gate["failures"])}

    production = production_metadata(model_dir)
    if production is None:
        return {"promote": True, "reason": "No production model yet; candidate passed the quality gate."}
    if production["model_version"] == version:
        return {"promote": False, "reason": "This version is already in production."}

    eval_set = pd.read_csv(candidate_dir / "eval_set.csv")
    candidate_score = score_model(candidate_dir / "churn_model.joblib", candidate["thresholds"]["decision"], eval_set)
    production_score = score_model(Path(model_dir) / "churn_model.joblib", production["thresholds"]["decision"], eval_set)
    comparison = {"candidate": candidate_score, "production": production_score,
                  "production_version": production["model_version"], "eval_rows": len(eval_set)}

    if candidate_score["pr_auc"] < production_score["pr_auc"] - tolerance:
        return {"promote": False, **comparison,
                "reason": f"Candidate PR-AUC {candidate_score['pr_auc']} is worse than production "
                          f"{production_score['pr_auc']} (tolerance {tolerance})."}
    if candidate_score["recall"] < gate["min_recall"]:
        return {"promote": False, **comparison,
                "reason": f"Candidate recall {candidate_score['recall']} on the evaluation set is below {gate['min_recall']}."}
    return {"promote": True, **comparison, "reason": "Candidate is at least as good as production."}


def main():
    parser = argparse.ArgumentParser(description="Promote a candidate model or roll back.")
    parser.add_argument("--model-dir", default="models")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--version", help="Candidate version in models/registry/ to evaluate for promotion")
    group.add_argument("--rollback", help="Registry version to put back into production")
    parser.add_argument("--tolerance", type=float, default=TOLERANCE)
    parser.add_argument("--fail-on-reject", action="store_true", help="Exit with code 1 if not promoted (CI)")
    args = parser.parse_args()
    model_dir = Path(args.model_dir)

    if args.rollback:
        previous = (production_metadata(model_dir) or {}).get("model_version")
        install_version(model_dir, args.rollback)
        append_history(model_dir, {"event": "rollback", "version": args.rollback, "replaced": previous})
        print(f"Rolled back production to {args.rollback} (was {previous}).")
        return

    decision = decide(model_dir, args.version, args.tolerance)
    if decision["promote"]:
        previous = (production_metadata(model_dir) or {}).get("model_version")
        install_version(model_dir, args.version)
        decision["replaced"] = previous
    append_history(model_dir, {"event": "promotion_decision", "version": args.version, **decision})
    (registry_dir(model_dir, args.version) / "promotion.json").write_text(json.dumps(decision, indent=2))
    print(("PROMOTED: " if decision["promote"] else "NOT PROMOTED: ") + decision["reason"])
    if not decision["promote"] and args.fail_on_reject:
        sys.exit(1)


if __name__ == "__main__":
    main()
