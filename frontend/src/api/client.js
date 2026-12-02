// All calls to the backend live here, so pages never build URLs themselves.
// Relative "/api" paths work in development (Vite proxy) and production (Nginx).

// Sends a request and turns API errors into readable messages.
async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`/api${path}`, options);
  } catch {
    throw new Error("Cannot reach the server. Is the backend running?");
  }
  const isJson = (response.headers.get("content-type") || "").includes("application/json");
  const body = isJson ? await response.json().catch(() => ({})) : await response.text();

  if (!response.ok) {
    // FastAPI validation errors come as a list; other errors as a string.
    const detail = body && Array.isArray(body.detail)
      ? body.detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join("; ")
      : body?.detail || `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return body;
}

const postJson = (path, data) =>
  request(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });

// Uploads a file as multipart form data (used for CSV uploads).
const postFile = (path, file) => {
  const form = new FormData();
  form.append("file", file);
  return request(path, { method: "POST", body: form });
};

// { risk: "High", circle: "" } -> "risk=High"
const query = (params) =>
  new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v !== undefined)).toString();

export const api = {
  options: () => request("/options"),
  predict: (customer) => postJson("/predict", customer),
  predictBulk: (file) => postFile("/predict/bulk", file),
  // Empty filters are left out of the URL; names such as "Jammu & Kashmir" are encoded safely.
  customers: ({ limit = 25, offset = 0, ...filters } = {}) => request(`/customers?${query({ limit, offset, ...filters })}`),
  retention: (filters) => request(`/analytics/retention?${query(filters)}`),
  customer: (id) => request(`/customers/${encodeURIComponent(id)}`),
  explain: (id) => request(`/explain/${encodeURIComponent(id)}`),
  overview: () => request("/analytics/overview"),
  circles: () => request("/analytics/circles"),
  segments: () => request("/analytics/segments"),
  revenueRisk: () => request("/analytics/revenue-risk"),
  behaviour: () => request("/analytics/behaviour"),
  tariffImpact: () => request("/analytics/tariff-impact"),
  modelInfo: () => request("/model-info"),
  modelMetrics: () => request("/model-metrics"),
  modelHistory: () => request("/model-history"),
  drift: () => request("/drift"),
  driftCheck: (file) => postFile("/drift/check", file),
  outcomes: (file) => postFile("/monitoring/outcomes", file),
};
