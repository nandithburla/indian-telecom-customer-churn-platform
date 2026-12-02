"""All ML logic used by the API.

Loads the production model and its artifacts ONCE at startup and keeps them in memory.
Routes only handle HTTP; everything about predictions, explanations, recommendations,
drift and performance lives here, so it can be tested without a web server.
"""

import json
import threading
from collections import deque
from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import average_precision_score, precision_score, recall_score, roc_auc_score

from ml import business, evaluation, retention, segmentation
from ml.data_prep import validate
from ml.explain import ChurnExplainer
from ml.features import INPUT_FEATURES, NUMERIC_FEATURES, TARGET, add_engineered_features
from ml.monitoring import drift
from ml.registry import ARTIFACT_FILES, read_history

SHAP_NOTE = ("Contributions show how each feature moved THIS prediction according to the model. "
             "They explain the model's reasoning, not proven causes of churn.")


class InputError(ValueError):
    """Raised for client mistakes (unknown category, bad CSV...). Routes turn it into HTTP 4xx."""


class ModelService:
    def __init__(self, model_dir: Path, horizon_months: int, drift_window: int, drift_every: int):
        model_dir = Path(model_dir)
        missing = [f for f in ARTIFACT_FILES if not (model_dir / f).exists()]
        if missing:
            raise FileNotFoundError(f"Model artifacts missing in {model_dir}: {missing}")

        self.pipeline = joblib.load(model_dir / "churn_model.joblib")
        self.segmenter = joblib.load(model_dir / "segmenter.joblib")
        self.metadata = json.loads((model_dir / "model_metadata.json").read_text())
        self.analytics = json.loads((model_dir / "analytics.json").read_text())
        self.reference = json.loads((model_dir / "reference_profile.json").read_text())
        self.history = read_history(model_dir)
        self.customers = pd.read_csv(model_dir / "customer_base.csv.gz").set_index("customer_id", drop=False)
        self.explainer = ChurnExplainer(self.pipeline, pd.read_csv(model_dir / "background.csv"))

        self.thresholds = self.metadata["thresholds"]
        self.categories = self.metadata["categories"]
        self.segment_names = {int(k): v for k, v in self.metadata["segment_names"].items()}
        self.network = self.analytics["network_by_circle"]     # network quality of each circle vs the rest of India
        self.horizon = horizon_months

        # Live drift: the most recent DISTINCT scored customers, protected by a lock because
        # several requests can arrive at the same time. The set of keys lets us skip a customer
        # who is already in the window: scoring the same customer again (a load test, or a user
        # clicking "Predict" many times) says nothing new about the incoming data and would
        # otherwise fill the window with copies and show false drift.
        self._window: deque = deque()
        self._window_keys: set = set()
        self._window_size = drift_window
        self._lock = threading.Lock()
        self._drift_every = drift_every
        self._since_drift_update = 0
        self.latest_drift: dict | None = None
        self.latest_performance: dict | None = None

    @property
    def version(self) -> str:
        return self.metadata["model_version"]

    # ---------- validation ----------

    def _check_categories(self, frame: pd.DataFrame) -> None:
        for column, allowed in self.categories.items():
            unknown = sorted(set(frame[column].dropna().astype(str)) - set(allowed))
            if unknown:
                raise InputError(f"Unknown {column} value(s): {', '.join(unknown[:5])}. "
                                 f"Allowed: {', '.join(allowed)}")

    # ---------- predictions ----------

    def _score(self, frame: pd.DataFrame) -> pd.DataFrame:
        X = frame[INPUT_FEATURES]
        probabilities = self.pipeline.predict_proba(X)[:, 1]
        out = pd.DataFrame(index=frame.index)
        out["churn_probability"] = probabilities.round(4)
        out["risk_level"] = [evaluation.risk_level(p, self.thresholds) for p in probabilities]
        out["predicted_churn"] = probabilities >= self.thresholds["decision"]
        out["segment"] = segmentation.assign(self.segmenter, self.segment_names, X).values
        out["revenue_at_risk"] = [business.revenue_at_risk(a, p, self.horizon) for a, p in zip(X["arpu"], probabilities)]
        return out

    def predict_one(self, customer: dict) -> dict:
        frame = pd.DataFrame([customer])
        self._check_categories(frame)
        scored = self._score(frame).iloc[0]
        explanation = self.explainer.explain_one(frame)
        values = {f["feature"]: f["value"] for f in explanation["all_contributions"]}
        contributions = {f["feature"]: f["contribution"] for f in explanation["all_contributions"]}
        recommendations = retention.recommend(values, contributions, scored["risk_level"], customer.get("arpu"),
                                              self.network.get(customer.get("circle")))
        self._remember(frame)
        return {
            "customer_id": customer.get("customer_id"),
            "churn_probability": float(scored["churn_probability"]),
            "risk_level": scored["risk_level"],
            "predicted_churn": bool(scored["predicted_churn"]),
            "segment": scored["segment"],
            "revenue_at_risk": float(scored["revenue_at_risk"]),
            "explanation": {k: explanation[k] for k in ("output_space", "top_factors", "increasing", "decreasing")}
            | {"note": SHAP_NOTE},
            "recommendations": recommendations,
            "model_version": self.version,
        }

    # Scores a whole uploaded CSV: probability, risk, segment, revenue at risk,
    # the top 3 risk-increasing reasons and the first recommended action per customer.
    def predict_bulk(self, frame: pd.DataFrame) -> pd.DataFrame:
        problems = validate(frame, require_target=False)
        if problems:
            raise InputError("; ".join(problems))
        frame = frame.reset_index(drop=True)
        scored = self._score(frame)
        contributions = self.explainer.shap_frame(frame[INPUT_FEATURES])
        # Engineered values for all rows at once (much faster than row by row).
        engineered = add_engineered_features(frame[INPUT_FEATURES])
        records = engineered.astype(object).where(engineered.notna(), None).to_dict("records")
        reasons, actions = [], []
        for i, values in enumerate(records):
            row = contributions.iloc[i]
            top = row[row > 0].sort_values(ascending=False).head(3)
            reasons.append("; ".join(top.index))
            first = retention.recommend(values, row.to_dict(), scored["risk_level"].iloc[i], frame["arpu"].iloc[i],
                                        self.network.get(values.get("circle")))[0]
            actions.append(first["action"])
        result = pd.concat([frame[["customer_id"]] if "customer_id" in frame else pd.DataFrame(
            {"customer_id": [f"row-{i + 1}" for i in range(len(frame))]}), scored], axis=1)
        result["top_risk_factors"] = reasons
        result["recommended_action"] = actions
        self._remember(frame)
        return result

    # ---------- existing customers (from the scored customer base) ----------

    def list_customers(self, risk: str | None, operator: str | None, circle: str | None, reason: str | None,
                       limit: int, offset: int) -> dict:
        frame = self.customers
        if risk:
            frame = frame[frame["risk_level"] == risk]
        if operator:
            frame = frame[frame["operator"] == operator]
        if circle:
            frame = frame[frame["circle"] == circle]
        if reason:
            frame = frame[frame["main_reason"] == reason]
        frame = frame.sort_values("revenue_at_risk", ascending=False)
        columns = ["customer_id", "operator", "circle", "plan_type", "arpu", "churn_probability",
                   "risk_level", "segment", "revenue_at_risk",
                   "main_reason", "first_action", "evidence", "other_reasons"]
        page = frame.iloc[offset:offset + limit][columns]
        return {"total": int(len(frame)), "offset": offset, "limit": limit,
                "customers": json.loads(page.to_json(orient="records"))}

    # Why customers of one circle (or all India) and risk level are at risk, and what helps most there.
    def region_retention(self, circle: str | None, risk: str | None) -> dict:
        if circle and circle not in self.categories["circle"]:
            raise KeyError(circle)
        return {**retention.region_summary(self.customers, circle, risk), "network": self.network.get(circle)}

    def get_customer(self, customer_id: str) -> dict:
        if customer_id not in self.customers.index:
            raise KeyError(customer_id)
        row = self.customers.loc[customer_id]
        record = json.loads(row.to_json())
        return {"customer": {k: record[k] for k in ["customer_id"] + INPUT_FEATURES},
                "actual_outcome": {"churned": record[TARGET], "activity_status": record["activity_status"]}}

    # Re-runs the prediction for a known customer, with SHAP and recommendations.
    # The model only sees the input features; the actual outcome is shown separately.
    def explain_customer(self, customer_id: str) -> dict:
        stored = self.get_customer(customer_id)
        result = self.predict_one(stored["customer"])
        return {**result, "customer": stored["customer"], "actual_outcome": stored["actual_outcome"]}

    # ---------- drift ----------

    # Adds newly scored customers to the live drift window, skipping exact repeats
    # of a customer already in it. The oldest customer drops out when the window is full.
    def _remember(self, frame: pd.DataFrame) -> None:
        with self._lock:
            added = 0
            for record in frame[INPUT_FEATURES].to_dict("records"):
                # Missing values become None, so two identical rows with gaps give the same key.
                key = tuple(None if pd.isna(v) else v for v in record.values())
                if key in self._window_keys:
                    continue
                self._window.append((key, record))
                self._window_keys.add(key)
                if len(self._window) > self._window_size:
                    oldest_key, _ = self._window.popleft()
                    self._window_keys.discard(oldest_key)
                added += 1
            self._since_drift_update += added
            due = added > 0 and self._since_drift_update >= self._drift_every
        if due:
            self.update_live_drift()

    def update_live_drift(self) -> dict:
        with self._lock:
            window = pd.DataFrame([record for _, record in self._window], columns=INPUT_FEATURES)
            self._since_drift_update = 0
        report = drift.compare(self.reference, window)
        report["source"] = "live window of recently scored customers"
        self.latest_drift = report
        return report

    def drift_check(self, frame: pd.DataFrame) -> dict:
        problems = validate(frame, require_target=False)
        if problems:
            raise InputError("; ".join(problems))
        report = drift.compare(self.reference, frame)
        report["source"] = "uploaded file"
        return report

    # ---------- performance on labelled outcomes ----------

    # When real outcomes become known, compare the model's predictions with them.
    # This is the only way to see whether accuracy actually dropped (drift alone cannot tell).
    def evaluate_outcomes(self, frame: pd.DataFrame) -> dict:
        problems = validate(frame, require_target=True)
        if problems:
            raise InputError("; ".join(problems))
        y = frame[TARGET].astype(int)
        if y.nunique() < 2:
            raise InputError("The labelled file must contain both churned and non-churned customers.")
        probabilities = self.pipeline.predict_proba(frame[INPUT_FEATURES])[:, 1]
        predicted = probabilities >= self.thresholds["decision"]
        current = {
            "roc_auc": round(float(roc_auc_score(y, probabilities)), 4),
            "pr_auc": round(float(average_precision_score(y, probabilities)), 4),
            "recall": round(float(recall_score(y, predicted)), 4),
            "precision": round(float(precision_score(y, predicted, zero_division=0)), 4),
            "actual_churn_rate": round(float(y.mean()), 4),
        }
        training = {k: self.metadata["metrics"][k] for k in ("roc_auc", "pr_auc", "recall", "precision")}
        drop = round(training["pr_auc"] - current["pr_auc"], 4)
        report = {
            "rows": int(len(frame)),
            "model_version": self.version,
            "current": current,
            "at_training_time": training,
            "pr_auc_drop": drop,
            "degraded": drop > 0.05,
            "advice": ("Performance dropped noticeably: train a candidate on recent labelled data and "
                       "promote it only if it beats production (python -m ml.training.promote)."
                       if drop > 0.05 else "Performance is in line with training-time evaluation."),
        }
        self.latest_performance = report
        return report

    # ---------- model information ----------

    def model_info(self) -> dict:
        m = self.metadata
        return {
            "model_version": m["model_version"], "model_type": m["model_type"], "algorithm": m["algorithm"],
            "imbalance_strategy": m["imbalance_strategy"], "trained_at": m["trained_at"],
            "features": m["features"], "dataset": {k: m["dataset"][k] for k in ("path", "fingerprint", "simulated", "split", "seed")},
            "thresholds": m["thresholds"], "metrics": m["metrics"], "quality_gate": m["quality_gate"],
            "selection": m["selection"], "library_versions": m["library_versions"],
        }

    def model_metrics(self) -> dict:
        m = self.metadata
        return {
            "model_version": m["model_version"],
            "selected": {"algorithm": m["algorithm"], "imbalance_strategy": m["imbalance_strategy"]},
            "selection_criterion": m["selection"]["criterion"],
            "validation_metrics": m["validation_metrics"],
            "test_metrics": m["metrics"],
            "test_curves": m["test_curves"],
            "classification_report": m["classification_report"],
            "comparison": m["comparison"],
            "feature_importance": m["feature_importance"],
            "thresholds": m["thresholds"],
            "hyperparameters": m["hyperparameters"],
        }

    def options(self) -> dict:
        return {"operators": self.categories["operator"], "circles": self.categories["circle"],
                "plan_types": self.categories["plan_type"]}

    def numeric_feature_names(self) -> list[str]:
        return NUMERIC_FEATURES
