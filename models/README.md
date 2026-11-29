# models/

The trained model is saved here by `python -m ml.training.train`:

- `churn_model.joblib`: the preprocessing + model pipeline
- `model_metadata.json`: version, metrics, feature list, training date

These files are **not committed**. CI trains the model, checks it against the
quality gate, and builds it into the backend Docker image.
