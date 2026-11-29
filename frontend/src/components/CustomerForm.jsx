// Customer input form. Field groups are defined once in FIELD_GROUPS,
// so adding a model feature only needs one new line here.
export const FIELD_GROUPS = [
  { title: "Recharge behaviour", fields: [
    ["arpu", "ARPU (Rs / month)", 1], ["avg_recharge_amount", "Average recharge (Rs)", 1],
    ["recharge_frequency_per_month", "Recharges per month", 0.1], ["days_since_last_recharge", "Days since last recharge", 1],
    ["recharge_amount_change_pct", "Recharge amount change (%)", 1], ["recharge_frequency_change_pct", "Recharge frequency change (%)", 1],
    ["tariff_hike_exposure_pct", "Tariff hike exposure (%)", 0.5],
  ] },
  { title: "Usage", fields: [
    ["data_usage_gb_per_month", "Data (GB / month)", 0.1], ["call_minutes_per_month", "Call minutes / month", 1],
    ["sms_per_month", "SMS / month", 1], ["usage_change_pct", "Usage change (%)", 1],
    ["days_since_last_usage", "Days since last usage", 1], ["inactive_days_last_30", "Inactive days (last 30)", 1],
  ] },
  { title: "Network and service", fields: [
    ["call_drop_rate_pct", "Call drop rate (%)", 0.1], ["signal_strength_dbm", "Signal strength (dBm)", 1],
    ["internet_speed_mbps", "Internet speed (Mbps)", 0.1], ["complaints_last_90d", "Complaints (90 days)", 1],
    ["customer_service_calls_90d", "Customer care calls (90 days)", 1],
  ] },
];

// A typical customer, so the form can be submitted straight away.
export const DEFAULT_CUSTOMER = {
  operator: "Jio", circle: "Kerala", plan_type: "balanced", tenure_months: 24, has_secondary_sim: 0,
  arpu: 340, avg_recharge_amount: 349, recharge_frequency_per_month: 1, days_since_last_recharge: 20,
  recharge_amount_change_pct: 0, recharge_frequency_change_pct: 0, tariff_hike_exposure_pct: 0,
  data_usage_gb_per_month: 12, call_minutes_per_month: 450, sms_per_month: 25, usage_change_pct: 0,
  days_since_last_usage: 1, inactive_days_last_30: 2, call_drop_rate_pct: 1.5, signal_strength_dbm: -85,
  internet_speed_mbps: 18, complaints_last_90d: 0, customer_service_calls_90d: 1,
};

export default function CustomerForm({ customer, options, onChange, onSubmit, busy }) {
  const set = (name, value) => onChange({ ...customer, [name]: value });
  const setNumber = (name, raw) => set(name, raw === "" ? "" : Number(raw));

  return (
    <form className="customer-form" onSubmit={(e) => { e.preventDefault(); onSubmit(); }}>
      <fieldset>
        <legend>Customer</legend>
        <div className="field-grid">
          {[["operator", "Operator", options.operators], ["circle", "Telecom circle", options.circles],
            ["plan_type", "Plan type", options.plan_types]].map(([name, text, values]) => (
            <label className="field" key={name}>
              <span>{text}</span>
              <select aria-label={text} value={customer[name]} onChange={(e) => set(name, e.target.value)}>
                {values.map((v) => <option key={v} value={v}>{v}</option>)}
              </select>
            </label>
          ))}
          <label className="field">
            <span>Tenure (months)</span>
            <input type="number" aria-label="Tenure (months)" min="0" step="1" required
              value={customer.tenure_months} onChange={(e) => setNumber("tenure_months", e.target.value)} />
          </label>
          <label className="field">
            <span>Second SIM (other operator)</span>
            <select aria-label="Second SIM" value={customer.has_secondary_sim}
              onChange={(e) => set("has_secondary_sim", Number(e.target.value))}>
              <option value={0}>No</option><option value={1}>Yes</option>
            </select>
          </label>
        </div>
      </fieldset>

      {FIELD_GROUPS.map((group) => (
        <fieldset key={group.title}>
          <legend>{group.title}</legend>
          <div className="field-grid">
            {group.fields.map(([name, text, step]) => (
              <label className="field" key={name}>
                <span>{text}</span>
                <input type="number" aria-label={text} step={step}
                  value={customer[name] ?? ""} onChange={(e) => setNumber(name, e.target.value)} />
              </label>
            ))}
          </div>
        </fieldset>
      ))}

      <button type="submit" className="btn btn-primary" disabled={busy}>
        {busy ? "Predicting…" : "Predict churn risk"}
      </button>
    </form>
  );
}
