<div align="center">

# Indian Telecom Customer Churn Prediction and Retention Platform

### Predict which prepaid customers will leave, explain why, and tell the retention team what to do

[![CI/CD](https://github.com/nandithburla/indian-telecom-customer-churn-platform/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/nandithburla/indian-telecom-customer-churn-platform/actions/workflows/ci-cd.yml)
[![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![scikit-learn](https://img.shields.io/badge/ML-scikit--learn%20%7C%20XGBoost%20%7C%20SHAP-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Docker](https://img.shields.io/badge/Containers-Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-Helm%20%2B%20HPA-326CE5?logo=kubernetes&logoColor=white)](https://kubernetes.io/)
[![Amazon EKS](https://img.shields.io/badge/Cloud-Amazon%20EKS%20%2B%20ECR-FF9900?logo=amazonaws&logoColor=white)](https://aws.amazon.com/eks/)
[![Prometheus](https://img.shields.io/badge/Monitoring-Prometheus%20%2B%20Grafana-E6522C?logo=prometheus&logoColor=white)](https://prometheus.io/)

**[Live demo (temporary)](http://a3c1f44bbeebb4fbb86c94504af4a819-666319520.eu-north-1.elb.amazonaws.com)** ·
**[EDA notebook](notebooks/01_eda.ipynb)** ·
**[Screenshots of every page](#all-platform-screenshots)** ·
**[Run it locally](#quick-start)** ·
**[Pipeline runs](https://github.com/nandithburla/indian-telecom-customer-churn-platform/actions)** ·
**[Full walk-through](docs/project-explained.md)**

![Start page](docs/images/start-page.jpg)

</div>

> [!IMPORTANT]
> **The live demo is temporary:** [open the website](http://a3c1f44bbeebb4fbb86c94504af4a819-666319520.eu-north-1.elb.amazonaws.com)
> (use `http://`, not `https://`). It runs on AWS EKS using limited AWS credits (about $0.24 per hour),
> so the EKS cluster will be turned off soon to save them. **If the link does not open, it has already
> been turned off.**
> Every page and chart is shown in the [screenshots](#all-platform-screenshots), and the whole platform
> runs on any laptop with one command: `docker compose up --build` (see [Quick start](#quick-start)).

---

## Contents

- [Overview](#overview)
- [What the platform does](#what-the-platform-does)
- [Screenshots](#screenshots)
- [Results](#results)
- [How every number is calculated](#how-every-number-is-calculated)
- [Architecture](#architecture)
- [How the project runs](#how-the-project-runs)
- [Technology stack](#technology-stack)
- [Repository structure](#repository-structure)
- [Quick start](#quick-start)
- [API](#api)
- [CI/CD pipeline](#cicd-pipeline)
- [Deployment on AWS EKS](#deployment-on-aws-eks)
- [Monitoring and alerts](#monitoring-and-alerts)
- [Testing](#testing)
- [Documentation](#documentation)
- [Limitations and future work](#limitations-and-future-work)

---

## Overview

Most Indian mobile customers are **prepaid**. They never cancel a contract: they simply stop
recharging, or move their number to another operator (MNP). By the time anyone notices, the SIM has
been silent for weeks. A churn score alone does not help a retention team much; they also need to
know **why** a customer is at risk, **how much money** is at stake and **what to do**.

This platform answers all four questions and runs like a real product: tested, deployed and
monitored automatically.

**Churn rule used in this project:** a customer has churned if, in the next 60 days, there is no
recharge **and** no usage, **or** the number is ported out. This is the project's own definition.
Customers who only slow down are tracked separately and are not counted as churn.

> **Data notice:** all 20,000 customers are **simulated** by the project's own generator
> (`ml/data_generation/`). No real Jio, Airtel, Vi or BSNL records are used, and differences between
> operators or circles come from the simulation, not from the real market.

## What the platform does

| Step | What happens | How |
|---|---|---|
| Predict | Chance of leaving in the next 60 days | Best of 18 models (Logistic Regression, Random Forest, XGBoost, each with 3 ways of handling class imbalance) |
| Prioritise | Low / Medium / High risk and revenue at risk | Thresholds chosen on validation data; monthly spend x 12 x probability |
| Explain | The reasons behind each prediction | SHAP values per customer, written as plain sentences |
| Act | Up to 3 personal retention actions with contact urgency | 9 reasons confirmed by the customer's own values, plan, spend and region |
| Compare regions | Which reasons are clearly different in a circle | Two-proportion z-test (z >= 3) against the rest of India |
| Group | Customer segments | K-Means, number of groups chosen by silhouette score |
| Scale | Score a whole CSV file at once | Upload up to 25,000 customers, download the results |
| Watch | Has customer behaviour changed? Is the model still good? | PSI drift per feature, real-outcome check, Prometheus alerts |
| Improve safely | Retrain only when it helps | Quality gate, candidate vs production comparison, promotion and rollback |

## Screenshots

| Overview dashboard | Reasons for one customer (SHAP) |
|---|---|
| ![Overview dashboard](docs/images/overview-dashboard.jpg) | ![Prediction reasons](docs/images/prediction-reasons.jpg) |
| **Personal retention actions** | **Reasons by region (Jammu & Kashmir vs rest of India)** |
| ![Retention actions](docs/images/prediction-actions.jpg) | ![Retention by region](docs/images/retention-by-region.jpg) |
| **Customer insights: churn by telecom circle** | **How good is the model?** |
| ![Customer insights](docs/images/customer-insights.jpg) | ![Model quality](docs/images/model-quality.jpg) |
| **Grafana: ML model monitoring** | **GitHub Actions: one pipeline run** |
| ![Grafana ML dashboard](docs/images/grafana-ml-dashboard.jpg) | ![GitHub Actions run](docs/images/github-actions-run.jpg) |

The website has seven pages: **Start here**, **Overview dashboard**, **Check one customer**,
**Explain existing customers**, **Score many customers**, **Customer insights** and
**How good is the model?**. Every chart starts with a one-line "What this shows" takeaway, and every
technical word has an information sign with a short meaning.

### All platform screenshots

Every screenshot of the platform (84 images) is stored in [docs/images/platform](docs/images/platform),
grouped into four folders. Click a group to open it.

<details>
<summary><b>Website pages and charts</b> (60 screenshots)</summary>

**Start here page: introduction, live headline numbers and navigation**

![Start here page: introduction, live headline numbers and navigation](docs/images/platform/1-website/01-home-top.png)

**How it works**

![How it works](docs/images/platform/1-website/02-home-steps.png)

**Try it in one click**

![Try it in one click](docs/images/platform/1-website/03-home-examples.png)

**What you can do here**

![What you can do here](docs/images/platform/1-website/04-home-pages.png)

**Glossary**

![Glossary](docs/images/platform/1-website/05-home-glossary.png)

**About the data and behind the scenes**

![About the data and behind the scenes](docs/images/platform/1-website/06-home-about.png)

**Overview dashboard: headline indicators**

![Overview dashboard: headline indicators](docs/images/platform/1-website/07-dash-top.png)

**How these numbers fit together**

![How these numbers fit together](docs/images/platform/1-website/08-dash-flow.png)

**Risk levels**

![Risk levels](docs/images/platform/1-website/09-dash-risk.png)

**Chance of leaving across all customers**

![Chance of leaving across all customers](docs/images/platform/1-website/10-dash-hist.png)

**Operators compared**

![Operators compared](docs/images/platform/1-website/11-dash-operators.png)

**What happened to the customers**

![What happened to the customers](docs/images/platform/1-website/12-dash-status.png)

**Check one customer: choosing a customer**

![Check one customer: choosing a customer](docs/images/platform/1-website/13-predict-top.png)

**Customer details form**

![Customer details form](docs/images/platform/1-website/14-predict-form.png)

**Prediction verdict for SIM-007178**

![Prediction verdict for SIM-007178](docs/images/platform/1-website/15-predict-verdict.png)

**Why this prediction (SHAP)**

![Why this prediction (SHAP)](docs/images/platform/1-website/16-predict-why.png)

**Recommended retention actions**

![Recommended retention actions](docs/images/platform/1-website/17-predict-actions.png)

**Explain existing customers: filters**

![Explain existing customers: filters](docs/images/platform/1-website/18-explain-top.png)

**Reasons for all India (high risk)**

![Reasons for all India (high risk)](docs/images/platform/1-website/19-explain-india.png)

**Reasons for Jammu & Kashmir (high risk)**

![Reasons for Jammu & Kashmir (high risk)](docs/images/platform/1-website/20-explain-jk.png)

**Customer list for Jammu & Kashmir**

![Customer list for Jammu & Kashmir](docs/images/platform/1-website/21-explain-list.png)

**Explanation of an existing customer with real outcome**

![Explanation of an existing customer with real outcome](docs/images/platform/1-website/22-explain-detail.png)

**Score many customers: sample files and upload**

![Score many customers: sample files and upload](docs/images/platform/1-website/23-bulk-top.png)

**Bulk results: summary**

![Bulk results: summary](docs/images/platform/1-website/24-bulk-kpis.png)

**Bulk results: risk levels**

![Bulk results: risk levels](docs/images/platform/1-website/25-bulk-risk.png)

**Bulk results: customers**

![Bulk results: customers](docs/images/platform/1-website/26-bulk-table.png)

**Customer insights: tabs**

![Customer insights: tabs](docs/images/platform/1-website/27-insights-top.png)

**Churn rate by telecom circle**

![Churn rate by telecom circle](docs/images/platform/1-website/28-insights-circles.png)

**Churn by state**

![Churn by state](docs/images/platform/1-website/29-insights-states.png)

**Customer groups (K-Means)**

![Customer groups (K-Means)](docs/images/platform/1-website/30-insights-groups.png)

**Churn rate per group**

![Churn rate per group](docs/images/platform/1-website/31-insights-group-chart.png)

**Warning signs: explanation**

![Warning signs: explanation](docs/images/platform/1-website/32-insights-warning-intro.png)

**Warning sign: Days since last recharge**

![Warning sign: Days since last recharge](docs/images/platform/1-website/33-insights-warning-01.png)

**Warning sign: Recharge delay**

![Warning sign: Recharge delay](docs/images/platform/1-website/34-insights-warning-02.png)

**Warning sign: Change in recharge amount**

![Warning sign: Change in recharge amount](docs/images/platform/1-website/35-insights-warning-03.png)

**Warning sign: Change in usage**

![Warning sign: Change in usage](docs/images/platform/1-website/36-insights-warning-04.png)

**Warning sign: Days since SIM last used**

![Warning sign: Days since SIM last used](docs/images/platform/1-website/37-insights-warning-05.png)

**Warning sign: Network problem score**

![Warning sign: Network problem score](docs/images/platform/1-website/38-insights-warning-06.png)

**Warning sign: Call drop rate**

![Warning sign: Call drop rate](docs/images/platform/1-website/39-insights-warning-07.png)

**Warning sign: Complaints (90 days)**

![Warning sign: Complaints (90 days)](docs/images/platform/1-website/40-insights-warning-08.png)

**Warning sign: Customer-care calls (90 days)**

![Warning sign: Customer-care calls (90 days)](docs/images/platform/1-website/41-insights-warning-09.png)

**Churn by plan type**

![Churn by plan type](docs/images/platform/1-website/42-insights-plans.png)

**Revenue at risk by risk level and group**

![Revenue at risk by risk level and group](docs/images/platform/1-website/43-insights-revenue.png)

**Top customers by revenue at risk**

![Top customers by revenue at risk](docs/images/platform/1-website/44-insights-top-customers.png)

**Revenue at risk by operator**

![Revenue at risk by operator](docs/images/platform/1-website/45-insights-operator-revenue.png)

**Price-increase scenario**

![Price-increase scenario](docs/images/platform/1-website/46-insights-tariff.png)

**Data change (PSI)**

![Data change (PSI)](docs/images/platform/1-website/47-insights-psi.png)

**How good is the model: summary**

![How good is the model: summary](docs/images/platform/1-website/48-model-top.png)

**Model summary indicators**

![Model summary indicators](docs/images/platform/1-website/49-model-kpis.png)

**Right and wrong predictions**

![Right and wrong predictions](docs/images/platform/1-website/50-model-confusion.png)

**Which details matter most**

![Which details matter most](docs/images/platform/1-website/51-model-importance.png)

**How the model was chosen**

![How the model was chosen](docs/images/platform/1-website/52-model-chosen.png)

**Technical indicators**

![Technical indicators](docs/images/platform/1-website/53-model-tech-kpis.png)

**All 18 candidates**

![All 18 candidates](docs/images/platform/1-website/54-model-candidates.png)

**ROC curve**

![ROC curve](docs/images/platform/1-website/55-model-roc.png)

**Precision-recall curve**

![Precision-recall curve](docs/images/platform/1-website/56-model-pr.png)

**Thresholds**

![Thresholds](docs/images/platform/1-website/57-model-thresholds.png)

**Live data-change check**

![Live data-change check](docs/images/platform/1-website/58-model-live-drift.png)

**Data-change check of a price-increase file**

![Data-change check of a price-increase file](docs/images/platform/1-website/59-model-file-drift.png)

**Model history**

![Model history](docs/images/platform/1-website/60-model-history.png)

</details>

<details>
<summary><b>Architecture, diagrams and flowcharts</b> (9 screenshots)</summary>

**System architecture on AWS EKS**

![System architecture on AWS EKS](docs/images/platform/2-design/01-arch-system.png)

**Data flow diagram, level 0**

![Data flow diagram, level 0](docs/images/platform/2-design/02-dfd-0.png)

**Data flow diagram, level 1**

![Data flow diagram, level 1](docs/images/platform/2-design/03-dfd-1.png)

**Use case diagram**

![Use case diagram](docs/images/platform/2-design/04-usecase.png)

**Overall flow of the project**

![Overall flow of the project](docs/images/platform/2-design/05-flow-overall.png)

**Flowchart of one prediction**

![Flowchart of one prediction](docs/images/platform/2-design/06-flow-prediction.png)

**Flowchart of the retention recommendation**

![Flowchart of the retention recommendation](docs/images/platform/2-design/07-flow-retention.png)

**Flowchart of the CI/CD pipeline**

![Flowchart of the CI/CD pipeline](docs/images/platform/2-design/08-flow-cicd.png)

**Flowchart of drift detection and retraining**

![Flowchart of drift detection and retraining](docs/images/platform/2-design/09-flow-drift.png)

</details>

<details>
<summary><b>GitHub and CI/CD</b> (4 screenshots)</summary>

**GitHub repository**

![GitHub repository](docs/images/platform/3-cicd/01-github-repo.png)

**GitHub Actions: pipeline runs**

![GitHub Actions: pipeline runs](docs/images/platform/3-cicd/02-github-actions.png)

**One pipeline run: four jobs, all green**

![One pipeline run: four jobs, all green](docs/images/platform/3-cicd/03-github-run.png)

**Deploy job: OIDC login, ECR push, Helm deploy to EKS**

![Deploy job: OIDC login, ECR push, Helm deploy to EKS](docs/images/platform/3-cicd/04-github-deploy-job.png)

</details>

<details>
<summary><b>Monitoring: Prometheus, Grafana and Alertmanager</b> (11 screenshots)</summary>

**Grafana: Kubernetes infrastructure**

![Grafana: Kubernetes infrastructure](docs/images/platform/4-monitoring/01-grafana-infra.png)

**Grafana: application and model**

![Grafana: application and model](docs/images/platform/4-monitoring/02-grafana-app.png)

**Grafana: ML model monitoring**

![Grafana: ML model monitoring](docs/images/platform/4-monitoring/03-grafana-ml.png)

**Prometheus: scrape targets (3 backend pods up)**

![Prometheus: scrape targets (3 backend pods up)](docs/images/platform/4-monitoring/04-prom-targets.png)

**Prometheus: the eight alert rules**

![Prometheus: the eight alert rules](docs/images/platform/4-monitoring/05-prom-alerts.png)

**PromQL: requests per second**

![PromQL: requests per second](docs/images/platform/4-monitoring/06-prom-query-requests.png)

**PromQL: 95th percentile latency**

![PromQL: 95th percentile latency](docs/images/platform/4-monitoring/07-prom-query-latency.png)

**PromQL: predictions by risk level**

![PromQL: predictions by risk level](docs/images/platform/4-monitoring/08-prom-query-risk.png)

**PromQL: largest feature drift (PSI)**

![PromQL: largest feature drift (PSI)](docs/images/platform/4-monitoring/09-prom-query-drift.png)

**Alertmanager: alerts**

![Alertmanager: alerts](docs/images/platform/4-monitoring/10-alertmanager-alerts.png)

**Alertmanager: status and configuration**

![Alertmanager: status and configuration](docs/images/platform/4-monitoring/11-alertmanager-status.png)

</details>


## Results

Simulated data, measured once on 4,000 test customers the model had never seen.

| Measure | Value |
|---|---|
| Chosen model | Logistic Regression (C = 0.1, no resampling): best validation PR-AUC and best calibrated |
| ROC-AUC | **0.7875** |
| PR-AUC | **0.4698** (random guessing is about 0.18, so 2.6 times better) |
| Recall / precision | **64.3% / 40.1%** at threshold 0.2139 (470 of 731 leavers caught) |
| Quality gate | ROC-AUC >= 0.72, PR-AUC >= 0.40, recall >= 0.60: **passed** |

Why Logistic Regression won: the simulated churn label comes from a formula close to what logistic
regression assumes, and it gives the most trustworthy probabilities, which matter because revenue at
risk uses them directly. The result shows that the method works, not real-world accuracy. Full
comparison of all 18 candidates: [docs/model-evaluation.md](docs/model-evaluation.md).

## How every number is calculated

| Number | Calculation | Result |
|---|---|---|
| Churn rate | Customers matching the churn rule / all customers | 3,658 / 20,000 = 18.3% |
| Chance of leaving | Logistic regression probability from 23 details + 3 engineered features | 0 to 100% |
| Flagged as likely to leave | Probability >= 0.2139 (best F1 on validation) | 5,792 customers |
| Risk level | Low < 0.1275 <= Medium < 0.4444 <= High | 10,303 / 7,866 / 1,831 |
| Revenue at risk | Monthly spend x 12 x probability, summed | Rs 1.51 crore |
| Main reason | SHAP values summed into 9 reasons; a reason counts only if it adds >= 0.05 and the customer's own values confirm it | e.g. "SIM inactive" |
| Contact urgency | High risk and spend >= Rs 500: senior agent within 24 h; High: agent within 2 days; Medium: message this week; Low: app message | - |
| Clearly different region | Two-proportion z-test, z >= 3, at least 5 expected customers | J&K network problems 18.3% vs 5.3% |
| Data change (PSI) | Sum over bins of (new share - training share) x ln(new share / training share) | < 0.10 stable, > 0.25 big change |

## Architecture

![Architecture](docs/images/architecture.png)

```
Browser ─► Frontend pod (React + Nginx) ─/api─► Backend pods (FastAPI + model, SHAP, K-Means, retention, PSI)
                                                       │ /metrics
                                                       ▼
                                  Prometheus ─► Grafana (3 dashboards) and alert rules ─► Alertmanager

git push ─► GitHub Actions: data → ML tests → train + quality gate → promote → API + UI tests
          → Docker build → Trivy scan → OIDC login → ECR push → helm upgrade --atomic on EKS → verify model version
```

Details: [docs/architecture.md](docs/architecture.md).

## How the project runs

<div align="center">
<img src="docs/images/project-flow.png" alt="Project flow" width="520">
</div>

## Technology stack

| Area | Tools |
|---|---|
| Machine learning | Python 3.14, pandas, scikit-learn, XGBoost, imbalanced-learn (SMOTE), SHAP, matplotlib |
| Backend | FastAPI, Pydantic, Uvicorn, prometheus-client, JSON logging |
| Frontend | React 19, Vite, React Router, Recharts, Nginx |
| Containers and orchestration | Docker, Docker Compose, Kubernetes, Helm, Horizontal Pod Autoscaler |
| Cloud | Amazon EKS, Amazon ECR, IAM with GitHub OIDC (no stored keys) |
| CI/CD and security | GitHub Actions (actions pinned to commit SHAs), Trivy |
| Monitoring | Prometheus, PromQL, Grafana, Alertmanager (kube-prometheus-stack) |
| Testing | pytest, Vitest and Testing Library, end-to-end script |

## Repository structure

```
├── ml/                     data generation, preparation, pipeline, evaluation, SHAP, K-Means,
│                           retention rules, analytics, drift (PSI), training, promotion, tests
├── notebooks/              EDA notebook: data quality, churn patterns, correlation
├── backend/                FastAPI app: routes, schemas, ModelService, Prometheus metrics, tests
├── frontend/               React pages and components, sample CSV files, Nginx config, tests
├── helm/churn-platform/    Helm chart: deployments, services, HPA, ServiceMonitor, probes
├── helm/*.yaml             settings for the monitoring stack and metrics-server
├── k8s/demo/               load-test job that shows the HPA scaling
├── infra/aws/              eksctl cluster and node group, IAM policies, helper scripts
├── monitoring/             Prometheus alert rules, Grafana dashboards as code, Alertmanager template
├── .github/workflows/      the CI/CD pipeline (4 jobs)
├── scripts/                end-to-end checks
├── reports/                training summary and charts
├── docs/                   12 guides and screenshots
└── docker-compose.yml      run backend + frontend locally with one command
```

Every file is explained in [docs/project-explained.md](docs/project-explained.md).

## Quick start

Prerequisites: Python 3.14, Node.js 24, Docker Desktop (with Kubernetes for option 2b), kubectl, Helm.

**1. Data and model**

```bash
python -m venv .venv && .venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements-dev.txt
python -m ml.data_generation.generate_dataset
python -m ml.data_generation.generate_dataset --scenario tariff_hike
python -m ml.training.train                               # prints the candidate version
python -m ml.training.promote --version <version>
```

**2a. Docker Compose (simplest)**

```bash
docker compose up --build                                 # http://localhost:8088
```

**2b. Kubernetes on Docker Desktop with Helm**

```bash
docker compose build
helm --kube-context docker-desktop upgrade --install churn helm/churn-platform \
  -n churn-platform --create-namespace -f helm/churn-platform/values-local.yaml --wait
kubectl --context docker-desktop -n churn-platform port-forward svc/frontend 8089:80   # http://localhost:8089
```

**2c. Without containers (development)**

```bash
cd backend && uvicorn app.main:app --port 8000           # API on http://localhost:8000/docs
cd frontend && npm install && npm run dev                 # second terminal; website on http://localhost:5173
```

## API

23 endpoints under `/api` plus `/metrics`. The most used ones:

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/predict` | Probability, risk, segment, revenue at risk, SHAP reasons and actions for one customer |
| POST | `/api/predict/bulk` | Score a CSV file |
| GET | `/api/customers` | Existing customers with risk, operator, circle and reason filters |
| GET | `/api/explain/{id}` | Prediction, reasons, actions and the real outcome of an existing customer |
| GET | `/api/analytics/retention` | Reasons and actions per region and risk level, compared with the rest of India |
| GET | `/api/drift` · POST `/api/drift/check` | Live data change, or data change of an uploaded file |
| POST | `/api/monitoring/outcomes` | Model quality on real outcomes |
| GET | `/api/health/live` · `/api/health/ready` | Kubernetes probes |

All endpoints with examples: [docs/api-documentation.md](docs/api-documentation.md).

## CI/CD pipeline

Every push to `main` runs [.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml):

| Job | Steps |
|---|---|
| 1. backend-and-model | Generate both datasets, 31 ML tests, train 18 models with the quality gate, promote, 47 API tests |
| 2. frontend | Install, 15 frontend tests, production build |
| 3. build-and-scan | Build both images, Trivy report, fail on fixable CRITICAL vulnerabilities |
| 4. deploy | OIDC login to AWS, push images tagged with the commit to ECR, `helm upgrade --atomic`, check the live model version |

There are no AWS keys in GitHub: the deploy role trusts only the `main` branch of this repository
through OIDC and may only push to the two ECR repositories and read the one cluster.

To save AWS credits, automatic deploy on push is switched off in the workflow itself: the deploy job runs
only when started by hand (Actions → CI/CD → Run workflow, "deploy" ticked). Every push still runs the
tests, training, quality gate, image build and security scan; only the deploy step is skipped.

## Deployment on AWS EKS

- Region eu-north-1, Kubernetes 1.34, own VPC without a NAT gateway.
- One worker node, m7i-flex.large (2 vCPU, 8 GiB), because the account allows 2 vCPU for this project.
- Backend 2 pods, scaled to 3 by the HPA at 70% CPU; frontend 1 pod behind an AWS load balancer.
- Non-root containers, read-only file system for the backend, liveness and readiness probes, resource limits.
- Load test: 8,216 requests in 3 minutes, 0 failed, backend scaled from 2 to 3 pods.
- Cost while running: about $0.24 per hour. **The current deployment is temporary and will be turned off
  to save AWS credits**; the live link then stops working. The cluster can be created again at any time
  with the steps below.

Step-by-step set-up and clean-up: [docs/eks-setup.md](docs/eks-setup.md) and [infra/aws/README.md](infra/aws/README.md).

## Monitoring and alerts

Three Grafana dashboards (Kubernetes infrastructure, application and model, ML model monitoring) and
eight Prometheus alert rules:

| Alert | Fires when |
|---|---|
| ChurnApiDown | No backend pod is up for 2 minutes |
| ChurnApiHighErrorRate | More than 5% of requests fail (5xx) for 5 minutes |
| ChurnApiSlowResponses | 95th percentile response time above 1 second for 5 minutes |
| ChurnPodRestarting | More than 3 restarts in 15 minutes |
| ChurnBackendAtMaxReplicas | The HPA is at its maximum for 10 minutes |
| ChurnFeatureDriftSignificant | Largest live PSI above 0.25 for 5 minutes |
| ChurnModelPerformanceDegraded | Live PR-AUC more than 0.05 below training |
| ChurnHighRiskShareSpike | Over half of the last 30 minutes' predictions are High risk |

Example PromQL:

```promql
sum by (route) (rate(http_requests_total{route!~"/health.*|/metrics"}[5m]))
histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))
sum by (risk_level) (increase(churn_predictions_total[30m]))
max by (feature) (churn_feature_drift_psi)
```

Grafana and Prometheus are not public; open them with `infra/aws/open-monitoring.ps1` (private
port-forward). Guide: [docs/monitoring-guide.md](docs/monitoring-guide.md).

## Testing

```bash
pytest ml/tests -q            # 31 ML tests
cd backend && pytest -q       # 47 API tests
cd frontend && npm test       # 15 frontend tests
python scripts/e2e_test.py --base-url http://localhost:8088   # 13 end-to-end checks (run against a deployment)
```

The ML, API and frontend tests run in the pipeline on every push. Results:
[docs/testing-report.md](docs/testing-report.md).

## Documentation

| Document | Contents |
|---|---|
| [project-explained.md](docs/project-explained.md) | Every folder, file, model and flow in plain language |
| [dataset-documentation.md](docs/dataset-documentation.md) | Data dictionary, churn rule, simulation, data-quality issues, tariff scenario |
| [ml-methodology.md](docs/ml-methodology.md) | Pipeline, imbalance, selection, thresholds, SHAP, segments, drift, retraining |
| [model-evaluation.md](docs/model-evaluation.md) | All 18 candidates, test results, confusion matrix, importance, limitations |
| [api-documentation.md](docs/api-documentation.md) | Every endpoint, errors, Prometheus metrics |
| [architecture.md](docs/architecture.md) | Components, flows, folder structure, technology choices |
| [deployment-guide.md](docs/deployment-guide.md) | Local, Compose, Kubernetes/Helm, CI/CD, AWS cost estimate |
| [eks-setup.md](docs/eks-setup.md) | Step-by-step EKS, OIDC role, monitoring and clean-up |
| [monitoring-guide.md](docs/monitoring-guide.md) | Dashboards, alert rules, PromQL, troubleshooting |
| [security-findings.md](docs/security-findings.md) | Trivy results and fixes |
| [testing-report.md](docs/testing-report.md) | Actual test results |
| [viva-notes.md](docs/viva-notes.md) | Questions and answers |

## Limitations and future work

**Limitations**

- Simulated data: real operator data needs retraining and may show different drivers.
- Moderate precision (about 40%) by design: missing a leaver costs more than an extra call.
- Customer groups overlap (silhouette 0.17), so they describe tendencies only.
- Retention actions are transparent rules; their effect on churn has not been measured yet.
- One worker node; Alertmanager has no e-mail receiver configured yet; no login.
- The live demo is temporary: the AWS deployment will be turned off to save credits.

**Future work:** A/B testing of retention offers with a control group, uplift modelling, a real
outcome feed for continuous evaluation, role-based login, Alertmanager notifications, a second node
and HTTPS with a domain name.

---

<div align="center">

Built by **Burla Nandith** · [GitHub](https://github.com/nandithburla)

</div>
