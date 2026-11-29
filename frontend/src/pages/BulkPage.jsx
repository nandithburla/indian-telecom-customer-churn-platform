// Bulk prediction: upload a CSV, see a summary and the scored rows, download the results.
// Uses POST /api/predict/bulk. The backend validates columns, values and file size.
import { useState } from "react";
import { api } from "../api/client.js";
import { RiskDonut } from "../components/charts.jsx";
import { Card, Empty, ErrorState, Kpi, Loading, RiskBadge } from "../components/ui.jsx";
import { num, pct, rupees, toCsv } from "../utils/format.js";

const PREVIEW_ROWS = 100;

export default function BulkPage() {
  const [file, setFile] = useState(null);
  const [state, setState] = useState({ loading: false, error: "", data: null });

  async function upload(e) {
    e.preventDefault();
    if (!file) return;
    setState({ loading: true, error: "", data: null });
    try {
      setState({ loading: false, error: "", data: await api.predictBulk(file) });
    } catch (err) {
      setState({ loading: false, error: err.message, data: null });
    }
  }

  // Builds the CSV in the browser from the returned rows and starts a download.
  function download() {
    const blob = new Blob([toCsv(state.data.rows)], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const link = Object.assign(document.createElement("a"), { href: url, download: "churn_predictions.csv" });
    link.click();
    URL.revokeObjectURL(url);
  }

  const data = state.data;
  return (
    <div className="page">
      <Card title="Upload customers (CSV)"
        subtitle="Columns: customer_id (optional) and all model input columns, the same as the generated dataset. Max 10 MB / 25,000 rows.">
        <form className="inline-form" onSubmit={upload}>
          <input type="file" accept=".csv,text/csv" aria-label="CSV file" onChange={(e) => setFile(e.target.files[0] || null)} />
          <button className="btn btn-primary" type="submit" disabled={!file || state.loading}>
            {state.loading ? "Scoring…" : "Predict churn"}
          </button>
        </form>
        <p className="muted small">Tip: <code>python -m ml.data_generation.generate_dataset --scenario tariff_hike</code> creates
          a test file. Uploaded customers also feed the live drift monitor.</p>
      </Card>

      {state.loading && <Loading text="Scoring customers…" />}
      {state.error && <ErrorState message={state.error} />}
      {!data && !state.loading && !state.error && <Empty text="Upload a CSV file to score many customers at once." />}

      {data && (
        <>
          <div className="kpi-row">
            <Kpi label="Customers scored" value={num(data.summary.rows)} />
            <Kpi label="Predicted churners" value={num(data.summary.predicted_churners)} />
            <Kpi label="High risk" value={num(data.summary.risk_distribution.High)} tone="danger" />
            <Kpi label="Revenue at risk" value={rupees(data.summary.revenue_at_risk_total)} tone="warning" />
            <Kpi label="Avg probability" value={pct(data.summary.avg_churn_probability)} />
          </div>
          <div className="grid-2">
            <Card title="Risk distribution"><RiskDonut distribution={data.summary.risk_distribution} /></Card>
            <Card title="Download" subtitle={`Model ${data.model_version}`}>
              <p>Results include probability, risk level, segment, revenue at risk, top risk factors and the first recommended action for every customer.</p>
              <button className="btn btn-primary" onClick={download}>Download results (CSV)</button>
            </Card>
          </div>
          <Card title={`Results (first ${Math.min(PREVIEW_ROWS, data.rows.length)} of ${num(data.rows.length)})`}>
            <div className="table-scroll">
              <table className="table compact">
                <thead><tr><th>Customer</th><th>Probability</th><th>Risk</th><th>Segment</th><th>Revenue at risk</th><th>Top risk factors</th><th>Recommended action</th></tr></thead>
                <tbody>
                  {data.rows.slice(0, PREVIEW_ROWS).map((r) => (
                    <tr key={r.customer_id}><td>{r.customer_id}</td><td>{pct(r.churn_probability)}</td><td><RiskBadge level={r.risk_level} /></td>
                      <td>{r.segment}</td><td>{rupees(r.revenue_at_risk)}</td><td className="small">{r.top_risk_factors}</td><td className="small">{r.recommended_action}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
