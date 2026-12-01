// Check one customer: pick an example (or load a customer ID, or type the details),
// then get probability, risk, reasons (SHAP) and actions from POST /api/predict.
// Links like /predict?id=SIM-007178 or /predict?example=network load and predict automatically.
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client.js";
import CustomerForm, { DEFAULT_CUSTOMER } from "../components/CustomerForm.jsx";
import PredictionResult from "../components/PredictionResult.jsx";
import { Async, Card, Empty, ErrorState, Loading, PageIntro } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";

// Ready-made example customers (typed in, not from the customer base).
const EXAMPLES = {
  loyal: { ...DEFAULT_CUSTOMER, operator: "Airtel", circle: "Karnataka", plan_type: "data_heavy", tenure_months: 60,
    arpu: 520, avg_recharge_amount: 499, recharge_frequency_per_month: 1.1, days_since_last_recharge: 8,
    recharge_amount_change_pct: 5, recharge_frequency_change_pct: 3, data_usage_gb_per_month: 32, usage_change_pct: 12,
    days_since_last_usage: 0, inactive_days_last_30: 0, call_drop_rate_pct: 0.8, signal_strength_dbm: -72,
    internet_speed_mbps: 35, complaints_last_90d: 0, customer_service_calls_90d: 0 },
  network: { ...DEFAULT_CUSTOMER, operator: "Vi", circle: "Assam", plan_type: "voice_heavy", tenure_months: 14, has_secondary_sim: 1,
    arpu: 260, avg_recharge_amount: 249, days_since_last_recharge: 34, recharge_amount_change_pct: -10, usage_change_pct: -22,
    days_since_last_usage: 2, inactive_days_last_30: 6, call_drop_rate_pct: 6.5, signal_strength_dbm: -108,
    internet_speed_mbps: 3, complaints_last_90d: 2, customer_service_calls_90d: 4 },
};

const CHOICES = [
  { key: "SIM-007178", tone: "high", text: "About to leave", note: "Real customer from the base" },
  { key: "network", tone: "medium", text: "Network problems", note: "Example customer" },
  { key: "loyal", tone: "low", text: "Loyal customer", note: "Example customer" },
  { key: "typical", tone: "neutral", text: "Typical customer", note: "Default values" },
];

// Empty optional fields are sent as null (the model fills them in).
const clean = (customer) =>
  Object.fromEntries(Object.entries(customer).map(([k, v]) => [k, v === "" ? null : v]));

export default function PredictPage() {
  const options = useApi(api.options);
  const [params] = useSearchParams();
  const [customer, setCustomer] = useState(DEFAULT_CUSTOMER);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [lookupId, setLookupId] = useState("");
  const [loadedFrom, setLoadedFrom] = useState("");
  const resultRef = useRef(null);

  async function predict(values = customer) {
    setBusy(true); setError("");
    try {
      setResult(await api.predict(clean(values)));
    } catch (e) {
      setResult(null); setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  // Fills the form with an existing customer from the customer base, then predicts.
  async function loadCustomer(id) {
    if (!id) return;
    setError("");
    try {
      const { customer: stored } = await api.customer(id.trim().toUpperCase());
      const values = { ...DEFAULT_CUSTOMER, ...stored };
      setCustomer(values); setLoadedFrom(`customer ${stored.customer_id}`);
      await predict(values);
    } catch (e) {
      setResult(null); setError(e.message);
    }
  }

  function choose(key) {
    if (key.startsWith("SIM-")) return loadCustomer(key);
    const values = EXAMPLES[key] || DEFAULT_CUSTOMER;
    setCustomer(values); setLoadedFrom(key === "typical" ? "typical customer" : `${key} example`);
    return predict(values);
  }

  // Bring each new answer into view (after the form has rendered), so nobody has to scroll to find it.
  useEffect(() => {
    if (!result || !options.data) return undefined;
    const timer = setTimeout(() => resultRef.current?.scrollIntoView?.({ behavior: "smooth", block: "start" }), 120);
    return () => clearTimeout(timer);
  }, [result, options.data]);

  // Deep links from the home page: ?id=SIM-xxxxxx or ?example=loyal|network
  useEffect(() => {
    const id = params.get("id");
    const example = params.get("example");
    if (id) loadCustomer(id);
    else if (example) choose(example);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params]);

  return (
    <div className="page">
      <PageIntro steps={["Pick an example or load a customer ID", "Check or change the details", "Press “Predict churn risk”"]}>
        The model reads 23 details about a prepaid customer and estimates the chance they will leave in the next 60 days.
      </PageIntro>

      <Card title="1. Choose a customer" subtitle="One click fills the form and shows the prediction.">
        <div className="choice-row">
          {CHOICES.map((c) => (
            <button key={c.key} type="button" className={`choice choice-${c.tone}`} onClick={() => choose(c.key)} disabled={busy}>
              <strong>{c.text}</strong><span>{c.note}</span>
            </button>
          ))}
        </div>
        <form className="inline-form lookup" onSubmit={(e) => { e.preventDefault(); loadCustomer(lookupId); }}>
          <label className="lookup-label" htmlFor="lookup">Or load any customer by ID</label>
          <input id="lookup" aria-label="Customer ID" placeholder="e.g. SIM-000123" value={lookupId} onChange={(e) => setLookupId(e.target.value)} />
          <button className="btn btn-small" type="submit">Load</button>
        </form>
      </Card>

      <Card title="2. Customer details" subtitle={loadedFrom ? `Showing the ${loadedFrom}. You can change any value and predict again.` : "Change any value, then press the button at the bottom."}>
        <Async state={options}>
          {(opts) => <CustomerForm customer={customer} options={opts} onChange={setCustomer} onSubmit={() => predict()} busy={busy} />}
        </Async>
      </Card>

      <div ref={resultRef} className="scroll-anchor">
        {busy && <Loading text="Predicting…" />}
        {error && <ErrorState message={error} />}
        {result && !busy ? <PredictionResult result={result} />
          : !error && !busy && <Empty text="Choose a customer above or press “Predict churn risk” to see the result here." />}
      </div>
    </div>
  );
}
