// Model insights: comparison of all candidates, test metrics, curves, confusion matrix,
// feature importance, live drift status, labelled-outcome check and model history.
import { useState } from "react";
import { api } from "../api/client.js";
import { BarSeries, CurveChart } from "../components/charts.jsx";
import { Async, Card, ErrorState, Kpi, Loading } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { label, num, pct } from "../utils/format.js";

// Short algorithm names keep the comparison chart labels readable.
const SHORT = { logistic_regression: "LR", random_forest: "RF", xgboost: "XGB" };

function ConfusionMatrix({ m }) {
  return (
    <table className="table confusion">
      <thead><tr><th /><th>Predicted stay</th><th>Predicted churn</th></tr></thead>
      <tbody>
        <tr><th>Actually stayed</th><td className="good">{num(m.tn)}<small>true negatives</small></td><td className="bad">{num(m.fp)}<small>false alarms</small></td></tr>
        <tr><th>Actually churned</th><td className="bad">{num(m.fn)}<small>missed churners</small></td><td className="good">{num(m.tp)}<small>caught churners</small></td></tr>
      </tbody>
    </table>
  );
}

// Uploads a CSV to a monitoring endpoint and shows the JSON result in a readable way.
function UploadCheck({ title, subtitle, action, render }) {
  const [file, setFile] = useState(null);
  const [state, setState] = useState({ loading: false, error: "", data: null });
  async function run(e) {
    e.preventDefault();
    setState({ loading: true, error: "", data: null });
    try { setState({ loading: false, error: "", data: await action(file) }); }
    catch (err) { setState({ loading: false, error: err.message, data: null }); }
  }
  return (
    <Card title={title} subtitle={subtitle}>
      <form className="inline-form" onSubmit={run}>
        <input type="file" accept=".csv" aria-label={`${title} file`} onChange={(e) => setFile(e.target.files[0] || null)} />
        <button className="btn btn-small" disabled={!file || state.loading}>{state.loading ? "Checking…" : "Check"}</button>
      </form>
      {state.loading && <Loading />}
      {state.error && <ErrorState message={state.error} />}
      {state.data && render(state.data)}
    </Card>
  );
}

function DriftTable({ report }) {
  if (!report.enough_data) return <p className="muted">{report.message}</p>;
  return (
    <>
      <p><strong>Overall: {report.overall_status}</strong> (max PSI {report.max_psi}, {num(report.rows)} customers)</p>
      <table className="table compact">
        <thead><tr><th>Feature</th><th>PSI</th><th>Status</th></tr></thead>
        <tbody>{report.features.slice(0, 10).map((f) => (
          <tr key={f.feature}><td>{label(f.feature)}</td><td>{f.psi}</td><td className={`drift-${f.status}`}>{f.status}</td></tr>
        ))}</tbody>
      </table>
    </>
  );
}

export default function ModelPage() {
  const metrics = useApi(api.modelMetrics);
  const info = useApi(api.modelInfo);
  const history = useApi(api.modelHistory);
  const drift = useApi(api.drift);

  return (
    <div className="page">
      <Async state={info}>
        {(i) => (
          <div className="kpi-row">
            <Kpi label="Model version" value={i.model_version} hint={`trained ${i.trained_at.slice(0, 10)}`} />
            <Kpi label="Algorithm" value={label(i.algorithm)} hint={`imbalance: ${i.imbalance_strategy}`} />
            <Kpi label="ROC-AUC (test)" value={i.metrics.roc_auc} />
            <Kpi label="PR-AUC (test)" value={i.metrics.pr_auc} hint="random = churn rate ≈ 0.18" />
            <Kpi label="Recall / precision" value={`${pct(i.metrics.recall)} / ${pct(i.metrics.precision)}`} hint={`at threshold ${i.thresholds.decision}`} />
            <Kpi label="Quality gate" value={i.quality_gate.passed ? "Passed" : "Failed"} tone={i.quality_gate.passed ? "good" : "danger"}
              hint={`ROC ≥ ${i.quality_gate.min_roc_auc}, PR ≥ ${i.quality_gate.min_pr_auc}, recall ≥ ${i.quality_gate.min_recall}`} />
          </div>
        )}
      </Async>

      <Async state={metrics}>
        {(m) => (
          <>
            <Card title="Model comparison (validation split)" subtitle={`Selection rule: ${m.selection_criterion}`}>
              <BarSeries data={m.comparison.map((c) => ({ name: `${SHORT[c.model]} · ${c.imbalance} · ${c.params_label}`, pr_auc: c.validation.pr_auc, roc_auc: c.validation.roc_auc }))}
                x="name" y="pr_auc" y2="roc_auc" height={360} valueType="score" domain={[0, 1]} />
              <div className="table-scroll">
                <table className="table compact">
                  <thead><tr><th>Algorithm</th><th>Imbalance</th><th>Setting</th><th>PR-AUC</th><th>ROC-AUC</th><th>F1</th><th>Recall</th><th>Precision</th><th>Brier</th></tr></thead>
                  <tbody>{m.comparison.map((c, idx) => {
                    const chosen = c.model === m.selected.algorithm && c.imbalance === m.selected.imbalance_strategy
                      && Object.entries(c.params).every(([k, v]) => m.hyperparameters[k] === v);
                    return (
                      <tr key={idx} className={chosen ? "selected" : ""}><td>{label(c.model)}{chosen && " ✔"}</td><td>{c.imbalance}</td><td>{c.params_label}</td>
                        <td>{c.validation.pr_auc}</td><td>{c.validation.roc_auc}</td><td>{c.validation.f1}</td>
                        <td>{c.validation.recall}</td><td>{c.validation.precision}</td><td>{c.validation.brier}</td></tr>
                    );
                  })}</tbody>
                </table>
              </div>
            </Card>

            <div className="grid-3">
              <Card title="ROC curve (test)"><CurveChart points={m.test_curves.roc} xLabel="False positive rate" yLabel="True positive rate" diagonal /></Card>
              <Card title="Precision-recall curve (test)"><CurveChart points={m.test_curves.pr} xLabel="Recall" yLabel="Precision" color="#d63b3b" /></Card>
              <Card title="Confusion matrix (test)" subtitle={`Decision threshold ${m.thresholds.decision}`}><ConfusionMatrix m={m.test_metrics.confusion_matrix} /></Card>
            </div>

            <div className="grid-2">
              <Card title="Global feature importance" subtitle="Mean |SHAP| on a test sample. Shows what the model relies on, not proven causes.">
                <BarSeries data={m.feature_importance.slice(0, 12).map((f) => ({ feature: label(f.feature), importance: f.mean_abs_shap }))} x="feature" y="importance" height={340} valueType="score" />
              </Card>
              <Card title="Risk thresholds" subtitle="Chosen on the validation split, never on the test split">
                <dl className="facts">
                  <dt>Medium risk from</dt><dd>{m.thresholds.medium} <span className="muted small">({m.thresholds.medium_rule})</span></dd>
                  <dt>High risk from</dt><dd>{m.thresholds.high} <span className="muted small">({m.thresholds.high_rule})</span></dd>
                  <dt>Predicted churn from</dt><dd>{m.thresholds.decision} <span className="muted small">(best F1 on validation)</span></dd>
                </dl>
              </Card>
            </div>
          </>
        )}
      </Async>

      <div className="grid-2">
        <Card title="Live data drift" subtitle="Recently scored customers vs training data"
          actions={<button className="btn btn-small" onClick={drift.reload}>Refresh</button>}>
          <Async state={drift}>{(d) => <DriftTable report={d} />}</Async>
          <p className="muted small">Drift means the inputs changed. It does not prove the model got worse; that needs real outcomes.</p>
        </Card>
        <div>
          <UploadCheck title="Check drift for a file" subtitle="PSI of an uploaded CSV vs training data" action={api.driftCheck}
            render={(d) => <DriftTable report={d} />} />
          <UploadCheck title="Evaluate real outcomes" subtitle="CSV with inputs and the actual 'churned' column" action={api.outcomes}
            render={(d) => (
              <dl className="facts">
                <dt>Customers</dt><dd>{num(d.rows)}</dd>
                <dt>PR-AUC now / at training</dt><dd>{d.current.pr_auc} / {d.at_training_time.pr_auc}</dd>
                <dt>Recall now / at training</dt><dd>{d.current.recall} / {d.at_training_time.recall}</dd>
                <dt>Degraded?</dt><dd className={d.degraded ? "bad" : "good"}>{d.degraded ? "Yes" : "No"}</dd>
                <dt>Advice</dt><dd>{d.advice}</dd>
              </dl>
            )} />
        </div>
      </div>

      <Card title="Model history" subtitle="Training runs, promotion decisions and rollbacks (controlled retraining)">
        <Async state={history}>
          {(h) => (
            <table className="table compact">
              <thead><tr><th>Time (UTC)</th><th>Event</th><th>Version</th><th>Details</th></tr></thead>
              <tbody>{[...h.events].reverse().map((e, idx) => (
                <tr key={idx}><td>{e.timestamp.replace("T", " ").slice(0, 19)}</td><td>{label(e.event)}</td><td>{e.version}</td>
                  <td className="small">{e.reason || (e.test_metrics ? `PR-AUC ${e.test_metrics.pr_auc}, recall ${e.test_metrics.recall}` : "")}</td></tr>
              ))}</tbody>
            </table>
          )}
        </Async>
      </Card>
    </div>
  );
}
