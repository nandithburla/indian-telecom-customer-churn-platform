// Small formatting helpers used across the dashboard.

// 0.1834 -> "18.3%"
export const pct = (value, digits = 1) =>
  value === null || value === undefined ? "–" : `${(value * 100).toFixed(digits)}%`;

// 1234567 -> "12,34,567" (Indian digit grouping)
export const num = (value, digits = 0) =>
  value === null || value === undefined
    ? "–"
    : Number(value).toLocaleString("en-IN", { maximumFractionDigits: digits, minimumFractionDigits: digits });

// Rupees with lakh / crore for large amounts: 15077998 -> "₹1.51 Cr"
export function rupees(value) {
  if (value === null || value === undefined) return "–";
  const v = Number(value);
  if (Math.abs(v) >= 1e7) return `₹${(v / 1e7).toFixed(2)} Cr`;
  if (Math.abs(v) >= 1e5) return `₹${(v / 1e5).toFixed(2)} L`;
  return `₹${num(v)}`;
}

// "days_since_last_recharge" -> "Days since last recharge", "pr_auc" -> "PR-AUC"
export const label = (name) => {
  const metric = { pr_auc: "PR-AUC", roc_auc: "ROC-AUC" }[name];
  if (metric) return metric;
  const text = String(name).replaceAll("_", " ").replace(/\bpct\b/, "%").replace(/\bgb\b/, "GB").replace(/\barpu\b/, "ARPU");
  return text.charAt(0).toUpperCase() + text.slice(1);
};

// Converts rows (array of objects) to CSV text for downloading.
export function toCsv(rows) {
  if (!rows?.length) return "";
  const columns = Object.keys(rows[0]);
  const escape = (v) => {
    const s = v === null || v === undefined ? "" : String(v);
    return /[",\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
  };
  return [columns.join(","), ...rows.map((r) => columns.map((c) => escape(r[c])).join(","))].join("\n");
}

export const RISK_COLORS = { Low: "#16a34a", Medium: "#d97706", High: "#dc2626" };
