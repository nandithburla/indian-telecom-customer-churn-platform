// Shows the prediction result: probability, a progress bar and the risk label.
export default function ResultCard({ result, error }) {
  if (error) {
    return (
      <section className="card result-card">
        <h2>Result</h2>
        <p className="error">{error}</p>
      </section>
    );
  }

  if (!result) {
    return (
      <section className="card result-card">
        <h2>Result</h2>
        <p className="muted">Fill in the customer details and press “Predict churn risk”.</p>
      </section>
    );
  }

  const percent = Math.round(result.churn_probability * 100);

  return (
    <section className="card result-card">
      <h2>Result</h2>
      <p className="probability">{percent}%</p>
      <p className="muted">estimated churn probability</p>

      {/* Bar width follows the probability. The colour follows the risk level. */}
      <div className="bar">
        <div className={`bar-fill risk-${result.risk_level.toLowerCase()}`} style={{ width: `${percent}%` }} />
      </div>

      <span className={`risk-pill risk-${result.risk_level.toLowerCase()}`}>
        {result.risk_level} risk
      </span>

      <p className="muted small">Predicted by model {result.model_version}</p>
    </section>
  );
}
