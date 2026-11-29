// Executive dashboard: headline KPIs, risk distribution and operator comparison.
// All numbers come from GET /api/analytics/overview (computed by the backend).
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import { BarSeries, RiskDonut } from "../components/charts.jsx";
import { Async, Card, Kpi } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { label, num, pct, rupees } from "../utils/format.js";

export default function DashboardPage() {
  const overview = useApi(api.overview);

  return (
    <Async state={overview}>
      {(o) => (
        <div className="page">
          <div className="kpi-row">
            <Kpi label="Total customers" value={num(o.total_customers)} hint="simulated customer base" />
            <Kpi label="Churned customers" value={num(o.churned_customers)} hint={`churn rate ${pct(o.churn_rate)}`} />
            <Kpi label="Predicted churners" value={num(o.predicted_churners)} hint="above decision threshold" />
            <Kpi label="High-risk customers" value={num(o.high_risk_customers)} tone="danger"
              hint={`${pct(o.high_risk_customers / o.total_customers)} of base`} />
            <Kpi label="Revenue at risk" value={rupees(o.revenue_at_risk_total)} tone="warning" hint="12-month expected exposure" />
            <Kpi label="Model version" value={o.model_version} hint={<Link to="/model">model insights →</Link>} />
          </div>

          <div className="grid-2">
            <Card title="Risk distribution" subtitle="Customers per risk level (thresholds chosen on validation data)">
              <RiskDonut distribution={o.risk_distribution} />
            </Card>
            <Card title="Churn probability distribution" subtitle="Number of customers per predicted probability range">
              <BarSeries data={o.probability_histogram} x="range" y="customers" />
            </Card>
          </div>

          <Card title="Operator comparison" subtitle="Actual churn rate vs average predicted probability">
            <BarSeries data={o.operators} x="operator" y="churn_rate" y2="avg_churn_probability" valueType="pct" />
            <table className="table compact">
              <thead><tr><th>Operator</th><th>Customers</th><th>Churn rate</th><th>High risk</th><th>Revenue at risk</th><th>Avg ARPU</th></tr></thead>
              <tbody>
                {o.operators.map((r) => (
                  <tr key={r.operator}><td>{r.operator}</td><td>{num(r.customers)}</td><td>{pct(r.churn_rate)}</td>
                    <td>{num(r.high_risk_customers)}</td><td>{rupees(r.revenue_at_risk)}</td><td>₹{num(r.avg_arpu)}</td></tr>
                ))}
              </tbody>
            </table>
          </Card>

          <Card title="Activity status" subtitle="Partial inactivity is kept separate from confirmed churn">
            <div className="chip-row">
              {Object.entries(o.activity_status).map(([k, v]) => (
                <span className="chip" key={k}><strong>{num(v)}</strong> {label(k)}</span>
              ))}
            </div>
            <p className="muted small">Data is simulated for demonstration. Operator differences come from random simulation
              effects and say nothing about real operators.</p>
          </Card>
        </div>
      )}
    </Async>
  );
}
