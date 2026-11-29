"""Charts for the EDA and model-evaluation reports (saved as PNG files in reports/figures/)."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")          # draw to files only, no window (works on servers and in CI)
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ml.features import NUMERIC_FEATURES, TARGET, add_engineered_features

COLORS = {"stayed": "#2a7de1", "churned": "#d64545", "bar": "#3b6fb6"}


def _save(fig, folder: Path, name: str) -> str:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path.name


# Exploratory data analysis charts. Returns the list of saved file names.
def eda_figures(df: pd.DataFrame, folder: Path) -> list[str]:
    saved = []
    frame = add_engineered_features(df)

    fig, ax = plt.subplots(figsize=(5, 3.5))
    counts = frame[TARGET].value_counts().sort_index()
    ax.bar(["Stayed", "Churned"], counts.values, color=[COLORS["stayed"], COLORS["churned"]])
    ax.set_title(f"Class balance (churn rate {frame[TARGET].mean():.1%})")
    for i, v in enumerate(counts.values):
        ax.text(i, v, f"{v:,}", ha="center", va="bottom")
    saved.append(_save(fig, folder, "eda_class_balance.png"))

    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6))
    for ax, column in zip(axes, ["operator", "plan_type", "activity_status"]):
        if column not in frame:
            continue
        rates = frame.groupby(column)[TARGET].mean().sort_values()
        ax.barh(rates.index.astype(str), rates.values, color=COLORS["bar"])
        ax.set_title(f"Churn rate by {column}")
        ax.set_xlim(0, 1 if column == "activity_status" else max(0.4, rates.max() * 1.2))
    saved.append(_save(fig, folder, "eda_churn_by_category.png"))

    key = ["days_since_last_recharge", "inactive_days_last_30", "usage_change_pct", "network_issue_score",
           "recharge_delay_ratio", "tenure_months", "complaints_last_90d", "tariff_hike_exposure_pct"]
    fig, axes = plt.subplots(2, 4, figsize=(15, 6))
    for ax, column in zip(axes.ravel(), key):
        for label, color in [(0, COLORS["stayed"]), (1, COLORS["churned"])]:
            values = frame.loc[frame[TARGET] == label, column].dropna()
            ax.hist(values.clip(upper=values.quantile(0.99)), bins=30, alpha=0.55, density=True, color=color,
                    label="churned" if label else "stayed")
        ax.set_title(column, fontsize=9)
    axes[0, 0].legend()
    saved.append(_save(fig, folder, "eda_feature_distributions.png"))

    numeric = frame[NUMERIC_FEATURES + ["recharge_delay_ratio", "network_issue_score", "activity_ratio", TARGET]]
    corr = numeric.corr()
    fig, ax = plt.subplots(figsize=(11, 9))
    image = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr)), corr.columns, rotation=90, fontsize=7)
    ax.set_yticks(range(len(corr)), corr.columns, fontsize=7)
    fig.colorbar(image, ax=ax, shrink=0.7)
    ax.set_title("Correlation between numeric features and churn")
    saved.append(_save(fig, folder, "eda_correlation.png"))

    missing = df.isna().sum()
    missing = missing[missing > 0]
    if len(missing):
        fig, ax = plt.subplots(figsize=(6, 3))
        ax.barh(missing.index, missing.values, color=COLORS["bar"])
        ax.set_title("Missing values per column (before imputation)")
        saved.append(_save(fig, folder, "eda_missing_values.png"))
    return saved


# Model comparison, curves, confusion matrix and SHAP importance.
def evaluation_figures(comparison: list[dict], curves: dict, confusion: dict, importance: list[dict],
                       folder: Path) -> list[str]:
    saved = []
    names = [f"{c['model']}\n{c['imbalance']} {c['params_label']}" for c in comparison]
    fig, ax = plt.subplots(figsize=(13, 4.5))
    x = np.arange(len(comparison))
    ax.bar(x - 0.2, [c["validation"]["pr_auc"] for c in comparison], 0.4, label="PR-AUC", color="#3b6fb6")
    ax.bar(x + 0.2, [c["validation"]["roc_auc"] for c in comparison], 0.4, label="ROC-AUC", color="#9bb8e0")
    ax.set_xticks(x, names, rotation=60, ha="right", fontsize=7)
    ax.set_ylim(0, 1)
    ax.set_title("Validation scores of all candidate models")
    ax.legend()
    saved.append(_save(fig, folder, "model_comparison.png"))

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    roc = np.array(curves["roc"]); pr = np.array(curves["pr"])
    axes[0].plot(roc[:, 0], roc[:, 1], color="#3b6fb6"); axes[0].plot([0, 1], [0, 1], "--", color="grey")
    axes[0].set_title("ROC curve (test)"); axes[0].set_xlabel("False positive rate"); axes[0].set_ylabel("True positive rate")
    axes[1].plot(pr[:, 0], pr[:, 1], color="#d64545")
    axes[1].set_title("Precision-recall curve (test)"); axes[1].set_xlabel("Recall"); axes[1].set_ylabel("Precision")
    saved.append(_save(fig, folder, "model_curves.png"))

    matrix = np.array([[confusion["tn"], confusion["fp"]], [confusion["fn"], confusion["tp"]]])
    fig, ax = plt.subplots(figsize=(4, 3.6))
    ax.imshow(matrix, cmap="Blues")
    for (i, j), value in np.ndenumerate(matrix):
        ax.text(j, i, f"{value:,}", ha="center", va="center", fontsize=12)
    ax.set_xticks([0, 1], ["Pred stay", "Pred churn"]); ax.set_yticks([0, 1], ["Stayed", "Churned"])
    ax.set_title("Confusion matrix (test)")
    saved.append(_save(fig, folder, "model_confusion_matrix.png"))

    top = importance[:15][::-1]
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.barh([t["feature"] for t in top], [t["mean_abs_shap"] for t in top], color=COLORS["bar"])
    ax.set_title("Global feature importance (mean |SHAP|, test sample)")
    saved.append(_save(fig, folder, "shap_global_importance.png"))
    return saved
