// All calls to the backend live here, so pages never build URLs themselves.
// Relative "/api" paths work both in development (Vite proxy) and production (Nginx).

// Sends a request and turns API errors into readable messages.
async function request(path, options = {}) {
  const response = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const body = await response.json().catch(() => ({}));

  if (!response.ok) {
    // FastAPI validation errors come as a list. Other errors come as a string.
    const detail = Array.isArray(body.detail)
      ? body.detail.map((d) => `${d.loc.at(-1)}: ${d.msg}`).join("; ")
      : body.detail || `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return body;
}

// Gets the valid operators and circles for the form dropdowns.
export const getOptions = () => request("/options");

// Gets the active model version and its test metrics.
export const getModelInfo = () => request("/model-info");

// Sends one customer and returns churn probability and risk level.
export const predictChurn = (customer) =>
  request("/predict", { method: "POST", body: JSON.stringify(customer) });
