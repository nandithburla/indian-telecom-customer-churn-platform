# Backend image: FastAPI + the trained ML model.
# Build from the PROJECT ROOT so the models/ folder can be copied in:
#   docker build -f backend/Dockerfile -t churn-backend .

# Small official Python image. Same Python version as local development.
FROM python:3.14-slim

# Stops Python from writing .pyc files and makes logs appear immediately.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Installs Debian's security update for libzstd1 (CVE-2026-124851).
# --only-upgrade updates just this one package that is already installed; nothing new
# is added. Removing the apt package lists afterwards keeps the image small.
RUN apt-get update \
 && apt-get install -y --no-install-recommends --only-upgrade libzstd1 \
 && rm -rf /var/lib/apt/lists/*

# Installs packages first, in their own layer. Docker reuses this layer
# when only the code changes, which makes rebuilds much faster.
COPY backend/requirements.txt .

# 1. Installs our pinned packages.
# 2. "pip check" stops the build if any installed packages conflict with each other.
# 3. Removes pip itself. The running API never needs pip, and pip carries its own old
#    copies of msgpack, setuptools and urllib3 (5 HIGH CVEs). Without pip, nobody can
#    install extra packages into a running container either.
RUN pip install --no-cache-dir -r requirements.txt \
 && pip check \
 && pip uninstall -y pip

# Copies the application code, the shared "ml" package (feature engineering, SHAP,
# recommendations, drift) and the PROMOTED production model with all its artifacts.
COPY backend/app ./app
COPY ml ./ml
COPY models/churn_model.joblib models/model_metadata.json models/segmenter.joblib \
     models/reference_profile.json models/analytics.json models/customer_base.csv.gz \
     models/background.csv models/evaluation_history.json ./models/

# Tells Python where to find the "ml" package and the app where the model folder is.
ENV PYTHONPATH=/app \
    MODEL_DIR=/app/models

# Runs as a normal user instead of root, so a break-in has fewer permissions.
RUN useradd --create-home --uid 10001 appuser
USER 10001

# Documents the port the API listens on.
EXPOSE 8000

# Starts the API server. 0.0.0.0 makes it reachable from outside the container.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
