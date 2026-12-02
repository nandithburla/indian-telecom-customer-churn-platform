# Testing Report

Every result below comes from a test that was actually run during development (Windows 11,
Python 3.14, Node 24, Docker Desktop Kubernetes v1.36). The same automated suites run in
GitHub Actions on every push.

## How to run

```bash
pytest ml/tests -q                                  # ML tests
cd backend && pytest -q                             # API tests (needs a promoted model in models/)
cd frontend && npm test                             # frontend tests
python scripts/e2e_test.py --base-url http://localhost:8088   # end-to-end, against a running stack
```

## Summary

| Suite | Tests | Result |
|---|---|---|
| ML (`ml/tests`) | 31 | ✅ 31 passed |
| Backend API (`backend/tests`) | 47 | ✅ 47 passed |
| Frontend (Vitest + Testing Library) | 15 | ✅ 15 passed |
| End-to-end, Docker Compose | 13 checks | ✅ 13/13 |
| End-to-end, Kubernetes (Helm) | 13 checks | ✅ 13/13 |
| End-to-end, **AWS EKS** (public load balancer) | 13 checks | ✅ 13/13 |
| CI job 1 simulated in a fresh clone | – | ✅ passed in 74 s |

## ML tests (31)

| Area | What is checked |
|---|---|
| Dataset generation | Same seed gives an identical dataset; churn label exactly follows the 60-day / porting rule; partial inactivity is never churn; churn rate is realistic (8–35%) |
| Data validation | Generated data passes; unknown categories and out-of-range values are reported; missing columns are reported |
| Cleaning and split | Duplicates and duplicate IDs are removed; train/validation/test are disjoint and stratified |
| Leakage | Label/future columns and the ID can never be features (and the guard raises if they are) |
| Feature engineering | `recharge_delay_ratio`, `network_issue_score`, `activity_ratio` formulas |
| Drift | Same data is stable; tariff-hike data is significant with tariff exposure as the top feature; too-small samples are refused; PSI status bands |
| Evaluation | Risk thresholds ordered and meeting the recall target; metrics include PR-AUC and the confusion matrix |
| Business rules | Revenue-at-risk formula; strongest confirmed reason first; no action without evidence; contact depends on risk and spend; network action depends on the region; no repeated offer; only clear regional differences are marked |
| Training | 18 candidates of 3 algorithms compared; gate passes; metadata marks the data as simulated |
| Quality gate | An impossible threshold makes training exit with code 1 |
| Promotion | First promotion; candidate-vs-production comparison; rollback; failed candidates are rejected |
| SHAP | Explanations merge one-hot columns back into original features and have valid signs |

## Backend tests (47)

| Area | What is checked |
|---|---|
| Health | Liveness; readiness reports the model version |
| Prediction | Full result (probability, risk, segment, revenue, SHAP, recommendations); consistency (same input gives the same output); a risky customer scores higher; revenue formula; missing network readings are accepted |
| Invalid input | 6 invalid cases → 422; missing field → 422 |
| Customers | Explain an existing customer; unknown ID → 404; risk filter and sorting |
| Analytics | All analytics endpoints; totals are consistent (risk counts and operator counts add up to all customers) |
| Model | model-info (simulated flag, gate, ordered thresholds); model-metrics (3 algorithms); model-history |
| Bulk CSV | JSON and CSV download; bulk equals single prediction; wrong file type 415; missing columns 422; empty file 422; unknown category 422; too many rows 413 |
| Monitoring | Live drift is stable for normal customers and significant after tariff-hike data; scoring the same customer 30 times adds it to the drift window only once; drift check on a file; outcome evaluation and its Prometheus metric; outcomes without labels → 422; `/metrics` contains app and ML metrics |

## Frontend tests (15)

Navigation shows all seven pages and a shortened model version; the start page shows live numbers and the glossary;
dashboard KPIs, "What this shows" takeaways and tooltips rendered from the API; error state with retry;
prediction form submits and shows the verdict in words, friendly reasons, recommendations and the SHAP note;
one-click example customer; region filter with the reasons panel; API validation errors shown; bulk upload shows friendly reasons and the download button
(and no developer command); formatting and glossary helpers (percentages, lakh/crore, labels, units, CSV escaping).
Checked by hand in the browser (1 December 2026): all pages at desktop and phone width, no horizontal overflow,
sample CSV (200 customers) scored through the real API.

## End-to-end checks (13, through Nginx like a browser)

Frontend page; backend readiness through Nginx; dashboard data; select a High-risk customer to get a
prediction with SHAP and recommendations; entering the same customer gives an identical prediction;
bulk CSV of 400 tariff-hike customers; drift detected (significant, max PSI 4.58); analytics,
model-metrics and model-history endpoints.

Also checked manually in the browser: every page renders with no console errors. Phone width (375 px)
causes no horizontal overflow on all 6 pages. The bulk upload error state lists the missing columns.

## Infrastructure tests

| Test | Result |
|---|---|
| Docker images build (`--pull --no-cache`) | ✅ backend and frontend |
| Containers non-root | ✅ backend uid 10001, frontend uid 101 |
| Backend with read-only filesystem and no capabilities | ✅ ready, explanations work |
| Helm chart lint | ✅ 0 failures |
| Helm install on Docker Desktop | ✅ deployed; all pods ready |
| HPA under load (load-test job, 3 min), phase 1 settings | ✅ backend scaled 2 → 3 pods and stopped at the maximum (3); 12,018 requests, 0 failed. (With the earlier 2–6 setting it reached 6 pods, 19,102 requests, 0 failed.) |
| Prometheus scraping | ✅ all backend pods UP; no target down |
| Alert rules loaded | ✅ 8 rules in 3 groups; drift, high-risk-spike and max-replicas alerts went pending under the matching test conditions |
| Grafana dashboards | ✅ all 3 loaded by the sidecar; every panel query returns data ("live model quality" only after outcomes are uploaded) |

## AWS EKS deployment (1 December 2026)

Cluster `telecom-churn-eks` (eu-north-1, Kubernetes 1.34) with one **m7i-flex.large** worker
(2 vCPU, 8 GiB), phase-1 settings. Images built from commit `e090564`, scanned and pushed to ECR,
then deployed with `infra/aws/deploy-from-workstation.ps1` (the same Helm steps as the CI deploy job).

| Test | Result |
|---|---|
| Trivy on the deployed images (fixable HIGH/CRITICAL) | ✅ 0 in backend, 0 in frontend |
| Helm install (`--wait --atomic`) | ✅ revision 1 deployed; backend 2/2, frontend 1/1 ready |
| Deployed model version | ✅ `/api/model-info` reports `e09056405c…`, the commit the model was trained for |
| End-to-end through the AWS load balancer | ✅ 13/13 (SIM-007178 → 0.9108 High; 402-row bulk CSV; drift significant, max PSI 4.60) |
| HPA under load (load-test job, 3 min) | ✅ backend scaled 2 → 3 and stopped at the phase-1 maximum; 8,511 requests, 0 failed |
| metrics-server | ✅ `kubectl top` works; HPA reads CPU |
| Prometheus targets | ✅ all up: backend 3/3, kubelet, apiserver, coredns, node-exporter, kube-state-metrics, Grafana, Alertmanager |
| Custom metrics | ✅ `churn_predictions_total`, `churn_probability`, `churn_feature_drift_psi`, `churn_model_info` and others scraped |
| Alerts | ✅ `ChurnFeatureDriftSignificant` fired after the tariff-hike upload (expected); `Watchdog` firing shows the alert pipeline works. **Correction:** the load test that ran afterwards repeated one customer about 8,500 times, which also pushes drift to "significant" (max PSI 9.12 seen later on an idle system). So on EKS this alert's firing cannot be credited to the tariff-hike upload alone. Fixed afterwards, see "Drift window fix" below. |
| Live UI in a browser | ✅ dashboard and prediction pages render with charts, SHAP and recommendations (`docs/images/eks-*.jpg`) |
| Mandi-to-Market protection | ✅ `eks:DescribeCluster` on `mandi-eks` returns an **explicit deny** from the admin policy |

Two problems found and solved during the deployment:
1. **The account is on the AWS Free Tier plan**, which only launches free-tier-eligible instance types.
   `t3.large` was refused, so the node is an `m7i-flex.large` (same 2 vCPU / 8 GiB, same vCPU quota use).
2. **Two read permissions were missing** from the admin policy for an EKS *managed* node group
   (`iam:GetRole` on the EKS service-linked roles, `eks:DescribeAddonConfiguration`). They are added to
   the policy file, but the project keeps the *self-managed* node group
   (`infra/aws/eksctl-nodegroup-interim.yaml`, same size, min = max = 1) as its final, single node.

### Drift window fix (1 December 2026, tested locally)

**Problem found in the project audit:** on EKS, the idle system showed "significant" drift on all 26
features (max PSI 9.12) and `ChurnFeatureDriftSignificant` kept firing. Cause: the load-test job sent the
**same** customer about 8,500 times, so the 1,000-customer drift window held only copies of it.

**Fix:** (1) `k8s/demo/load-test-job.yaml` now scores random real customers (`GET /api/explain/SIM-xxxxxx`);
(2) the drift window keeps only **distinct** customers (`backend/app/services/model_service.py`).

| Test (local API, production model `e090564`) | Result |
|---|---|
| New load-test script, 90 s, 16 threads | ✅ 2,902 requests, 0 failed; window 1,000 customers; drift **stable**, max PSI 0.019 |
| Old behaviour: the same customer posted 300 times | ✅ window grew by only 1 customer |
| Tariff-hike CSV uploaded afterwards | ✅ drift **significant**, max PSI 4.79 (`tariff_hike_exposure_pct`, `recharge_amount_change_pct`, …) |
| Backend tests | ✅ 43 passed (2 new) |

Not yet on EKS: the new backend image has not been deployed, and the running pods still hold the old window.

## CI/CD deploy from GitHub Actions (1 December 2026)

First deployment by the pipeline itself, started by hand (Actions → CI/CD → Run workflow, "deploy" ticked) on
commit `f003c69` (includes the drift fix `022304c`). After this succeeded, deploy-on-push was switched on
(`AWS_DEPLOY_ENABLED=true`); the first automatic deploy is recorded below the table.

| Check | Evidence | Result |
|---|---|---|
| Tests, quality gate, build, Trivy | Run #14: backend-and-model, frontend (10/10), build-and-scan green | ✅ |
| OIDC login (no stored AWS keys) | Attempt 1 refused: GitHub sends the immutable subject `repo:nandithburla@150075721/indian-telecom-customer-churn-platform@1476893018:ref:refs/heads/main`, the role expected the old form. Trust policy updated to the new form (same repo + `main` only); attempt 2 assumed the role | ✅ after fix |
| Images in ECR | `churn-backend` and `churn-frontend` tagged `f003c69f9c98…`, pushed 03:52 UTC | ✅ |
| Helm | Revision 2 `deployed` ("Upgrade complete"), revision 1 `superseded`; rolling update, no downtime | ✅ |
| Pods | backend 2/2 and frontend 1/1 on the ECR images of `f003c69`, 0 restarts | ✅ |
| Model version | `/api/model-info` and `/api/health/ready` report `f003c69…`; Logistic Regression, test PR-AUC 0.4698, ROC-AUC 0.7875 (same as before) | ✅ |
| Frontend | `GET /` through the load balancer → 200 | ✅ |
| Drift fix active | New pods start with 0 rows; the same customer requested 20 times → 1 row per pod | ✅ |
| Load test (new script, random real customers, 3 min) | 8,216 requests, 0 failed; HPA 2 → 3 and stopped at 3; node CPU fully used during the test (≈1.98 cores), 4 % after | ✅ |
| Drift after the load test | All 3 pods: 1,000 customers, **stable**, max PSI 0.025–0.029; `ChurnFeatureDriftSignificant` not firing (before the fix: significant, PSI 9.12) | ✅ |
| Node health | Ready; no memory, disk or PID pressure | ✅ |

**First automatic deploy (push, no manual step):** commit `a89d8bc`, run #16 green (deploy job 1 m 23 s).
Both images tagged `a89d8bc…` in ECR, Helm revision 3 `deployed` (revision 2 `superseded`), backend 2/2 and
frontend 1/1 on the new images, `/api/model-info` reports `a89d8bc…`, frontend 200. Before it, push run #15
(`15c5510`, variable not yet set) passed with the deploy job **skipped** and the cluster unchanged.

## Security scans (Trivy 0.70.0, CI settings)

| Image | Gate (CRITICAL with fix) | Report (HIGH+CRITICAL) |
|---|---|---|
| Frontend | ✅ pass | 0 findings |
| Backend | ✅ pass | 53 HIGH (Debian, no fix available yet: 46 affected, 7 fix-deferred), 0 CRITICAL |

Details: [security-findings.md](security-findings.md).

## Not tested

- **Alertmanager e-mail on EKS:** prepared and tested locally with dummy values; real delivery needs the
  owner's app password (`infra/aws/set-alert-email.ps1`).
- **More than one node:** not planned; the project stays on one node.
