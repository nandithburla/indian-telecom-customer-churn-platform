// Top-level layout: header with the active model version, then the page content.
import { useEffect, useState } from "react";
import { getModelInfo } from "./api/client.js";
import PredictionPage from "./pages/PredictionPage.jsx";

export default function App() {
  const [modelInfo, setModelInfo] = useState(null);

  // Loads model details once, when the app opens.
  useEffect(() => {
    getModelInfo().then(setModelInfo).catch(() => setModelInfo(null));
  }, []);

  return (
    <div className="app">
      <header className="app-header">
        <div>
          <h1>Churn Retention Platform</h1>
          <p className="subtitle">Indian prepaid telecom · churn risk prediction</p>
        </div>
        {/* Shows which model is serving predictions, so a new deployment is visible. */}
        <span className="model-badge">
          {modelInfo ? `Model ${modelInfo.model_version}` : "Model offline"}
        </span>
      </header>

      <main>
        <PredictionPage />
      </main>

      <footer className="app-footer">
        Trained on simulated data for demonstration. Not real operator customer data.
      </footer>
    </div>
  );
}
