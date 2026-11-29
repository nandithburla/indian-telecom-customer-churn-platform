// App layout: sidebar navigation + the six sections, each on its own route.
// Pages are loaded lazily (only when opened), so the first screen downloads less code.
import { lazy, Suspense } from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import { api } from "./api/client.js";
import { Loading } from "./components/ui.jsx";
import { useApi } from "./hooks/useApi.js";

const DashboardPage = lazy(() => import("./pages/DashboardPage.jsx"));
const PredictPage = lazy(() => import("./pages/PredictPage.jsx"));
const ExplainPage = lazy(() => import("./pages/ExplainPage.jsx"));
const AnalyticsPage = lazy(() => import("./pages/AnalyticsPage.jsx"));
const BulkPage = lazy(() => import("./pages/BulkPage.jsx"));
const ModelPage = lazy(() => import("./pages/ModelPage.jsx"));

export const SECTIONS = [
  { path: "/", label: "Executive dashboard", element: <DashboardPage /> },
  { path: "/predict", label: "Customer prediction", element: <PredictPage /> },
  { path: "/explain", label: "Prediction explanation", element: <ExplainPage /> },
  { path: "/analytics", label: "Customer analytics", element: <AnalyticsPage /> },
  { path: "/bulk", label: "Bulk prediction", element: <BulkPage /> },
  { path: "/model", label: "Model insights", element: <ModelPage /> },
];

export default function App() {
  const info = useApi(api.modelInfo);
  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">CR</span>
          <div><strong>Churn Retention</strong><small>Indian prepaid telecom</small></div>
        </div>
        <nav>
          {SECTIONS.map((s) => (
            <NavLink key={s.path} to={s.path} end className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
              {s.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-footer">
          <span className={`status-dot ${info.data ? "online" : "offline"}`} />
          {info.data ? `Model ${info.data.model_version}` : info.loading ? "Connecting…" : "Model offline"}
          <p>Simulated data for demonstration. Not real operator customer records.</p>
        </div>
      </aside>
      <main className="content">
        <Suspense fallback={<Loading text="Loading page…" />}>
          <Routes>
            {SECTIONS.map((s) => (
              <Route key={s.path} path={s.path} element={<><h1 className="page-title">{s.label}</h1>{s.element}</>} />
            ))}
            <Route path="*" element={<p>Page not found.</p>} />
          </Routes>
        </Suspense>
      </main>
    </div>
  );
}
