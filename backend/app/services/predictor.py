"""ML prediction logic.

This file knows how to load the trained model and turn customer details
into a churn probability and a risk level. It does not know anything
about HTTP, so it can be tested on its own.
"""

import json
from pathlib import Path

import joblib
import pandas as pd


# Raised when a request contains a value the model was not trained on.
class InvalidCategoryError(ValueError):
    pass


class ChurnPredictor:
    # Loads the saved pipeline (preprocessing + model) and its metadata once,
    # at startup, so each request does not have to read files from disk.
    def __init__(self, model_path: Path, metadata_path: Path,
                 medium_threshold: float, high_threshold: float):
        self.pipeline = joblib.load(model_path)
        self.metadata = json.loads(Path(metadata_path).read_text())
        self.features = self.metadata["features"]
        self.categories = self.metadata["categories"]
        self.medium_threshold = medium_threshold
        self.high_threshold = high_threshold

    @property
    def version(self) -> str:
        return self.metadata["model_version"]

    # Converts a probability into a business-friendly risk label.
    def risk_level(self, probability: float) -> str:
        if probability >= self.high_threshold:
            return "High"
        if probability >= self.medium_threshold:
            return "Medium"
        return "Low"

    # Checks that operator and circle are values the model knows.
    def _validate_categories(self, customer: dict) -> None:
        for column, allowed in self.categories.items():
            if customer[column] not in allowed:
                raise InvalidCategoryError(
                    f"Unknown {column} '{customer[column]}'. Allowed values: {', '.join(allowed)}"
                )

    # Predicts the churn probability and risk level for one customer.
    def predict(self, customer: dict) -> dict:
        self._validate_categories(customer)

        # Builds a one-row table with columns in the same order used in training.
        row = pd.DataFrame([customer])[self.features]

        # predict_proba returns [probability of staying, probability of churning].
        probability = float(self.pipeline.predict_proba(row)[0][1])

        return {
            "churn_probability": round(probability, 4),
            "risk_level": self.risk_level(probability),
            "model_version": self.version,
        }
