// How good is the model? Plain-language summary first (how many leavers it catches, how many
// alerts are right, which details matter), then a "Technical details" section for evaluators:
// all 18 candidates, curves, thresholds, live data-change check, real-outcome check, history.
import { useState } from "react";
import { api } from "../api/client.js";
import { BarSeries, CurveChart } from "../components/charts.jsx";
import { Async, Card, Collapsible, ErrorState, Info, Insight, Kpi, Loading, PageIntro } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { featureLabel, shortVersion } from "../utils/glossary.js";
import { label, num, pct } from "../utils/format.js";

const SHORT = { logistic_regression: "LR", random_forest: "RF", xgboost: "XGB" };
const FAMILY = {
  logistic_regression: { name: "Logistic regression", term: "logisticRegression" },
  random_forest: { name: "Random forest", term: "randomForest" },
  xgboost: { name: "XGBoost", term: "xgboost" },
};
const IMBALANCE = { none: "no adjustment", class_weight: "leavers weighted more", smote: "SMOTE extra examples" };

// The 2 × 2 right/wrong table, written in plain words.
function ConfusionPlain({ m }) {
  return (
    <div className="confusion-plain">
      <div className="cm good"><strong>{num(m.tp)}</strong><span>leavers correctly caught</span></div>
      <div className="cm bad"><strong>{num(m.fn)}</strong><span>leavers missed</span></div>
      <div className="cm warn"><strong>{num(m.fp)}</strong><span>false alarms (stayed, but flagged)</span></div>
      <div className="cm good"><strong>{num(m.tn)}</strong><span>stayers correctly left alone</span></div>
    </div>
  );
}

// Uploads a CSV to a monitoring endpoint and shows the result in a readable way.
function UploadCheck({ title, subtitle, action, render, info }) {
  const [file, setFile] = useState(null);
  const [state, setState] = useState({ loading: false, error: "", data: null });
  async function run(e) {
    e.preventDefault();
    setState({ loading: true, error: "", data: null });
    try { setState({ loading: false, error: "", data: await action(file) }); }
    catch (err) { setState({ loading: false, error: err.message, data: null }); }
  }
  return (
    <Card title={title} subtitle={subtitle} info={info}>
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
  const words = { stable: "no change", moderate: "some change", significant: "big change" };
  return (
    <>
      <p><strong>Overall: {words[report.overall_status] || report.overall_status}</strong>{" "}
        (largest PSI {report.max_psi}, {num(report.rows)} customers)</p>
      <table className="table compact">
        <thead><tr><th>Customer detail</th><th>PSI</th><th>Status</th></tr></thead>
        <tbody>{report.features.slice(0, 8).map((f) => (
          <tr key={f.feature}><td>{featureLabel(f.feature)}</td><td>{f.psi}</td><td className={`drift-${f.status}`}>{words[f.status] || f.status}</td></tr>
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
      <PageIntro icon="💡">
        The model was tested on customers it had never seen, so these numbers show how it would behave on new
        customers. Simple explanation first; full technical detail for evaluators at the bottom.
      </PageIntro>

      <Async state={metrics}>
        {(m) => {
          const cm = m.test_metrics.confusion_matrix;
          const total = cm.tn + cm.fp + cm.fn + cm.tp;
          const baseRate = (cm.fn + cm.tp) / total;
          const t = m.test_metrics;
          const best = Object.keys(FAMILY).map((fam) => {
            const runs = m.comparison.filter((c) => c.model === fam);
            const top = runs.reduce((a, c) => (c.validation.pr_auc > a.validation.pr_auc ? c : a), runs[0]);
            return { fam, top, count: runs.length };
          });
          return (
            <>
              <div className="kpi-row">
                <Kpi icon="🎯" label="Leavers caught" value={`${Math.round(t.recall * 100)} of 100`} tone="good" info="recall"
                  hint="out of every 100 customers who really left" />
                <Kpi icon="📣" label="Alerts that are right" value={`${Math.round(t.precision * 10)} of 10`} info="precision"
                  hint="flagged customers who really left" />
                <Kpi icon="📈" label="Better than guessing" value={`${(t.pr_auc / baseRate).toFixed(1)}×`} info="prAuc"
                  hint={`PR-AUC ${t.pr_auc} vs ${baseRate.toFixed(2)} by chance`} />
                <Kpi icon="✅" label="Quality check" info="qualityGate" hint="must beat fixed minimums on unseen customers"
                  value={info.data ? (info.data.quality_gate.passed ? "Passed" : "Failed") : "–"}
                  tone={info.data?.quality_gate.passed ? "good" : "danger"} />
              </div>

              <div className="grid-2">
                <Card title={`Tested on ${num(total)} unseen customers`} info="confusionMatrix"
                  subtitle={`Customers above the ${pct(m.thresholds.decision, 0)} cut-off are flagged as likely to leave.`}>
                  <Insight>Out of {num(cm.fn + cm.tp)} real leavers, the model caught {num(cm.tp)}. It also flagged {num(cm.fp)} customers who
                    stayed: a phone call to them is cheap compared with losing a customer.</Insight>
                  <ConfusionPlain m={cm} />
                </Card>
                <Card title="Which details matter most" info="shap" subtitle="Average influence of each customer detail on the predictions (SHAP).">
                  <Insight>The strongest signals are {featureLabel(m.feature_importance[0].feature).toLowerCase()} and{" "}
                    {featureLabel(m.feature_importance[1].feature).toLowerCase()}. This shows what the model relies on, not proven causes.</Insight>
                  <BarSeries data={m.feature_importance.slice(0, 8).map((f) => ({ feature: featureLabel(f.feature), importance: f.mean_abs_shap }))}
                    x="feature" y="importance" height={300} valueType="score" />
                </Card>
              </div>

              <Card title="How the model was chosen" subtitle="18 models were trained: 3 algorithms, each in 6 versions, all judged on the same validation customers.">
                <div className="family-cards">
                  {best.map(({ fam, top, count }) => {
                    const chosen = fam === m.selected.algorithm;
                    return (
                      <div className={`family ${chosen ? "family-chosen" : ""}`} key={fam}>
                        {chosen && <span className="chosen-tag">✔ Chosen</span>}
                        <h3>{FAMILY[fam].name}<Info term={FAMILY[fam].term} /></h3>
                        <p className="muted small">{count} versions tried · best PR-AUC {top.validation.pr_auc}</p>
                      </div>
                    );
                  })}
                </div>
                <p>The chosen model is <strong>{label(m.selected.algorithm)}</strong> ({IMBALANCE[m.selected.imbalance_strategy] || m.selected.imbalance_strategy}).
                  It found leavers best and its percentages are the most trustworthy, which matters because the money-at-risk
                  figure uses them directly. It is also the easiest to explain.</p>
                <div className="risk-bands">
                  <div className="band band-low"><strong>Low risk</strong><span>below {pct(m.thresholds.medium, 0)}</span></div>
                  <div className="band band-medium"><strong>Medium risk</strong><span>{pct(m.thresholds.medium, 0)} – {pct(m.thresholds.high, 0)}</span></div>
                  <div className="band band-high"><strong>High risk</strong><span>above {pct(m.thresholds.high, 0)}</span></div>
                </div>
                <p className="muted small">The bands were chosen so that Medium-or-higher catches at least 80% of leavers and at least
                  60% of High-risk customers really leave.</p>
              </Card>

              <Collapsible title="🔬 Technical details for evaluators" subtitle="(all candidates, curves, thresholds, monitoring, history)">
                <div className="page">
                  <Async state={info}>
                    {(i) => (
                      <div className="kpi-row">
                        <Kpi label="Model version" value={shortVersion(i.model_version)} hint={`trained ${i.trained_at.slice(0, 10)}`} />
                        <Kpi label="Algorithm" value={label(i.algorithm)} hint={`imbalance: ${i.imbalance_strategy}`} />
                        <Kpi label="ROC-AUC (test)" value={i.metrics.roc_auc} info="rocAuc" />
                        <Kpi label="PR-AUC (test)" value={i.metrics.pr_auc} info="prAuc" hint="random ≈ churn rate ≈ 0.18" />
                        <Kpi label="Recall / precision" value={`${pct(i.metrics.recall)} / ${pct(i.metrics.precision)}`} hint={`at threshold ${i.thresholds.decision}`} />
                        <Kpi label="Quality gate" value={i.quality_gate.passed ? "Passed" : "Failed"} tone={i.quality_gate.passed ? "good" : "danger"}
                          hint={`ROC ≥ ${i.quality_gate.min_roc_auc}, PR ≥ ${i.quality_gate.min_pr_auc}, recall ≥ ${i.quality_gate.min_recall}`} />
                      </div>
                    )}
                  </Async>

                  <Card title="All 18 candidates (validation data)" info="validation" subtitle={`Selection rule: ${m.selection_criterion}`}>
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

                  <div className="grid-2">
                    <Card title="ROC curve (test)" info="rocAuc"><CurveChart points={m.test_curves.roc} xLabel="False positive rate" yLabel="True positive rate" diagonal /></Card>
                    <Card title="Precision-recall curve (test)" info="prAuc"><CurveChart points={m.test_curves.pr} xLabel="Recall" yLabel="Precision" color="#dc2626" /></Card>
                  </div>

                  <Card title="Thresholds" info="threshold" subtitle="Chosen on the validation data, never on the test data">
                    <dl className="facts">
                      <dt>Medium risk from</dt><dd>{m.thresholds.medium} <span className="muted small">({m.thresholds.medium_rule})</span></dd>
                      <dt>High risk from</dt><dd>{m.thresholds.high} <span className="muted small">({m.thresholds.high_rule})</span></dd>
                      <dt>Flagged as likely to leave from</dt><dd>{m.thresholds.decision} <span className="muted small">(best F1 on validation)</span></dd>
                    </dl>
                  </Card>

                  <div className="grid-2">
                    <Card title="Live data-change check" info="drift" subtitle="Recently scored customers compared with the training customers"
                      actions={<button className="btn btn-small" onClick={drift.reload}>Refresh</button>}>
                      <Async state={drift}>{(d) => <DriftTable report={d} />}</Async>
                      <p className="muted small">A data change means customers behave differently; it does not prove the model got worse.
                        That needs real outcomes (right).</p>
                    </Card>
                    <div className="page">
                      <UploadCheck title="Check a file for data change" info="psi" subtitle="PSI of an uploaded CSV vs the training customers"
                        action={api.driftCheck} render={(d) => <DriftTable report={d} />} />
                      <UploadCheck title="Check against real outcomes" subtitle="CSV with the 23 details and the real 'churned' column (0/1)"
                        action={api.outcomes} render={(d) => (
                          <dl className="facts">
                            <dt>Customers</dt><dd>{num(d.rows)}</dd>
                            <dt>PR-AUC now / at training</dt><dd>{d.current.pr_auc} / {d.at_training_time.pr_auc}</dd>
                            <dt>Recall now / at training</dt><dd>{d.current.recall} / {d.at_training_time.recall}</dd>
                            <dt>Got worse?</dt><dd className={d.degraded ? "bad" : "good"}>{d.degraded ? "Yes" : "No"}</dd>
                            <dt>Advice</dt><dd>{d.advice}</dd>
                          </dl>
                        )} />
                    </div>
                  </div>

                  <Card title="Model history" subtitle="Training runs, promotion decisions and rollbacks">
                    <Async state={history}>
                      {(h) => (
                        <div className="table-scroll">
                          <table className="table compact">
                            <thead><tr><th>Time (UTC)</th><th>Event</th><th>Version</th><th>Details</th></tr></thead>
                            <tbody>{[...h.events].reverse().map((e, idx) => (
                              <tr key={idx}><td>{e.timestamp.replace("T", " ").slice(0, 19)}</td><td>{label(e.event)}</td><td>{shortVersion(e.version)}</td>
                                <td className="small">{e.reason || (e.test_metrics ? `PR-AUC ${e.test_metrics.pr_auc}, recall ${e.test_metrics.recall}` : "")}</td></tr>
                            ))}</tbody>
                          </table>
                        </div>
                      )}
                    </Async>
                  </Card>
                </div>
              </Collapsible>
            </>
          );
        }}
      </Async>
    </div>
  );
}
