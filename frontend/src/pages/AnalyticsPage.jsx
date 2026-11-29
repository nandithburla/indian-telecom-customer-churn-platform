// Customer analytics: operators and circles, segments, behaviour, revenue at risk
// and the tariff-hike scenario. Each tab loads its own /api/analytics/* endpoint.
import { useState } from "react";
import { api } from "../api/client.js";
import { BarSeries, BucketChart } from "../components/charts.jsx";
import { Async, Card, RiskBadge, Tabs } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { label, num, pct, rupees } from "../utils/format.js";

const TABS = [
  { id: "geo", label: "Operators & circles" }, { id: "segments", label: "Segments" },
  { id: "behaviour", label: "Recharge, usage & network" }, { id: "revenue", label: "Revenue at risk" },
  { id: "tariff", label: "Tariff-hike impact" },
];

function GroupTable({ rows, keyName }) {
  return (
    <table className="table compact">
      <thead><tr><th>{label(keyName)}</th><th>Customers</th><th>Churn rate</th><th>Avg probability</th><th>High risk</th><th>Revenue at risk</th></tr></thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r[keyName]}><td>{r[keyName]}</td><td>{num(r.customers)}</td><td>{pct(r.churn_rate)}</td>
            <td>{pct(r.avg_churn_probability)}</td><td>{num(r.high_risk_customers)}</td><td>{rupees(r.revenue_at_risk)}</td></tr>
        ))}
      </tbody>
    </table>
  );
}

function GeoTab() {
  const state = useApi(api.circles);
  return (
    <Async state={state}>
      {(d) => (
        <>
          <Card title="Circle-wise churn rate" subtitle="Sorted from highest to lowest churn rate">
            <BarSeries data={d.circles} x="circle" y="churn_rate" valueType="pct" height={320} />
          </Card>
          <div className="grid-2">
            <Card title="State-wise churn" subtitle="Circles grouped into states (some circles are cities or split states)">
              <GroupTable rows={d.states} keyName="state" />
            </Card>
            <Card title="Circle details"><GroupTable rows={d.circles} keyName="circle" /></Card>
          </div>
        </>
      )}
    </Async>
  );
}

function SegmentsTab() {
  const state = useApi(api.segments);
  return (
    <Async state={state}>
      {(d) => (
        <>
          <Card title="Customer segments (K-Means)"
            subtitle={`k = ${d.chosen_k} chosen by silhouette score (${Object.entries(d.silhouette_by_k).map(([k, s]) => `k${k}: ${s}`).join(", ")}). Scores near 0.15–0.2 mean the groups overlap; they describe tendencies, not hard boundaries.`}>
            <BarSeries data={d.profiles} x="segment" y="churn_rate" valueType="pct" height={240} />
          </Card>
          <Card title="Segment profiles">
            <table className="table compact">
              <thead><tr><th>Segment</th><th>Customers</th><th>Churn rate</th><th>Avg ARPU</th><th>Data (GB)</th><th>Call min</th><th>Network issues</th><th>Activity</th><th>Tenure (m)</th></tr></thead>
              <tbody>
                {d.profiles.map((p) => (
                  <tr key={p.segment}><td>{p.segment}</td><td>{num(p.customers)} ({pct(p.share)})</td><td>{pct(p.churn_rate)}</td>
                    <td>₹{num(p.avg_arpu)}</td><td>{num(p.avg_data_gb, 1)}</td><td>{num(p.avg_call_minutes)}</td>
                    <td>{p.avg_network_issue_score}</td><td>{pct(p.avg_activity_ratio, 0)}</td><td>{p.avg_tenure_months}</td></tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </Async>
  );
}

function BehaviourTab() {
  const state = useApi(api.behaviour);
  const panels = (group) => Object.entries(group).map(([feature, buckets]) => (
    <Card key={feature} title={label(feature)} subtitle="Actual churn rate per range"><BucketChart buckets={buckets} /></Card>
  ));
  return (
    <Async state={state}>
      {(d) => (
        <>
          <h3 className="section-title">Recharge behaviour</h3><div className="grid-3">{panels(d.recharge)}</div>
          <h3 className="section-title">Usage trends</h3><div className="grid-3">{panels(d.usage)}</div>
          <h3 className="section-title">Network quality</h3><div className="grid-3">{panels(d.network)}</div>
          <h3 className="section-title">Complaints and customer care</h3><div className="grid-3">{panels(d.complaints)}</div>
          <Card title="Plan types"><GroupTable rows={d.plan_types} keyName="plan_type" /></Card>
        </>
      )}
    </Async>
  );
}

function RevenueTab() {
  const state = useApi(api.revenueRisk);
  return (
    <Async state={state}>
      {(d) => (
        <>
          <Card title={`Total revenue at risk: ${rupees(d.total)}`} subtitle={`${d.formula} (${d.horizon_months} months). ${d.note}`}>
            <div className="grid-2">
              <BarSeries data={Object.entries(d.by_risk_level).map(([risk, value]) => ({ risk, value }))} x="risk" y="value" valueType="rupees" />
              <BarSeries data={d.by_segment} x="segment" y="revenue_at_risk" valueType="rupees" />
            </div>
          </Card>
          <Card title="Top customers by revenue at risk" subtitle="Candidates for priority retention review">
            <table className="table compact">
              <thead><tr><th>Customer</th><th>Operator</th><th>Circle</th><th>Segment</th><th>ARPU</th><th>Probability</th><th>Risk</th><th>Revenue at risk</th></tr></thead>
              <tbody>
                {d.top_customers.map((c) => (
                  <tr key={c.customer_id}><td>{c.customer_id}</td><td>{c.operator}</td><td>{c.circle}</td><td>{c.segment}</td>
                    <td>₹{num(c.arpu)}</td><td>{pct(c.churn_probability)}</td><td><RiskBadge level={c.risk_level} /></td><td>{rupees(c.revenue_at_risk)}</td></tr>
                ))}
              </tbody>
            </table>
          </Card>
          <Card title="By operator"><GroupTable rows={d.by_operator} keyName="operator" /></Card>
        </>
      )}
    </Async>
  );
}

function TariffTab() {
  const state = useApi(api.tariffImpact);
  return (
    <Async state={state}>
      {(d) => {
        const rows = [["Customers", "customers", num], ["Actual churn rate", "churn_rate", pct],
          ["Avg recharge amount", "avg_recharge_amount", (v) => `₹${num(v)}`], ["Avg ARPU", "avg_arpu", (v) => `₹${num(v)}`],
          ["Avg days since last recharge", "avg_days_since_last_recharge", (v) => num(v, 1)],
          ["Avg tariff exposure", "avg_tariff_exposure_pct", (v) => `${num(v, 1)}%`],
          ["Avg predicted probability", "avg_predicted_probability", pct], ["High-risk share", "high_risk_share", pct]];
        return (
          <>
            <Card title="Normal period vs simulated tariff hike" subtitle={d.note}>
              <table className="table compact">
                <thead><tr><th>Measure</th><th>Normal period</th><th>Tariff hike</th></tr></thead>
                <tbody>{rows.map(([text, key, f]) => <tr key={key}><td>{text}</td><td>{f(d.baseline[key])}</td><td>{f(d.tariff_hike[key])}</td></tr>)}</tbody>
              </table>
            </Card>
            <Card title={`Data drift: ${d.drift.overall_status} (max PSI ${d.drift.max_psi})`}
              subtitle="PSI < 0.10 stable · 0.10–0.25 moderate · > 0.25 significant. Drift shows changed inputs, not lower accuracy.">
              <BarSeries data={d.top_drifted_features.map((f) => ({ feature: label(f.feature), psi: f.psi }))} x="feature" y="psi" height={300} color="#d98a00" valueType="score" />
            </Card>
          </>
        );
      }}
    </Async>
  );
}

export default function AnalyticsPage() {
  const [tab, setTab] = useState("geo");
  return (
    <div className="page">
      <Tabs tabs={TABS} active={tab} onChange={setTab} />
      {tab === "geo" && <GeoTab />}
      {tab === "segments" && <SegmentsTab />}
      {tab === "behaviour" && <BehaviourTab />}
      {tab === "revenue" && <RevenueTab />}
      {tab === "tariff" && <TariffTab />}
    </div>
  );
}
