// Chart components built on Recharts. Every chart receives real API data as props.
// Series get human names (e.g. "Actual churn rate"), axes use round numbers, and
// risk colours are the same everywhere (green = low, amber = medium, red = high).
import {
  Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { featureLabel } from "../utils/glossary.js";
import { RISK_COLORS, num, pct, rupees } from "../utils/format.js";

export const BLUE = "#4f46e5";
export const GREY = "#a5b4cb";
export const AMBER = "#d97706";

// Charts draw immediately (no grow-in animation): numbers are visible at once,
// and screenshots and tests always show the final chart.
const ANIMATE = false;

// Number formats for chart axes and tooltips.
const FORMATS = {
  pct: (v) => `${+(Number(v) * 100).toFixed(1)}%`,
  rupees,
  score: (v) => Number(v).toFixed(2),
  number: (v) => num(v),
};

// Default human names for common series keys.
const SERIES_NAMES = {
  churn_rate: "Actual churn rate",
  avg_churn_probability: "Average predicted chance",
  customers: "Customers",
  revenue_at_risk: "Revenue at risk",
  value: "Revenue at risk",
  pr_auc: "PR-AUC (leaver-finding)",
  roc_auc: "ROC-AUC (ranking)",
  psi: "PSI (data change)",
  importance: "Influence",
};

// Round axis ticks: about 4 steps of a "nice" size (0.214 → 0, 10%, 20%, 30%; 8,300 → 0, 2,500 … 10,000).
function niceTicks(max) {
  if (!max || max <= 0) return [0, 1];
  const rough = max / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((v) => v >= rough);
  const top = Math.ceil(max / step - 1e-9) * step;
  return Array.from({ length: Math.round(top / step) + 1 }, (_, i) => +(i * step).toPrecision(12));
}

const tooltipStyle = { borderRadius: 10, border: "1px solid #e3e8f2", boxShadow: "0 6px 20px rgba(20,32,51,.12)", fontSize: 13 };

// Generic vertical bar chart. valueType decides how numbers are shown.
export function BarSeries({ data, x, y, valueType = "number", height = 260, color = BLUE, y2, color2 = GREY,
  domain, names = {}, colorBy }) {
  const fmt = FORMATS[valueType] || FORMATS.number;
  const rotate = data.length > 6;
  const nameOf = (key) => names[key] || SERIES_NAMES[key] || featureLabel(key);
  const ticks = domain ? undefined : niceTicks(Math.max(...data.map((d) => Math.max(Number(d[y]) || 0, y2 ? Number(d[y2]) || 0 : 0))));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 12, left: 4, bottom: 8 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e8edf5" />
        <XAxis dataKey={x} tick={{ fontSize: 12, fill: "#51607a" }} interval={0} angle={rotate ? -35 : 0}
          textAnchor={rotate ? "end" : "middle"} height={rotate ? 90 : 30} tickLine={false} />
        <YAxis tickFormatter={fmt} tick={{ fontSize: 12, fill: "#51607a" }} width={64} axisLine={false} tickLine={false}
          domain={domain || [0, ticks.at(-1)]} ticks={ticks} />
        <Tooltip formatter={(v, name) => [fmt(v), nameOf(name)]} contentStyle={tooltipStyle} cursor={{ fill: "#eef1fb" }} />
        {y2 && <Legend formatter={nameOf} verticalAlign="top" height={30} iconType="circle" />}
        <Bar dataKey={y} fill={color} radius={[6, 6, 0, 0]} isAnimationActive={ANIMATE} maxBarSize={56}>
          {colorBy && data.map((d, i) => <Cell key={i} fill={colorBy(d) || color} />)}
        </Bar>
        {y2 && <Bar dataKey={y2} fill={color2} radius={[6, 6, 0, 0]} isAnimationActive={ANIMATE} maxBarSize={56} />}
      </BarChart>
    </ResponsiveContainer>
  );
}

// Churn rate per value range of one feature ("bucket"), from /api/analytics/behaviour.
export function BucketChart({ buckets, height = 220 }) {
  return <BarSeries data={buckets} x="bucket" y="churn_rate" valueType="pct" height={height} />;
}

// Donut of Low / Medium / High customers, always in that order, with the total in the middle.
export function RiskDonut({ distribution, height = 250 }) {
  const order = ["Low", "Medium", "High"];
  const total = order.reduce((s, k) => s + (distribution[k] || 0), 0);
  const data = order.map((name) => ({ name, value: distribution[name] || 0 }));
  return (
    <div className="donut-wrap">
      <ResponsiveContainer width="100%" height={height}>
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="name" innerRadius="58%" outerRadius="86%" paddingAngle={2}
            startAngle={90} endAngle={-270} isAnimationActive={ANIMATE} stroke="none">
            {data.map((d) => <Cell key={d.name} fill={RISK_COLORS[d.name]} />)}
          </Pie>
          <Tooltip formatter={(v, n) => [`${num(v)} (${pct(v / total)})`, `${n} risk`]} contentStyle={tooltipStyle} />
        </PieChart>
      </ResponsiveContainer>
      <div className="donut-center" aria-hidden="true"><strong>{num(total)}</strong><span>customers</span></div>
      <ul className="donut-legend">
        {data.map((d) => (
          <li key={d.name}><span className="dot" style={{ background: RISK_COLORS[d.name] }} />
            {d.name} risk <strong>{num(d.value)}</strong> <span className="muted">({pct(d.value / total)})</span></li>
        ))}
      </ul>
    </div>
  );
}

// SHAP contributions with friendly names: red bars push risk up, green bars push it down.
export function ShapChart({ factors, height }) {
  const data = factors.map((f) => ({ ...f, name: featureLabel(f.feature) }));
  return (
    <ResponsiveContainer width="100%" height={height || Math.max(180, data.length * 36)}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 18 }}>
        <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#e8edf5" />
        <XAxis type="number" tick={{ fontSize: 11, fill: "#51607a" }} tickFormatter={(v) => Number(v).toFixed(1)}
          label={{ value: "← lowers risk      effect on risk      raises risk →", position: "insideBottom", offset: -10, fontSize: 11, fill: "#51607a" }} />
        <YAxis type="category" dataKey="name" width={190} tick={{ fontSize: 12, fill: "#2b3648" }} />
        <Tooltip formatter={(v) => [Number(v).toFixed(3), "Effect (SHAP)"]} contentStyle={tooltipStyle}
          labelFormatter={(l, p) => `${l} = ${p?.[0]?.payload?.value ?? "–"}`} />
        <Bar dataKey="contribution" isAnimationActive={ANIMATE} radius={4}>
          {data.map((d) => <Cell key={d.feature} fill={d.contribution > 0 ? "#dc2626" : "#16a34a"} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

// ROC or precision-recall curve from [[x, y], ...] points.
export function CurveChart({ points, xLabel, yLabel, diagonal = false, color = BLUE, height = 240 }) {
  const data = points.map(([xv, yv]) => ({ x: xv, y: yv, d: xv }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 16 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#e8edf5" />
        <XAxis dataKey="x" type="number" domain={[0, 1]} tick={{ fontSize: 11 }}
          label={{ value: xLabel, position: "insideBottom", offset: -8, fontSize: 11 }} />
        <YAxis domain={[0, 1]} tick={{ fontSize: 11 }}
          label={{ value: yLabel, angle: -90, position: "insideLeft", fontSize: 11 }} />
        <Tooltip formatter={(v) => Number(v).toFixed(3)} contentStyle={tooltipStyle} />
        <Line dataKey="y" stroke={color} dot={false} strokeWidth={2.5} name={yLabel} isAnimationActive={ANIMATE} />
        {diagonal && <Line dataKey="d" stroke={GREY} dot={false} strokeDasharray="4 4" name="random guessing" isAnimationActive={ANIMATE} />}
      </LineChart>
    </ResponsiveContainer>
  );
}
