"""Application settings.

Values are read from environment variables (or a .env file), so the same
code works on a laptop, in Docker and in Kubernetes. Only the settings change.
"""

from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root folder (three levels above this file: core -> app -> backend -> root).
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# .env files are looked up by absolute path, so it does not matter which folder
# the server is started from. If both exist, backend/.env wins.
ENV_FILES = (PROJECT_ROOT / ".env", PROJECT_ROOT / "backend" / ".env")


class Settings(BaseSettings):
    # Name shown in the API docs.
    app_name: str = "Indian Telecom Churn Prediction API"

    # Where the trained model and its metadata are loaded from.
    # Defaults work for local development. Docker/Kubernetes override them.
    model_path: Path = PROJECT_ROOT / "models" / "churn_model.joblib"
    model_metadata_path: Path = PROJECT_ROOT / "models" / "model_metadata.json"

    # Probability limits for the Low / Medium / High risk labels.
    risk_medium_threshold: float = 0.35
    risk_high_threshold: float = 0.65

    # Browser origins allowed to call the API (the React dev server).
    cors_origins: list[str] = ["http://localhost:5173"]

    # Reads .env files if present. Real environment variables still take priority.
    model_config = SettingsConfigDict(env_file=ENV_FILES, extra="ignore", protected_namespaces=())

    # A relative model path (e.g. "models/churn_model.joblib") is treated as
    # relative to the project root, not to whatever folder the server runs in.
    @field_validator("model_path", "model_metadata_path")
    @classmethod
    def resolve_relative_path(cls, value: Path) -> Path:
        return value if value.is_absolute() else PROJECT_ROOT / value


# One shared settings object for the whole app.
settings = Settings()
