"""Model evaluation: metrics, threshold selection and curve data for reports and the UI."""

import numpy as np
from sklearn.metrics import (
    accuracy_score, average_precision_score, brier_score_loss, classification_report,
    confusion_matrix, f1_score, precision_recall_curve, precision_score, recall_score,
    roc_auc_score, roc_curve,
)

# Targets used to choose the risk thresholds on the VALIDATION split.
MEDIUM_RISK_RECALL_TARGET = 0.80     # "Medium or higher" should catch at least 80% of churners
HIGH_RISK_PRECISION_TARGET = 0.60    # at least 60% of "High risk" customers should really churn


# All metrics at one decision threshold. PR-AUC (average precision) is included because
# with ~17% churners it says more about the churn class than accuracy or ROC-AUC.
def compute_metrics(y_true, probabilities, threshold: float) -> dict:
    predicted = (probabilities >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, predicted, labels=[0, 1]).ravel()
    return {
        "threshold": round(float(threshold), 4),
        "accuracy": round(accuracy_score(y_true, predicted), 4),
        "precision": round(precision_score(y_true, predicted, zero_division=0), 4),
        "recall": round(recall_score(y_true, predicted), 4),
        "f1": round(f1_score(y_true, predicted), 4),
        "roc_auc": round(roc_auc_score(y_true, probabilities), 4),
        "pr_auc": round(average_precision_score(y_true, probabilities), 4),
        "brier": round(brier_score_loss(y_true, probabilities), 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


# Threshold with the best F1 (balance of precision and recall) on the given data.
def best_f1_threshold(y_true, probabilities) -> float:
    precision, recall, thresholds = precision_recall_curve(y_true, probabilities)
    f1 = 2 * precision * recall / np.clip(precision + recall, 1e-9, None)
    return float(thresholds[int(np.argmax(f1[:-1]))])


# Chooses the Low/Medium/High cut-offs from the validation data instead of guessing.
# Medium: highest threshold that still catches >= 80% of churners.
# High:   lowest threshold where >= 60% of flagged customers really churn
#         (falls back to the best-F1 threshold if 60% precision is never reached).
def risk_thresholds(y_true, probabilities) -> dict:
    precision, recall, thresholds = precision_recall_curve(y_true, probabilities)
    precision, recall = precision[:-1], recall[:-1]

    meets_recall = np.where(recall >= MEDIUM_RISK_RECALL_TARGET)[0]
    medium = float(thresholds[meets_recall[-1]]) if len(meets_recall) else float(thresholds[0])

    meets_precision = np.where(precision >= HIGH_RISK_PRECISION_TARGET)[0]
    high_rule = "precision >= {:.0%}".format(HIGH_RISK_PRECISION_TARGET)
    if len(meets_precision):
        high = float(thresholds[meets_precision[0]])
    else:
        high, high_rule = best_f1_threshold(y_true, probabilities), "best F1 (precision target not reachable)"
    if high <= medium:
        high = min(0.99, medium + 0.05)

    return {
        "medium": round(medium, 4),
        "high": round(high, 4),
        "medium_rule": f"recall >= {MEDIUM_RISK_RECALL_TARGET:.0%} on validation",
        "high_rule": f"{high_rule} on validation",
    }


# Turns probabilities into Low / Medium / High using the chosen thresholds.
def risk_level(probability: float, thresholds: dict) -> str:
    if probability >= thresholds["high"]:
        return "High"
    if probability >= thresholds["medium"]:
        return "Medium"
    return "Low"


# Down-sampled ROC and precision-recall curve points (enough for a chart, small to store).
def curve_points(y_true, probabilities, points: int = 60) -> dict:
    fpr, tpr, _ = roc_curve(y_true, probabilities)
    precision, recall, _ = precision_recall_curve(y_true, probabilities)

    def sample(a, b):
        idx = np.unique(np.linspace(0, len(a) - 1, points).astype(int))
        return [[round(float(a[i]), 4), round(float(b[i]), 4)] for i in idx]

    return {"roc": sample(fpr, tpr), "pr": sample(recall, precision)}


def text_report(y_true, probabilities, threshold: float) -> dict:
    predicted = (probabilities >= threshold).astype(int)
    return classification_report(y_true, predicted, target_names=["stayed", "churned"],
                                 output_dict=True, zero_division=0)
