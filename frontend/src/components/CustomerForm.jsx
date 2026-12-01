// Customer input form. Fields are grouped into 4 sections with friendly names and a
// one-line help text each (from utils/glossary.js), so non-experts know what to type.
// Only "About the customer" is open at first; the other sections fold open on click.
import { FEATURES, PLAN_TYPE_NAMES } from "../utils/glossary.js";

// [model column, step for the number box]
export const FIELD_GROUPS = [
  { title: "Spending and recharges", icon: "💳", fields: [
    ["arpu", 1], ["avg_recharge_amount", 1], ["recharge_frequency_per_month", 0.1], ["days_since_last_recharge", 1],
    ["recharge_amount_change_pct", 1], ["recharge_frequency_change_pct", 1], ["tariff_hike_exposure_pct", 0.5],
  ] },
  { title: "How much the SIM is used", icon: "📱", fields: [
    ["data_usage_gb_per_month", 0.1], ["call_minutes_per_month", 1], ["sms_per_month", 1], ["usage_change_pct", 1],
    ["days_since_last_usage", 1], ["inactive_days_last_30", 1],
  ] },
  { title: "Network quality and customer care", icon: "📶", fields: [
    ["call_drop_rate_pct", 0.1], ["signal_strength_dbm", 1], ["internet_speed_mbps", 0.1],
    ["complaints_last_90d", 1], ["customer_service_calls_90d", 1],
  ] },
];

// A typical, happy customer, so the form can be submitted straight away.
export const DEFAULT_CUSTOMER = {
  operator: "Jio", circle: "Kerala", plan_type: "balanced", tenure_months: 24, has_secondary_sim: 0,
  arpu: 340, avg_recharge_amount: 349, recharge_frequency_per_month: 1, days_since_last_recharge: 20,
  recharge_amount_change_pct: 0, recharge_frequency_change_pct: 0, tariff_hike_exposure_pct: 0,
  data_usage_gb_per_month: 12, call_minutes_per_month: 450, sms_per_month: 25, usage_change_pct: 0,
  days_since_last_usage: 1, inactive_days_last_30: 2, call_drop_rate_pct: 1.5, signal_strength_dbm: -85,
  internet_speed_mbps: 18, complaints_last_90d: 0, customer_service_calls_90d: 1,
};

function NumberField({ name, step, value, onChange }) {
  const meta = FEATURES[name];
  // Units that the label already says in words ("Days since…", "Months with…") are not repeated.
  const unit = meta.unit && !["ratio", "days", "months", "min"].includes(meta.unit) ? ` (${meta.unit})` : "";
  return (
    <label className="field">
      <span className="field-label">{meta.label}{unit}</span>
      <input type="number" step={step} value={value ?? ""} onChange={(e) => onChange(name, e.target.value)} />
      <span className="field-help">{meta.help}</span>
    </label>
  );
}

export default function CustomerForm({ customer, options, onChange, onSubmit, busy }) {
  const set = (name, value) => onChange({ ...customer, [name]: value });
  const setNumber = (name, raw) => set(name, raw === "" ? "" : Number(raw));

  const selects = [
    ["operator", options.operators, (v) => v],
    ["circle", options.circles, (v) => v],
    ["plan_type", options.plan_types, (v) => PLAN_TYPE_NAMES[v] || v],
  ];

  return (
    <form className="customer-form" onSubmit={(e) => { e.preventDefault(); onSubmit(); }}>
      <fieldset className="form-section form-section-open">
        <legend><span aria-hidden="true">👤</span> About the customer</legend>
        <div className="field-grid">
          {selects.map(([name, values, show]) => (
            <label className="field" key={name}>
              <span className="field-label">{FEATURES[name].label}</span>
              <select value={customer[name]} onChange={(e) => set(name, e.target.value)}>
                {values.map((v) => <option key={v} value={v}>{show(v)}</option>)}
              </select>
              <span className="field-help">{FEATURES[name].help}</span>
            </label>
          ))}
          <NumberField name="tenure_months" step={1} value={customer.tenure_months} onChange={setNumber} />
          <label className="field">
            <span className="field-label">{FEATURES.has_secondary_sim.label}</span>
            <select value={customer.has_secondary_sim} onChange={(e) => set("has_secondary_sim", Number(e.target.value))}>
              <option value={0}>No</option><option value={1}>Yes</option>
            </select>
            <span className="field-help">{FEATURES.has_secondary_sim.help}</span>
          </label>
        </div>
      </fieldset>

      {FIELD_GROUPS.map((group) => (
        <details className="form-section" key={group.title}>
          <summary>
            <span><span aria-hidden="true">{group.icon}</span> {group.title}</span>
            <span className="muted small">{group.fields.length} details · click to view or change</span>
          </summary>
          <div className="field-grid">
            {group.fields.map(([name, step]) => (
              <NumberField key={name} name={name} step={step} value={customer[name]} onChange={setNumber} />
            ))}
          </div>
        </details>
      ))}

      <div className="form-actions">
        <button type="submit" className="btn btn-primary btn-large" disabled={busy}>
          {busy ? "Predicting…" : "Predict churn risk"}
        </button>
        <span className="muted small">Takes under a second. Nothing is saved.</span>
      </div>
    </form>
  );
}
