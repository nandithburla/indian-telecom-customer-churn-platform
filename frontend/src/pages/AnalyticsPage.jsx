// Customer insights: regions, customer groups, behaviour patterns, money at risk and the
// price-increase scenario. Each tab loads its own /api/analytics/* endpoint and starts with
// a plain "What this shows" sentence computed from the real numbers.
import { useState } from "react";
import { api } from "../api/client.js";
import { AMBER, BarSeries, BucketChart } from "../components/charts.jsx";
import { Async, Card, Collapsible, Info, Insight, PageIntro, RiskBadge, Tabs } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { PLAN_TYPE_NAMES, featureLabel } from "../utils/glossary.js";
import { RISK_COLORS, num, pct, rupees } from "../utils/format.js";

const TABS = [
  { id: "geo", icon: "🗺️", label: "Regions" },
  { id: "segments", icon: "👥", label: "Customer groups" },
  { id: "behaviour", icon: "📉", label: "Warning signs" },
  { id: "revenue", icon: "💰", label: "Money at risk" },
  { id: "tariff", icon: "📈", label: "Price-increase scenario" },
];

// Plain description of each K-Means group (names come from the backend).
const SEGMENT_NOTES = {
  "Regular customers": "Lower spend and data use: the largest and most price-sensitive group.",
  "Heavy data users": "Use a lot of mobile internet; medium spend.",
  "High-value customers": "Highest monthly spend; the most valuable to keep.",
  "Network-problem customers": "Experience more call drops, weak signal or slow data.",
  "Low-engagement customers": "Use the SIM on fewer days.",
  "Frequent rechargers": "Recharge more often than others.",
  "Voice-focused customers": "Mostly make calls.",
  "New customers": "Joined recently.",
};

function GroupTable({ rows, keyName, title }) {
  return (
    <div className="table-scroll">
      <table className="table compact">
        <thead><tr><th>{title}</th><th>Customers</th><th>Churn rate</th><th>Average predicted chance</th><th>High risk</th><th>Revenue at risk</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r[keyName]}><td><strong>{keyName === "plan_type" ? PLAN_TYPE_NAMES[r[keyName]] || r[keyName] : r[keyName]}</strong></td>
              <td>{num(r.customers)}</td><td>{pct(r.churn_rate)}</td>
              <td>{pct(r.avg_churn_probability)}</td><td>{num(r.high_risk_customers)}</td><td>{rupees(r.revenue_at_risk)}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function GeoTab() {
  const state = useApi(api.circles);
  return (
    <Async state={state}>
      {(d) => {
        const sorted = [...d.circles].sort((a, b) => b.churn_rate - a.churn_rate);
        const top = sorted[0], bottom = sorted.at(-1);
        return (
          <>
            <Card title="Churn rate by telecom circle" info="circle" subtitle="Share of customers who left, per region, highest first.">
              <Insight>{top.circle} has the highest churn ({pct(top.churn_rate)}) and {bottom.circle} the lowest ({pct(bottom.churn_rate)}).
                Regions at the top need the most attention from the retention team.</Insight>
              <BarSeries data={sorted} x="circle" y="churn_rate" valueType="pct" height={330}
                colorBy={(r) => (r.churn_rate >= top.churn_rate - 0.01 ? RISK_COLORS.High : undefined)} />
              <p className="muted small">Regions are simulated: differences come from random network-quality effects, not real operator performance.</p>
            </Card>
            <Collapsible title="Table: churn by state" subtitle="(circles grouped into states)">
              <GroupTable rows={d.states} keyName="state" title="State" />
            </Collapsible>
          </>
        );
      }}
    </Async>
  );
}

function SegmentsTab() {
  const state = useApi(api.segments);
  return (
    <Async state={state}>
      {(d) => {
        const worst = [...d.profiles].sort((a, b) => b.churn_rate - a.churn_rate)[0];
        return (
          <>
            <Card title="Customer groups found automatically" info="kmeans"
              subtitle="K-Means (automatic customer grouping) put customers with similar spending, usage and activity together.">
              <Insight>{worst.segment} leave most often ({pct(worst.churn_rate)}). The groups overlap
                (silhouette score {d.silhouette_by_k[d.chosen_k]} <Info term="silhouette" />), so they describe tendencies,
                not strict boxes.</Insight>
              <div className="segment-cards">
                {d.profiles.map((p) => (
                  <div className="segment-card" key={p.segment}>
                    <h3>{p.segment}</h3>
                    <p className="muted small">{SEGMENT_NOTES[p.segment] || ""}</p>
                    <dl>
                      <div><dt>Customers</dt><dd>{num(p.customers)} ({pct(p.share, 0)})</dd></div>
                      <div><dt>Churn rate</dt><dd className={p.segment === worst.segment ? "bad" : ""}>{pct(p.churn_rate)}</dd></div>
                      <div><dt>Monthly spend</dt><dd>₹{num(p.avg_arpu)}</dd></div>
                      <div><dt>Data per month</dt><dd>{num(p.avg_data_gb, 1)} GB</dd></div>
                      <div><dt>Call minutes</dt><dd>{num(p.avg_call_minutes)}</dd></div>
                      <div><dt>Active days</dt><dd>{pct(p.avg_activity_ratio, 0)}</dd></div>
                    </dl>
                  </div>
                ))}
              </div>
            </Card>
            <Card title="Churn rate per group">
              <BarSeries data={d.profiles} x="segment" y="churn_rate" valueType="pct" height={240} />
            </Card>
            <p className="muted small">The number of groups ({d.chosen_k}) was chosen automatically by trying 3 to 6 groups and keeping
              the best-separated result ({Object.entries(d.silhouette_by_k).map(([k, s]) => `${k} groups: ${s}`).join(", ")}).</p>
          </>
        );
      }}
    </Async>
  );
}

function BehaviourTab() {
  const state = useApi(api.behaviour);
  const panels = (group) => Object.entries(group).map(([feature, buckets]) => (
    <Card key={feature} title={featureLabel(feature)} subtitle="Churn rate for each range of values">
      <BucketChart buckets={buckets} />
    </Card>
  ));
  return (
    <Async state={state}>
      {(d) => (
        <>
          <Insight>Each chart shows how the churn rate changes with one behaviour. Bars that rise to the right are
            warning signs: for example, the longer since the last recharge, the more customers leave.</Insight>
          <h3 className="section-title">💳 Recharges</h3><div className="grid-3">{panels(d.recharge)}</div>
          <h3 className="section-title">📱 Usage</h3><div className="grid-3">{panels(d.usage)}</div>
          <h3 className="section-title">📶 Network quality</h3><div className="grid-3">{panels(d.network)}</div>
          <h3 className="section-title">☎️ Complaints and customer care</h3><div className="grid-3">{panels(d.complaints)}</div>
          <Card title="By plan type"><GroupTable rows={d.plan_types} keyName="plan_type" title="Plan type" /></Card>
        </>
      )}
    </Async>
  );
}

function RevenueTab() {
  const state = useApi(api.revenueRisk);
  return (
    <Async state={state}>
      {(d) => {
        const byRisk = Object.entries(d.by_risk_level).map(([risk, value]) => ({ risk, value }));
        const highShare = (d.by_risk_level.High || 0) / d.total;
        return (
          <>
            <Card title={`Total revenue at risk: ${rupees(d.total)}`} info="revenueAtRisk"
              subtitle={`Monthly spend × ${d.horizon_months} months × chance of leaving, added up over all customers. An estimate for planning, not a guaranteed loss.`}>
              <Insight>High-risk customers are a small part of the base but carry {pct(highShare, 0)} of the money at risk,
                so keeping them pays off most.</Insight>
              <div className="grid-2">
                <div><h3 className="chart-title">By risk level</h3>
                  <BarSeries data={byRisk} x="risk" y="value" valueType="rupees" colorBy={(r) => RISK_COLORS[r.risk]} /></div>
                <div><h3 className="chart-title">By customer group</h3>
                  <BarSeries data={d.by_segment} x="segment" y="revenue_at_risk" valueType="rupees" /></div>
              </div>
            </Card>
            <Card title="Top customers by revenue at risk" subtitle="The retention team's priority call list.">
              <div className="table-scroll">
                <table className="table compact">
                  <thead><tr><th>Customer</th><th>Operator</th><th>Region</th><th>Group</th><th>Monthly spend</th><th>Chance of leaving</th><th>Risk</th><th>Revenue at risk</th></tr></thead>
                  <tbody>
                    {d.top_customers.map((c) => (
                      <tr key={c.customer_id}><td>{c.customer_id}</td><td>{c.operator}</td><td>{c.circle}</td><td>{c.segment}</td>
                        <td>₹{num(c.arpu)}</td><td>{pct(c.churn_probability)}</td><td><RiskBadge level={c.risk_level} /></td><td>{rupees(c.revenue_at_risk)}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
            <Collapsible title="Table: revenue at risk by operator">
              <GroupTable rows={d.by_operator} keyName="operator" title="Operator" />
            </Collapsible>
          </>
        );
      }}
    </Async>
  );
}

function TariffTab() {
  const state = useApi(api.tariffImpact);
  return (
    <Async state={state}>
      {(d) => {
        const b = d.baseline, t = d.tariff_hike;
        const compare = [
          ["Churn rate (actual)", pct(b.churn_rate), pct(t.churn_rate), t.churn_rate > b.churn_rate],
          ["High-risk customers", pct(b.high_risk_share), pct(t.high_risk_share), t.high_risk_share > b.high_risk_share],
          ["Average predicted chance", pct(b.avg_predicted_probability), pct(t.avg_predicted_probability), t.avg_predicted_probability > b.avg_predicted_probability],
          ["Average recharge", `₹${num(b.avg_recharge_amount)}`, `₹${num(t.avg_recharge_amount)}`, false],
          ["Days since last recharge", num(b.avg_days_since_last_recharge, 1), num(t.avg_days_since_last_recharge, 1), true],
          ["Average price increase", `${num(b.avg_tariff_exposure_pct, 1)}%`, `${num(t.avg_tariff_exposure_pct, 1)}%`, false],
        ];
        return (
          <>
            <Card title="What if operators raise prices?" info="tariffHike"
              subtitle="A simulated tariff hike (most plans 10–25% dearer) compared with a normal month.">
              <Insight tone="warning">After the price increase, churn rises from {pct(b.churn_rate)} to {pct(t.churn_rate)} and
                the share of high-risk customers from {pct(b.high_risk_share)} to {pct(t.high_risk_share)}. The model notices
                the change without being retrained.</Insight>
              <div className="compare-grid">
                {compare.map(([text, before, after, worse]) => (
                  <div className="compare" key={text}>
                    <span>{text}</span>
                    <div><small>Normal</small><strong>{before}</strong></div>
                    <span className="compare-arrow" aria-hidden="true">→</span>
                    <div><small>After hike</small><strong className={worse ? "bad" : ""}>{after}</strong></div>
                  </div>
                ))}
              </div>
            </Card>
            <Card title={`Has customer behaviour changed? ${d.drift.overall_status === "significant" ? "Yes, strongly" : d.drift.overall_status}`} info="psi"
              subtitle="PSI (data change score) per detail: below 0.10 no change, 0.10–0.25 some change, above 0.25 big change.">
              <Insight tone="warning">The biggest changes are in {d.top_drifted_features.slice(0, 3).map((f) => featureLabel(f.feature).toLowerCase()).join(", ")}.
                This is the alarm that tells the team to check the model with real outcomes. A change in data does not by itself mean the model got worse.</Insight>
              <BarSeries data={d.top_drifted_features.map((f) => ({ feature: featureLabel(f.feature), psi: f.psi }))} x="feature" y="psi"
                height={300} color={AMBER} valueType="score" />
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
      <PageIntro icon="💡">
        Patterns across all 20,000 customers. Pick a topic below; every chart starts with a one-line takeaway.
      </PageIntro>
      <Tabs tabs={TABS} active={tab} onChange={setTab} />
      {tab === "geo" && <GeoTab />}
      {tab === "segments" && <SegmentsTab />}
      {tab === "behaviour" && <BehaviourTab />}
      {tab === "revenue" && <RevenueTab />}
      {tab === "tariff" && <TariffTab />}
    </div>
  );
}
