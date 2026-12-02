// Explain existing customers: choose risk level, region and main reason, see why customers
// there are at risk (compared with the rest of India), then open one customer for the full
// explanation, the personal retention actions and what really happened (simulated outcome).
import { useRef, useState } from "react";
import { api } from "../api/client.js";
import PredictionResult from "../components/PredictionResult.jsx";
import { Async, Card, Empty, ErrorState, Info, Insight, Loading, PageIntro, RiskBadge } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { num, pct, rupees } from "../utils/format.js";

const RISKS = [["High", "High risk"], ["Medium", "Medium risk"], ["Low", "Low risk"], ["", "All customers"]];
const PAGE_SIZE = 10;

const NETWORK_TEXT = {
  worse: "has a clearly worse network than the rest of India, so network complaints here are an area problem for the network team.",
  average: "has an average network, so network problems here are checked customer by customer.",
  better: "has a clearly better network than the rest of India, so network problems here are checked customer by customer.",
};

// Why customers in the chosen region and risk level are at risk, and the usual first action per reason.
function RegionReasons({ data, risk, reason, onReason }) {
  const place = data.circle || "All India";
  const clear = data.reasons.filter((r) => r.clear_difference);
  const top = data.reasons[0];
  return (
    <Card title={`Why ${risk ? `${risk.toLowerCase()}-risk ` : ""}customers are at risk: ${place}`}
      subtitle={`${num(data.customers)} customers, ${rupees(data.revenue_at_risk)} at risk. Click a reason to list only those customers.`}>
      {top ? (
        <>
          <Insight>
            The most common main reason is <strong>{top.reason}</strong> ({pct(top.share)}).{" "}
            {data.circle && (clear.length
              ? <>Clearly different from the rest of India: {clear.map((r) => `${r.reason} (${pct(r.share)} here, ${pct(r.rest_of_india_share)} elsewhere)`).join("; ")}.</>
              : "No reason is clearly different from the rest of India; small gaps can be chance.")}{" "}
            {data.network && `${data.circle} ${NETWORK_TEXT[data.network.network_status]}`}
          </Insight>
          <div className="table-scroll">
            <table className="table compact clickable">
              <thead><tr><th>Main reason</th><th>Customers</th><th>Share here</th>{data.circle && <th>Rest of India</th>}<th>Most common first action</th></tr></thead>
              <tbody>
                {data.reasons.map((r) => (
                  <tr key={r.reason} className={reason === r.reason ? "selected" : ""} onClick={() => onReason(reason === r.reason ? "" : r.reason)}>
                    <td><button className="link" onClick={(e) => { e.stopPropagation(); onReason(reason === r.reason ? "" : r.reason); }}>{r.reason}</button>
                      {r.clear_difference && <span className="tag-clear">clearly different</span>}</td>
                    <td>{num(r.customers)}</td><td>{pct(r.share)}</td>{data.circle && <td>{pct(r.rest_of_india_share)}</td>}
                    <td>{r.typical_action}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted small">"Clearly different" needs a strict statistical check and enough customers. The data is
            simulated, so differences say nothing about real operators or regions.</p>
        </>
      ) : <Empty text="No customers match this choice." />}
    </Card>
  );
}

export default function ExplainPage() {
  const options = useApi(api.options);
  const [filter, setFilter] = useState({ risk: "High", circle: "", reason: "" });
  const [page, setPage] = useState(0);
  const { risk, circle, reason } = filter;
  const list = useApi(() => api.customers({ risk, circle, reason, limit: PAGE_SIZE, offset: page * PAGE_SIZE }), [risk, circle, reason, page]);
  const region = useApi(() => api.retention({ risk, circle }), [risk, circle]);
  const [selected, setSelected] = useState(null);
  const [state, setState] = useState({ loading: false, error: "", data: null });
  const resultRef = useRef(null);

  // Any filter change starts again at page 1; a new risk level or region also clears the reason.
  const change = (patch) => { setFilter((f) => ({ ...f, reason: "", ...patch })); setPage(0); };

  async function explain(id) {
    setSelected(id);
    setState({ loading: true, error: "", data: null });
    setTimeout(() => resultRef.current?.scrollIntoView?.({ behavior: "smooth", block: "start" }), 50);
    try {
      setState({ loading: false, error: "", data: await api.explain(id) });
    } catch (e) {
      setState({ loading: false, error: e.message, data: null });
    }
  }

  return (
    <div className="page">
      <PageIntro steps={["Choose a risk level and region", "See why customers there are at risk", "Click a customer for personal actions"]}>
        Customers from the (simulated) customer base, highest money at risk first. Each customer's actions follow their own
        strongest reasons, their plan and their region. Because the real outcome is known, you can also check the model.
      </PageIntro>

      <Card title="Choose customers">
        <div className="filter-row">
          <div className="segmented" role="group" aria-label="Risk filter">
            {RISKS.map(([value, text]) => (
              <button key={text} type="button" className={risk === value ? "active" : ""} onClick={() => change({ risk: value })}>
                {value && <span className={`dot dot-${value.toLowerCase()}`} />}{text}</button>
            ))}
          </div>
          <label className="filter">Region
            <select aria-label="Region" value={circle} onChange={(e) => change({ circle: e.target.value })}>
              <option value="">All India</option>
              {(options.data?.circles || []).map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </label>
          {reason && <button className="btn btn-small" onClick={() => change({ reason: "" })}>Reason: {reason} (clear)</button>}
        </div>
      </Card>

      <Async state={region}>{(d) => <RegionReasons data={d} risk={risk} reason={reason} onReason={(r) => change({ reason: r })} />}</Async>

      <Card title="Customers" subtitle="Click any row to explain that customer.">
        <Async state={list}>
          {(data) => (data.total === 0 ? <Empty text="No customers match this choice." /> : (
            <>
              <div className="table-scroll">
                <table className="table clickable">
                  <thead><tr><th>Customer</th><th>Chance of leaving</th>
                    <th>Revenue at risk <Info term="revenueAtRisk" /></th><th>First action and why</th></tr></thead>
                  <tbody>
                    {data.customers.map((c) => (
                      <tr key={c.customer_id} onClick={() => explain(c.customer_id)}
                        className={selected === c.customer_id ? "selected" : ""}>
                        <td><button className="link" onClick={(e) => { e.stopPropagation(); explain(c.customer_id); }}>{c.customer_id}</button>
                          <span className="cell-note">{c.operator}, {c.circle}</span></td>
                        <td>{pct(c.churn_probability)} <RiskBadge level={c.risk_level} /></td>
                        <td>{rupees(c.revenue_at_risk)}</td>
                        <td className="cell-action">{c.first_action}<span className="cell-note">{c.main_reason}: {c.evidence}</span>
                          {c.other_reasons && <span className="cell-note">Also: {c.other_reasons}</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="pager">
                <button className="btn btn-small" disabled={page === 0} onClick={() => setPage(page - 1)}>← Previous</button>
                <span className="muted small">Showing {data.offset + 1}–{data.offset + data.customers.length} of {data.total.toLocaleString("en-IN")}</span>
                <button className="btn btn-small" disabled={data.offset + data.limit >= data.total} onClick={() => setPage(page + 1)}>Next →</button>
              </div>
            </>
          ))}
        </Async>
      </Card>

      <div ref={resultRef} className="scroll-anchor">
        {state.loading && <Loading text="Explaining prediction…" />}
        {state.error && <ErrorState message={state.error} />}
        {state.data && (
          <>
            <h2 className="result-title">Customer {selected}</h2>
            <PredictionResult result={state.data} actualOutcome={state.data.actual_outcome} />
          </>
        )}
      </div>
    </div>
  );
}
