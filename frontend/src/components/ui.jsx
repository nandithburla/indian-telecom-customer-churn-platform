// Small reusable UI building blocks: cards, KPI tiles, badges, tooltips, page intros,
// "what this shows" insight boxes and loading/error/empty states.
import { useId } from "react";
import { GLOSSARY } from "../utils/glossary.js";
import { RISK_COLORS, pct } from "../utils/format.js";

export function Card({ title, subtitle, actions, children, className = "", info }) {
  return (
    <section className={`card ${className}`}>
      {(title || actions) && (
        <header className="card-header">
          <div>
            {title && <h2>{title}{info && <Info term={info} />}</h2>}
            {subtitle && <p className="muted small">{subtitle}</p>}
          </div>
          {actions}
        </header>
      )}
      {children}
    </section>
  );
}

// ⓘ next to a word: hover, focus (keyboard) or tap shows the short meaning from the glossary.
export function Info({ term, text }) {
  const id = useId();
  const entry = GLOSSARY[term];
  const tip = text || (entry ? `${entry.term}: ${entry.long}` : term);
  return (
    <span className="info">
      <button type="button" className="info-btn" aria-label={`What is ${entry?.term || term}?`} aria-describedby={id}>i</button>
      <span role="tooltip" id={id} className="info-tip">{tip}</span>
    </span>
  );
}

// A technical word with its 2–4 word meaning in brackets, e.g. "SHAP (factor influence score)".
export function Term({ name, children }) {
  const entry = GLOSSARY[name];
  return (
    <span className="term">
      {children || entry?.term}
      {entry && <span className="term-short"> ({entry.short.toLowerCase()})</span>}
    </span>
  );
}

// Short introduction at the top of a page: what it is for and how to use it.
export function PageIntro({ icon, children, steps }) {
  return (
    <div className="page-intro">
      {icon && <span className="page-intro-icon" aria-hidden="true">{icon}</span>}
      <div>
        <p>{children}</p>
        {steps && (
          <ol className="steps-inline">
            {steps.map((s) => <li key={s}>{s}</li>)}
          </ol>
        )}
      </div>
    </div>
  );
}

// Highlighted one-line takeaway above a chart ("What this shows").
export function Insight({ children, tone = "info" }) {
  return (
    <p className={`insight insight-${tone}`}>
      <span className="insight-label">What this shows</span>
      {children}
    </p>
  );
}

export function Kpi({ label, value, hint, tone, info, icon }) {
  return (
    <div className={`kpi ${tone ? `kpi-${tone}` : ""}`}>
      <span className="kpi-label">
        {icon && <span className="kpi-icon" aria-hidden="true">{icon}</span>}
        {label}{info && <Info term={info} />}
      </span>
      <strong className="kpi-value">{value}</strong>
      {hint && <span className="kpi-hint">{hint}</span>}
    </div>
  );
}

const RISK_WORDS = { Low: "Low risk", Medium: "Medium risk", High: "High risk" };

export function RiskBadge({ level }) {
  return <span className={`risk-badge risk-${String(level).toLowerCase()}`} style={{ background: RISK_COLORS[level] || "#888" }}>{RISK_WORDS[level] || `${level} risk`}</span>;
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

export function Empty({ text, icon = "👆" }) {
  return <div className="state state-empty"><span aria-hidden="true">{icon}</span>{text}</div>;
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
          {t.icon && <span aria-hidden="true">{t.icon} </span>}{t.label}
        </button>
      ))}
    </div>
  );
}

// A section that can be opened and closed (used for technical details).
export function Collapsible({ title, subtitle, children, open = false }) {
  return (
    <details className="collapsible" open={open}>
      <summary>
        <span className="collapsible-title">{title}</span>
        {subtitle && <span className="muted small"> {subtitle}</span>}
      </summary>
      <div className="collapsible-body">{children}</div>
    </details>
  );
}
