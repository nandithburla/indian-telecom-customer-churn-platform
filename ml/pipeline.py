"""Builds the reusable preprocessing + model pipelines that are compared during training."""

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

from ml.features import CATEGORICAL_FEATURES, ENGINEERED_FEATURES, NUMERIC_FEATURES, FeatureEngineer

ALL_NUMERIC = NUMERIC_FEATURES + ENGINEERED_FEATURES


# Preprocessing for one model:
# - numbers: fill missing values with the training median (+ scale for linear models)
# - text: fill missing with the most common value, then one-hot encode
# Everything is learned from the TRAINING split only (fit happens on train data).
def build_preprocessor(scale_numeric: bool) -> ColumnTransformer:
    numeric_steps = [("impute", SimpleImputer(strategy="median"))]
    if scale_numeric:
        numeric_steps.append(("scale", StandardScaler()))
    categorical_steps = [
        ("impute", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ]
    return ColumnTransformer([
        ("num", Pipeline(numeric_steps), ALL_NUMERIC),
        ("cat", Pipeline(categorical_steps), CATEGORICAL_FEATURES),
    ])


# The three model families we compare, each with a small set of settings.
# class_weight / scale_pos_weight are filled in per experiment (see train.py).
def candidate_models(positive_weight: float | None):
    weight = "balanced" if positive_weight else None
    yield "logistic_regression", {"C": 0.1}, True, LogisticRegression(C=0.1, max_iter=2000, class_weight=weight)
    yield "logistic_regression", {"C": 1.0}, True, LogisticRegression(C=1.0, max_iter=2000, class_weight=weight)
    for depth in (8, 14):
        yield "random_forest", {"max_depth": depth}, False, RandomForestClassifier(
            n_estimators=300, max_depth=depth, min_samples_leaf=5, n_jobs=-1, random_state=42,
            class_weight="balanced_subsample" if positive_weight else None)
    for depth in (3, 5):
        yield "xgboost", {"max_depth": depth}, False, XGBClassifier(
            n_estimators=400, learning_rate=0.05, max_depth=depth, subsample=0.8, colsample_bytree=0.8,
            min_child_weight=3, eval_metric="logloss", random_state=42, n_jobs=-1,
            scale_pos_weight=positive_weight or 1.0)


# Wraps feature engineering + preprocessing + model into one pipeline object.
# This single object is what gets saved and served by the API.
def assemble(preprocessor, model) -> Pipeline:
    return Pipeline([("features", FeatureEngineer()), ("preprocess", preprocessor), ("model", model)])
