// Small reusable UI building blocks: cards, KPI tiles, badges and loading/error/empty states.
import { RISK_COLORS, pct } from "../utils/format.js";

export function Card({ title, subtitle, actions, children, className = "" }) {
  return (
    <section className={`card ${className}`}>
      {(title || actions) && (
        <header className="card-header">
          <div>
            {title && <h2>{title}</h2>}
            {subtitle && <p className="muted small">{subtitle}</p>}
          </div>
          {actions}
        </header>
      )}
      {children}
    </section>
  );
}

export function Kpi({ label, value, hint, tone }) {
  return (
    <div className={`kpi ${tone ? `kpi-${tone}` : ""}`}>
      <span className="kpi-label">{label}</span>
      <strong className="kpi-value">{value}</strong>
      {hint && <span className="kpi-hint">{hint}</span>}
    </div>
  );
}

export function RiskBadge({ level }) {
  return <span className="risk-badge" style={{ background: RISK_COLORS[level] || "#888" }}>{level} risk</span>;
}

// Horizontal bar showing a probability, coloured by risk level.
export function ProbabilityBar({ probability, level }) {
  return (
    <div className="prob-bar" role="img" aria-label={`Churn probability ${pct(probability)}`}>
      <div className="prob-fill" style={{ width: `${Math.round(probability * 100)}%`, background: RISK_COLORS[level] }} />
    </div>
  );
}

export function Loading({ text = "Loading…" }) {
  return <div className="state state-loading" role="status"><span className="spinner" />{text}</div>;
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="state state-error" role="alert">
      <strong>Something went wrong.</strong> {message}
      {onRetry && <button className="btn btn-small" onClick={onRetry}>Try again</button>}
    </div>
  );
}

export function Empty({ text }) {
  return <div className="state state-empty">{text}</div>;
}

// Wraps a data-loading block: shows loading, error or the content.
export function Async({ state, children }) {
  if (state.loading) return <Loading />;
  if (state.error) return <ErrorState message={state.error} onRetry={state.reload} />;
  if (!state.data) return <Empty text="No data available." />;
  return children(state.data);
}

export function Tabs({ tabs, active, onChange }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((t) => (
        <button key={t.id} role="tab" aria-selected={active === t.id}
          className={`tab ${active === t.id ? "tab-active" : ""}`} onClick={() => onChange(t.id)}>
          {t.label}
        </button>
      ))}
    </div>
  );
}
