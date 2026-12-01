// Plain-language words for the whole website, kept in ONE place:
//  - GLOSSARY: every technical term with a 2–4 word meaning (shown in the ⓘ tooltips and the Help section)
//  - FEATURES: a friendly name, unit and one-line help text for every model input
// Why: faculty, students and business users must understand the screens without a data-science background.

export const GLOSSARY = {
  churn: { term: "Churn", short: "Customer leaving", long: "A customer stops using the SIM for 60 days or moves the number to another operator." },
  churnRate: { term: "Churn rate", short: "Share who left", long: "Out of all customers, the percentage who actually left." },
  probability: { term: "Churn probability", short: "Chance of leaving", long: "The model's estimate (0–100%) that this customer will leave in the next 60 days." },
  riskLevel: { term: "Risk level", short: "Low / Medium / High", long: "Probability grouped into three bands so the retention team knows whom to call first." },
  arpu: { term: "ARPU", short: "Average monthly spend", long: "Average Revenue Per User: how much the customer pays the operator per month (₹)." },
  revenueAtRisk: { term: "Revenue at risk", short: "Money likely lost", long: "Monthly spend × 12 months × churn probability. An estimate for planning, not a guaranteed loss." },
  tenure: { term: "Tenure", short: "Months with operator", long: "How long the customer has used this operator." },
  circle: { term: "Telecom circle", short: "Telecom service region", long: "India is divided into 22 telecom circles (mostly states, some big cities)." },
  portOut: { term: "Ported out", short: "Moved to another operator", long: "The customer kept their number but switched operator (Mobile Number Portability, MNP)." },
  segment: { term: "Segment", short: "Customer group", long: "Customers with similar behaviour, found automatically by K-Means." },
  kmeans: { term: "K-Means", short: "Automatic customer grouping", long: "An algorithm that puts similar customers into the same group without being told the groups." },
  silhouette: { term: "Silhouette score", short: "Group separation score", long: "How clearly the groups are separated (−1 to 1). Around 0.17 means the groups overlap." },
  shap: { term: "SHAP", short: "Factor influence score", long: "Splits one prediction into how much each factor pushed the risk up or down." },
  psi: { term: "PSI", short: "Data change score", long: "Population Stability Index: below 0.10 = stable, 0.10–0.25 = some change, above 0.25 = big change." },
  drift: { term: "Data drift", short: "Input data changed", long: "New customers behave differently from the customers the model learned from." },
  model: { term: "ML model", short: "Learned prediction formula", long: "A formula learned from past customers that estimates the chance of leaving." },
  logisticRegression: { term: "Logistic regression", short: "Weighted-sum probability model", long: "Gives every factor a weight, adds them up and turns the total into a probability." },
  randomForest: { term: "Random forest", short: "Voting decision trees", long: "Hundreds of decision trees that each vote on the answer." },
  xgboost: { term: "XGBoost", short: "Error-correcting tree chain", long: "Decision trees built one after another, each fixing the previous mistakes." },
  recall: { term: "Recall", short: "Leavers caught", long: "Out of all customers who really left, the share the model flagged." },
  precision: { term: "Precision", short: "Correct alerts", long: "Out of all customers the model flagged, the share who really left." },
  rocAuc: { term: "ROC-AUC", short: "Ranking quality score", long: "How well the model ranks leavers above stayers (0.5 = guessing, 1.0 = perfect)." },
  prAuc: { term: "PR-AUC", short: "Leaver-finding score", long: "How well the model finds the rare leavers. Guessing would score about 0.18 here." },
  brier: { term: "Brier score", short: "Probability accuracy", long: "How close the predicted probabilities are to what really happened (lower is better)." },
  threshold: { term: "Threshold", short: "Cut-off value", long: "The probability above which a customer is flagged or put in a higher risk band." },
  confusionMatrix: { term: "Confusion matrix", short: "Right / wrong table", long: "Counts of correct and wrong predictions on customers the model had never seen." },
  qualityGate: { term: "Quality gate", short: "Minimum standard check", long: "A model is only used if it scores above fixed minimums on unseen customers." },
  validation: { term: "Validation data", short: "Data for choosing", long: "Customers used to choose the best model and thresholds (not for the final score)." },
  testData: { term: "Test data", short: "Final exam data", long: "Customers the model never saw, used once for the honest final score." },
  imbalance: { term: "Class imbalance", short: "Few leavers", long: "Only about 18% of customers leave, so models need care to notice them." },
  smote: { term: "SMOTE", short: "Synthetic extra examples", long: "Creates artificial leaver examples in the training data only." },
  simulated: { term: "Simulated data", short: "Realistic made-up data", long: "Generated by our program; no real Jio, Airtel, Vi or BSNL customer records are used." },
  tariffHike: { term: "Tariff hike", short: "Price increase", long: "Operators raise plan prices; we simulate how customers react." },
  bulk: { term: "Bulk prediction", short: "Many customers at once", long: "Upload a CSV file and score thousands of customers in one go." },
  csv: { term: "CSV file", short: "Spreadsheet text file", long: "A table saved as text, which Excel and Google Sheets can open." },
};

// Friendly names for the model inputs and engineered features.
// unit: shown after the value; help: one sentence for the form and the explanation.
export const FEATURES = {
  operator: { label: "Operator", help: "The customer's mobile operator." },
  circle: { label: "Telecom circle", help: "Region of India where the customer uses the SIM." },
  plan_type: { label: "Plan type", help: "What kind of plan the customer mostly buys." },
  tenure_months: { label: "Months with operator", unit: "months", help: "How long the customer has been with this operator." },
  has_secondary_sim: { label: "Uses a second SIM", help: "Does the customer also use another operator's SIM? Switching is then easy." },
  arpu: { label: "Monthly spend", unit: "₹", prefix: true, help: "Average amount the customer pays per month (ARPU)." },
  avg_recharge_amount: { label: "Average recharge", unit: "₹", prefix: true, help: "Typical recharge value." },
  recharge_frequency_per_month: { label: "Recharges per month", help: "How often the customer recharges." },
  days_since_last_recharge: { label: "Days since last recharge", unit: "days", help: "A long gap is an early warning sign." },
  recharge_amount_change_pct: { label: "Change in recharge amount", unit: "%", help: "Last month vs the two months before (negative = spending less)." },
  recharge_frequency_change_pct: { label: "Change in recharge frequency", unit: "%", help: "Negative = recharging less often." },
  tariff_hike_exposure_pct: { label: "Recent price increase", unit: "%", help: "How much the customer's plan price went up in the last 90 days." },
  data_usage_gb_per_month: { label: "Mobile data per month", unit: "GB", help: "Internet data used per month." },
  call_minutes_per_month: { label: "Call minutes per month", unit: "min", help: "Voice calls per month." },
  sms_per_month: { label: "SMS per month", help: "Text messages per month." },
  usage_change_pct: { label: "Change in usage", unit: "%", help: "Last month vs the two months before (negative = using the SIM less)." },
  days_since_last_usage: { label: "Days since SIM last used", unit: "days", help: "Days since any call, SMS or data use." },
  inactive_days_last_30: { label: "Inactive days (last 30)", unit: "days", help: "Days in the last month with no activity at all." },
  call_drop_rate_pct: { label: "Call drop rate", unit: "%", help: "Share of calls that got cut. Above 2–3% is poor." },
  signal_strength_dbm: { label: "Signal strength", unit: "dBm", help: "−70 is strong, −100 is weak (closer to zero is better)." },
  internet_speed_mbps: { label: "Internet speed", unit: "Mbps", help: "Typical download speed." },
  complaints_last_90d: { label: "Complaints (90 days)", help: "Complaints raised with the operator." },
  customer_service_calls_90d: { label: "Customer-care calls (90 days)", help: "All calls to customer care, including complaints." },
  recharge_delay_ratio: { label: "Recharge delay", unit: "× usual gap", help: "How late the customer is compared with their own usual recharge rhythm." },
  network_issue_score: { label: "Network problem score", help: "Combines call drops, weak signal and slow data (0 = no problems)." },
  activity_ratio: { label: "Share of active days", unit: "ratio", help: "1.0 = used the SIM every day in the last 30 days." },
};

export const PLAN_TYPE_NAMES = { data_heavy: "Data-heavy", balanced: "Balanced", voice_heavy: "Voice-heavy", budget: "Budget" };

export const ACTIVITY_NAMES = {
  active: { text: "Still active", note: "Using the SIM normally" },
  partially_inactive: { text: "Slowed down", note: "Using it much less, but not churned" },
  inactive_60_days: { text: "Stopped for 60 days", note: "Churned: no recharge and no usage" },
  ported_out: { text: "Moved to another operator", note: "Churned: number ported out" },
};

// Friendly name of a feature (falls back to a tidy version of the column name).
export function featureLabel(name) {
  if (FEATURES[name]) return FEATURES[name].label;
  const text = String(name).replaceAll("_", " ").replace(/\bpct\b/, "%");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

// A feature value with its unit, e.g. "80 days", "₹1,643", "Yes".
export function featureValue(name, value) {
  if (value === null || value === undefined || value === "") return "not recorded";
  if (name === "has_secondary_sim") return Number(value) === 1 ? "Yes" : "No";
  if (name === "plan_type") return PLAN_TYPE_NAMES[value] || value;
  const meta = FEATURES[name];
  const number = typeof value === "number" ? Number(value.toFixed(2)).toLocaleString("en-IN") : value;
  if (!meta?.unit || meta.unit === "ratio") return String(number);
  return meta.prefix ? `${meta.unit}${number}` : `${number} ${meta.unit}`;
}

// Short version of a model version (a Git commit), e.g. "a89d8bc".
export const shortVersion = (version) => (version && /^[0-9a-f]{20,}$/.test(version) ? version.slice(0, 7) : version);
