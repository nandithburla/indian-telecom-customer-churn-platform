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
| ML (`ml/tests`) | 26 | ✅ 26 passed |
| Backend API (`backend/tests`) | 41 | ✅ 41 passed |
| Frontend (Vitest + Testing Library) | 10 | ✅ 10 passed |
| End-to-end, Docker Compose | 13 checks | ✅ 13/13 |
| End-to-end, Kubernetes (Helm) | 13 checks | ✅ 13/13 |
| CI job 1 simulated in a fresh clone | – | ✅ passed in 74 s |

## ML tests (26)

| Area | What is checked |
|---|---|
| Dataset generation | Same seed gives an identical dataset; churn label exactly follows the 60-day / porting rule; partial inactivity is never churn; churn rate is realistic (8–35%) |
| Data validation | Generated data passes; unknown categories and out-of-range values are reported; missing columns are reported |
| Cleaning and split | Duplicates and duplicate IDs are removed; train/validation/test are disjoint and stratified |
| Leakage | Label/future columns and the ID can never be features (and the guard raises if they are) |
| Feature engineering | `recharge_delay_ratio`, `network_issue_score`, `activity_ratio` formulas |
| Drift | Same data is stable; tariff-hike data is significant with tariff exposure as the top feature; too-small samples are refused; PSI status bands |
| Evaluation | Risk thresholds ordered and meeting the recall target; metrics include PR-AUC and the confusion matrix |
| Business rules | Revenue-at-risk formula; recommendations follow SHAP risk factors; urgent priority for high-value High-risk customers |
| Training | 18 candidates of 3 algorithms compared; gate passes; metadata marks the data as simulated |
| Quality gate | An impossible threshold makes training exit with code 1 |
| Promotion | First promotion; candidate-vs-production comparison; rollback; failed candidates are rejected |
| SHAP | Explanations merge one-hot columns back into original features and have valid signs |

## Backend tests (41)

| Area | What is checked |
|---|---|
| Health | Liveness; readiness reports the model version |
| Prediction | Full result (probability, risk, segment, revenue, SHAP, recommendations); consistency (same input gives the same output); a risky customer scores higher; revenue formula; missing network readings are accepted |
| Invalid input | 6 invalid cases → 422; missing field → 422 |
| Customers | Explain an existing customer; unknown ID → 404; risk filter and sorting |
| Analytics | All analytics endpoints; totals are consistent (risk counts and operator counts add up to all customers) |
| Model | model-info (simulated flag, gate, ordered thresholds); model-metrics (3 algorithms); model-history |
| Bulk CSV | JSON and CSV download; bulk equals single prediction; wrong file type 415; missing columns 422; empty file 422; unknown category 422; too many rows 413 |
| Monitoring | Live drift is significant after tariff-hike data; drift check on a file; outcome evaluation and its Prometheus metric; outcomes without labels → 422; `/metrics` contains app and ML metrics |

## Frontend tests (10)

Navigation shows all six sections; dashboard KPIs rendered from the API; error state with retry;
prediction form submits and shows probability, risk, recommendations and the SHAP note;
API validation errors shown; bulk upload shows results and the download button;
formatting helpers (percentages, lakh/crore, labels, CSV escaping).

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

## Security scans (Trivy 0.70.0, CI settings)

| Image | Gate (CRITICAL with fix) | Report (HIGH+CRITICAL) |
|---|---|---|
| Frontend | ✅ pass | 0 findings |
| Backend | ✅ pass | 53 HIGH (Debian, no fix available yet: 46 affected, 7 fix-deferred), 0 CRITICAL |

Details: [security-findings.md](security-findings.md).

## Not tested

- **AWS ECR/EKS deployment:** not performed (credentials invalid; needs budget approval).
- **Alertmanager notifications:** not tested; no e-mail or Slack receiver is configured.
- **Load beyond one laptop:** the HPA test ran on a single-node local cluster.
