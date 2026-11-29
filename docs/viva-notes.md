# Viva Notes — Stage 1

Short answers for likely faculty questions, grouped by module.

---

## 1. Dataset (`ml/data_generation/generate_dataset.py`)

**What:** A script that creates 5,000 simulated prepaid customers with recharge, usage,
network-quality and activity features, plus a churn label.

**How the label is made:** Each customer gets a hidden "risk score". Long recharge gaps,
call drops, inactivity, falling usage, weak signal and slow internet raise it, and long
tenure lowers it. Random noise is added. The score becomes a probability (sigmoid),
and the label is drawn from that probability.

| Question | Answer |
|---|---|
| Is this real Jio/Airtel data? | No. Customer-level telecom data is private. The data is simulated, and the project says so everywhere. |
| Why a fixed seed? | The same command always gives the same data, so results can be reproduced and CI trains on identical data. |
| Why add noise? | Without noise the model would find the rules perfectly, which is unrealistic. Noise means some customers behave unpredictably, like real people. |
| Didn't the model just learn your own rules? | Yes, partly. The data is there to show the platform works end to end. On real operator data, the same pipeline would retrain without code changes. |
| Why are operators equally likely? | In Stage 1 we avoid building market assumptions into the data. Stage 2 will use verified TRAI figures with the reporting period cited. |

---

## 2. Model training (`ml/training/train.py`)

**What:** Trains a scikit-learn Pipeline (OneHotEncoder + StandardScaler + Logistic
Regression), evaluates it on a 20% test set, checks a quality gate, and saves the model with metadata.

| Question | Answer |
|---|---|
| Why Logistic Regression first? | It's simple, fast and explainable: a good baseline. Stage 2 compares it with Random Forest and XGBoost. |
| Why a Pipeline? | Preprocessing and the model are saved together, so the API applies exactly the same preprocessing as training. That avoids training/serving mismatch. |
| Why `class_weight="balanced"`? | Churners are the minority. Balancing makes the model pay more attention to them, which improves recall. |
| Why not only accuracy? | With imbalanced data a model can look accurate while missing most churners. We report precision, recall, F1, ROC-AUC and the confusion matrix. |
| What is recall here? | Of all customers who really churned, how many we caught. Missing a churner costs more than a false alarm. |
| What is ROC-AUC? | How well the model ranks churners above non-churners across all thresholds. 0.5 = random, 1.0 = perfect. |
| What is the quality gate? | Minimum ROC-AUC 0.70 and recall 0.60. If the model scores lower, training exits with an error and CI stops, so a weak model is never deployed. |
| What is `stratify=y`? | It keeps the same churn percentage in the training and test sets. |

---

## 3. Backend API (`backend/app/`)

| File | Role |
|---|---|
| `main.py` | Creates the app, loads the model at startup, connects routes and middleware |
| `core/config.py` | Settings from environment variables (model path, risk thresholds) |
| `schemas/customer.py` | Pydantic input/output models with value ranges |
| `services/predictor.py` | Loads the model, predicts the probability, assigns the risk level |
| `api/routes/*.py` | HTTP endpoints only |
| `monitoring/metrics.py` | Prometheus counters, histograms and gauges |

| Endpoint | Purpose |
|---|---|
| `POST /api/predict` | Churn probability + Low/Medium/High risk |
| `GET /api/model-info` | Active model version and its test metrics |
| `GET /api/options` | Valid operators and circles for the form |
| `GET /api/health/live` | Liveness probe |
| `GET /api/health/ready` | Readiness probe (ready only after the model loads) |
| `GET /metrics` | Prometheus metrics |

| Question | Answer |
|---|---|
| Why separate routes and services? | Routes handle HTTP, services hold the logic. The logic can be tested and reused without HTTP. |
| What happens with bad input? | Pydantic rejects wrong types or out-of-range values with a 422 error before the model runs. Unknown operators or circles also get 422. |
| Why load the model at startup? | Loading once is fast. Loading on every request would be slow. |
| Liveness vs readiness? | Liveness = "is the process alive?" (if not, restart it). Readiness = "can it serve traffic?" (if not, stop sending requests, but don't restart). |
| How are risk levels decided? | Probability ≥ 0.65 → High, ≥ 0.35 → Medium, otherwise Low. The thresholds are configurable through the ConfigMap. |

**Tests:** `backend/tests/test_api.py` has 10 pytest tests (valid prediction, invalid input,
health, model-info, options, metrics, and a sanity check that a risky customer scores higher than a safe one).

---

## 4. Frontend (`frontend/`)

React (Vite) app with a prediction form and a result card. All API calls are in
`src/api/client.js`. Dropdown values come from `/api/options`, so they are never hardcoded.

| Question | Answer |
|---|---|
| How does the frontend reach the API? | It calls relative `/api/...` paths. In development, Vite's proxy forwards them to port 8000. In Docker or Kubernetes, Nginx forwards them to the `backend` service. |
| Why Nginx? | After `npm run build` the app is just static files. Nginx serves them efficiently and acts as a reverse proxy for `/api`. |

---

## 5. Docker

| Question | Answer |
|---|---|
| Why is requirements.txt copied before the code? | Docker caches layers. If only the code changes, the slow `pip install` layer is reused. |
| What is a multi-stage build (frontend)? | Stage 1 uses Node to build the app. Stage 2 copies only the built files into Nginx. The final image has no Node or source code, so it's smaller and safer. |
| Why a non-root user? | If someone breaks into the container, they don't get root permissions. |
| Why is the model inside the image? | Each image is a complete, versioned unit: code + approved model. Rolling back the image also rolls back the model. |
| Why is pip removed from the backend image? | pip is only needed to install packages during the build. It carried old private copies of msgpack, setuptools and urllib3, which caused 5 HIGH CVEs. Removing it after `pip install` and `pip check` fixed them. It also stops anyone from installing extra packages into a running container. |
| What does `pip check` do? | It verifies that all installed packages have compatible versions of their dependencies. If anything conflicts, the build fails. |
| Why upgrade only libzstd1 and not all OS packages? | It was the only OS package with a security fix available. `--only-upgrade libzstd1` changes just that package (a Debian security patch, same upstream version), so nothing else in the image changes unexpectedly. |
| Why are 53 HIGH findings still there? | They are in Debian base packages with no fix released yet (46), or Debian deferred the fix (7). We can't fix them ourselves. CI rebuilds from a fresh base image on every push, so fixes arrive automatically once Debian publishes them, and the Trivy report keeps them visible. |
| Why did the frontend need a different base image? | The official nginx-unprivileged project moved from `nginxinc/` to `nginx/` on Docker Hub, so the old name stopped getting security updates. The new name provides nginx 1.30.8, which fixes 4 CRITICAL nginx CVEs. |

---

## 6. Kubernetes (`k8s/`)

| Resource | Why |
|---|---|
| Namespace | Keeps all project resources together |
| Deployment (backend, frontend) | Rolling updates with zero downtime, self-healing. The frontend has 2 replicas. The backend's pod count is managed by the HPA |
| kustomization.yaml | Applies all manifests with `kubectl apply -k k8s/`. On EKS it swaps in the ECR images before applying |
| Service `backend` (ClusterIP) | Stable internal name `backend:8000`, reachable only inside the cluster |
| Service `frontend` (LoadBalancer) | Public entry point (an AWS load balancer on EKS) |
| ConfigMap | Risk thresholds outside the image |
| ServiceAccount | Least privilege: no Kubernetes API token mounted |
| HPA | Scales backend pods from 2 to 6 when CPU is above 70% |

| Question | Answer |
|---|---|
| What are requests and limits? | Requests = guaranteed resources (used for scheduling and HPA %). Limits = the maximum a container may use. |
| What does `maxUnavailable: 0` do? | During an update a new pod must be ready before an old one is removed, so there's no downtime. |
| Why `readOnlyRootFilesystem`? | An attacker can't write files into the container. |
| What does HPA need? | metrics-server to read CPU usage, and CPU requests on the pods. |
| How did you test the HPA? | `k8s/demo/load-test-job.yaml` runs 16 threads sending predictions for 3 minutes. In our local test, CPU went far above the 70% target and the HPA scaled the backend from 2 to 4 to 6 pods. 47,689 requests, 0 failed. When the load stops, it scales back down after a cool-down period. |

---

## 7. CI/CD (`.github/workflows/ci-cd.yml`)

**Flow:** push → train + quality gate + pytest → frontend build → Docker build →
Trivy scan → push to ECR → deploy to EKS → verify model version.

| Question | Answer |
|---|---|
| How are AWS credentials handled? | With OIDC. GitHub gets a short-lived token by assuming an IAM role. No AWS keys are stored anywhere. |
| What does Trivy do? | It scans images for known vulnerabilities (CVEs). A report step lists all HIGH and CRITICAL findings, for visibility only. A separate gate step fails the pipeline if a CRITICAL issue has a fix available. |
| Why pin actions to commit SHAs? | A tag like `v1` can be moved to point at different code. That happened to trivy-action in 2026. A full commit SHA can't change, so the pipeline always runs exactly the code we reviewed. |
| Why no `replicas` in the backend Deployment? | The HPA controls the pod count. If the Deployment also set replicas, every `kubectl apply` would reset the count and undo the autoscaling. |
| How does the EKS deploy use the ECR image? | The pipeline adds an `images:` section to `k8s/kustomization.yaml` on the runner. Kustomize writes the ECR image into the manifests before anything is applied, so the cluster never sees a wrong image. |
| Why tag images with the commit SHA? | Every running image can be traced back to the exact code and model that built it. |
| How do you know the deployment worked? | `kubectl rollout status` waits for healthy pods. The pipeline then calls `/api/model-info` inside the pod and checks it reports the new version. |

---

## 8. Monitoring

| Question | Answer |
|---|---|
| How does Prometheus find our app? | A ServiceMonitor tells it to scrape `/metrics` on the `backend` Service every 15 seconds. |
| What custom metrics do we expose? | Request count, request latency, predictions by risk/operator/circle, churn probability distribution, and the active model version. |
| Counter vs gauge vs histogram? | Counter only goes up (total requests). Gauge goes up and down (model info, replicas). Histogram groups values into buckets (latency, probabilities). |
| What is PromQL `rate()`? | The per-second increase of a counter over a time window, e.g. requests per second. |
| Why Helm for Prometheus? | The stack is dozens of resources. Helm installs and upgrades them as one release, with our settings in a values file. |
