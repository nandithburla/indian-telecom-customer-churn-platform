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
backend ClusterIP Service, HPA (backend 2–3 pods at 70% CPU in phase 1), ServiceMonitor, frontend Deployment (1 pod)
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

Project-specific plan, IAM policies, account check and cluster file: **[infra/aws/README.md](../infra/aws/README.md)**.
General steps: [eks-setup.md](eks-setup.md). Region `eu-north-1`, cluster `telecom-churn-eks` (the account ID is kept in the git-ignored `infra/aws/local/values.json`).

### Phased sizing

| | Phase 1 (now) | Phase 2 (only after quota approval **and** explicit approval) |
|---|---|---|
| Worker nodes | 1 × m7i-flex.large (min = desired = max = 1) | 2 × m7i-flex.large (`eksctl scale nodegroup … --nodes 2`, by hand) |
| Backend | 2 pods, HPA 2–3 | HPA 2–4 (`-f values-eks-phase2.yaml`, enabled with repository variable `EKS_PHASE=2`) |
| Frontend | 1 pod | 1 pod |

Why phases: the account's EC2 vCPU quota is 8 and other workloads already use 6, so only one
2-vCPU node fits until AWS raises the quota to 16. The scheduled workflow
`.github/workflows/quota-check.yml` checks the quota every 6 hours with a **read-only** role and
opens a GitHub issue when it is approved. It never scales or changes anything.

### Estimated cost (prices from the AWS Pricing API, eu-north-1)

| Resource | Price | Phase 1, 8-hour day | Phase 1, 30 days | Phase 2, 8-hour day |
|---|---|---|---|---|
| EKS control plane | $0.10 / hour | $0.80 | ~$73 | $0.80 |
| m7i-flex.large node(s) | $0.1018 / hour each | $0.81 | ~$74 | $1.63 |
| Node disks (20 GB gp3 each) | $0.0836 / GB-month | ~$0.05 | ~$1.7 | ~$0.10 |
| Load balancer (frontend) | $0.0266 / hour + $0.0076 / GB | ~$0.21 | ~$19 | ~$0.21 |
| Public IPv4 (node(s) + LB) | $0.005 / hour each | ~$0.08 | ~$7 | ~$0.12 |
| ECR storage (~1 GB) | ~$0.10 / GB-month | ~$0 | ~$0.10 | ~$0 |
| NAT gateway | **not created** | $0 | $0 | $0 |
| **Total** | | **≈ $1.95** | **≈ $175** | **≈ $2.86** |

**Create it on the demo day and delete it the same day** (`eksctl delete cluster -f infra/aws/eksctl-cluster.yaml --profile telecom-churn`).
The 30-day column shows why leaving it running is expensive.

### Status

**Deployed** on 1 December 2026: cluster `telecom-churn-eks` with one m7i-flex.large node, monitoring
installed, app release `churn` from commit `e090564`. 13/13 end-to-end checks passed through the AWS load
balancer, and the HPA scaled 2 → 3 under load (8,511 requests, 0 failed). Details: testing-report.md.

The account is on the AWS Free Tier plan, so the node is an `m7i-flex.large` (t3.large is not eligible).
Until the GitHub secret and variables are set, deploy from a workstation with
`powershell -File infra/aws/deploy-from-workstation.ps1` (same steps as the CI job).
