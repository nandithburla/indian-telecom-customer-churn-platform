// Prediction explanation for customers in the customer base:
// pick a customer from the list (highest revenue at risk first) and see
// GET /api/explain/{id}: probability, SHAP reasons and retention actions.
import { useState } from "react";
import { api } from "../api/client.js";
import PredictionResult from "../components/PredictionResult.jsx";
import { Async, Card, ErrorState, Loading, RiskBadge } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { pct, rupees } from "../utils/format.js";

export default function ExplainPage() {
  const [risk, setRisk] = useState("High");
  const [page, setPage] = useState(0);
  const list = useApi(() => api.customers({ risk, limit: 12, offset: page * 12 }), [risk, page]);
  const [selected, setSelected] = useState(null);
  const [state, setState] = useState({ loading: false, error: "", data: null });

  async function explain(id) {
    setSelected(id);
    setState({ loading: true, error: "", data: null });
    try {
      setState({ loading: false, error: "", data: await api.explain(id) });
    } catch (e) {
      setState({ loading: false, error: e.message, data: null });
    }
  }

  return (
    <div className="page">
      <Card title="Customers to explain" subtitle="Sorted by revenue at risk"
        actions={
          <select aria-label="Risk filter" value={risk} onChange={(e) => { setRisk(e.target.value); setPage(0); }}>
            <option value="High">High risk</option><option value="Medium">Medium risk</option>
            <option value="Low">Low risk</option><option value="">All</option>
          </select>
        }>
        <Async state={list}>
          {(data) => (
            <>
              <table className="table clickable">
                <thead><tr><th>Customer</th><th>Operator</th><th>Circle</th><th>Segment</th><th>Probability</th><th>Risk</th><th>Revenue at risk</th></tr></thead>
                <tbody>
                  {data.customers.map((c) => (
                    <tr key={c.customer_id} onClick={() => explain(c.customer_id)}
                      className={selected === c.customer_id ? "selected" : ""}>
                      <td><button className="link" onClick={(e) => { e.stopPropagation(); explain(c.customer_id); }}>{c.customer_id}</button></td>
                      <td>{c.operator}</td><td>{c.circle}</td><td>{c.segment}</td><td>{pct(c.churn_probability)}</td>
                      <td><RiskBadge level={c.risk_level} /></td><td>{rupees(c.revenue_at_risk)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="pager">
                <button className="btn btn-small" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
                <span className="muted small">{data.offset + 1}–{data.offset + data.customers.length} of {data.total}</span>
                <button className="btn btn-small" disabled={data.offset + data.limit >= data.total} onClick={() => setPage(page + 1)}>Next</button>
              </div>
            </>
          )}
        </Async>
      </Card>

      {state.loading && <Loading text="Explaining prediction…" />}
      {state.error && <ErrorState message={state.error} />}
      {state.data && <PredictionResult result={state.data} actualOutcome={state.data.actual_outcome} />}
    </div>
  );
}
