# Architecture and Project Structure

## 1. What the platform does

Predicts which Indian prepaid telecom customers are likely to churn, **explains why** (SHAP),
**ranks them by risk and revenue at risk**, **suggests retention actions**, segments customers,
and **monitors** both the application and the model (data drift, real-outcome performance).
Machine Learning is the core; Docker, Kubernetes, Helm, CI/CD and Prometheus/Grafana deploy,
automate, scale and monitor it.

## 2. High-level architecture

```
                    ┌────────────────────────── Kubernetes (Docker Desktop → EKS), installed with Helm ──────────────────────────┐
 Browser ──HTTP──►  │  frontend pods: React + Nginx ──/api──► backend pods: FastAPI + ModelService      ◄── HPA (2–3 pods, CPU)   │
                    │                                           │  loads once at startup:                                         │
                    │                                           │   churn_model.joblib (features+preprocess+model)               │
                    │                                           │   SHAP explainer, segmenter, analytics, drift reference          │
                    │                                           └─/metrics──► Prometheus ──► Grafana (infra, app, ML dashboards)   │
                    │                                                              └──► alert rules ──► Alertmanager               │
                    └──────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
                                                        ▲ helm upgrade --install (images = commit SHA)
 git push ──► GitHub Actions: data → ML tests → train 18 models + quality gate → promote → API tests → frontend tests
                              → Docker build → Trivy report + gate → ECR → EKS → verify model version
```

## 3. Main flows

**Offline training (`ml/`):** simulated data, then validation and cleaning, then a 60/20/20 split,
then 18 candidates, then the best on validation (PR-AUC, then calibration), then thresholds from
validation, then a single test evaluation with the quality gate, then SHAP importance, segmentation,
analytics and the drift reference, then a candidate version in `models/registry/`, then **controlled
promotion** to `models/` (the production copy).

**Prediction (`backend/`):**
1. The React page posts customer data to `/api/predict`.
2. Pydantic validates it.
3. `ModelService` runs the saved pipeline, which adds the engineered features, imputes, encodes and predicts.
4. It then assigns the risk level (validation thresholds) and the segment (K-Means), computes revenue at risk, explains the prediction with SHAP and applies the recommendation rules.
5. Prometheus metrics and the live drift window are updated.

**Monitoring:** Prometheus scrapes `/metrics` every 15 s through the ServiceMonitor. Grafana shows
the 3 dashboards. Alert rules cover API health, restarts, HPA capacity, drift (PSI > 0.25),
measured degradation and high-risk spikes.

## 4. Folder structure

```
indian-telecom-customer-churn-platform/
├── .github/workflows/ci-cd.yml   CI/CD pipeline (4 jobs, SHA-pinned actions, OIDC to AWS)
├── ml/                           Machine learning (the core)
│   ├── data_generation/          Simulated dataset generator (normal + tariff-hike scenario)
│   ├── features.py               Column lists + engineered features (FeatureEngineer transformer)
│   ├── data_prep.py              Validation, cleaning, leakage guard, stratified split
│   ├── pipeline.py               Preprocessing + the 18 candidate models
│   ├── evaluation.py             Metrics, PR-AUC, thresholds from validation, curves
│   ├── explain.py                SHAP explanations (per customer and global)
│   ├── segmentation.py           K-Means segments with silhouette-based k
│   ├── business.py               Revenue at risk
│   ├── retention.py              Personal retention actions + reasons per region
│   ├── analytics.py              Dashboard analytics from the scored customer base
│   ├── reporting.py              EDA and evaluation charts
│   ├── registry.py               Model versions, artifacts, evaluation history
│   ├── monitoring/drift.py       PSI drift detection
│   ├── training/train.py         Train, compare, evaluate, gate, save candidate
│   ├── training/promote.py       Controlled promotion and rollback
│   └── tests/                    31 ML tests
├── backend/                      FastAPI application
│   ├── app/api/routes/           health, predict, customers, analytics, model, monitoring
│   ├── app/services/model_service.py   All ML logic used by the API
│   ├── app/schemas/              Pydantic request/response models
│   ├── app/core/                 Settings (env vars) and JSON logging
│   ├── app/monitoring/metrics.py Prometheus metrics + request middleware
│   ├── tests/                    41 API tests
│   └── Dockerfile                Non-root, pip removed, ships the ml package + model
├── frontend/                     React (Vite) dashboard: 6 sections, Recharts, 10 tests, Nginx image
├── helm/
│   ├── churn-platform/           Helm chart for the app (values.yaml for EKS, values-local.yaml)
│   ├── monitoring-values*.yaml   kube-prometheus-stack settings
│   └── metrics-server-values.yaml
├── monitoring/                   Alert rules + 3 Grafana dashboards (generated by build_dashboards.py)
├── k8s/demo/load-test-job.yaml   Load test for the HPA demo
├── scripts/e2e_test.py           End-to-end test against a running deployment
├── reports/                      EDA and evaluation charts + training summary (committed)
├── data/, models/                Generated data and models (not committed; rebuilt from code)
├── docs/                         All documentation
└── docker-compose.yml            Local full stack
```

## 5. Technology choices

| Area | Tool | Why |
|---|---|---|
| ML | scikit-learn, XGBoost (`xgboost-cpu`), imbalanced-learn | Standard, explainable models; small CPU build of XGBoost; SMOTE |
| Explainability | SHAP | Per-customer reasons and global importance |
| API | FastAPI + Pydantic | Fast, typed validation, automatic Swagger docs |
| Frontend | React + Vite + React Router + Recharts | Component-based UI, lazy-loaded pages, light charts |
| Tests | pytest, Vitest + Testing Library, e2e script | Each layer tested separately and end to end |
| Containers | Docker (multi-stage frontend, non-root, pip-less backend) | Same image everywhere |
| Security scan | Trivy (report + gate) | Blocks images with fixable CRITICAL CVEs |
| CI/CD | GitHub Actions | Tests → gate → build → scan → deploy on every push |
| Registry / cloud | Amazon ECR, Amazon EKS, IAM + GitHub OIDC | Managed Kubernetes; no stored AWS keys |
| Orchestration | Kubernetes + Helm | Self-healing, rolling updates, HPA; one reusable chart |
| Monitoring | Prometheus, PromQL, Grafana, Alertmanager | Metrics, dashboards and alerts as code |

## 6. Security in the design

- Containers run as **non-root** with **no Linux capabilities**. The backend filesystem is **read-only**.
- No Kubernetes API token is mounted.
- The backend is internal-only (ClusterIP). Only the frontend is exposed.
- pip is **removed** from the backend image, and Trivy's gate blocks fixable CRITICAL CVEs.
- **No secrets in Git:** AWS access is through GitHub OIDC, and optional app secrets are passed at install time.
- Uploads are size-, type- and row-limited and processed in memory. Logs contain no customer data.
- All GitHub Actions are pinned to full commit SHAs.
