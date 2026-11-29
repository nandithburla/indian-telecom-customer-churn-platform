# Model Evaluation Report

Model version `2.0.0-local` (CI builds use the Git commit as the version; the training is
deterministic, so the numbers are identical). Charts: [`reports/figures/`](../reports/figures).
Machine-readable summary: [`reports/training_summary.json`](../reports/training_summary.json).

> All results are on **simulated** data. They show that the pipeline works and how models compare
> on this data. They are **not** a claim about performance on real operator data.

## 1. Data used

| | Rows | Churn rate |
|---|---|---|
| Loaded | 20,080 | |
| After removing duplicates | 20,000 | 18.29% (3,658 churners) |
| Train / validation / test | 12,000 / 4,000 / 4,000 | stratified |

## 2. Candidate comparison (validation split, sorted by PR-AUC)

| Algorithm | Imbalance | Setting | PR-AUC | ROC-AUC | F1 | Recall | Precision | Brier |
|---|---|---|---|---|---|---|---|---|
| **Logistic Regression** ✔ | none | C=0.1 | **0.4720** | 0.7761 | 0.4872 | 0.6366 | 0.3946 | **0.1236** |
| Logistic Regression | none | C=1.0 | 0.4715 | 0.7759 | 0.4879 | 0.6311 | 0.3976 | 0.1236 |
| Logistic Regression | class_weight | C=0.1 | 0.4714 | 0.7757 | 0.4849 | 0.6366 | 0.3916 | 0.1888 |
| Logistic Regression | class_weight | C=1.0 | 0.4712 | 0.7757 | 0.4858 | 0.6448 | 0.3898 | 0.1888 |
| Logistic Regression | smote | C=0.1 | 0.4689 | 0.7763 | 0.4834 | 0.5478 | 0.4326 | 0.1884 |
| Logistic Regression | smote | C=1.0 | 0.4686 | 0.7762 | 0.4834 | 0.5464 | 0.4334 | 0.1884 |
| Random Forest | none | depth 8 | 0.4629 | 0.7670 | 0.4714 | 0.6749 | 0.3622 | 0.1258 |
| XGBoost | smote | depth 3 | 0.4614 | 0.7692 | 0.4729 | 0.5423 | 0.4192 | 0.1260 |
| Random Forest | none | depth 14 | 0.4608 | 0.7650 | 0.4684 | 0.6421 | 0.3686 | 0.1255 |
| XGBoost | none | depth 3 | 0.4590 | 0.7665 | 0.4714 | 0.6298 | 0.3766 | 0.1258 |
| XGBoost | class_weight | depth 3 | 0.4564 | 0.7652 | 0.4652 | 0.6202 | 0.3721 | 0.1806 |
| Random Forest | class_weight | depth 14 | 0.4522 | 0.7663 | 0.4710 | 0.6776 | 0.3610 | 0.1428 |
| XGBoost | smote | depth 5 | 0.4515 | 0.7588 | 0.4688 | 0.5137 | 0.4312 | 0.1279 |
| Random Forest | class_weight | depth 8 | 0.4489 | 0.7687 | 0.4729 | 0.5902 | 0.3945 | 0.1715 |
| XGBoost | none | depth 5 | 0.4467 | 0.7564 | 0.4591 | 0.5178 | 0.4124 | 0.1285 |
| XGBoost | class_weight | depth 5 | 0.4437 | 0.7564 | 0.4627 | 0.5929 | 0.3794 | 0.1634 |
| Random Forest | smote | depth 14 | 0.4374 | 0.7622 | 0.4668 | 0.5820 | 0.3898 | 0.1344 |
| Random Forest | smote | depth 8 | 0.4165 | 0.7552 | 0.4602 | 0.6038 | 0.3717 | 0.1480 |

(F1, recall and precision use each candidate's own best-F1 threshold on validation.)

![Model comparison](../reports/figures/model_comparison.png)

### Why Logistic Regression won

- It had the highest validation PR-AUC (0.4720), and was also the best calibrated (lowest Brier score).
- The tree models were close (PR-AUC 0.44–0.46) but not better. In this simulated data the churn
  signal is mostly additive (each factor adds to the risk), which a linear model captures well.
  Deeper trees mostly fit noise (depth 5 or 14 is worse than depth 3 or 8).
- Class weighting and SMOTE did **not** improve PR-AUC for the selected model. They mainly move
  the probabilities (worse Brier score), which threshold tuning handles anyway. This is an
  honest negative result: rebalancing is not automatically better.

## 3. Final evaluation (test split, used once)

Decision threshold 0.2139 (best F1 on validation).

| Metric | Validation | **Test** |
|---|---|---|
| ROC-AUC | 0.7761 | **0.7875** |
| PR-AUC | 0.4720 | **0.4698** |
| Recall | 0.6366 | **0.6430** |
| Precision | 0.3946 | **0.4007** |
| F1 | 0.4872 | **0.4937** |
| Accuracy | 0.7548 | **0.7590** |
| Brier score | 0.1236 | **0.1228** |

Validation and test scores are very close, so there is no sign of overfitting to the validation split.

**Confusion matrix (test, 4,000 customers):**

| | Predicted stay | Predicted churn |
|---|---|---|
| **Actually stayed** | 2,566 (true negatives) | 703 (false alarms) |
| **Actually churned** | 261 (missed) | 470 (caught) |

The model catches **64%** of churners. About **40%** of the customers it flags really churn,
which is **2.2×** better than random targeting (18.3%). For retention, a false alarm only costs
a reminder or an offer, while a missed churner loses the customer, so recall matters more than precision.

![ROC and PR curves](../reports/figures/model_curves.png)
![Confusion matrix](../reports/figures/model_confusion_matrix.png)

## 4. Quality gate

| Check | Minimum | Test result | Passed |
|---|---|---|---|
| ROC-AUC | 0.72 | 0.7875 | ✅ |
| PR-AUC | 0.40 | 0.4698 | ✅ |
| Recall | 0.60 | 0.6430 | ✅ |

## 5. Risk levels (customer base of 20,000)

| Level | Range | Customers |
|---|---|---|
| Low | < 0.1275 | 10,303 |
| Medium | 0.1275 – 0.4444 | 7,866 |
| High | ≥ 0.4444 | 1,831 |

## 6. Global feature importance (mean |SHAP|, 1,000 test customers)

| Feature | Mean \|SHAP\| | Direction |
|---|---|---|
| usage_change_pct | 0.308 | higher → less risk |
| days_since_last_recharge | 0.302 | higher → more risk |
| recharge_amount_change_pct | 0.181 | higher → less risk |
| inactive_days_last_30 | 0.164 | higher → more risk |
| activity_ratio | 0.149 | higher → less risk |
| internet_speed_mbps | 0.137 | higher → less risk |
| sms_per_month | 0.131 | higher → less risk |
| tenure_months | 0.128 | higher → less risk |
| call_drop_rate_pct | 0.121 | higher → more risk |
| has_secondary_sim | 0.112 | higher → more risk |

These match the simulation's design (falling usage, late recharges, inactivity, poor network
and dual-SIM raise risk). That confirms the model learned sensible patterns, **not** that these
are real-world causes.

![SHAP importance](../reports/figures/shap_global_importance.png)

## 7. Behaviour of the scored customer base

| Observation | Churn rate |
|---|---|
| Last recharge 0–14 days ago → 60+ days ago | 9.5% → 35.4% |
| Network issues: none → severe | 16.4% → 32.4% |
| Operators (random simulation effects) | Vi 18.8%, Airtel 18.4%, Jio 18.3%, BSNL 17.7% |

## 8. Robustness check on new data (tariff-hike scenario)

| | Normal period | Tariff hike |
|---|---|---|
| Actual churn rate | 18.3% | 23.3% |
| High-risk share (predicted) | 9.2% | 14.2% |
| Max PSI (drift) | – | 4.83 (significant) |
| PR-AUC on real outcomes | 0.470 (test) | 0.533 |

The input data drifted strongly, but the model still ranked churners well. This shows why drift
alerts must be followed by an outcome-based check before retraining.

## 9. Limitations

- Simulated data, so the results reflect the simulation's assumptions.
- Precision is moderate (40%): one in every 2–3 flagged customers churns.
- The segments overlap (silhouette 0.17).
- Recommendations have not been tested in an experiment.
