// App layout: sidebar navigation (grouped by what the visitor wants to do) + the pages.
// Pages are loaded lazily (only when opened), so the first screen downloads less code.
// On phones the sidebar becomes a top bar with a "Menu" button.
import { lazy, Suspense, useEffect, useState } from "react";
import { NavLink, Route, Routes, useLocation } from "react-router-dom";
import { api } from "./api/client.js";
import { Loading } from "./components/ui.jsx";
import { useApi } from "./hooks/useApi.js";
import { shortVersion } from "./utils/glossary.js";

const HomePage = lazy(() => import("./pages/HomePage.jsx"));
const DashboardPage = lazy(() => import("./pages/DashboardPage.jsx"));
const PredictPage = lazy(() => import("./pages/PredictPage.jsx"));
const ExplainPage = lazy(() => import("./pages/ExplainPage.jsx"));
const AnalyticsPage = lazy(() => import("./pages/AnalyticsPage.jsx"));
const BulkPage = lazy(() => import("./pages/BulkPage.jsx"));
const ModelPage = lazy(() => import("./pages/ModelPage.jsx"));

// Every page: menu group, icon, menu label, page title and a one-line subtitle.
export const SECTIONS = [
  { path: "/", group: "Start", icon: "🏠", label: "Start here", title: "Customer churn prediction & retention",
    subtitle: "Find prepaid customers who are about to leave, understand why, and keep them.", element: <HomePage /> },
  { path: "/dashboard", group: "Start", icon: "📊", label: "Overview dashboard", title: "Overview dashboard",
    subtitle: "The whole customer base at a glance: who left, who may leave, and how much money is at stake.", element: <DashboardPage /> },
  { path: "/predict", group: "Predict", icon: "🔮", label: "Check one customer", title: "Check one customer",
    subtitle: "Enter a customer's details (or pick an example) to see their chance of leaving, why, and what to do.", element: <PredictPage /> },
  { path: "/explain", group: "Predict", icon: "🔍", label: "Explain existing customers", title: "Explain existing customers",
    subtitle: "Pick any customer from the customer base to see the reasons behind their risk.", element: <ExplainPage /> },
  { path: "/bulk", group: "Predict", icon: "📁", label: "Score many customers", title: "Score many customers at once",
    subtitle: "Upload a spreadsheet (CSV file) and get the risk of every customer in it.", element: <BulkPage /> },
  { path: "/analytics", group: "Understand", icon: "🗺️", label: "Customer insights", title: "Customer insights",
    subtitle: "Where churn is highest, which customer groups leave most, and what a price increase would do.", element: <AnalyticsPage /> },
  { path: "/model", group: "Understand", icon: "🧠", label: "How good is the model?", title: "How good is the model?",
    subtitle: "How the prediction model was chosen and tested, in simple terms first and full detail below.", element: <ModelPage /> },
];

const GROUPS = ["Start", "Predict", "Understand"];

export default function App() {
  const info = useApi(api.modelInfo);
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();

  // Close the phone menu and go to the top whenever the page changes.
  useEffect(() => {
    setMenuOpen(false);
    window.scrollTo?.(0, 0);
  }, [location.pathname]);

  return (
    <div className="layout">
      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <div className="sidebar-top">
          <NavLink to="/" className="brand" end>
            <span className="brand-mark" aria-hidden="true">📡</span>
            <div><strong>Churn Retention</strong><small>Indian prepaid telecom</small></div>
          </NavLink>
          <button className="menu-btn" aria-expanded={menuOpen} aria-controls="main-nav"
            onClick={() => setMenuOpen(!menuOpen)}>{menuOpen ? "Close" : "Menu"}</button>
        </div>
        <nav id="main-nav" aria-label="Main">
          {GROUPS.map((g) => (
            <div className="nav-group" key={g}>
              <span className="nav-group-title">{g}</span>
              {SECTIONS.filter((s) => s.group === g).map((s) => (
                <NavLink key={s.path} to={s.path} end className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
                  <span className="nav-icon" aria-hidden="true">{s.icon}</span>{s.label}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="model-status">
            <span className={`status-dot ${info.data ? "online" : "offline"}`} />
            {info.data
              ? <span>Model online<br /><small>version {shortVersion(info.data.model_version)} · trained {info.data.trained_at?.slice(0, 10)}</small></span>
              : info.loading ? "Connecting…" : "Model offline"}
          </div>
          <p>All customer data is simulated for demonstration. No real operator records are used.</p>
        </div>
      </aside>
      <main className="content">
        <Suspense fallback={<Loading text="Loading page…" />}>
          <Routes>
            {SECTIONS.map((s) => (
              <Route key={s.path} path={s.path} element={
                <>
                  <header className="page-header">
                    <h1 className="page-title">{s.title}</h1>
                    <p className="page-subtitle">{s.subtitle}</p>
                  </header>
                  {s.element}
                </>
              } />
            ))}
            <Route path="*" element={<p>Page not found.</p>} />
          </Routes>
        </Suspense>
      </main>
    </div>
  );
}
