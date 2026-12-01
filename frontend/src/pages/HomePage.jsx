// "Start here": the first page a visitor sees. Explains in plain words what the platform does,
// shows the live headline numbers, offers one-click examples, links to every page
// and lists the technical words with short meanings.
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import { useApi } from "../hooks/useApi.js";
import { GLOSSARY } from "../utils/glossary.js";
import { num, pct, rupees } from "../utils/format.js";

const STEPS = [
  { icon: "🗂️", title: "1. Customer data", text: "20,000 simulated Indian prepaid customers with 23 details each: recharges, usage, network quality, complaints." },
  { icon: "🧠", title: "2. Learn from the past", text: "18 machine-learning models are trained and compared; the best one is chosen and tested on customers it has never seen." },
  { icon: "🔮", title: "3. Predict and explain", text: "For each customer: the chance of leaving in the next 60 days, the risk level, and the reasons behind it." },
  { icon: "🤝", title: "4. Act and monitor", text: "Suggested retention actions, money at risk, and an alarm when customer behaviour starts to change." },
];

const PAGES = [
  { to: "/dashboard", icon: "📊", title: "Overview dashboard", text: "How many customers left, how many may leave, and the money at stake." },
  { to: "/predict", icon: "🔮", title: "Check one customer", text: "Type in a customer (or pick an example) and get a prediction with reasons and actions." },
  { to: "/explain", icon: "🔍", title: "Explain existing customers", text: "Browse the riskiest customers and see why each one may leave." },
  { to: "/bulk", icon: "📁", title: "Score many customers", text: "Upload a spreadsheet and score thousands of customers at once." },
  { to: "/analytics", icon: "🗺️", title: "Customer insights", text: "Regions, customer groups, behaviour patterns and a price-increase scenario." },
  { to: "/model", icon: "🧠", title: "How good is the model?", text: "How well the model performs, explained simply, with full details for experts." },
];

const STACK = ["Python", "scikit-learn", "XGBoost", "SHAP", "FastAPI", "React", "Docker", "Kubernetes", "Helm",
  "AWS EKS", "GitHub Actions", "Trivy", "Prometheus", "Grafana"];

const GLOSSARY_KEYS = ["churn", "probability", "riskLevel", "arpu", "revenueAtRisk", "segment", "shap", "psi", "drift",
  "recall", "precision", "prAuc", "rocAuc", "threshold", "qualityGate", "simulated"];

export default function HomePage() {
  const overview = useApi(api.overview);
  const o = overview.data;

  return (
    <div className="page home">
      <section className="hero">
        <div className="hero-text">
          <span className="hero-kicker">Machine learning for telecom retention</span>
          <h2>Know which customers will leave, before they do.</h2>
          <p>
            Every month, prepaid customers quietly stop recharging or switch to another operator. This platform
            predicts <strong>who is likely to leave</strong>, explains <strong>why</strong>, estimates the
            <strong> money at risk</strong> and suggests <strong>how to keep them</strong>.
          </p>
          <div className="hero-actions">
            <Link className="btn btn-primary btn-large" to="/predict?id=SIM-007178">Try a high-risk customer →</Link>
            <Link className="btn btn-light btn-large" to="/dashboard">See the overview</Link>
          </div>
        </div>
        <div className="hero-stats" aria-label="Headline numbers">
          {o ? (
            <>
              <div><strong>{num(o.total_customers)}</strong><span>customers analysed</span></div>
              <div><strong>{pct(o.churn_rate)}</strong><span>actually left (churn rate)</span></div>
              <div><strong>{num(o.high_risk_customers)}</strong><span>high-risk customers now</span></div>
              <div><strong>{rupees(o.revenue_at_risk_total)}</strong><span>revenue at risk (12 months)</span></div>
            </>
          ) : <div className="hero-loading">{overview.error ? "Live numbers unavailable." : "Loading live numbers…"}</div>}
        </div>
      </section>

      <section>
        <h2 className="section-heading">How it works</h2>
        <div className="steps">
          {STEPS.map((s) => (
            <div className="step" key={s.title}>
              <span className="step-icon" aria-hidden="true">{s.icon}</span>
              <h3>{s.title}</h3>
              <p>{s.text}</p>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2 className="section-heading">Try it in one click</h2>
        <div className="examples">
          <Link className="example example-high" to="/predict?id=SIM-007178">
            <strong>🔴 A customer about to leave</strong>
            <span>80 days without a recharge, inactive on 14 of the last 30 days, high monthly spend.</span>
          </Link>
          <Link className="example example-medium" to="/predict?example=network">
            <strong>🟠 A customer with network problems</strong>
            <span>Frequent call drops, weak signal, slow internet and two complaints.</span>
          </Link>
          <Link className="example example-low" to="/predict?example=loyal">
            <strong>🟢 A loyal customer</strong>
            <span>Five years with the operator, recharges on time, growing usage.</span>
          </Link>
        </div>
      </section>

      <section>
        <h2 className="section-heading">What you can do here</h2>
        <div className="page-cards">
          {PAGES.map((p) => (
            <Link className="page-card" to={p.to} key={p.to}>
              <span className="page-card-icon" aria-hidden="true">{p.icon}</span>
              <div><strong>{p.title}</strong><span>{p.text}</span></div>
            </Link>
          ))}
        </div>
      </section>

      <section className="card">
        <h2 className="section-heading">Words used on this site</h2>
        <p className="muted small">Look for the <span className="info-btn info-btn-static" aria-hidden="true">i</span> sign next to a word anywhere on the site: hover or tap it for the meaning.</p>
        <dl className="glossary">
          {GLOSSARY_KEYS.map((k) => (
            <div key={k}>
              <dt>{GLOSSARY[k].term} <span className="muted">({GLOSSARY[k].short.toLowerCase()})</span></dt>
              <dd>{GLOSSARY[k].long}</dd>
            </div>
          ))}
        </dl>
      </section>

      <div className="grid-2">
        <section className="card note-card">
          <h2 className="section-heading">About the data</h2>
          <p>All 20,000 customers are <strong>simulated</strong> (realistic made-up data) by the project's own generator.
            No real Jio, Airtel, Vi or BSNL records are used, and differences between operators or regions come from the
            simulation, not from the real world.</p>
          <p className="muted small">A customer counts as <strong>churned</strong> if, in the next 60 days, they neither
            recharge nor use the SIM, or they move their number to another operator.</p>
        </section>
        <section className="card note-card">
          <h2 className="section-heading">Behind the scenes</h2>
          <p>Built and run like a real product: tested and deployed automatically, running on Amazon's cloud and
            watched by monitoring dashboards.</p>
          <div className="chip-row">{STACK.map((s) => <span className="chip" key={s}>{s}</span>)}</div>
        </section>
      </div>
    </div>
  );
}
