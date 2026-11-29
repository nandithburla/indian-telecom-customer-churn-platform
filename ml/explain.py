"""SHAP explanations for the churn model.

SHAP splits one prediction into contributions from each feature:
  positive contribution -> pushes the churn risk UP
  negative contribution -> pushes the churn risk DOWN
It explains what the MODEL learned. It does NOT prove that a feature causes churn.
"""

import numpy as np
import pandas as pd
import shap

from ml.features import CATEGORICAL_FEATURES, ENGINEERED_FEATURES, INPUT_FEATURES, NUMERIC_FEATURES


# Maps every transformed column (e.g. "cat__operator_Jio") back to the original
# feature name ("operator"), so explanations use names people understand.
def _original_feature_names(transformed_names) -> list[str]:
    names = []
    for name in transformed_names:
        group, _, rest = name.partition("__")
        if group == "cat":
            names.append(next(c for c in CATEGORICAL_FEATURES if rest.startswith(c + "_")))
        else:
            names.append(rest)
    return names


class ChurnExplainer:
    # Builds the right SHAP explainer for the model type.
    # Trees: exact TreeSHAP. Linear: LinearExplainer with a small background sample.
    def __init__(self, pipeline, background: pd.DataFrame):
        self.features_step = pipeline.named_steps["features"]
        self.preprocess = pipeline.named_steps["preprocess"]
        self.model = pipeline.named_steps["model"]
        self.names = _original_feature_names(self.preprocess.get_feature_names_out())
        model_name = type(self.model).__name__
        if model_name == "LogisticRegression":
            background_matrix = self._transform(background.sample(min(100, len(background)), random_state=0))
            self.explainer = shap.LinearExplainer(self.model, background_matrix)
        else:
            self.explainer = shap.TreeExplainer(self.model)
        self.output_space = "log-odds" if model_name in ("LogisticRegression", "XGBClassifier") else "probability"

    def _transform(self, X: pd.DataFrame) -> np.ndarray:
        return self.preprocess.transform(self.features_step.transform(X[INPUT_FEATURES]))

    # SHAP values per ORIGINAL feature (one-hot columns are added together).
    def shap_frame(self, X: pd.DataFrame) -> pd.DataFrame:
        values = self.explainer.shap_values(self._transform(X))
        values = np.asarray(values)
        if values.ndim == 3:            # some tree models return one array per class
            values = values[..., 1]
        frame = pd.DataFrame(values, columns=self.names)
        return frame.T.groupby(level=0, sort=False).sum().T

    # Average absolute SHAP value per feature = global importance (bigger = more influence).
    def global_importance(self, X: pd.DataFrame) -> list[dict]:
        frame = self.shap_frame(X)
        importance = frame.abs().mean().sort_values(ascending=False)
        direction = frame.corrwith(self._raw_numeric(X)).reindex(importance.index)
        return [{"feature": f, "mean_abs_shap": round(float(v), 4),
                 "direction": None if pd.isna(direction.get(f)) else ("higher -> more risk" if direction[f] > 0 else "higher -> less risk")}
                for f, v in importance.items()]

    @staticmethod
    def _raw_numeric(X: pd.DataFrame) -> pd.DataFrame:
        from ml.features import add_engineered_features
        frame = add_engineered_features(X[INPUT_FEATURES].reset_index(drop=True))
        return frame[NUMERIC_FEATURES + ENGINEERED_FEATURES].astype(float)

    # Explanation for ONE customer: every feature's contribution, biggest first.
    def explain_one(self, customer: pd.DataFrame, top: int = 6) -> dict:
        contributions = self.shap_frame(customer).iloc[0]
        raw = self._raw_values(customer)
        ordered = contributions.reindex(contributions.abs().sort_values(ascending=False).index)
        items = [{"feature": f, "value": raw.get(f), "contribution": round(float(c), 4),
                  "effect": "increases risk" if c > 0 else "decreases risk"} for f, c in ordered.items()]
        return {
            "output_space": self.output_space,
            "top_factors": items[:top],
            "increasing": [i for i in items if i["contribution"] > 0][:top],
            "decreasing": [i for i in items if i["contribution"] < 0][:top],
            "all_contributions": items,
        }

    @staticmethod
    def _raw_values(customer: pd.DataFrame) -> dict:
        from ml.features import add_engineered_features
        row = add_engineered_features(customer[INPUT_FEATURES].reset_index(drop=True)).iloc[0]
        values = {}
        for key, value in row.items():
            if isinstance(value, (np.floating, float)) and pd.isna(value):
                values[key] = None
            elif isinstance(value, np.generic):
                values[key] = value.item()
            else:
                values[key] = value
        return values
