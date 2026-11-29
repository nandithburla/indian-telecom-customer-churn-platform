"""Application settings.

Values are read from environment variables (or a .env file), so the same
code works on a laptop, in Docker and in Kubernetes. Only the settings change.
Risk thresholds are NOT configured here: they are chosen on validation data during
training and stored in the model metadata.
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
    app_name: str = "Indian Telecom Churn Prediction and Retention API"

    # Folder with the production model and all its artifacts (see ml/registry.py).
    model_dir: Path = PROJECT_ROOT / "models"

    # Planning horizon for revenue at risk (months of future revenue at stake).
    revenue_horizon_months: int = 12

    # Bulk CSV upload limits (protect the server from very large files).
    max_upload_mb: float = 10.0
    max_bulk_rows: int = 25000

    # How many recent customers are kept in memory to measure live data drift.
    drift_window_size: int = 1000
    # Live drift is recalculated after this many new customers have been scored.
    drift_update_every: int = 50

    # Logging level for the JSON logs (DEBUG, INFO, WARNING...).
    log_level: str = "INFO"

    # Browser origins allowed to call the API directly (the React dev server).
    cors_origins: list[str] = ["http://localhost:5173"]

    # Reads .env files if present. Real environment variables still take priority.
    model_config = SettingsConfigDict(env_file=ENV_FILES, extra="ignore", protected_namespaces=())

    # A relative path (e.g. "models") is treated as relative to the project root,
    # not to whatever folder the server is started from.
    @field_validator("model_dir")
    @classmethod
    def resolve_relative_path(cls, value: Path) -> Path:
        return value if value.is_absolute() else PROJECT_ROOT / value


# One shared settings object for the whole app.
settings = Settings()
