# Indian Telecom Customer Churn Prediction and Retention Platform

An end-to-end machine-learning platform for Indian **prepaid** telecom. It predicts which customers
will churn, **explains why** (SHAP), ranks them by **risk and revenue at risk**, **recommends
retention actions**, segments customers and **monitors data drift and model quality**. It is deployed
with Docker, Helm and Kubernetes, automated with GitHub Actions and monitored with Prometheus and Grafana.

> **Data notice:** all customer data is **simulated** (`ml/data_generation/`). It is not real
> Jio, Airtel, Vi or BSNL customer data, and operator differences are random simulation effects.

![Executive dashboard](docs/images/dashboard.png)

## Problem statement

Prepaid customers rarely "cancel"; they simply stop recharging or port their number to another
operator. Retention teams need to know **who** is likely to leave, **why**, **how much revenue** is
at stake and **what to do**, early enough to act. A plain churn score answers only the first question.

**Project churn definition:** no recharge **and** no usage for 60 consecutive days, **or** ported out.
This is our own assumption, not an official definition. Partial inactivity is tracked separately.

## What the platform does

| Capability | How |
|---|---|
| Churn probability | Best of 18 candidates (Logistic Regression, Random Forest, XGBoost × none / class-weight / SMOTE) |
| Risk level | Low / Medium / High from thresholds **chosen on validation data** |
| Explanation | SHAP: per-customer reasons and global importance (not causal proof) |
| Retention actions | Transparent rules driven by each customer's top SHAP risk factors |
| Revenue at risk | Monthly ARPU × 12 months × probability (expected exposure, not guaranteed loss) |
| Segmentation | K-Means (k chosen by silhouette score) |
| Analytics | Operator, circle, state, segment, recharge, usage, network, complaint and tariff-hike analysis |
| Bulk prediction | CSV upload → scored CSV download |
| Drift and quality | PSI drift per feature; real-outcome evaluation; Prometheus alerts |
| Controlled retraining | Quality gate → candidate vs production comparison → promotion or rejection → rollback |

## Results (simulated data, test split, used once)

| Metric | Value |
|---|---|
| Selected model | Logistic Regression (C=0.1, no resampling), the best validation PR-AUC and best calibrated |
| ROC-AUC | **0.7875** |
| PR-AUC | **0.4698** (random ≈ 0.18) |
| Recall / precision | **64.3% / 40.1%** at threshold 0.214 |
| Quality gate | ROC-AUC ≥ 0.72, PR-AUC ≥ 0.40, recall ≥ 0.60: **passed** |

The trees were close but not better on this data. Full comparison and discussion:
[docs/model-evaluation.md](docs/model-evaluation.md).

![Model insights](docs/images/model-insights.png)

## Architecture

```
Browser ─► React + Nginx ─/api─► FastAPI + ModelService (model, SHAP, segments, analytics, drift)
                                         │ /metrics
                                         ▼
                        Prometheus ─► Grafana (infra · app · ML dashboards) ─► Alertmanager

git push ─► GitHub Actions: data → ML tests → train + quality gate → promote → API + UI tests
          → Docker build → Trivy report/gate → ECR → Helm deploy to EKS → verify model version
```

Details: [docs/architecture.md](docs/architecture.md).

## Technology stack

| Area | Tools |
|---|---|
| ML | Python 3.14, pandas, scikit-learn, XGBoost (`xgboost-cpu`), imbalanced-learn (SMOTE), SHAP, matplotlib |
| Backend | FastAPI, Pydantic, Uvicorn, prometheus-client, JSON logging |
| Frontend | React 19, Vite, React Router, Recharts |
| Testing | pytest (78 tests), Vitest + Testing Library (15), end-to-end script (13 checks) |
| DevOps | Git, GitHub Actions (SHA-pinned), Docker, Trivy, Helm, Kubernetes, HPA |
| Cloud | Amazon ECR, Amazon EKS, IAM with GitHub OIDC (no stored keys) |
| Monitoring | Prometheus, PromQL, Grafana, Alertmanager (kube-prometheus-stack) |

## Quick start

Prerequisites: Python 3.14, Node.js 24, Docker Desktop (with Kubernetes for option 3), kubectl, Helm.

```bash
# 1. Environment, data and model
python -m venv .venv && .venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements-dev.txt
python -m ml.data_generation.generate_dataset
python -m ml.data_generation.generate_dataset --scenario tariff_hike
python -m ml.training.train                               # prints the candidate version
python -m ml.training.promote --version <version>

# 2a. Docker Compose (simplest)
docker compose up --build                                 # http://localhost:8088

# 2b. Or Kubernetes (Docker Desktop) with Helm
docker compose build
helm --kube-context docker-desktop upgrade --install churn helm/churn-platform \
  -n churn-platform --create-namespace -f helm/churn-platform/values-local.yaml --wait
kubectl --context docker-desktop -n churn-platform port-forward svc/frontend 8089:80   # http://localhost:8089
```

Tests:

```bash
pytest ml/tests -q            # 31 ML tests
cd backend && pytest -q       # 47 API tests
cd frontend && npm test       # 10 UI tests
python scripts/e2e_test.py --base-url http://localhost:8088   # 13 end-to-end checks
```

Swagger API docs: http://localhost:8000/docs. Monitoring setup: [docs/monitoring-guide.md](docs/monitoring-guide.md).
HPA demo: `kubectl apply -f k8s/demo/load-test-job.yaml`.

![Customer analytics](docs/images/analytics.png)

## Frontend pages (plain language, for non-experts)

Every page starts with a short introduction, every chart with a one-line "What this shows" takeaway, and every
technical word has an ⓘ tooltip with a 2–4 word meaning (glossary in `frontend/src/utils/glossary.js`).

1. **Start here:** what the platform does, live headline numbers, how it works in 4 steps, one-click examples, glossary.
2. **Overview dashboard:** customers, who left, who is flagged, high risk, revenue at risk, how the numbers fit together.
3. **Check one customer:** pick an example or load an ID → verdict in words, reasons (SHAP), suggested actions.
4. **Explain existing customers:** filter by risk, region and main reason; why customers there leave (vs the rest of India); personal actions and what really happened.
5. **Score many customers:** download a sample CSV, upload, summary, results download.
6. **Customer insights:** regions, customer groups (K-Means), warning signs, money at risk, price-increase scenario.
7. **How good is the model?:** leavers caught, correct alerts, right/wrong table, how the model was chosen; full
   technical detail (18-model comparison, curves, thresholds, drift, outcome check, history) in a collapsible section.

## DevOps and security

- **CI/CD:** every push runs data generation, ML tests, training with the quality gate, controlled
  promotion, API and UI tests, image builds and Trivy. The deploy job (ECR → Helm on EKS → model
  version check) runs on `main` when `AWS_DEPLOY_ENABLED=true`.
- **Kubernetes:** non-root containers with no capabilities, a read-only backend filesystem,
  startup/readiness/liveness probes, resource limits, an HPA (backend 2–3 pods in phase 1) and an internal-only backend.
- **AWS:** running on Amazon EKS in eu-north-1 (one worker node in phase 1), images in ECR, Prometheus
  and Grafana on the cluster, and an IAM policy that explicitly denies any action on another project's
  resources in the same account. Details: [infra/aws/README.md](infra/aws/README.md).

  ![Live prediction on EKS](docs/images/eks-prediction.jpg)
- **Security scans:** frontend has **0 HIGH / 0 CRITICAL**. Backend has **0 CRITICAL**, with 53 HIGH in
  Debian packages that have no fix yet, documented in [docs/security-findings.md](docs/security-findings.md).
- **No secrets in Git:** AWS access uses GitHub OIDC; all actions are pinned to commit SHAs.

## Documentation

| Document | Contents |
|---|---|
| [dataset-documentation.md](docs/dataset-documentation.md) | Data dictionary, churn rule, simulation, data-quality issues, tariff scenario |
| [ml-methodology.md](docs/ml-methodology.md) | Pipeline, imbalance, selection, thresholds, SHAP, segments, drift, retraining |
| [model-evaluation.md](docs/model-evaluation.md) | All 18 candidates, test results, confusion matrix, importance, limitations |
| [api-documentation.md](docs/api-documentation.md) | Every endpoint, errors, Prometheus metrics |
| [architecture.md](docs/architecture.md) | Components, flows, folder structure, technology choices |
| [deployment-guide.md](docs/deployment-guide.md) | Local, Compose, Kubernetes/Helm, CI/CD, AWS cost estimate |
| [eks-setup.md](docs/eks-setup.md) | Step-by-step EKS, OIDC role, monitoring and cleanup |
| [monitoring-guide.md](docs/monitoring-guide.md) | Dashboards, alert rules, PromQL, troubleshooting |
| [security-findings.md](docs/security-findings.md) | Trivy results and fixes |
| [testing-report.md](docs/testing-report.md) | Actual test results |
| [viva-notes.md](docs/viva-notes.md) | Questions and answers for the viva |

## Project status

| Item | Status |
|---|---|
| Dataset, ML pipeline, SHAP, segments, recommendations, revenue at risk, drift, retraining | ✅ Done and tested |
| Backend API, bulk CSV, React frontend (6 sections) | ✅ Done and tested |
| Docker, Trivy, Helm, Kubernetes, HPA, Prometheus, Grafana, alerts | ✅ Verified locally (Docker Desktop) |
| GitHub Actions CI | ✅ Runs on every push |
| AWS ECR/EKS deployment | ✅ Deployed on EKS (eu-north-1, 1 node): 13/13 end-to-end checks, HPA 2 → 3, monitoring live |
| GitHub Actions deploy job | ✅ First CI deploy succeeded (run #14, commit `f003c69`): OIDC login, ECR push, Helm revision 2, model version verified. Every push to `main` now deploys automatically after tests, quality gate and Trivy scan; manual "Run workflow" + "deploy" also works |

## Limitations

- Simulated data: real operator data would need retraining and may show different drivers.
- Moderate precision (about 40%); overlapping segments (silhouette 0.17).
- Recommendations are rules whose effect on churn has not been measured.
- No login and no Alertmanager e-mail/Slack receiver yet.

## Future improvements

A/B testing of retention offers, uplift modelling, a real label feed for continuous evaluation,
role-based login (Admin and Analyst), Alertmanager notifications and HTTPS with a domain name for the EKS load balancer.
