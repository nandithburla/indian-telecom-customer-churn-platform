// Explain existing customers: pick a customer from the customer base (highest revenue at risk
// first) and see GET /api/explain/{id}: chance of leaving, reasons (SHAP), actions, and what
// really happened to that (simulated) customer.
import { useRef, useState } from "react";
import { api } from "../api/client.js";
import PredictionResult from "../components/PredictionResult.jsx";
import { Async, Card, ErrorState, Info, Loading, PageIntro, RiskBadge } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { pct, rupees } from "../utils/format.js";

const FILTERS = [["High", "High risk"], ["Medium", "Medium risk"], ["Low", "Low risk"], ["", "All customers"]];

export default function ExplainPage() {
  const [risk, setRisk] = useState("High");
  const [page, setPage] = useState(0);
  const list = useApi(() => api.customers({ risk, limit: 10, offset: page * 10 }), [risk, page]);
  const [selected, setSelected] = useState(null);
  const [state, setState] = useState({ loading: false, error: "", data: null });
  const resultRef = useRef(null);

  async function explain(id) {
    setSelected(id);
    setState({ loading: true, error: "", data: null });
    setTimeout(() => resultRef.current?.scrollIntoView?.({ behavior: "smooth", block: "start" }), 50);
    try {
      setState({ loading: false, error: "", data: await api.explain(id) });
    } catch (e) {
      setState({ loading: false, error: e.message, data: null });
    }
  }

  return (
    <div className="page">
      <PageIntro steps={["Choose a risk level", "Click a customer", "Read the reasons and suggested actions"]}>
        These are customers from the (simulated) customer base, sorted so the ones with the most money at risk come first.
        Because their real outcome is known, you can also check whether the model was right.
      </PageIntro>

      <Card title="Customers" subtitle="Click any row to explain that customer."
        actions={
          <div className="segmented" role="group" aria-label="Risk filter">
            {FILTERS.map(([value, text]) => (
              <button key={text} type="button" className={risk === value ? "active" : ""}
                onClick={() => { setRisk(value); setPage(0); }}>{value && <span className={`dot dot-${value.toLowerCase()}`} />}{text}</button>
            ))}
          </div>
        }>
        <Async state={list}>
          {(data) => (
            <>
              <div className="table-scroll">
                <table className="table clickable">
                  <thead><tr><th>Customer</th><th>Operator</th><th>Region</th><th>Customer group <Info term="segment" /></th>
                    <th>Chance of leaving</th><th>Risk</th><th>Revenue at risk <Info term="revenueAtRisk" /></th><th /></tr></thead>
                  <tbody>
                    {data.customers.map((c) => (
                      <tr key={c.customer_id} onClick={() => explain(c.customer_id)}
                        className={selected === c.customer_id ? "selected" : ""}>
                        <td><button className="link" onClick={(e) => { e.stopPropagation(); explain(c.customer_id); }}>{c.customer_id}</button></td>
                        <td>{c.operator}</td><td>{c.circle}</td><td>{c.segment}</td>
                        <td><div className="mini-bar"><span style={{ width: pct(c.churn_probability) }} /></div>{pct(c.churn_probability)}</td>
                        <td><RiskBadge level={c.risk_level} /></td><td>{rupees(c.revenue_at_risk)}</td>
                        <td className="row-action">Explain →</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="pager">
                <button className="btn btn-small" disabled={page === 0} onClick={() => setPage(page - 1)}>← Previous</button>
                <span className="muted small">Showing {data.offset + 1}–{data.offset + data.customers.length} of {data.total.toLocaleString("en-IN")}</span>
                <button className="btn btn-small" disabled={data.offset + data.limit >= data.total} onClick={() => setPage(page + 1)}>Next →</button>
              </div>
            </>
          )}
        </Async>
      </Card>

      <div ref={resultRef} className="scroll-anchor">
        {state.loading && <Loading text="Explaining prediction…" />}
        {state.error && <ErrorState message={state.error} />}
        {state.data && (
          <>
            <h2 className="result-title">Customer {selected}</h2>
            <PredictionResult result={state.data} actualOutcome={state.data.actual_outcome} />
          </>
        )}
      </div>
    </div>
  );
}
