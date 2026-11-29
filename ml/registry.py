"""Model versioning: where model versions are stored and how history is recorded.

Layout:
  models/registry/<version>/   every trained candidate (kept for comparison and rollback)
  models/                       the PRODUCTION copy that the API loads
  models/evaluation_history.json   one entry per training run and per promotion decision
"""

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

# Files that make up one complete model version.
ARTIFACT_FILES = [
    "churn_model.joblib",       # feature engineering + preprocessing + classifier
    "model_metadata.json",      # version, metrics, thresholds, hyperparameters, dataset info
    "segmenter.joblib",         # K-Means customer segmentation
    "reference_profile.json",   # training distributions for drift detection (PSI)
    "analytics.json",           # pre-computed dashboard analytics
    "customer_base.csv.gz",     # scored customer base (for lookups and explanations by ID)
    "background.csv",           # small training sample needed by the SHAP explainer
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def registry_dir(model_dir: Path, version: str) -> Path:
    return Path(model_dir) / "registry" / version


def append_history(model_dir: Path, entry: dict) -> None:
    path = Path(model_dir) / "evaluation_history.json"
    history = json.loads(path.read_text()) if path.exists() else []
    history.append({"timestamp": now_iso(), **entry})
    path.write_text(json.dumps(history, indent=2))


def read_history(model_dir: Path) -> list:
    path = Path(model_dir) / "evaluation_history.json"
    return json.loads(path.read_text()) if path.exists() else []


# Copies one registry version into the production folder.
def install_version(model_dir: Path, version: str) -> None:
    source = registry_dir(model_dir, version)
    missing = [f for f in ARTIFACT_FILES if not (source / f).exists()]
    if missing:
        raise FileNotFoundError(f"Version {version} is incomplete, missing: {missing}")
    for name in ARTIFACT_FILES:
        shutil.copy2(source / name, Path(model_dir) / name)


def production_metadata(model_dir: Path) -> dict | None:
    path = Path(model_dir) / "model_metadata.json"
    return json.loads(path.read_text()) if path.exists() else None
