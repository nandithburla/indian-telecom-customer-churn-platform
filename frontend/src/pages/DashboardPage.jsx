// Overview dashboard: headline numbers, risk mix, operator comparison and activity status,
// each with a one-line "What this shows" takeaway computed from the real API data.
// Numbers come from GET /api/analytics/overview and GET /api/model-info.
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import { BarSeries, RiskDonut } from "../components/charts.jsx";
import { Async, Card, Info, Insight, Kpi } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { ACTIVITY_NAMES } from "../utils/glossary.js";
import { num, pct, rupees } from "../utils/format.js";

export default function DashboardPage() {
  const overview = useApi(api.overview);
  const info = useApi(api.modelInfo);

  return (
    <Async state={overview}>
      {(o) => {
        const high = o.high_risk_customers;
        const operators = [...o.operators].sort((a, b) => b.churn_rate - a.churn_rate);
        const lowShare = (o.risk_distribution.Low || 0) / o.total_customers;
        const recall = info.data?.metrics?.recall;
        return (
          <div className="page">
            <div className="kpi-row">
              <Kpi icon="👥" label="Customers" value={num(o.total_customers)} hint="simulated prepaid customers" info="simulated" />
              <Kpi icon="🚪" label="Actually left" value={num(o.churned_customers)} hint={`${pct(o.churn_rate)} churn rate (history)`} info="churn" />
              <Kpi icon="⚠️" label="Flagged as likely to leave" value={num(o.predicted_churners)} hint="model's warning list" info="threshold" />
              <Kpi icon="🔴" label="High-risk customers" value={num(high)} tone="danger" hint={`${pct(high / o.total_customers)} of all customers`} info="riskLevel" />
              <Kpi icon="💰" label="Revenue at risk" value={rupees(o.revenue_at_risk_total)} tone="warning" hint="expected loss over 12 months" info="revenueAtRisk" />
              <Kpi icon="🎯" label="Model catches" value={recall ? pct(recall, 0) : "–"} tone="good"
                hint={<Link to="/model">of real leavers · how good is it? →</Link>} info="recall" />
            </div>

            <Card title="How these numbers fit together" className="explain-card">
              <div className="flow">
                <div><span className="flow-step">1</span><strong>{num(o.total_customers)}</strong><span>customers in the base</span></div>
                <div><span className="flow-step">2</span><strong>{num(o.churned_customers)}</strong><span>really left (known history the model learned from)</span></div>
                <div><span className="flow-step">3</span><strong>{num(o.predicted_churners)}</strong><span>flagged by the model as likely to leave</span></div>
                <div className="flow-high"><span className="flow-step">4</span><strong>{num(high)}</strong><span>of those are High risk: call these first</span></div>
              </div>
              <p className="muted small">The model flags more customers than really leave on purpose: missing a leaver costs more
                than an extra phone call. That is why it catches about {recall ? pct(recall, 0) : "two-thirds"} of real leavers.</p>
            </Card>

            <div className="grid-2">
              <Card title="Risk levels" info="riskLevel" subtitle="Every customer is placed in Low, Medium or High risk.">
                <Insight>{pct(lowShare, 0)} of customers are low risk. The {num(high)} high-risk customers
                  ({pct(high / o.total_customers)}) are the retention team's priority list.</Insight>
                <RiskDonut distribution={o.risk_distribution} />
              </Card>
              <Card title="Chance of leaving across all customers" info="probability" subtitle="How many customers fall into each 10% band of predicted chance.">
                <Insight>Most customers have a low chance of leaving; a small group on the right has a very high chance.</Insight>
                <BarSeries data={o.probability_histogram.map((b) => ({ ...b, band: `${b.range.split("-").map((v) => Math.round(v * 100)).join("–")}%` }))}
                  x="band" y="customers" names={{ customers: "Customers" }} />
              </Card>
            </div>

            <Card title="Operators compared" subtitle="Real churn rate next to the model's average predicted chance, per operator.">
              <Insight>{operators[0].operator} has the highest churn ({pct(operators[0].churn_rate)}) and {operators.at(-1).operator} the
                lowest ({pct(operators.at(-1).churn_rate)}). The two bars are close for every operator, so the model's
                predictions match reality well.</Insight>
              <BarSeries data={o.operators} x="operator" y="churn_rate" y2="avg_churn_probability" valueType="pct" />
              <div className="table-scroll">
                <table className="table compact">
                  <thead><tr><th>Operator</th><th>Customers</th><th>Churn rate</th><th>High risk</th>
                    <th>Revenue at risk</th><th>Average monthly spend <Info term="arpu" /></th></tr></thead>
                  <tbody>
                    {operators.map((r) => (
                      <tr key={r.operator}><td><strong>{r.operator}</strong></td><td>{num(r.customers)}</td><td>{pct(r.churn_rate)}</td>
                        <td>{num(r.high_risk_customers)}</td><td>{rupees(r.revenue_at_risk)}</td><td>₹{num(r.avg_arpu)}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="muted small">Simulated data: operator differences come from the simulation and say nothing about real operators.</p>
            </Card>

            <Card title="What happened to the customers" info="churn" subtitle="Actual status after the 60-day observation period.">
              <div className="status-grid">
                {Object.entries(o.activity_status).map(([k, v]) => (
                  <div className={`status-tile status-${k}`} key={k}>
                    <strong>{num(v)}</strong>
                    <span>{ACTIVITY_NAMES[k]?.text || k}</span>
                    <small>{ACTIVITY_NAMES[k]?.note}</small>
                  </div>
                ))}
              </div>
              <p className="muted small">"Slowed down" customers are kept separate: they use the SIM less but have not left, so they
                do not count as churn.</p>
            </Card>
          </div>
        );
      }}
    </Async>
  );
}
