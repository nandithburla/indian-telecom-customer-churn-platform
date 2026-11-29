// Shows one prediction: probability, risk, segment, revenue at risk,
// the SHAP explanation and the retention recommendations.
import { ShapChart } from "./charts.jsx";
import { Card, ProbabilityBar, RiskBadge } from "./ui.jsx";
import { label, pct, rupees } from "../utils/format.js";

export default function PredictionResult({ result, actualOutcome }) {
  const { explanation } = result;
  return (
    <div className="result-grid">
      <Card title="Prediction" subtitle={`Model ${result.model_version}`}>
        <div className="result-headline">
          <span className="big-number" data-testid="probability">{pct(result.churn_probability)}</span>
          <RiskBadge level={result.risk_level} />
        </div>
        <ProbabilityBar probability={result.churn_probability} level={result.risk_level} />
        <dl className="facts">
          <dt>Predicted to churn</dt><dd>{result.predicted_churn ? "Yes" : "No"}</dd>
          <dt>Customer segment</dt><dd>{result.segment}</dd>
          <dt>Revenue at risk (12 months)</dt><dd>{rupees(result.revenue_at_risk)}</dd>
          {actualOutcome && (
            <>
              <dt>Actual outcome (simulated)</dt>
              <dd>{actualOutcome.churned ? "Churned" : "Stayed"} · {label(actualOutcome.activity_status)}</dd>
            </>
          )}
        </dl>
        <p className="muted small">Revenue at risk = monthly ARPU × 12 months × churn probability. It is an expected
          exposure for planning, not guaranteed lost revenue.</p>
      </Card>

      <Card title="Why this prediction?" subtitle="SHAP contributions of the most influential features">
        <ShapChart factors={explanation.top_factors} />
        <div className="factor-columns">
          <div>
            <h3 className="up">Raising the risk</h3>
            <ul>{explanation.increasing.slice(0, 4).map((f) => <li key={f.feature}>{label(f.feature)} <span className="muted">({String(f.value)})</span></li>)}</ul>
          </div>
          <div>
            <h3 className="down">Lowering the risk</h3>
            <ul>{explanation.decreasing.slice(0, 4).map((f) => <li key={f.feature}>{label(f.feature)} <span className="muted">({String(f.value)})</span></li>)}</ul>
          </div>
        </div>
        <p className="muted small">{explanation.note}</p>
      </Card>

      <Card title="Recommended retention actions" subtitle="Rule-based suggestions; their effect on churn has not been measured">
        <ol className="recommendations">
          {result.recommendations.map((r) => (
            <li key={r.action}>
              <div className="rec-head"><strong>{r.action}</strong><span className={`priority priority-${r.priority.toLowerCase()}`}>{r.priority}</span></div>
              <span className="muted">{r.reason}</span>
            </li>
          ))}
        </ol>
      </Card>
    </div>
  );
}
