# Deployment Guide

Five ways to run the platform, from simplest to production-like. All commands run from the project root.

| Option | Use it for | URL |
|---|---|---|
| A. Local Python + Vite | Development | http://localhost:5173 |
| B. Docker Compose | Quick full-stack demo | http://localhost:8088 |
| C. Kubernetes (Docker Desktop) + Helm | Kubernetes, HPA, monitoring demo | port-forward → http://localhost:8089 |
| D. CI/CD (GitHub Actions) | Automated test, gate, build, scan | GitHub |
| E. AWS EKS | Cloud demo | AWS load balancer URL |

## Prerequisites

Python 3.14, Node.js 24, Docker Desktop with Kubernetes enabled, kubectl, Helm.
AWS CLI and eksctl are needed only for option E. See the README for versions.

## Step 0: data and model (needed by every option)

```bash
python -m venv .venv
.venv\Scripts\activate                     # Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements-dev.txt

python -m ml.data_generation.generate_dataset
python -m ml.data_generation.generate_dataset --scenario tariff_hike
python -m ml.training.train                 # trains 18 candidates, saves a candidate version
python -m ml.training.promote --version <version printed by train>
```

`promote` copies the approved candidate into `models/`, which the API and the Docker image use.

## A. Local development

```bash
cd backend && uvicorn app.main:app --reload --port 8000      # API + Swagger at /docs
cd frontend && npm install && npm run dev                     # http://localhost:5173
```

## B. Docker Compose

```bash
docker compose up --build        # http://localhost:8088 (backend also on :8000)
docker compose down
```

## C. Kubernetes on Docker Desktop with Helm

```bash
docker compose build                                          # builds churn-backend:local, churn-frontend:local
helm --kube-context docker-desktop upgrade --install churn helm/churn-platform \
  -n churn-platform --create-namespace -f helm/churn-platform/values-local.yaml --wait
kubectl --context docker-desktop -n churn-platform port-forward svc/frontend 8089:80
```

Then:
- **Monitoring:** follow [monitoring-guide.md](monitoring-guide.md) (metrics-server, kube-prometheus-stack, `kubectl apply -k monitoring/`).
- **HPA demo:** `kubectl --context docker-desktop apply -f k8s/demo/load-test-job.yaml`, then `kubectl -n churn-platform get hpa backend --watch`.
- **End-to-end check:** `python scripts/e2e_test.py --base-url http://localhost:8089`.
- **Roll back a release:** `helm history churn -n churn-platform`, then `helm rollback churn <revision> -n churn-platform`.
- **Remove:** `helm uninstall churn -n churn-platform`.

What the chart creates: a ServiceAccount (no API token), ConfigMap, backend Deployment
(startup/readiness/liveness probes, read-only filesystem, non-root user 10001, no capabilities),
backend ClusterIP Service, HPA (2–6 pods at 70% CPU), ServiceMonitor, frontend Deployment
(non-root user 101), frontend LoadBalancer Service, an optional Ingress and an optional Secret.

## D. CI/CD pipeline (`.github/workflows/ci-cd.yml`)

Runs on every push and pull request to `main`:

1. **backend-and-model:** generate both datasets → ML tests → train 18 candidates + **quality gate** →
   **controlled promotion** → API tests → upload the approved model.
2. **frontend:** `npm ci` → Vitest tests → production build.
3. **build-and-scan:** build both images with the approved model → Trivy report (HIGH+CRITICAL) →
   Trivy **gate** (fails on CRITICAL with a fix) → save the scanned images.
4. **deploy** (only on `main`, only when `AWS_DEPLOY_ENABLED=true`): OIDC login → push to ECR
   (tag = commit SHA) → `helm upgrade --install --wait --atomic` → rollout check → verify `/api/model-info`
   reports this commit's model version.

A failing test, quality gate or security gate stops everything after it, so nothing broken is deployed.
All actions are pinned to full commit SHAs.

## E. AWS EKS

Follow **[eks-setup.md](eks-setup.md)**: budget alert, ECR repositories, cluster without a NAT
gateway, GitHub OIDC role, access entry, GitHub variables, monitoring, cleanup.

### Estimated cost (check with the AWS Pricing Calculator before creating anything)

Approximate on-demand prices; they vary by region and change over time.

| Resource | Approx. price | Per demo day (8 h) | If left running a month |
|---|---|---|---|
| EKS control plane | $0.10 / hour | $0.80 | ~$73 |
| 2 × t3.medium nodes | ~$0.04–0.05 / hour each | ~$0.75 | ~$65 |
| Node disks (2 × 20 GB gp3) | ~$0.08 / GB-month | < $0.10 | ~$3 |
| 1 load balancer (frontend) | ~$0.025 / hour + data | ~$0.20 | ~$18 |
| ECR storage (~1 GB) | ~$0.10 / GB-month | negligible | ~$0.10 |
| NAT gateway | **not created** (`--vpc-nat-mode Disable`) | $0 | $0 |
| **Total** | | **≈ $2 per 8-hour day** | **≈ $160 per month** |

**Create it on the demo day and delete it the same day** (cleanup commands are in eks-setup.md,
step 9). The monthly column shows why leaving it running is expensive.

### Status

AWS deployment has **not** been performed. The saved local AWS credentials are invalid
(`InvalidClientTokenId`), and creating paid resources needs budget approval. Everything else is
prepared: the workflow's deploy job, OIDC role instructions, the Helm chart and cleanup steps.
