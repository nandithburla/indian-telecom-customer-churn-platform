// Customer prediction: fill in (or load) a customer and get probability, risk,
// SHAP explanation and recommendations from POST /api/predict.
import { useState } from "react";
import { api } from "../api/client.js";
import CustomerForm, { DEFAULT_CUSTOMER } from "../components/CustomerForm.jsx";
import PredictionResult from "../components/PredictionResult.jsx";
import { Async, Card, Empty, ErrorState } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";

// Empty optional fields are sent as null (the model fills them in).
const clean = (customer) =>
  Object.fromEntries(Object.entries(customer).map(([k, v]) => [k, v === "" ? null : v]));

export default function PredictPage() {
  const options = useApi(api.options);
  const [customer, setCustomer] = useState(DEFAULT_CUSTOMER);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [lookupId, setLookupId] = useState("");

  async function predict() {
    setBusy(true); setError("");
    try {
      setResult(await api.predict(clean(customer)));
    } catch (e) {
      setResult(null); setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  // Fills the form with an existing customer from the customer base.
  async function loadCustomer(id) {
    if (!id) return;
    setError("");
    try {
      const { customer: stored } = await api.customer(id.trim());
      setCustomer({ ...DEFAULT_CUSTOMER, ...stored });
      setResult(null);
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div className="page">
      <Card title="Customer details" subtitle="Enter a customer, or load one from the customer base by ID (e.g. SIM-000001)"
        actions={
          <form className="inline-form" onSubmit={(e) => { e.preventDefault(); loadCustomer(lookupId); }}>
            <input aria-label="Customer ID" placeholder="Customer ID" value={lookupId} onChange={(e) => setLookupId(e.target.value)} />
            <button className="btn btn-small" type="submit">Load</button>
            <button className="btn btn-small btn-ghost" type="button" onClick={() => { setCustomer(DEFAULT_CUSTOMER); setResult(null); }}>Reset</button>
          </form>
        }>
        <Async state={options}>
          {(opts) => <CustomerForm customer={customer} options={opts} onChange={setCustomer} onSubmit={predict} busy={busy} />}
        </Async>
      </Card>

      {error && <ErrorState message={error} />}
      {result ? <PredictionResult result={result} />
        : !error && <Empty text="Submit the form to see the churn probability, the reasons behind it and suggested actions." />}
    </div>
  );
}
