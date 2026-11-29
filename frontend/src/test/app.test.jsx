// Component tests: the pages render API data, submit forms and show errors.
// fetch is replaced by a small fake server, so these tests do not need the backend.
// (The real backend integration is covered by the end-to-end tests.)
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../App.jsx";

const OVERVIEW = {
  total_customers: 20000, churned_customers: 3658, churn_rate: 0.1829, predicted_churners: 5792,
  risk_distribution: { Low: 10303, Medium: 7866, High: 1831 }, high_risk_customers: 1831,
  revenue_at_risk_total: 15077998, monthly_revenue_total: 1, avg_churn_probability: 0.2,
  probability_histogram: [{ range: "0.0-0.1", customers: 8000 }], activity_status: { active: 15000 },
  model_version: "2.0.0-test", operators: [{ operator: "Jio", customers: 5000, churn_rate: 0.18, avg_churn_probability: 0.19,
    high_risk_customers: 400, revenue_at_risk: 3000000, avg_arpu: 380 }],
};
const OPTIONS = { operators: ["Jio", "Airtel"], circles: ["Kerala", "Delhi"], plan_types: ["balanced", "budget"] };
const PREDICTION = {
  customer_id: null, churn_probability: 0.9111, risk_level: "High", predicted_churn: true, segment: "Regular customers",
  revenue_at_risk: 2329.5, model_version: "2.0.0-test",
  explanation: { output_space: "log-odds", note: "They explain the model's reasoning, not proven causes of churn.",
    top_factors: [{ feature: "usage_change_pct", value: -52, contribution: 0.9, effect: "increases risk" }],
    increasing: [{ feature: "usage_change_pct", value: -52, contribution: 0.9, effect: "increases risk" }],
    decreasing: [{ feature: "tenure_months", value: 37, contribution: -0.2, effect: "decreases risk" }] },
  recommendations: [{ action: "Send a recharge reminder", reason: "No recharge for a long time.", priority: "High" }],
};

// Fake API: answers by URL; individual tests can override responses.
function mockApi(overrides = {}) {
  const routes = { "/api/model-info": { model_version: "2.0.0-test" }, "/api/analytics/overview": OVERVIEW,
    "/api/options": OPTIONS, "/api/predict": PREDICTION, ...overrides };
  globalThis.fetch = vi.fn(async (url) => {
    // Longest matching route wins, so "/api/predict/bulk" is not answered by "/api/predict".
    const key = Object.keys(routes).filter((k) => url.startsWith(k)).sort((a, b) => b.length - a.length)[0];
    const value = routes[key];
    if (value instanceof Error) {
      return new Response(JSON.stringify({ detail: value.message }), { status: 422, headers: { "content-type": "application/json" } });
    }
    return new Response(JSON.stringify(value ?? {}), { status: value ? 200 : 404, headers: { "content-type": "application/json" } });
  });
}

const renderAt = (path) => render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);

afterEach(() => vi.restoreAllMocks());

describe("Churn Retention app", () => {
  it("shows all six sections in the navigation", async () => {
    mockApi();
    renderAt("/");
    for (const name of ["Executive dashboard", "Customer prediction", "Prediction explanation",
      "Customer analytics", "Bulk prediction", "Model insights"]) {
      expect(screen.getByRole("link", { name })).toBeInTheDocument();
    }
  });

  it("renders dashboard KPIs from the API", async () => {
    mockApi();
    renderAt("/");
    expect(await screen.findByText("20,000")).toBeInTheDocument();
    expect(screen.getByText("3,658")).toBeInTheDocument();
    expect(screen.getByText("₹1.51 Cr")).toBeInTheDocument();
    expect(screen.getAllByText("2.0.0-test").length).toBeGreaterThan(0);
  });

  it("shows an error state when the API fails", async () => {
    mockApi({ "/api/analytics/overview": new Error("Model is not loaded") });
    renderAt("/");
    expect(await screen.findByRole("alert")).toHaveTextContent("Model is not loaded");
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("submits the prediction form and shows the result with explanation", async () => {
    mockApi();
    renderAt("/predict");
    const button = await screen.findByRole("button", { name: "Predict churn risk" });
    await userEvent.click(button);
    expect(await screen.findByTestId("probability")).toHaveTextContent("91.1%");
    expect(screen.getAllByText("High risk").length).toBeGreaterThan(0);
    expect(screen.getByText("Send a recharge reminder")).toBeInTheDocument();
    expect(screen.getByText(/not proven causes/)).toBeInTheDocument();
    const [, options] = globalThis.fetch.mock.calls.find(([url]) => url === "/api/predict");
    expect(JSON.parse(options.body).operator).toBe("Jio");
  });

  it("shows validation errors from the API on the prediction page", async () => {
    mockApi({ "/api/predict": new Error("Unknown operator value(s): FakeTel") });
    renderAt("/predict");
    await userEvent.click(await screen.findByRole("button", { name: "Predict churn risk" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("FakeTel");
  });

  it("uploads a CSV for bulk prediction and shows the summary", async () => {
    mockApi({ "/api/predict/bulk": { summary: { rows: 2, predicted_churners: 1, revenue_at_risk_total: 5000,
      avg_churn_probability: 0.5, risk_distribution: { Low: 1, Medium: 0, High: 1 } }, model_version: "2.0.0-test",
      rows: [{ customer_id: "A", churn_probability: 0.9, risk_level: "High", segment: "S", revenue_at_risk: 4000,
        top_risk_factors: "usage_change_pct", recommended_action: "Re-activation campaign" }] } });
    renderAt("/bulk");
    const file = new File(["customer_id,operator\nA,Jio\n"], "customers.csv", { type: "text/csv" });
    await userEvent.upload(await screen.findByLabelText("CSV file"), file);
    await userEvent.click(screen.getByRole("button", { name: "Predict churn" }));
    await waitFor(() => expect(screen.getByText("Re-activation campaign")).toBeInTheDocument());
    expect(screen.getByRole("button", { name: "Download results (CSV)" })).toBeInTheDocument();
  });
});
