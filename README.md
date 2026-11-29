# Indian Telecom Customer Churn Prediction and Retention Platform

A cloud-native platform that predicts which Indian prepaid telecom customers are likely
to leave, and is built to explain why, estimate revenue at risk, and suggest a retention
action. It is containerised with Docker, deployed on Kubernetes (local cluster → AWS EKS),
automated with GitHub Actions, and monitored with Prometheus and Grafana.

> **Data notice:** The dataset is **simulated** by `ml/data_generation/generate_dataset.py`.
> It is not real Jio, Airtel, Vi or BSNL customer data.

## Current status

**Stage 1 — thin application + DevOps pipeline** (in progress)

| Part | Status |
|---|---|
| Simulated dataset generator (fixed seed) | ✅ Basic version |
| Baseline model (Logistic Regression) with quality gate | ✅ |
| FastAPI backend: `/api/predict`, `/api/model-info`, health, `/metrics` | ✅ 10 pytest tests |
| React prediction page | ✅ |
| Docker images + docker-compose | ✅ |
| Kubernetes manifests (local cluster) | ✅ Running on Docker Desktop Kubernetes |
| HPA autoscaling | ✅ Scaled 2 → 6 pods in a local load test |
| Prometheus + Grafana via Helm, first dashboard, alert rules | ✅ Verified locally |
| GitHub Actions CI/CD (test → gate → build → Trivy → ECR → EKS) | ✅ Runs on every push to `main`. The ECR/EKS deploy job stays off until AWS is set up. Scan results: [docs/security-findings.md](docs/security-findings.md) |
| AWS ECR + EKS deployment | ⏳ Needs AWS setup ([docs/eks-setup.md](docs/eks-setup.md)) |

**Stage 2** (main ML work): realistic data, tariff-hike dataset, EDA, model comparison,
SHAP, revenue at risk, recommendations, circle-wise analysis, CSV bulk prediction, drift
detection, controlled retraining.

## Architecture

See [docs/architecture.md](docs/architecture.md) for the full diagram and folder structure.

```
React (Nginx) ──/api──► FastAPI + ML model ──/metrics──► Prometheus ──► Grafana
                                                             └──► Alertmanager
GitHub push ──► GitHub Actions ──► tests ─► model quality gate ─► Docker build ─► Trivy ─► ECR ─► EKS
```

## Prerequisites

| Tool | Version used | Needed for |
|---|---|---|
| Python | 3.14 | ML training and backend (the pinned scikit-learn needs a recent Python) |
| Node.js / npm | 24 / 11 | Frontend |
| Docker Desktop | with **Kubernetes enabled** | Containers and the local cluster |
| kubectl | 1.36 | Kubernetes commands (includes kustomize, `-k`) |
| Helm | 4.x | Installing Prometheus, Grafana and metrics-server |
| AWS CLI + eksctl | latest | Only for the cloud demo ([docs/eks-setup.md](docs/eks-setup.md)) |

> Windows note: if `docker` prints nothing in PowerShell, check for a stray file named
> `docker` without an extension in `C:\Windows\System32` that hides the real command.

## Run locally

### 1. Python environment, data and model

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r ml/requirements.txt -r backend/requirements-dev.txt

python -m ml.data_generation.generate_dataset --rows 5000 --seed 42
python -m ml.training.train
```

Train the model before running the backend, its tests or Docker. They all need `models/`.
Optional settings: copy `.env.example` to `.env`. It works unchanged.

### 2. Backend and tests

```bash
cd backend
pytest -q
uvicorn app.main:app --reload --port 8000     # API docs: http://localhost:8000/docs
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev                                   # http://localhost:5173
```

### 4. Docker (both services together)

```bash
docker compose up --build                     # http://localhost:8088
```

### 5. Local Kubernetes (Docker Desktop)

Build the images first (`docker compose build`). Docker Desktop's cluster can use them directly.

```bash
kubectl --context docker-desktop apply -k k8s/
kubectl --context docker-desktop -n churn-platform port-forward svc/frontend 8089:80
# open http://localhost:8089
```

`-k` applies everything listed in `k8s/kustomization.yaml`, with the namespace first.

HPA demo (sends load for 3 minutes, then watch pods being added):

```bash
kubectl --context docker-desktop apply -f k8s/demo/load-test-job.yaml
kubectl --context docker-desktop -n churn-platform get hpa backend --watch
```

Monitoring setup: see [docs/monitoring.md](docs/monitoring.md).

## Project structure

```
.github/workflows/   CI/CD pipeline
backend/             FastAPI app (routes, schemas, services, monitoring) + tests
frontend/            React app + Nginx config
ml/                  Dataset generator, training, shared feature list
k8s/                 Kubernetes manifests for the app (+ demo/ load test)
helm/                Helm values for Prometheus/Grafana and metrics-server
monitoring/          ServiceMonitor, alert rules, Grafana dashboards
docs/                Architecture, monitoring, EKS setup and viva notes
```

## Tech stack

Python · pandas · scikit-learn · FastAPI · React · Docker · Kubernetes · Helm ·
GitHub Actions · Trivy · Amazon ECR · Amazon EKS · Prometheus · Grafana · Alertmanager
