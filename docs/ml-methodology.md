# ML Methodology

How the churn model is built, chosen, explained and kept under control. Code references point to `ml/`.

## 1. Pipeline overview

```
CSV ─► validate + clean ─► split 60/20/20 ─► 18 candidates on TRAIN ─► choose on VALIDATION
     (data_prep.py)        (stratified)       (pipeline.py, train.py)    (PR-AUC, then Brier)
                                                                              │
     thresholds on VALIDATION ─► evaluate ONCE on TEST ─► quality gate ─► candidate in registry
          (evaluation.py)                                   (train.py)        (registry.py)
                                                                              │
                                        controlled promotion (promote.py) ─► production model
```

## 2. Data preparation (`ml/data_prep.py`)

- **Validation:** required columns, allowed categories (operator, circle, plan type) and valid
  numeric ranges. Training stops if the data is invalid; the API returns 422.
- **Cleaning:** exact duplicates and duplicate customer IDs are removed (80 rows).
- **Leakage guard:** `assert_no_leakage()` stops training if a future/label column
  (`days_without_*_next_60`, `activity_status`, `porting_status`, `churned`) or the ID is used as a feature.
- **Split:** 60% train (12,000), 20% validation (4,000), 20% test (4,000), stratified so each
  part has the same churn rate (18.3%).

## 3. Preprocessing and feature engineering (`ml/features.py`, `ml/pipeline.py`)

One scikit-learn `Pipeline` per model:

1. `FeatureEngineer`: adds `recharge_delay_ratio`, `network_issue_score`, `activity_ratio`.
2. `ColumnTransformer`:
   - numbers: median imputation (+ standard scaling for Logistic Regression)
   - categories: most-frequent imputation + one-hot encoding (unknown values ignored)
3. The classifier.

Every step is **fitted on the training split only**. The whole pipeline is saved as one file,
so the API applies exactly the same preprocessing (no training/serving mismatch).

## 4. Class imbalance

Only 18.3% of customers churn. Three strategies are compared for every algorithm:

| Strategy | How |
|---|---|
| none | Plain training |
| class_weight | Churners get more weight (`balanced`, or `scale_pos_weight` for XGBoost) |
| smote | **SMOTE on the training split only, after preprocessing.** Synthetic churners are never created in validation or test data, and SMOTE is not part of the saved pipeline |

## 5. Candidates (18 = 3 algorithms × 3 strategies × 2 settings)

| Algorithm | Settings tried |
|---|---|
| Logistic Regression | C = 0.1, 1.0 |
| Random Forest (300 trees, min leaf 5) | max_depth = 8, 14 |
| XGBoost (400 trees, learning rate 0.05, subsample 0.8) | max_depth = 3, 5 |

## 6. Model selection (on the validation split)

1. **Primary metric: PR-AUC** (area under the precision-recall curve). With 18% churners, it
   describes churner detection better than accuracy (a model saying "nobody churns" is 82% accurate).
2. **Tie-break: Brier score** (calibration). Candidates within 0.005 PR-AUC of the best are
   treated as equal, and the best-calibrated one wins, because revenue at risk uses the probabilities directly.

Result: **Logistic Regression, C = 0.1, no resampling** (validation PR-AUC 0.472, Brier 0.124).
Full table: [model-evaluation.md](model-evaluation.md).

## 7. Thresholds (on the validation split, never the test split)

| Threshold | Value | Rule |
|---|---|---|
| Decision ("predicted churn") | 0.2139 | Best F1 on validation |
| Medium risk from | 0.1275 | Highest threshold that still catches ≥ 80% of churners |
| High risk from | 0.4444 | Lowest threshold where ≥ 60% of flagged customers really churn |

So: Low < 0.1275 ≤ Medium < 0.4444 ≤ High.

## 8. Quality gate and evaluation (test split, used once)

The candidate must reach **ROC-AUC ≥ 0.72, PR-AUC ≥ 0.40 and recall ≥ 0.60** on the test split.
Random guessing would give ROC-AUC 0.50 and PR-AUC ≈ 0.18. If any check fails, `train.py` exits
with code 1 and CI stops: no image is built and nothing is deployed.

## 9. Explainability: SHAP (`ml/explain.py`)

- **Linear model:** `shap.LinearExplainer` with a 100-row training background. Trees use the exact `TreeExplainer`.
- **Per customer:** the contribution of each feature to the prediction (in log-odds for this model).
  Positive values push risk up, negative values push it down. One-hot columns are added back
  together into their original feature (e.g. all `operator_*` columns become "operator").
- **Global importance:** mean |SHAP| on 1,000 test customers.
- **Limit:** SHAP explains what the **model** learned. It does not prove that a feature **causes** churn.

## 10. Segmentation (`ml/segmentation.py`)

K-Means on behaviour (ARPU, data, calls, recharge frequency, network issues, activity, tenure),
log-scaled where skewed and then standardised. k = 3–6 was tried and k = 3 had the best silhouette
score (0.170). Clusters are named from their profiles: Regular customers, Heavy data users and
High-value customers. A silhouette score of 0.17 means the groups overlap: they describe
tendencies, not sharp boundaries.

## 11. Business layer (`ml/business.py`)

- **Revenue at risk** = monthly ARPU × 12 months × churn probability. Twelve months is a
  planning-horizon assumption (`REVENUE_HORIZON_MONTHS`), not a measured customer lifetime.
  It is an expected exposure, not guaranteed lost revenue.
- **Recommendations** (`ml/retention.py`): SHAP values are added up into 9 reasons (late recharge, spending
  less, price increase, usage dropping, SIM inactive, network problems, complaints, second SIM, new customer).
  A reason is used only if it raises this customer's risk **and** the customer's own values confirm it. Reasons are
  ordered by influence, so the first action differs per customer. The text uses the customer's values, plan type,
  spend and region; the risk level decides the contact (senior agent, agent, message, or app only).
  Their effect on churn has **not** been measured.
- **Regions:** each circle's network score is compared with the rest of India (z-test, |z| ≥ 3). Network problems in a
  "worse" circle go to the network team; elsewhere the customer's own phone, SIM and location are checked. The main
  reasons per circle and risk level are compared the same way (and need at least 5 expected customers), because
  hundreds of comparisons would otherwise show chance differences. In the simulation only network quality depends on
  the circle, so most clear differences concern the network; a few others may still be chance.

## 12. Drift and performance monitoring (`ml/monitoring/drift.py`)

- **Reference:** bin edges and shares of every monitored feature in the **training** data
  (deciles; very common values such as 0 get their own bin).
- **PSI** = Σ (new% − train%) × ln(new% / train%) per feature.
  Below 0.10 is stable, 0.10–0.25 is a moderate shift, and above 0.25 is significant.
- The API keeps the last 1,000 **distinct** scored customers per pod and publishes PSI to Prometheus.
  Repeats of a customer already in the window are skipped, because the same customer scored many
  times (for example by a load test) would otherwise look like a change in the incoming data.
- **Drift is not degradation.** Only labelled outcomes (`POST /api/monitoring/outcomes`) can
  show whether accuracy fell. Example: the tariff-hike data has significant drift (PSI 4.8),
  yet PR-AUC on its real outcomes was 0.533, higher than at training time.

## 13. Versioning, controlled retraining and rollback (`ml/registry.py`, `ml/training/promote.py`)

- Every training run saves a **candidate** in `models/registry/<version>/` with its metadata:
  version, date, dataset fingerprint, algorithm, hyperparameters and metrics.
- `promote.py` puts a candidate into production **only if** it passed the gate **and**, when a
  production model exists, it is not worse on a fixed labelled evaluation set
  (PR-AUC within 0.005) and still meets the recall minimum.
- Every decision is logged in `models/evaluation_history.json`, which the API serves as model history.
- **Rollback:** `python -m ml.training.promote --rollback <version>`. On Kubernetes, `helm rollback churn <revision>`.

Retraining workflow: new labelled data, then `train.py` (candidate), then `promote.py`
(compare with production), then the pipeline builds and deploys the image only if it was promoted.
