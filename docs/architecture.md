# Architecture and Project Structure

This document explains how the platform is built, how its parts talk to each other,
and why the folders are organised the way they are.

## 1. What the platform does

The platform predicts which Indian prepaid telecom customers are likely to leave,
explains why, estimates the revenue at risk, and suggests a retention action.
It is deployed with Docker and Kubernetes, updated through a CI/CD pipeline, and
monitored with Prometheus and Grafana.

**Main idea:** Machine Learning is the core of the project. DevOps is the foundation
that deploys, automates, scales and monitors the ML solution.

## 2. High-level architecture

```
                         ┌──────────────────────────────────────────────┐
                         │            Kubernetes (kind → EKS)           │
                         │                                              │
 User (browser) ───────► │  Frontend pod (React + Nginx)                │
                         │        │  /api/* requests                    │
                         │        ▼                                     │
                         │  Backend pods (FastAPI + ML model)  ◄── HPA  │
                         │        │  /metrics                           │
                         │        ▼                                     │
                         │  Prometheus ──► Grafana dashboards           │
                         │        │                                     │
                         │        └──► Alertmanager (alerts)            │
                         └──────────────────────────────────────────────┘
                                         ▲
                                         │ deploys new image
 Developer ── git push ──► GitHub ──► GitHub Actions
                                         │ tests → model quality check →
                                         │ docker build → Trivy scan → ECR
                                         ▼
                                    Amazon ECR (images)
```

### How a prediction flows

1. The user fills in customer details on the React page.
2. The frontend sends a `POST /api/predict` request.
3. FastAPI validates the input with Pydantic.
4. The predictor service passes the data to the saved scikit-learn pipeline.
5. The pipeline preprocesses the data and returns a churn probability.
6. The API converts the probability into a risk level and sends the result back.
7. The request is counted in Prometheus metrics, which Grafana displays.

### How the ML model gets into production

1. `ml/data_generation` creates the simulated dataset with a fixed random seed.
2. `ml/training` trains the model, evaluates it, and saves the model with its metadata.
3. A quality gate fails the pipeline if the model's ROC-AUC or recall is below the set threshold.
4. The backend Docker image is built **with** the approved model file inside it.
5. Each image is tagged with the Git commit, so we always know which code and model is running.

## 3. Folder structure

```
indian-telecom-churn-prediction-platform/
├── .github/workflows/        CI/CD pipelines (GitHub Actions)
├── backend/                  FastAPI application
│   ├── app/
│   │   ├── api/routes/       API endpoints (health, predict, model-info)
│   │   ├── core/             Configuration (settings from environment variables)
│   │   ├── monitoring/       Prometheus metrics definitions
│   │   ├── schemas/          Pydantic request/response models
│   │   ├── services/         Business and ML prediction logic
│   │   └── main.py           Creates the FastAPI app and connects everything
│   ├── tests/                pytest tests for the API
│   ├── Dockerfile            Builds the backend container image
│   └── requirements.txt      Backend Python packages
├── frontend/                 React (Vite) dashboard
│   ├── src/
│   │   ├── api/              Functions that call the backend
│   │   ├── components/       Reusable UI pieces
│   │   └── pages/            Full pages (Prediction, later Dashboard, etc.)
│   ├── Dockerfile            Builds the React app and serves it with Nginx
│   └── nginx.conf            Serves the app and forwards /api to the backend
├── ml/                       Machine Learning code
│   ├── data_generation/      Simulated Indian telecom dataset generator
│   ├── training/             Model training, evaluation and quality gate
│   ├── features.py           Single list of features shared by training and API
│   └── requirements.txt      ML Python packages
├── data/                     Generated datasets (CSV files are not committed)
├── models/                   Trained model + metadata (built, not committed)
├── k8s/                      Kubernetes manifests for our application
├── helm/                     Helm values for installing Prometheus + Grafana
├── monitoring/
│   ├── prometheus/           Alert rules
│   └── grafana/dashboards/   Grafana dashboard JSON files
├── docs/                     Architecture, dataset notes, viva notes
├── docker-compose.yml        Runs frontend + backend locally with one command
├── .env.example              Example environment variables (placeholders only)
├── .gitignore                Files Git should not track
└── README.md                 Project overview and how to run it
```

### Why this layout

| Folder | Why it is separate |
|---|---|
| `ml/` | Training code runs **offline**. The API only loads the finished model, so training code never runs inside the web server. |
| `backend/app/api/routes` | Routes only handle HTTP. They stay small and easy to read. |
| `backend/app/services` | Holds the actual logic, so it can be tested without HTTP. |
| `backend/app/schemas` | Input validation lives in one place. Bad input is rejected before it reaches the model. |
| `data/`, `models/` | These are **outputs** of code. They are rebuilt from code with a fixed seed, so they are not committed to Git. |
| `k8s/` vs `helm/` | `k8s/` holds our own app's manifests, written by hand so we can explain each one. `helm/` installs third-party tools (Prometheus, Grafana) that are too big to write by hand. |
| `monitoring/` | Dashboards and alert rules are saved as code, so they can be version-controlled and re-applied. |

## 4. Technologies and responsibilities

| Area | Tool | Responsibility |
|---|---|---|
| ML | Python, Pandas, NumPy, scikit-learn | Data processing, training, prediction |
| ML (Stage 2) | XGBoost, SHAP, imbalanced-learn | Stronger model, explanations, SMOTE on training data only |
| Backend | FastAPI, Pydantic, Uvicorn | REST API, input validation, web server |
| Frontend | React, Vite | Dashboard and forms |
| Testing | pytest | Automated API and model tests |
| Version control | Git, GitHub | Source code and history |
| CI/CD | GitHub Actions | Test → quality check → build → scan → push → deploy |
| Containers | Docker | Package frontend and backend |
| Security | Trivy | Scan images for known vulnerabilities |
| Registry | Amazon ECR | Store Docker images |
| Orchestration | Kubernetes (kind locally, EKS in cloud) | Run, scale and heal containers |
| Packaging | Helm | Install Prometheus and Grafana |
| Monitoring | Prometheus, PromQL | Collect and query metrics |
| Dashboards | Grafana | Visualise metrics |
| Alerts | Alertmanager | Send alerts when rules fire |
| Scaling | HPA | Add or remove backend pods based on CPU |

## 5. Development workflow

**Stage 1 — Thin app and full DevOps pipeline (current stage)**

1. Basic simulated dataset → basic model → API → React page.
2. Run everything locally (Python + `npm run dev`, then `docker compose`).
3. Deploy to a local Kubernetes cluster (kind).
4. CI on every push: tests, model quality gate, Docker build, Trivy scan.
5. CD: push images to ECR and deploy to EKS (only for the final cloud demo, to save cost).
6. Install Prometheus + Grafana with Helm and add the first dashboard.

**Stage 2 — Main ML development**

Realistic dataset with noise, a tariff-hike dataset, EDA, model comparison
(Logistic Regression, Random Forest, XGBoost), SHAP, revenue at risk, recommendations,
circle-wise analysis, CSV bulk prediction, drift detection and controlled retraining.

**Stage 3 — Integration and validation**

Login (Admin and Analyst roles), all dashboards, alerts, the HPA demo and the full end-to-end demo.

## 6. Cost and safety notes

- Develop on **kind** locally. Create EKS only for the final demo and delete it the same day.
- Set an **AWS Budget alert** before creating any AWS resource.
- AWS credentials live only in **GitHub Secrets**, never in the repository.
