# Viva Notes

Short, simple answers to likely questions, grouped by topic.

## 0. The 60-second pitch

> "Indian telecom operators lose prepaid customers silently: people just stop recharging or port
> their number. My platform predicts which customers will churn, explains **why** for each customer
> using SHAP, puts them into Low/Medium/High risk using thresholds chosen on validation data,
> estimates the **revenue at risk**, and suggests a **retention action**. I compared 18 models
> (Logistic Regression, Random Forest, XGBoost, each with three imbalance strategies) and picked
> the best on validation data, with a quality gate before deployment. It is packaged with Docker,
> deployed with Helm on Kubernetes with autoscaling, tested and security-scanned in a GitHub Actions
> pipeline, and monitored with Prometheus and Grafana, including **data drift** and real-outcome
> model performance. The data is simulated, because real customer data is private."

---

## 1. Dataset

| Question | Answer |
|---|---|
| Is the data real? | No, it is simulated by my generator with a fixed seed. Customer-level telecom data is private. I never claim it is Jio/Airtel/Vi/BSNL data. |
| How do you define churn for prepaid? | My project rule: no recharge AND no usage for 60 consecutive days, or ported out. It is an assumption, not an official definition. |
| What is "partially inactive"? | Customers who stopped using the SIM for 15+ days but not 60. They are **not** churners, so inactivity is kept separate from confirmed churn. |
| How did you keep it realistic? | A hidden tendency that the model never sees, random noise at every step, overlapping groups, missing values, duplicates and outliers. The best ROC-AUC is about 0.79, not an unrealistic 0.99. |
| What is data leakage and how do you prevent it? | Using information from the future as an input. The next-60-day columns, porting status and activity status are only used to build the label; a guard function and a test make sure they are never features. |
| Why a tariff-hike dataset? | To simulate a behaviour change (higher prices, later recharges) and show that drift detection notices it. |

## 2. ML pipeline

| Question | Answer |
|---|---|
| Why split train/validation/test? | Train fits the models. **Validation** chooses the model and the thresholds. **Test** is used once at the end for an honest score. |
| Why one scikit-learn Pipeline? | Feature engineering, imputation, encoding and the model are saved together, so the API applies exactly the same steps as training. |
| How do you handle imbalance (18% churners)? | I compared no rebalancing, class weights and SMOTE. SMOTE is applied **only to training data**, after the split, so the validation and test sets stay real. |
| Did SMOTE help? | Not for the best model. It shifted the probabilities (worse calibration) without improving PR-AUC. That is an honest result: rebalancing isn't automatically better. |
| Which model won and why? | Logistic Regression (C=0.1). It had the highest validation PR-AUC (0.472) and the best calibration. The trees were close but not better, because the churn signal in this data is mostly additive. |
| Why not choose by accuracy? | A model that says "nobody churns" is 82% accurate and useless. I chose by PR-AUC, which focuses on finding churners. |
| What is PR-AUC? | The area under the precision-recall curve. Random guessing gives about 0.18 here (the churn rate), and we get 0.47. |
| What are your test results? | ROC-AUC 0.7875, PR-AUC 0.4698, recall 64%, precision 40% at threshold 0.214. |
| How did you choose the thresholds? | On validation data. Medium risk catches 80% of churners (prob ≥ 0.1275). High risk means at least 60% of flagged customers churn (prob ≥ 0.4444). The decision threshold is the best F1 (0.2139). |
| What is the quality gate? | Minimum ROC-AUC 0.72, PR-AUC 0.40 and recall 0.60 on test. If a check fails, training exits with an error and CI stops, so nothing is deployed. |

## 3. Explainability, segments, business logic

| Question | Answer |
|---|---|
| What is SHAP? | It splits one prediction into contributions per feature. Red bars push the risk up and green bars push it down. Averaging absolute values over many customers gives global importance. |
| Does SHAP prove causes? | No. It explains what the **model** learned, not what causes churn in reality. |
| Top features? | Usage change, days since last recharge, recharge amount change, inactive days, activity ratio, internet speed. |
| How does segmentation work? | K-Means on scaled behaviour features. k = 3 to 6 was tested and k = 3 had the best silhouette score (0.17): Regular, Heavy data users, High-value. A score of 0.17 means the groups overlap; they describe tendencies. |
| Revenue at risk? | Monthly ARPU × 12 months × churn probability. Twelve months is an assumed planning horizon. It is expected exposure, not guaranteed loss. |
| How are recommendations made? | Transparent rules. SHAP values are added up into 9 reasons; a reason counts only if the customer's own values confirm it. The strongest reason gives the first action, written with the customer's numbers, plan and region; the risk level decides who contacts them. Their effect has not been measured; that would need an A/B test. |
| Do all high-risk customers get the same advice? | No. The first version did show the same first action for all 20 top customers, because the rules had a fixed order. Now 1,831 high-risk customers get 40 different first actions, the most common for 9% of them. The reasons can still repeat: SIM inactivity really is the main reason for 47% of them. |
| Are retention reasons different per region? | Where the data supports it. In Jammu & Kashmir network problems are the main reason for 18% of high-risk customers, against 5% elsewhere, so the action is to escalate to the network team. Only differences that pass a strict statistical check are marked, because small gaps can be chance. The data is simulated. |

## 4. Drift, monitoring of the model, retraining

| Question | Answer |
|---|---|
| What is data drift? | New input data is distributed differently from the training data. |
| How do you measure it? | PSI per feature: Σ(new% − old%) × ln(new% / old%). Below 0.1 is stable, 0.1–0.25 moderate, above 0.25 significant. |
| Does drift mean the model is worse? | No. The tariff-hike data had PSI 4.8 (huge drift), but on its real outcomes PR-AUC was 0.53, better than at training. Only labelled outcomes can show degradation. |
| Why did the drift alert fire on an idle system? | The old load test sent one customer about 8,500 times, so the drift window held 1,000 copies of it, which looks nothing like the training data (PSI 9.1). Fix: the load test now scores random real customers, and the window keeps only distinct customers. A 2,902-request load test then gave PSI 0.019 (stable). |
| How do you check real performance? | Upload a CSV with real outcomes to `/api/monitoring/outcomes`. The API compares it with training-time metrics, flags a PR-AUC drop over 0.05, and Prometheus can alert on it. |
| How does controlled retraining work? | Train a candidate on new labelled data. `promote.py` checks the gate and compares it with production on the same labelled evaluation set. It is promoted only if it isn't worse. Every decision is logged. |
| How do you roll back? | `python -m ml.training.promote --rollback <version>` for the model, or `helm rollback` for the deployment. |
| Model versioning? | Each version has the date, dataset fingerprint, algorithm, hyperparameters and metrics, stored in `models/registry/<version>/`. CI uses the Git commit as the version, and `/api/model-info` shows it. |

## 5. Backend and frontend

| Question | Answer |
|---|---|
| Why FastAPI? | Fast, automatic input validation with Pydantic, and automatic Swagger docs at `/docs`. |
| How is the code organised? | Routes only handle HTTP; `ModelService` holds the ML logic; schemas validate input; config comes from environment variables. |
| How is the model loaded? | Once at startup into memory, together with the SHAP explainer, segmenter and analytics. The readiness probe reports "ready" only after that. |
| How do you protect bulk uploads? | `.csv` only, max 10 MB and 25,000 rows, read in memory, columns/categories/ranges validated, clear error codes (413/415/422). |
| What do you log? | One JSON line per request (route, status, duration). Never customer data. |
| How does the frontend get data? | Every number comes from the API. Pages are lazy-loaded, and every page has loading, error and empty states. |

## 6. Docker, Kubernetes, Helm, HPA

| Question | Answer |
|---|---|
| Why Docker? | The same image runs on a laptop, in CI and on EKS. |
| Why remove pip from the backend image? | It's only needed for building. It carried old library copies (5 HIGH CVEs), and removing it also stops anyone installing packages into a running container. |
| Why a multi-stage frontend build? | Node builds the app; only the static files go into a small non-root Nginx image. |
| Why Helm? | One reusable chart with different values per environment (local vs EKS). It has releases and `helm rollback`. |
| What is in the chart? | Deployments, Services, HPA, ConfigMap, optional Secret and Ingress, a ServiceMonitor, and a ServiceAccount without an API token. |
| Liveness vs readiness vs startup probe? | Startup: allows time to load the model. Readiness: send traffic only when ready. Liveness: restart if the process stops responding. |
| How does the HPA work? | It reads CPU from metrics-server and adds backend pods when average CPU is above 70% of the request: 2 to 3 pods on the single node. The load test scaled it from 2 to 3 pods and stopped at the maximum, with 0 failed requests. |
| Why no `replicas` in the backend Deployment? | The HPA owns the pod count. A fixed number would reset the scaling on every deploy. |
| Security settings? | Non-root users, no capabilities, read-only filesystem for the backend, internal-only backend Service. |

## 7. CI/CD and security

| Question | Answer |
|---|---|
| What does the pipeline do? | Generates data, runs ML tests, trains with the quality gate, promotes, runs API tests and frontend tests, builds images, runs the Trivy report and gate, then (when enabled) pushes to ECR, runs Helm on EKS and verifies the model version. |
| What stops a bad release? | Any failing test, the ML quality gate, the promotion check or the Trivy gate stops all later steps. Helm `--atomic` rolls back a failed upgrade. |
| How does GitHub log in to AWS? | OIDC: GitHub gets a short-lived token for an IAM role limited to this repo's `main` branch. No AWS keys are stored. |
| Why pin actions to commit SHAs? | A tag can be moved to malicious code (as happened to trivy-action in 2026); a commit SHA can't. |
| Trivy results? | Frontend: 0 HIGH / 0 CRITICAL. Backend: 0 CRITICAL; 53 HIGH in Debian packages with no fix yet, documented. The gate fails only on CRITICAL with an available fix. |

## 8. Monitoring

| Question | Answer |
|---|---|
| How does Prometheus find the API? | Through the ServiceMonitor in the Helm chart, which scrapes `/metrics` on each backend pod every 15 s. |
| What dashboards are there? | Infrastructure (nodes, pods, CPU, memory, network, restarts, HPA), Application (traffic, latency, errors, availability, endpoints) and ML (predictions, risk mix, operators/circles, probability distribution, model version, drift, live vs training quality). |
| What alerts? | API down, high error rate, slow responses, crash-looping pods, HPA at max, significant drift, measured performance drop and high-risk spike. None should fire on a healthy, idle system (the drift alert once did, because an old load test repeated one customer; fixed, see section 4). |
| Counter vs gauge vs histogram? | A counter only goes up (requests). A gauge goes up and down (PSI, model info). A histogram groups values into buckets (latency, probabilities). |

## 9. AWS (deployed on EKS)

| Question | Answer |
|---|---|
| What runs on AWS? | ECR (images), EKS with one m7i-flex.large node (2 vCPU, 8 GiB) (the only worker node; the account's vCPU quota leaves room for exactly one) and one load balancer for the frontend. No NAT gateway. |
| Why m7i-flex.large and not t3.large? | The AWS account is on the Free Tier plan, which only launches free-tier-eligible types. m7i-flex.large has the same 2 vCPU and 8 GiB, so the sizing and the vCPU quota use stay the same. |
| Why a self-managed node group? | A managed node group needed two read permissions the admin policy did not have. Instead of widening the policy myself, I used a self-managed group (an Auto Scaling group, min = max = 1) that the policy already allowed. Since the project stays on one node, it is the final setup. |
| How does GitHub deploy to AWS without keys? | OIDC: GitHub gives the job a short-lived signed token, and AWS lets it assume one role only if the token's `sub` is exactly this repository's `main` branch. GitHub now sends an immutable `sub` that includes the owner and repository IDs, so the trust policy was updated to that form; a renamed or re-created repository cannot match. |
| How did you prove the other project is safe? | The admin policy has explicit Deny statements for its clusters, VPC, NAT gateway, instances, load balancer, target group, registries, roles and tagged node resources. I checked it: describing `mandi-eks` returns "explicit deny". |
| What did the EKS test show? | 13/13 end-to-end checks through the AWS load balancer, the HPA went 2 → 3 under load with 8,511 requests and 0 failures, all Prometheus targets up, and the drift alert fired after the tariff-hike upload. |
| Cost? | About $2 for an 8-hour demo day; about $175/month if left running. So it is deleted after the demo (cleanup in `infra/aws/README.md`). |
| Is it deployed now? | It was deployed and tested on EKS in its own AWS account in eu-north-1 from 1 December 2026. It has since been shut down because there is no budget to keep paying for it, so the live demo is offline. The screenshots in `docs/images/platform` show every page, and `docker compose up --build` runs the whole platform locally. |
| Why is the app's address so long? | A Kubernetes `LoadBalancer` Service makes AWS create a load balancer, and AWS gives it a random name under `elb.amazonaws.com`. It cannot be renamed. A short name needs a domain with a CNAME record pointing to it; with a domain, HTTPS can be added using a free AWS Certificate Manager certificate. |
| Why are Grafana and Prometheus not public? | They show internal details and have an admin login, and a second load balancer costs extra. They are opened through a private `kubectl port-forward` tunnel (`infra/aws/open-monitoring.ps1`), so only someone with the project's AWS access can see them. |

## 10. Limitations and future work

- Simulated data: real operator data would need retraining and might show different drivers.
- Precision is 40%: one in every 2–3 flagged customers really churns.
- The segments overlap (silhouette 0.17).
- Recommendations are rules, not proven to reduce churn.
- **Future work:**
  - A/B testing of retention offers
  - uplift modelling (who is persuadable)
  - a real label feed
  - login with Admin and Analyst roles
  - Alertmanager e-mail/Slack notifications
