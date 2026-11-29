// Chart components built on Recharts. Every chart receives real API data as props.
import {
  Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { RISK_COLORS, label, num, pct, rupees } from "../utils/format.js";

const BLUE = "#2f6fdc";
const GREY = "#9aa8bd";

// Charts draw immediately (no grow-in animation): numbers are visible at once,
// and screenshots and tests always show the final chart.
const ANIMATE = false;

// Number formats for chart axes and tooltips.
const FORMATS = {
  pct: (v) => pct(v),
  rupees,
  score: (v) => Number(v).toFixed(2),     // model scores such as AUC or SHAP values
  number: (v) => num(v),
};

// Generic vertical bar chart. valueType decides how numbers are shown;
// domain can fix the axis range (e.g. [0, 1] for AUC scores).
export function BarSeries({ data, x, y, valueType = "number", height = 260, color = BLUE, y2, color2 = GREY, domain }) {
  const fmt = FORMATS[valueType] || FORMATS.number;
  const rotate = data.length > 6;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 12, left: 4, bottom: 8 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey={x} tick={{ fontSize: 11 }} interval={0} angle={rotate ? -35 : 0}
          textAnchor={rotate ? "end" : "middle"} height={rotate ? 90 : 30} />
        <YAxis tickFormatter={fmt} tick={{ fontSize: 11 }} width={60} domain={domain || [0, "auto"]} />
        <Tooltip formatter={(v, name) => [fmt(v), label(name)]} />
        {y2 && <Legend formatter={label} verticalAlign="top" height={28} />}
        <Bar dataKey={y} fill={color} radius={[4, 4, 0, 0]} isAnimationActive={ANIMATE} />
        {y2 && <Bar dataKey={y2} fill={color2} radius={[4, 4, 0, 0]} isAnimationActive={ANIMATE} />}
      </BarChart>
    </ResponsiveContainer>
  );
}

// Churn rate per value range of one feature ("bucket"), from /api/analytics/behaviour.
export function BucketChart({ buckets, height = 220 }) {
  return <BarSeries data={buckets} x="bucket" y="churn_rate" valueType="pct" height={height} />;
}

export function RiskDonut({ distribution, height = 240 }) {
  const data = Object.entries(distribution).map(([name, value]) => ({ name, value }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <PieChart>
        <Pie data={data} dataKey="value" nameKey="name" innerRadius="55%" outerRadius="85%" paddingAngle={2} isAnimationActive={ANIMATE}>
          {data.map((d) => <Cell key={d.name} fill={RISK_COLORS[d.name]} />)}
        </Pie>
        <Tooltip formatter={(v) => num(v)} />
        <Legend />
      </PieChart>
    </ResponsiveContainer>
  );
}

// SHAP contributions: red bars push risk up, green bars push it down.
export function ShapChart({ factors, height }) {
  const data = factors.map((f) => ({ ...f, name: label(f.feature) }));
  return (
    <ResponsiveContainer width="100%" height={height || Math.max(180, data.length * 34)}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 4 }}>
        <CartesianGrid strokeDasharray="3 3" horizontal={false} />
        <XAxis type="number" tick={{ fontSize: 11 }} />
        <YAxis type="category" dataKey="name" width={190} tick={{ fontSize: 11 }} />
        <Tooltip formatter={(v) => [Number(v).toFixed(3), "SHAP contribution"]}
          labelFormatter={(l, p) => `${l} = ${p?.[0]?.payload?.value ?? "–"}`} />
        <Bar dataKey="contribution" isAnimationActive={ANIMATE}>
          {data.map((d) => <Cell key={d.feature} fill={d.contribution > 0 ? "#d63b3b" : "#1e9e5a"} />)}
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
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="x" type="number" domain={[0, 1]} tick={{ fontSize: 11 }}
          label={{ value: xLabel, position: "insideBottom", offset: -8, fontSize: 11 }} />
        <YAxis domain={[0, 1]} tick={{ fontSize: 11 }}
          label={{ value: yLabel, angle: -90, position: "insideLeft", fontSize: 11 }} />
        <Tooltip formatter={(v) => Number(v).toFixed(3)} />
        <Line dataKey="y" stroke={color} dot={false} strokeWidth={2} name={yLabel} isAnimationActive={ANIMATE} />
        {diagonal && <Line dataKey="d" stroke={GREY} dot={false} strokeDasharray="4 4" name="random" isAnimationActive={ANIMATE} />}
      </LineChart>
    </ResponsiveContainer>
  );
}
