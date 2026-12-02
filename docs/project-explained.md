# The Whole Project, Explained

**Indian Telecom Customer Churn Prediction and Retention Platform** — a complete walk-through for
explaining the project: what every folder and file does, how they connect, which models are used,
and how one request travels through the system. Written in plain language; every technical word has
a short meaning in brackets the first time it appears.

---

## 1. The project in one minute

Telecom companies lose customers every month. A customer who stops using the SIM or moves to another
operator is called **churn** (customer leaving). This platform:

1. **Creates** a realistic but **simulated** dataset of 20,000 Indian prepaid customers (no real data is used).
2. **Trains and compares 18 machine-learning models** and keeps the best one.
3. **Predicts** for any customer how likely they are to leave in the next 60 days, and puts them in
   Low / Medium / High risk.
4. **Explains why** with SHAP (each factor's influence), **groups** customers with K-Means
   (automatic customer grouping), estimates **revenue at risk** (money likely lost) and **suggests
   retention actions** (ways to keep the customer).
5. **Watches the incoming data** with PSI (data change score) to notice when customers start behaving
   differently, for example after a price increase.
6. Runs as a **website** (React frontend + FastAPI backend) in **Docker containers** (packaged apps),
   on **Kubernetes** (container manager) in **AWS EKS** (Amazon's managed Kubernetes), deployed
   automatically by **GitHub Actions** (automatic build pipeline), and monitored with **Prometheus**
   (metrics collector) and **Grafana** (monitoring dashboards).

ML is the core; DevOps makes it reliable, repeatable and observable.

---

## 2. The big picture (how everything connects)

```
                    ┌──────────────────────────── DEVELOPMENT ─────────────────────────────┐
                    │  ml/data_generation ──► data/*.csv ──► ml/training/train.py           │
                    │        (simulate)        (dataset)      (compare 18 models)           │
                    │                                              │                        │
                    │                                              ▼                        │
                    │                       models/registry/<version>/ ──► promote.py ──► models/
                    │                       (candidate model + files)    (quality check)  (production)
                    └──────────────────────────────────────────────────────────────────────┘
                                                                   │ copied into the image
 Browser                                                           ▼
 ┌────────┐   HTTP   ┌──────────────────────┐  /api/*  ┌──────────────────────────────────┐
 │ User   │ ───────► │ Frontend container   │ ───────► │ Backend container (FastAPI)      │
 │        │ ◄─────── │ Nginx + React pages  │ ◄─────── │ ModelService: model, SHAP,       │
 └────────┘          └──────────────────────┘          │ K-Means, revenue, actions, PSI   │
                                                       └──────────────┬───────────────────┘
                                                                      │ /metrics
                                                                      ▼
                                       Prometheus ──► Grafana (3 dashboards)
                                            └──────► alert rules ──► Alertmanager

 Delivery: git push ─► GitHub Actions (test ► train ► quality gate ► build ► Trivy scan)
           ─► Amazon ECR (image store) ─► Helm upgrade ─► EKS cluster (1 node, 2 vCPU)
```

---

## 3. Categories and file counts

The repository holds **149 files** (counted with `git ls-files`, including this one). Generated files such as the dataset
CSVs and the trained model files are **not** committed; they are recreated by the pipeline.

| # | Category | Folder | Files | Main languages / tools |
|---|---|---|---|---|
| 1 | Machine learning core | `ml/` | 24 | Python, scikit-learn, XGBoost, SHAP, imbalanced-learn |
| 2 | Backend API | `backend/` | 26 | Python, FastAPI, Pydantic, Prometheus client |
| 3 | Frontend website | `frontend/` | 30 | React, Vite, Recharts, Nginx |
| 4 | Kubernetes and Helm | `helm/`, `k8s/` | 11 | YAML, Helm charts |
| 5 | AWS infrastructure | `infra/aws/` | 14 | eksctl, IAM JSON, PowerShell |
| 6 | Monitoring | `monitoring/` | 7 | Prometheus rules, Grafana JSON, Alertmanager |
| 7 | CI/CD | `.github/workflows/` | 1 | GitHub Actions YAML |
| 8 | Documentation | `docs/` | 17 (12 guides + 5 screenshots) | Markdown |
| 9 | Reports | `reports/` | 10 (1 summary + 9 charts) | JSON, PNG |
| 10 | Test scripts | `scripts/` | 1 | Python |
| 11 | Data and model folders | `data/`, `models/` | 2 (README only) | – |
| 12 | Root settings | project root | 6 | Docker Compose, git, env |

By file type: 47 Python, 13 React (JSX), 6 JavaScript, 17 YAML, 11 JSON, 6 PowerShell, 16 Markdown,
14 images, plus Dockerfiles, CSS, HTML and config files.

Tests live inside their areas: `ml/tests/` (31 tests), `backend/tests/` (47 tests),
`frontend/src/test/` (15 tests) and `scripts/e2e_test.py` (13 end-to-end checks).

---

## 4. The models used

### 4.1 How many?

| Model | Type | How many | Used for |
|---|---|---|---|
| **Logistic Regression** | Supervised (learns from labelled examples) | 6 candidates | **Chosen** churn model |
| Random Forest | Supervised, many decision trees voting | 6 candidates | Compared, not chosen |
| XGBoost | Supervised, trees built one after another to fix earlier errors | 6 candidates | Compared, not chosen |
| **K-Means** | Unsupervised (finds groups without labels) | 1 (k = 3 groups) | Customer segments |

**18 churn models are trained and compared** = 3 algorithms × 3 ways of handling the class imbalance
(few churners) × 2 settings each:

- **Imbalance handling** (only about 18% of customers churn):
  `none` (plain), `class_weight` (count churners more), `SMOTE` (create synthetic churner examples,
  training data only).
- **Settings:** Logistic Regression C = 0.1 / 1.0 (strength of simplification); Random Forest depth 8 / 14;
  XGBoost depth 3 / 5 (how deep each tree may grow).

So in production **2 trained models** run inside the backend: the **churn classifier** (Logistic
Regression in a pipeline) and the **K-Means segmenter**. Two more methods are used on top of them:
**SHAP** (explains a prediction) and **PSI** (measures data change); they are calculations, not models.

### 4.2 How the winner is chosen (no cheating)

1. Data split **60 / 20 / 20**: train (learn) / validation (choose) / test (final exam, used once).
2. Every candidate is trained on the train split only.
3. All 18 are scored on validation with **PR-AUC** (how well churners are found; better than accuracy
   when churners are rare).
4. Candidates within 0.005 of the best are treated as equal; among them the one with the lowest
   **Brier score** (probability accuracy) wins, because revenue at risk uses the probability directly.
5. Thresholds (cut-off values) are chosen on validation:
   - Medium risk from 0.1275 (catches at least 80% of churners)
   - High risk from 0.4444 (at least 60% of "High" really churn)
   - "Predicted churn" from 0.2139 (best balance, F1)
6. The winner is tested **once** on the test split. It must pass the **quality gate**
   (minimum standard): ROC-AUC ≥ 0.72, PR-AUC ≥ 0.40, recall ≥ 0.60.

**Result:** Logistic Regression — test ROC-AUC 0.7875, PR-AUC 0.4698 (random guessing ≈ 0.18),
recall 64.3% (churners caught), precision 40.1% (alerts that are correct). It passed the gate.

**Why Logistic Regression won:** the simulated churn label is generated with a formula that is close
to what logistic regression assumes, and it is also the best calibrated (its probabilities are
trustworthy). This is stated openly: the result shows the method works, not real-world accuracy.

### 4.3 How each method works (simple)

- **Logistic Regression:** gives every factor a weight, adds them up, and squeezes the total into a
  probability between 0 and 1. Easy to explain.
- **Random Forest:** hundreds of decision trees, each sees a random part of the data; they vote.
- **XGBoost:** trees built one after another, each correcting the mistakes of the previous ones.
- **K-Means:** places k centre points and assigns every customer to the closest centre, moving the
  centres until stable. k = 3 was chosen by the **silhouette score** (how well separated the groups are;
  0.17 here, so groups overlap and describe tendencies). Names: Regular customers, Heavy data users,
  High-value customers.
- **SHAP:** splits one prediction into "how much each factor pushed the risk up or down". Checked to
  add up exactly to the model's output.
- **PSI:** compares the shape of new data with training data per feature.
  Below 0.10 stable, 0.10–0.25 moderate, above 0.25 significant change.
- **Revenue at risk:** monthly ARPU (average monthly spend) × 12 months × churn probability.
- **Recommendations:** SHAP values are grouped into 9 reasons (for example "Late recharge"). The strongest reason that the
  customer's own values confirm gives the first action; plan, spend, region and risk level shape the rest.

### 4.4 The churn definition (the label)

A customer is **churned** if, in the next 60 days, they have **no recharge AND no usage**, **or** they
**ported out** (moved their number to another operator). This is the project's own rule. The future
columns used to build the label are never given to the model (no data leakage = no peeking at the answer).

---

## 5. Category by category: every file explained

### 5.1 Machine learning core — `ml/` (24 files)

| File | Role | Key functions | Connects to |
|---|---|---|---|
| `features.py` | **Single source of truth** for column names and the 3 engineered features | `add_engineered_features()` (recharge delay ratio, network issue score, activity ratio), class `FeatureEngineer` | Used by every other ML file and by the backend |
| `data_generation/generate_dataset.py` | Creates the **simulated** dataset (normal period or tariff hike) | `generate_customers()`, `simulate_outcome()` (60-day future + churn rule), `add_data_quality_issues()` (missing values, outliers, duplicates), `main()` | Writes `data/telecom_customers.csv` and `data/telecom_customers_tariff_hike.csv` |
| `data_prep.py` | Loads, validates, cleans and splits the data | `validate()`, `load_and_clean()` (removes duplicates), `split()` (60/20/20 stratified), `assert_no_leakage()` | Called by `train.py`, backend validation |
| `pipeline.py` | Builds the preprocessing + model pipelines | `build_preprocessor()` (fill missing, scale, one-hot encode), `candidate_models()` (the 6 model settings), `assemble()` | Used by `train.py` |
| `evaluation.py` | Metrics and thresholds | `compute_metrics()`, `best_f1_threshold()`, `risk_thresholds()`, `risk_level()`, `curve_points()` | `train.py`, backend |
| `explain.py` | SHAP explanations | class `ChurnExplainer`: `shap_frame()`, `global_importance()`, `explain_one()` | `train.py`, backend `ModelService` |
| `segmentation.py` | K-Means customer groups | `fit_segments()` (tries k = 3–6), `_name_clusters()`, `assign()`, `profile()` | `train.py`, backend |
| `business.py` | Revenue at risk | `revenue_at_risk()` | `train.py`, backend |
| `retention.py` | Personal retention actions and the reasons per region | `REASONS` (9), `ranked_reasons()`, `recommend()`, `network_by_circle()`, `region_summary()` | `train.py`, backend |
| `analytics.py` | Pre-computes every dashboard number | `overview()`, `behaviour()`, `revenue_risk()`, `tariff_impact()`, `build_all()` | Output `analytics.json` → backend → frontend |
| `monitoring/drift.py` | PSI drift detection | `build_reference_profile()` (training shape), `compare()` (new vs training), `status()` | `train.py`, backend live drift |
| `registry.py` | Model versioning | `registry_dir()`, `append_history()`, `install_version()`, `production_metadata()` | `train.py`, `promote.py` |
| `reporting.py` | Saves the report charts (PNG) | `eda_figures()`, `evaluation_figures()` | Writes `reports/figures/` |
| `training/train.py` | **Main training program** (9 steps) | `compare_candidates()`, `select_best()`, `check_gate()`, `score_customers()`, `main()` | Uses all of the above; writes `models/registry/<version>/` |
| `training/promote.py` | Controlled promotion to production | `score_model()`, `decide()` (candidate must not be worse than production), `main()`, rollback option | Copies the approved version to `models/` |
| `tests/test_dataset.py` | 12 tests: columns, ranges, churn rate, label rule, data issues | – | `generate_dataset.py`, `data_prep.py` |
| `tests/test_components.py` | 14 tests: features, PSI, thresholds, retention actions, regions | – | Individual ML modules |
| `tests/test_training.py` | 5 tests: full training run, gate, promotion, rollback | – | `train.py`, `promote.py` |
| `tests/conftest.py` | Shared test setup (small dataset) | fixtures | All ML tests |
| `requirements.txt` | Exact Python package versions | – | CI and local setup |
| 4 × `__init__.py` | Mark folders as Python packages | – | – |

**Files produced by training** (in `models/`, not committed): `churn_model.joblib` (the pipeline),
`segmenter.joblib` (K-Means), `model_metadata.json` (version, metrics, thresholds), `reference_profile.json`
(for PSI), `analytics.json` (dashboard numbers), `customer_base.csv.gz` (20,000 scored customers),
`background.csv` (sample for SHAP), `eval_set.csv`, `evaluation_history.json` (training/promotion log).

### 5.2 Backend API — `backend/` (26 files)

| File | Role | Key functions | Connects to |
|---|---|---|---|
| `app/main.py` | Creates the FastAPI app, loads the model at start-up, adds the routes and `/metrics` | `lifespan()` (load model once), `prometheus_metrics()` | All routes, `ModelService`, metrics |
| `app/services/model_service.py` | **The brain of the API**: holds the model and all ML files in memory | `predict_one()`, `predict_bulk()`, `explain_customer()`, `list_customers()`, `_remember()` (live drift window of 1,000 distinct customers), `update_live_drift()`, `drift_check()`, `evaluate_outcomes()`, `model_info()` | Uses `ml/` code + `models/` files |
| `app/api/routes/predict.py` | Single and bulk prediction | `POST /api/predict`, `POST /api/predict/bulk`, `GET /api/options` | `ModelService`, metrics |
| `app/api/routes/customers.py` | Existing customers | `GET /api/customers`, `GET /api/customers/{id}`, `GET /api/explain/{id}` | `ModelService` |
| `app/api/routes/analytics.py` | Dashboard data (8 endpoints) | `/api/analytics/overview`, `/operators`, `/circles`, `/segments`, `/revenue-risk`, `/behaviour`, `/retention`, `/tariff-impact` | `analytics.json` |
| `app/api/routes/model.py` | Model information | `/api/model-info`, `/api/model-metrics`, `/api/model-history` | `model_metadata.json` |
| `app/api/routes/monitoring.py` | Drift and real-outcome checks | `GET /api/drift`, `POST /api/drift/check`, `POST /api/monitoring/outcomes`, `GET /api/monitoring/performance` | `ModelService`, metrics |
| `app/api/routes/health.py` | Health checks for Kubernetes | `/api/health/live` (process alive), `/api/health/ready` (model loaded) | Kubernetes probes |
| `app/api/dependencies.py` | Shared helpers | `get_service()`, `read_csv_upload()` (type, size, row limits) | Routes |
| `app/schemas/customer.py` | Input and output shapes, validated automatically | `CustomerInput`, `PredictionResponse`, `Explanation`, `Recommendation`, `OptionsResponse` | Routes |
| `app/core/config.py` | Settings from environment variables | class `Settings` (model folder, upload limits, drift window) | `main.py` |
| `app/core/logging.py` | JSON logs (machine-readable lines) | `JsonFormatter`, `configure_logging()` | `main.py` |
| `app/monitoring/metrics.py` | Prometheus metrics | 12 metrics (requests, latency, predictions, probability, drift PSI, model info, live quality…), `track_requests()` | `/metrics` → Prometheus |
| `tests/test_api.py` | 22 test functions (health, prediction, validation, analytics, model) | – | Whole API |
| `tests/test_uploads_and_monitoring.py` | 14 test functions (bulk CSV, drift, outcomes, metrics) | – | Whole API |
| `tests/conftest.py` | Test client and sample customer | fixtures | Tests |
| `Dockerfile` | Builds the backend image (Python 3.14 slim, non-root, pip removed, model copied in) | – | CI, ECR |
| `requirements.txt`, `requirements-dev.txt` | Package versions (run / test) | – | Docker, CI |
| 7 × `__init__.py` | Python packages | – | – |

**23 API endpoints** plus `/metrics`. Swagger page (automatic API documentation) at `/docs`.

### 5.3 Frontend website — `frontend/` (26 files)

| File | Role | Connects to |
|---|---|---|
| `src/main.jsx` | Starts React and the page router | `App.jsx` |
| `src/App.jsx` | Layout: grouped sidebar menu (Start / Predict / Understand), phone menu button, the 7 pages (loaded only when opened) | All pages |
| `src/pages/HomePage.jsx` | **Start here**: what the platform does, live numbers, 4-step how-it-works, one-click examples, glossary | `/api/analytics/overview` |
| `src/pages/DashboardPage.jsx` | Overview dashboard: plain KPIs, how the numbers fit together, risk donut, chance-of-leaving chart, operators, what happened to customers | `/api/analytics/overview` |
| `src/pages/PredictPage.jsx` | Check one customer: one-click examples, load by ID, form → prediction (scrolls to the answer) | `/api/options`, `/api/predict`, `/api/customers/{id}` |
| `src/pages/ExplainPage.jsx` | Explain existing customers: risk, region and reason filters, reasons per region, list → actions, real outcome | `/api/analytics/retention`, `/api/customers`, `/api/explain/{id}` |
| `src/pages/AnalyticsPage.jsx` | Customer insights, 5 tabs (regions, customer groups, warning signs, money at risk, price increase), each with a takeaway | `/api/analytics/*` |
| `src/pages/BulkPage.jsx` | Score many customers: download a sample CSV, upload, summary, results download | `/api/predict/bulk` |
| `src/pages/ModelPage.jsx` | How good is the model?: plain summary (leavers caught, correct alerts, right/wrong table, how it was chosen) + collapsible technical details | `/api/model-*`, `/api/drift` |
| `src/components/CustomerForm.jsx` | Customer form: friendly labels, help text under each field, folding sections | Predict page |
| `src/components/PredictionResult.jsx` | Verdict in words, key facts, reasons as sentences (SHAP), numbered action cards | Predict + Explain pages |
| `src/components/charts.jsx` | Reusable charts (bars, donut, SHAP bars, curves) | All pages |
| `src/components/ui.jsx` | Cards, KPI tiles, tooltips (`Info`), page intros, "What this shows" boxes, badges, tabs, collapsible sections, loading/error states | All pages |
| `src/api/client.js` | **All** calls to the backend in one place | Backend `/api` |
| `src/hooks/useApi.js` | Loads data and tracks loading / error | Pages |
| `src/utils/format.js` | Formats %, ₹ lakh/crore, labels, CSV | Everywhere |
| `src/utils/glossary.js` | **Plain-language dictionary**: every technical term with a short meaning, friendly names and units for all 26 customer details | Tooltips, forms, reasons |
| `public/samples/*.csv` (2) | Sample files (200 simulated customers each, normal and after a price increase) for the bulk page | Bulk page |
| `src/styles.css` | Look and layout (colours, cards, mobile rules) | Everywhere |
| `src/test/app.test.jsx`, `format.test.js`, `setup.js` | 14 tests with a fake API | Pages, helpers |
| `index.html` | The single HTML page React fills | `main.jsx` |
| `vite.config.js` | Build tool settings, dev proxy to the backend | – |
| `package.json`, `package-lock.json` | Package list with exact versions | npm |
| `nginx.conf` | Web server: serves the pages and forwards `/api` to the backend | Backend service |
| `Dockerfile`, `.dockerignore` | Two-stage image: build with Node, serve with unprivileged Nginx | CI, ECR |

### 5.4 Kubernetes and Helm — `helm/`, `k8s/` (11 files)

| File | Role |
|---|---|
| `helm/churn-platform/Chart.yaml` | Name and version of the app package (Helm chart = install recipe) |
| `helm/churn-platform/values.yaml` | Default settings for EKS: backend 2 pods, HPA 2–3 at 70% CPU, frontend 1 pod, CPU/memory requests and limits, LoadBalancer |
| `helm/churn-platform/values-local.yaml` | Overrides for Docker Desktop (local Kubernetes) |
| `helm/churn-platform/templates/backend.yaml` | Backend Deployment (pods), Service, ConfigMap (settings), Secret, **HPA** (auto-scaling), **ServiceMonitor** (tells Prometheus to collect), probes (health checks), non-root, read-only disk |
| `helm/churn-platform/templates/frontend.yaml` | Frontend Deployment, LoadBalancer Service (public address), optional Ingress |
| `helm/churn-platform/templates/_helpers.tpl` | Shared labels and names |
| `helm/monitoring-values.yaml` | Settings for the Prometheus + Grafana + Alertmanager package |
| `helm/monitoring-values-local.yaml` | Local-only fix for Docker Desktop |
| `helm/monitoring-values-email.yaml` | Makes Alertmanager read its e-mail settings from a Kubernetes Secret |
| `helm/metrics-server-values.yaml` | Local settings for metrics-server (CPU numbers the HPA needs) |
| `k8s/demo/load-test-job.yaml` | 3-minute load test (random real customers) to show the HPA scaling |

### 5.5 AWS infrastructure — `infra/aws/` (14 files)

| File | Role |
|---|---|
| `README.md` | Full AWS plan, status, costs, rebuild steps, CI/CD settings |
| `eksctl-cluster.yaml` | Creates the EKS cluster: own VPC (private network), no NAT gateway (saves money), EKS 1.34 |
| `eksctl-nodegroup-interim.yaml` | The **single worker node**: 1 × m7i-flex.large (2 vCPU, 8 GiB), min = max = 1 |
| `iam/telecom-churn-admin-policy.json` | Permissions for the project user, with explicit **Deny** rules protecting another project's resources |
| `iam/github-oidc-trust-policy.json` | Lets **only** this repository's `main` branch log in to AWS (OIDC = keyless login) |
| `iam/github-deploy-policy.json` | What the pipeline may do: push 2 images, read 1 cluster |
| `iam/github-quota-check-*.json` (2) | Read-only role from the dropped quota watch (kept for reference) |
| `check-account.ps1` | Safety check: stops unless the right AWS account and user are active |
| `fill-policies.ps1` | Fills account IDs into the policy templates (output is git-ignored) |
| `install-monitoring.ps1` | Installs metrics-server + Prometheus/Grafana/Alertmanager on EKS |
| `deploy-from-workstation.ps1` | Same deploy as CI, run from a laptop |
| `open-monitoring.ps1` | Opens Grafana, Prometheus, Alertmanager through a private tunnel |
| `set-alert-email.ps1` | Asks for e-mail settings (hidden password) and stores them only in a Kubernetes Secret |

### 5.6 Monitoring — `monitoring/` (7 files)

| File | Role |
|---|---|
| `prometheus/alert-rules.yaml` | 8 alert rules: API down, high errors, slow responses, pod restarting, HPA at maximum, significant drift, model quality drop, high-risk spike |
| `grafana/dashboards/infrastructure-dashboard.json` | Dashboard 1: nodes, pods, CPU, memory, network, restarts, HPA |
| `grafana/dashboards/application-dashboard.json` | Dashboard 2: traffic, latency, errors, availability, endpoints |
| `grafana/dashboards/ml-dashboard.json` | Dashboard 3: predictions, risk mix, probability distribution, model version, drift, live vs training quality |
| `grafana/build_dashboards.py` | Generates the 3 dashboard files from Python (dashboards as code) |
| `alertmanager/alertmanager-email.template.yaml` | E-mail alert settings template (placeholders only) |
| `kustomization.yaml` | Installs the rules and dashboards with one command (`kubectl apply -k monitoring/`) |

### 5.7 CI/CD — `.github/workflows/ci-cd.yml` (1 file, 4 jobs)

| Job | What it does |
|---|---|
| 1. `backend-and-model` | Generates the datasets, runs 31 ML tests, trains the 18 models with the quality gate, promotes the model, 47 API tests |
| 2. `frontend` | Installs packages, 15 frontend tests, production build |
| 3. `build-and-scan` | Builds both Docker images, **Trivy** (security scanner) report + gate (fails on CRITICAL problems that have a fix) |
| 4. `deploy` | OIDC login to AWS, push images to **ECR** (image store), `helm upgrade --atomic` (auto-undo on failure), checks the live model version |

Every push to `main` runs all four jobs; deploy runs only after everything else passed.

### 5.8 Documentation — `docs/` (12 guides + 5 screenshots)

| File | What it covers |
|---|---|
| `project-explained.md` | This file |
| `architecture.md` | System design and folder structure |
| `dataset-documentation.md` | Every column, the simulation and the churn rule |
| `ml-methodology.md` | Preparation, models, thresholds, SHAP, K-Means, PSI |
| `model-evaluation.md` | All results and limitations |
| `api-documentation.md` | Every endpoint with examples |
| `deployment-guide.md` | Local, Docker, Kubernetes and AWS deployment |
| `eks-setup.md` | Step-by-step AWS EKS setup and cleanup |
| `monitoring-guide.md` | Dashboards, alerts, PromQL (Prometheus query language), troubleshooting |
| `security-findings.md` | Trivy findings and fixes |
| `testing-report.md` | Every test with results and evidence |
| `viva-notes.md` | Questions and answers for the viva |
| `images/*` | Screenshots (local and live EKS) |

### 5.9 Reports, scripts, data, root files

| File | Role |
|---|---|
| `reports/training_summary.json` | Summary of the last full training run |
| `reports/figures/*.png` (9) | EDA charts (data exploration) and model charts (comparison, curves, confusion matrix, SHAP importance) |
| `scripts/e2e_test.py` | 13 end-to-end checks through the real website (page, health, dashboard, prediction, bulk, drift) |
| `data/README.md`, `models/README.md` | Explain what gets generated there |
| `README.md` | Project front page |
| `docker-compose.yml` | Runs backend + frontend locally with one command |
| `.env.example` | Example settings (no secrets) |
| `.gitignore`, `.gitattributes`, `.dockerignore` | What git and Docker should ignore, line endings |

---

## 6. How the platform works (flows)

### 6.1 Training flow (offline, in CI on every push)

```
generate_dataset.py ─► data/telecom_customers.csv (20,080 rows incl. 80 duplicates)
        │
data_prep.load_and_clean() ─► 20,000 clean rows ─► split 60/20/20
        │
pipeline.candidate_models() × 3 imbalance strategies ─► 18 trained candidates
        │
evaluation (validation) ─► select_best() = Logistic Regression ─► thresholds
        │
test split (once) ─► quality gate ─► SHAP importance, K-Means, analytics, PSI reference
        │
registry: models/registry/<git commit>/ ─► promote.py ─► models/ (production files)
```

### 6.2 One prediction (what happens when you click "Predict")

1. The React form (`CustomerForm.jsx`) sends the customer's 23 values to `POST /api/predict`
   through `api/client.js`.
2. Nginx (frontend container) forwards `/api/...` to the backend service.
3. FastAPI checks the input with `CustomerInput` (wrong values → clear error 422).
4. `ModelService.predict_one()`:
   - the saved pipeline adds the 3 engineered features, fills gaps, encodes, and the
     Logistic Regression returns the **probability**;
   - `evaluation.risk_level()` turns it into Low / Medium / High;
   - `segmentation.assign()` gives the K-Means **segment**;
   - `business.revenue_at_risk()` computes the **₹ at risk**;
   - `ChurnExplainer.explain_one()` computes **SHAP** reasons;
   - `retention.recommend()` picks **actions**;
   - `_remember()` adds the customer to the live **drift window**.
5. `metrics.py` counts the prediction for Prometheus.
6. The JSON answer goes back; `PredictionResult.jsx` shows it.

### 6.3 Other flows

- **Bulk:** CSV upload → `read_csv_upload()` (≤ 10 MB, ≤ 25,000 rows) → `predict_bulk()` → summary
  + table + downloadable CSV.
- **Dashboard and analytics:** numbers were pre-computed during training (`analytics.json`), so pages
  load instantly.
- **Drift:** each backend pod keeps the last 1,000 *distinct* scored customers; every 50 new ones it
  recomputes PSI and publishes it to Prometheus; the alert fires if PSI > 0.25 for 5 minutes.
- **Real outcomes:** upload a CSV with the real `churned` column → the API measures real accuracy
  and alerts if PR-AUC drops by more than 0.05.

### 6.4 Delivery flow (DevOps)

```
git push main ─► GitHub Actions
   ├─ tests + training + quality gate + promotion + API tests
   ├─ frontend tests + build
   ├─ Docker build ─► Trivy scan (gate)
   └─ deploy: OIDC login ─► ECR push ─► helm upgrade --atomic ─► rolling update (no downtime)
                                                                  └─► verify model version
```

### 6.5 Running on AWS

- **Region** eu-north-1 (Stockholm), **cluster** `telecom-churn-eks`, **1 node** m7i-flex.large
  (2 vCPU, 8 GiB), no NAT gateway.
- **Pods:** backend 2 (auto-scales to 3 under load), frontend 1, plus monitoring pods.
- **Public access:** an AWS load balancer address for the website; Grafana and Prometheus are private
  (opened through a tunnel).
- **Cost:** about $0.24 per hour while running (≈ $1.95 for an 8-hour day).
- **Safety:** a separate AWS user and policy; Deny rules make another project's resources untouchable.

---

## 7. How the files are connected (dependency map)

```
ml/features.py ◄──────────── used by everything (one definition of columns)
     ▲
     ├── ml/data_prep.py ◄── ml/training/train.py ──► ml/pipeline.py
     ├── ml/explain.py   ◄──┤                     ──► ml/evaluation.py
     ├── ml/segmentation.py ◄┤                     ──► ml/business.py
     ├── ml/monitoring/drift.py ◄┤                 ──► ml/analytics.py, ml/reporting.py
     │                           └──► ml/registry.py ◄── ml/training/promote.py
     │
backend/app/services/model_service.py ──► imports ml/* and loads models/*
     ▲
backend/app/api/routes/*.py ──► model_service + schemas + metrics
     ▲
backend/app/main.py ──► routes + /metrics ──► Prometheus (via ServiceMonitor in helm/…/backend.yaml)
     ▲  HTTP /api
frontend/nginx.conf ◄── frontend/src/api/client.js ◄── pages ◄── components ◄── utils/format.js

.github/workflows/ci-cd.yml ──► runs ml/tests, train.py, promote.py, backend/tests, frontend tests,
                                 Dockerfiles, Trivy, helm/churn-platform ──► infra/aws (role, cluster)
monitoring/ ──► Prometheus rules + Grafana dashboards (installed with helm/monitoring-values.yaml)
```

---

## 8. Key numbers to remember

| What | Value |
|---|---|
| Customers (simulated) | 20,000 (churn rate 18.3%) |
| Input features | 23 (3 categories + 20 numbers) + 3 engineered |
| Models compared | 18 (Logistic Regression, Random Forest, XGBoost) |
| Chosen model | Logistic Regression, no imbalance handling, C = 0.1 |
| Test ROC-AUC / PR-AUC | 0.7875 / 0.4698 |
| Recall / precision | 64.3% / 40.1% |
| Segments (K-Means) | 3 (silhouette 0.17) |
| High-risk customers | 1,831 (9.2%) |
| Revenue at risk | ₹1.51 crore (12-month expected) |
| Tariff-hike drift | PSI 4.8 = significant; churn 18.3% → 23.3% |
| API endpoints | 23 + `/metrics` |
| Tests | 31 ML + 47 API + 15 frontend + 13 end-to-end |
| Alert rules / dashboards | 8 / 3 |
| Load test on EKS | 8,216 requests, 0 failed, backend 2 → 3 pods |

---

## 9. Glossary (short meanings)

| Term | Meaning |
|---|---|
| Churn | Customer leaving |
| ARPU | Average monthly revenue |
| Tenure | Months with operator |
| Port out / MNP | Moving to another operator |
| Circle | Telecom service region |
| Feature | Input column |
| Label / target | Answer to predict |
| Train / validation / test | Learn / choose / final exam |
| Data leakage | Peeking at answers |
| Class imbalance | Few churners |
| SMOTE | Synthetic minority examples |
| Logistic Regression | Weighted-sum probability model |
| Random Forest | Voting decision trees |
| XGBoost | Error-correcting tree chain |
| Hyperparameter | Model setting |
| Threshold | Cut-off value |
| Recall | Churners caught |
| Precision | Correct alerts |
| F1 | Recall–precision balance |
| ROC-AUC | Ranking quality score |
| PR-AUC | Churner-finding score |
| Brier score | Probability accuracy |
| Calibration | Trustworthy probabilities |
| Confusion matrix | Right/wrong table |
| Quality gate | Minimum standard check |
| SHAP | Factor influence score |
| K-Means | Automatic customer grouping |
| Silhouette score | Group separation score |
| PSI | Data change score |
| Drift | Input data change |
| Revenue at risk | Money likely lost |
| API | Program-to-program interface |
| FastAPI | Python web framework |
| React | Website building library |
| Nginx | Web server |
| Docker image / container | Packaged app / running package |
| Kubernetes | Container manager |
| Pod | Running app copy |
| Helm | Kubernetes install recipe |
| HPA | Automatic pod scaling |
| Probe | Health check |
| EKS | Amazon managed Kubernetes |
| ECR | Amazon image store |
| IAM | AWS permission system |
| OIDC | Keyless secure login |
| VPC | Private cloud network |
| Load balancer | Public traffic entry |
| CI/CD | Automatic test and deploy |
| GitHub Actions | GitHub automation pipeline |
| Trivy | Security vulnerability scanner |
| Prometheus | Metrics collector |
| Grafana | Monitoring dashboards |
| Alertmanager | Alert notification sender |
| ServiceMonitor | Prometheus collection rule |

---

## 10. Suggested order to explain in a viva (about 10 minutes)

1. **Problem:** prepaid churn in India, why it matters (revenue).
2. **Data:** simulated, 20,000 customers, churn rule, data-quality issues added on purpose.
3. **ML:** 18 models, PR-AUC, no leakage, quality gate, why Logistic Regression won.
4. **Explainability and business:** SHAP reasons, K-Means segments, revenue at risk, actions.
5. **Live demo:** Start here → "Try a high-risk customer" (SIM-007178, 91% High) → reasons and actions →
   Customer insights → Price-increase scenario → How good is the model?
6. **DevOps:** Docker → GitHub Actions (tests, gate, Trivy) → ECR → Helm → EKS, HPA 2 → 3.
7. **Monitoring:** Grafana dashboards, alert rules, drift alert.
8. **Honesty:** simulated data, segments overlap, recommendations not measured, single node.
