// Component tests: the pages render API data in plain language, submit forms and show errors.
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
  probability_histogram: [{ range: "0.0-0.1", customers: 8000 }], activity_status: { active: 15000, ported_out: 1000 },
  model_version: "2.0.0-test", operators: [{ operator: "Jio", customers: 5000, churn_rate: 0.18, avg_churn_probability: 0.19,
    high_risk_customers: 400, revenue_at_risk: 3000000, avg_arpu: 380 }],
};
const MODEL_INFO = { model_version: "a89d8bcff4351c726904300d2087976ccdb53a1b", trained_at: "2026-12-01T03:42:18+00:00",
  metrics: { recall: 0.643, precision: 0.401, pr_auc: 0.47, roc_auc: 0.79 }, quality_gate: { passed: true } };
const OPTIONS = { operators: ["Jio", "Airtel", "Vi"], circles: ["Kerala", "Delhi", "Karnataka", "Assam"], plan_types: ["balanced", "budget", "data_heavy", "voice_heavy"] };
const PREDICTION = {
  customer_id: null, churn_probability: 0.9111, risk_level: "High", predicted_churn: true, segment: "Regular customers",
  revenue_at_risk: 2329.5, model_version: "a89d8bcff4351c726904300d2087976ccdb53a1b",
  explanation: { output_space: "log-odds", note: "They explain the model's reasoning, not proven causes of churn.",
    top_factors: [{ feature: "usage_change_pct", value: -52, contribution: 0.9, effect: "increases risk" }],
    increasing: [{ feature: "usage_change_pct", value: -52, contribution: 0.9, effect: "increases risk" }],
    decreasing: [{ feature: "tenure_months", value: 37, contribution: -0.2, effect: "decreases risk" }] },
  recommendations: [{ action: "Send a recharge reminder", reason: "No recharge for a long time.", priority: "High" }],
};

// Fake API: answers by URL; individual tests can override responses.
function mockApi(overrides = {}) {
  const routes = { "/api/model-info": MODEL_INFO, "/api/analytics/overview": OVERVIEW,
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
const postedBody = () => JSON.parse(globalThis.fetch.mock.calls.find(([url]) => url === "/api/predict")[1].body);

afterEach(() => vi.restoreAllMocks());

describe("Churn Retention app", () => {
  it("shows all seven pages in the navigation, grouped", async () => {
    mockApi();
    renderAt("/");
    for (const name of ["Start here", "Overview dashboard", "Check one customer", "Explain existing customers",
      "Score many customers", "Customer insights", "How good is the model?"]) {
      expect(screen.getByRole("link", { name: new RegExp(name.replace("?", "\\?")) })).toBeInTheDocument();
    }
    // The long Git commit is shortened for people: v + 7 characters.
    expect(await screen.findByText(/version a89d8bc · trained 2026-12-01/)).toBeInTheDocument();
  });

  it("start page explains the platform with live numbers and a glossary", async () => {
    mockApi();
    renderAt("/");
    expect(await screen.findByText("Know which customers will leave, before they do.")).toBeInTheDocument();
    expect(await screen.findByText("₹1.51 Cr")).toBeInTheDocument();
    expect(screen.getByText("How it works")).toBeInTheDocument();
    expect(screen.getByText(/Words used on this site/)).toBeInTheDocument();
    expect(screen.getAllByText(/factor influence score/).length).toBeGreaterThan(0);
  });

  it("dashboard shows plain-language KPIs and takeaways from the API", async () => {
    mockApi();
    renderAt("/dashboard");
    expect(await screen.findByText("Actually left")).toBeInTheDocument();
    expect(screen.getAllByText("20,000").length).toBeGreaterThan(0);
    expect(screen.getAllByText("3,658").length).toBeGreaterThan(0);
    expect(screen.getByText("₹1.51 Cr")).toBeInTheDocument();
    expect(await screen.findByText("64%")).toBeInTheDocument();      // model catches 64% of leavers
    expect(screen.getAllByText("What this shows").length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "What is Revenue at risk?" })).toBeInTheDocument();
  });

  it("shows an error state when the API fails", async () => {
    mockApi({ "/api/analytics/overview": new Error("Model is not loaded") });
    renderAt("/dashboard");
    expect(await screen.findByRole("alert")).toHaveTextContent("Model is not loaded");
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("submits the prediction form and explains the result in plain words", async () => {
    mockApi();
    renderAt("/predict");
    await userEvent.click(await screen.findByRole("button", { name: "Predict churn risk" }));
    expect(await screen.findByTestId("probability")).toHaveTextContent("91.1%");
    expect(screen.getByText("High risk: act now")).toBeInTheDocument();
    expect(screen.getByText("Change in usage: -52 %")).toBeInTheDocument();
    expect(screen.getByText("Send a recharge reminder")).toBeInTheDocument();
    expect(screen.getByText(/not proven causes/)).toBeInTheDocument();
    expect(postedBody().operator).toBe("Jio");
  });

  it("one-click example fills the form and predicts", async () => {
    mockApi();
    renderAt("/predict");
    await userEvent.click(await screen.findByRole("button", { name: /Loyal customer/ }));
    expect(await screen.findByTestId("probability")).toBeInTheDocument();
    expect(postedBody()).toMatchObject({ operator: "Airtel", tenure_months: 60 });
  });

  it("filters existing customers by region and shows why customers there are at risk", async () => {
    const reasons = (circle) => ({ circle, risk: "High", customers: 120, revenue_at_risk: 900000,
      network: circle ? { network_status: "worse" } : null, reasons: [{ reason: "Network problems", customers: 22, share: 0.18,
        rest_of_india_share: circle ? 0.05 : null, clear_difference: Boolean(circle), typical_action: "Escalate call drops" }] });
    mockApi({ "/api/options": { ...OPTIONS, circles: ["Kerala", "Jammu & Kashmir"] },
      "/api/analytics/retention?risk=High": reasons(null),
      "/api/analytics/retention?risk=High&circle=Jammu+%26+Kashmir": reasons("Jammu & Kashmir"),
      "/api/customers": { total: 1, offset: 0, limit: 10, customers: [{ customer_id: "SIM-000001", operator: "Jio", circle: "Jammu & Kashmir",
        churn_probability: 0.8, risk_level: "High", revenue_at_risk: 9000, main_reason: "Network problems", first_action: "Escalate weak signal",
        evidence: "signal -110 dBm", other_reasons: "Late recharge" }] } });
    renderAt("/explain");
    expect(await screen.findByText(/at risk: All India/)).toBeInTheDocument();
    await screen.findByRole("option", { name: "Jammu & Kashmir" });
    await userEvent.selectOptions(screen.getByLabelText("Region"), "Jammu & Kashmir");
    expect(await screen.findByText("clearly different")).toBeInTheDocument();
    expect(await screen.findByText("Escalate weak signal")).toBeInTheDocument();
    expect(screen.getByText("Also: Late recharge")).toBeInTheDocument();
    expect(globalThis.fetch.mock.calls.some(([url]) => url.startsWith("/api/customers") && url.includes("circle=Jammu+%26+Kashmir"))).toBe(true);
  });

  it("shows validation errors from the API on the prediction page", async () => {
    mockApi({ "/api/predict": new Error("Unknown operator value(s): FakeTel") });
    renderAt("/predict");
    await userEvent.click(await screen.findByRole("button", { name: "Predict churn risk" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("FakeTel");
  });

  it("uploads a CSV for bulk prediction and shows friendly reasons", async () => {
    mockApi({ "/api/predict/bulk": { summary: { rows: 2, predicted_churners: 1, revenue_at_risk_total: 5000,
      avg_churn_probability: 0.5, risk_distribution: { Low: 1, Medium: 0, High: 1 } }, model_version: "2.0.0-test",
      rows: [{ customer_id: "A", churn_probability: 0.9, risk_level: "High", segment: "S", revenue_at_risk: 4000,
        top_risk_factors: "usage_change_pct; days_since_last_recharge", recommended_action: "Re-activation campaign" }] } });
    renderAt("/bulk");
    expect(screen.queryByText(/python -m/)).not.toBeInTheDocument();
    expect(await screen.findByText("Normal month")).toBeInTheDocument();
    const file = new File(["customer_id,operator\nA,Jio\n"], "customers.csv", { type: "text/csv" });
    await userEvent.upload(screen.getByLabelText("CSV file"), file);
    await userEvent.click(screen.getByRole("button", { name: "Predict churn" }));
    await waitFor(() => expect(screen.getByText("Re-activation campaign")).toBeInTheDocument());
    expect(screen.getByText("Change in usage, Days since last recharge")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download results (CSV)" })).toBeInTheDocument();
  });
});
