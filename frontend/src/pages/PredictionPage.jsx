// Prediction page: a customer form on the left, the result on the right.
import { useEffect, useState } from "react";
import { getOptions, predictChurn } from "../api/client.js";
import NumberField from "../components/NumberField.jsx";
import ResultCard from "../components/ResultCard.jsx";

// Form fields grouped into sections. Keeping them in one list means
// adding a new feature only needs one new line here.
const SECTIONS = [
  {
    title: "Recharge behaviour",
    fields: [
      { name: "avg_recharge_amount", label: "Average recharge (₹)", step: 1 },
      { name: "recharge_frequency_per_month", label: "Recharges per month", step: 0.1 },
      { name: "days_since_last_recharge", label: "Days since last recharge", step: 1 },
      { name: "tenure_months", label: "Tenure (months)", step: 1 },
    ],
  },
  {
    title: "Usage",
    fields: [
      { name: "data_usage_gb_per_month", label: "Data used (GB / month)", step: 0.1 },
      { name: "call_minutes_per_month", label: "Call minutes / month", step: 1 },
      { name: "sms_per_month", label: "SMS / month", step: 1 },
      { name: "inactive_days_last_30", label: "Inactive days (last 30)", step: 1 },
      { name: "usage_change_pct", label: "Usage change (%)", step: 1 },
    ],
  },
  {
    title: "Network quality",
    fields: [
      { name: "call_drop_rate_pct", label: "Call drop rate (%)", step: 0.1 },
      { name: "signal_strength_dbm", label: "Signal strength (dBm)", step: 1 },
      { name: "internet_speed_mbps", label: "Internet speed (Mbps)", step: 0.1 },
    ],
  },
];

// Starting values so the form can be submitted straight away in a demo.
const DEFAULT_CUSTOMER = {
  operator: "Jio",
  circle: "Kerala",
  tenure_months: 24,
  avg_recharge_amount: 299,
  recharge_frequency_per_month: 1,
  days_since_last_recharge: 20,
  data_usage_gb_per_month: 12,
  call_minutes_per_month: 450,
  sms_per_month: 30,
  call_drop_rate_pct: 1.5,
  signal_strength_dbm: -85,
  internet_speed_mbps: 18,
  inactive_days_last_30: 3,
  usage_change_pct: 0,
};

export default function PredictionPage() {
  const [customer, setCustomer] = useState(DEFAULT_CUSTOMER);
  const [options, setOptions] = useState({ operators: [], circles: [] });
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  // Loads dropdown values from the API, so the frontend never hardcodes them.
  useEffect(() => {
    getOptions().then(setOptions).catch((e) => setError(e.message));
  }, []);

  // Updates one field. Number inputs are stored as numbers, not text.
  const update = (name, value) =>
    setCustomer((current) => ({ ...current, [name]: value }));

  // Sends the form to the API and shows the result or the error.
  async function handleSubmit(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      setResult(await predictChurn(customer));
    } catch (e) {
      setResult(null);
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="prediction-layout">
      <form className="card form-card" onSubmit={handleSubmit}>
        <h2>Customer details</h2>

        <fieldset>
          <legend>Customer</legend>
          <div className="field-grid">
            <label className="field">
              <span>Operator</span>
              <select value={customer.operator} onChange={(e) => update("operator", e.target.value)}>
                {options.operators.map((op) => <option key={op}>{op}</option>)}
              </select>
            </label>
            <label className="field">
              <span>Telecom circle</span>
              <select value={customer.circle} onChange={(e) => update("circle", e.target.value)}>
                {options.circles.map((c) => <option key={c}>{c}</option>)}
              </select>
            </label>
          </div>
        </fieldset>

        {SECTIONS.map((section) => (
          <fieldset key={section.title}>
            <legend>{section.title}</legend>
            <div className="field-grid">
              {section.fields.map((field) => (
                <NumberField
                  key={field.name}
                  {...field}
                  value={customer[field.name]}
                  onChange={(value) => update(field.name, value)}
                />
              ))}
            </div>
          </fieldset>
        ))}

        <button type="submit" disabled={loading}>
          {loading ? "Predicting…" : "Predict churn risk"}
        </button>
      </form>

      <ResultCard result={result} error={error} />
    </div>
  );
}
