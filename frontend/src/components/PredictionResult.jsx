// Shows one prediction in plain language:
//  1. the verdict ("91% chance this customer will leave") with the risk level,
//  2. the key facts (predicted to leave, customer group, money at risk),
//  3. WHY: the factors that push the risk up or down (SHAP), as sentences and a chart,
//  4. WHAT TO DO: the retention actions, as cards.
import { ShapChart } from "./charts.jsx";
import { Card, Info, ProbabilityBar, RiskBadge } from "./ui.jsx";
import { ACTIVITY_NAMES, FEATURES, featureLabel, featureValue, shortVersion } from "../utils/glossary.js";
import { pct, rupees } from "../utils/format.js";

const VERDICT = {
  High: { title: "High risk: act now", advice: "Contact this customer soon with a retention offer." },
  Medium: { title: "Medium risk: keep an eye", advice: "Include this customer in the next engagement campaign." },
  Low: { title: "Low risk: likely to stay", advice: "No special action needed; keep the usual service." },
};

function Reason({ factor, direction }) {
  const help = FEATURES[factor.feature]?.help;
  return (
    <li className={`reason reason-${direction}`}>
      <span className="reason-arrow" aria-hidden="true">{direction === "up" ? "▲" : "▼"}</span>
      <div>
        <strong>{featureLabel(factor.feature)}: {featureValue(factor.feature, factor.value)}</strong>
        {help && <span className="muted small">{help}</span>}
      </div>
    </li>
  );
}

export default function PredictionResult({ result, actualOutcome }) {
  const { explanation } = result;
  const verdict = VERDICT[result.risk_level] || VERDICT.Low;
  const up = explanation.increasing.slice(0, 4);
  const down = explanation.decreasing.slice(0, 3);

  return (
    <div className="result">
      <section className={`verdict verdict-${result.risk_level.toLowerCase()}`} aria-live="polite">
        <div className="verdict-main">
          <span className="big-number" data-testid="probability">{pct(result.churn_probability)}</span>
          <div>
            <RiskBadge level={result.risk_level} />
            <h2>{verdict.title}</h2>
            <p>
              {pct(result.churn_probability)} chance that this customer stops using the SIM or moves to another
              operator in the next 60 days. {verdict.advice}
            </p>
          </div>
        </div>
        <ProbabilityBar probability={result.churn_probability} level={result.risk_level} />
        <div className="verdict-facts">
          <div><span>Flagged as likely to leave?<Info term="threshold" text="Flagged when the chance is above the cut-off value chosen on validation data (see “How good is the model?”)." /></span>
            <strong>{result.predicted_churn ? "Yes" : "No"}</strong></div>
          <div><span>Customer group<Info term="segment" /></span><strong>{result.segment}</strong></div>
          <div><span>Revenue at risk (12 months)<Info term="revenueAtRisk" /></span><strong>{rupees(result.revenue_at_risk)}</strong></div>
          {actualOutcome && (
            <div><span>What really happened (simulated)</span>
              <strong>{actualOutcome.churned ? "Left" : "Stayed"} · {ACTIVITY_NAMES[actualOutcome.activity_status]?.text || actualOutcome.activity_status}</strong></div>
          )}
        </div>
      </section>

      <div className="result-grid">
        <Card title="Why this prediction?" info="shap"
          subtitle="The factors that moved this customer's risk the most, worked out with SHAP (factor influence score).">
          <div className="factor-columns">
            <div>
              <h3 className="up">Raising the risk</h3>
              {up.length ? <ul className="reasons">{up.map((f) => <Reason key={f.feature} factor={f} direction="up" />)}</ul>
                : <p className="muted small">Nothing important raises the risk.</p>}
            </div>
            <div>
              <h3 className="down">Lowering the risk</h3>
              {down.length ? <ul className="reasons">{down.map((f) => <Reason key={f.feature} factor={f} direction="down" />)}</ul>
                : <p className="muted small">Nothing important lowers the risk.</p>}
            </div>
          </div>
          <details className="mini-details">
            <summary>Show the influence chart</summary>
            <ShapChart factors={explanation.top_factors} />
          </details>
          <p className="muted small">{explanation.note}</p>
        </Card>

        <Card title="What should the retention team do?"
          subtitle="Ordered by what raises this customer's risk most. The effect of these suggestions has not been measured yet.">
          <ol className="recommendations">
            {result.recommendations.map((r) => (
              <li key={r.action} className={`rec rec-${r.priority.toLowerCase()}`}>
                <div className="rec-head"><strong>{r.action}</strong><span className={`priority priority-${r.priority.toLowerCase()}`}>{r.priority}</span></div>
                <span className="muted">{r.reason}</span>
                {r.contact && <span className="rec-contact">{r.contact}{r.based_on && ` · reason: ${r.based_on}`}</span>}
              </li>
            ))}
          </ol>
        </Card>
      </div>
      <p className="muted small model-note">Prediction made by model version {shortVersion(result.model_version)}.</p>
    </div>
  );
}
