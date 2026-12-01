// Score many customers: download a sample file (or use your own), upload it, see a plain
// summary and the scored rows, and download the results. Uses POST /api/predict/bulk.
// The backend validates columns, values and file size.
import { useState } from "react";
import { api } from "../api/client.js";
import { RiskDonut } from "../components/charts.jsx";
import { Card, Empty, ErrorState, Info, Insight, Kpi, Loading, PageIntro, RiskBadge } from "../components/ui.jsx";
import { featureLabel } from "../utils/glossary.js";
import { num, pct, rupees, toCsv } from "../utils/format.js";

const PREVIEW_ROWS = 100;

// Files in frontend/public/samples (200 simulated customers each).
const SAMPLES = [
  { file: "/samples/sample-customers.csv", title: "Normal month", text: "200 typical customers." },
  { file: "/samples/sample-customers-after-price-increase.csv", title: "After a price increase", text: "200 customers after a simulated tariff hike: watch the risk go up." },
];

// "usage_change_pct; days_since_last_recharge" -> "Change in usage, Days since last recharge"
const friendlyFactors = (text) => String(text || "").split(/[;,|]\s*/).filter(Boolean).map(featureLabel).join(", ");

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
  const s = data?.summary;
  return (
    <div className="page">
      <PageIntro icon="💡" steps={["Download a sample file (or use your own)", "Upload it", "Read the summary and download the results"]}>
        Useful when the retention team wants a risk list for a whole region or campaign. The file must have the same 23
        columns as the sample files; the customer ID column is optional.
      </PageIntro>

      <div className="grid-2">
        <Card title="1. Get a file" info="csv" subtitle="Sample files with simulated customers, ready to upload.">
          <div className="sample-list">
            {SAMPLES.map((x) => (
              <a key={x.file} className="sample" href={x.file} download>
                <span aria-hidden="true">⬇️</span>
                <div><strong>{x.title}</strong><span>{x.text}</span></div>
              </a>
            ))}
          </div>
        </Card>
        <Card title="2. Upload and score" subtitle="CSV file, up to 10 MB or 25,000 customers.">
          <form className="upload-form" onSubmit={upload}>
            <label className="file-drop">
              <input type="file" accept=".csv,text/csv" aria-label="CSV file" onChange={(e) => setFile(e.target.files[0] || null)} />
              <span>{file ? `📄 ${file.name}` : "Click to choose a CSV file"}</span>
            </label>
            <button className="btn btn-primary" type="submit" disabled={!file || state.loading}>
              {state.loading ? "Scoring…" : "Predict churn"}
            </button>
          </form>
          <p className="muted small">Uploaded customers are only held in memory to compute the result and the live
            data-change check; nothing is stored.</p>
        </Card>
      </div>

      {state.loading && <Loading text="Scoring customers…" />}
      {state.error && <ErrorState message={state.error} />}
      {!data && !state.loading && !state.error && <Empty text="Upload a CSV file to see the results here." icon="📁" />}

      {data && (
        <>
          <h2 className="result-title">3. Results</h2>
          <div className="kpi-row">
            <Kpi icon="👥" label="Customers scored" value={num(s.rows)} />
            <Kpi icon="⚠️" label="Flagged as likely to leave" value={num(s.predicted_churners)} hint={pct(s.predicted_churners / s.rows)} info="threshold" />
            <Kpi icon="🔴" label="High risk" value={num(s.risk_distribution.High)} tone="danger" info="riskLevel" />
            <Kpi icon="💰" label="Revenue at risk" value={rupees(s.revenue_at_risk_total)} tone="warning" info="revenueAtRisk" />
            <Kpi icon="📈" label="Average chance of leaving" value={pct(s.avg_churn_probability)} info="probability" />
          </div>
          <div className="grid-2">
            <Card title="Risk levels in this file">
              <Insight>{num(s.risk_distribution.High)} of {num(s.rows)} customers ({pct(s.risk_distribution.High / s.rows)}) are high
                risk and should be contacted first.</Insight>
              <RiskDonut distribution={s.risk_distribution} />
            </Card>
            <Card title="Download the full results" subtitle="One row per customer, ready to open in Excel.">
              <p>Includes each customer's chance of leaving, risk level, customer group, revenue at risk, the top reasons and the
                first suggested action.</p>
              <button className="btn btn-primary" onClick={download}>Download results (CSV)</button>
            </Card>
          </div>
          <Card title={`Customers (first ${Math.min(PREVIEW_ROWS, data.rows.length)} of ${num(data.rows.length)})`}>
            <div className="table-scroll">
              <table className="table compact">
                <thead><tr><th>Customer</th><th>Chance of leaving</th><th>Risk</th><th>Customer group</th><th>Revenue at risk</th>
                  <th>Main reasons</th><th>Suggested action</th></tr></thead>
                <tbody>
                  {data.rows.slice(0, PREVIEW_ROWS).map((r) => (
                    <tr key={r.customer_id}><td>{r.customer_id}</td><td>{pct(r.churn_probability)}</td><td><RiskBadge level={r.risk_level} /></td>
                      <td>{r.segment}</td><td>{rupees(r.revenue_at_risk)}</td><td className="small">{friendlyFactors(r.top_risk_factors)}</td>
                      <td className="small">{r.recommended_action}</td></tr>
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
