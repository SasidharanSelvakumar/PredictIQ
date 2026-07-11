/**
 * App.jsx — Root Application Component
 * ======================================
 *
 * WHAT THIS COMPONENT DOES:
 *   The top-level component that:
 *   1. Manages global state: model metrics, API health status, active tab
 *   2. Fetches data on mount (getModelInfo, checkHealth)
 *   3. Renders the page header with status indicator
 *   4. Renders tab navigation (Dashboard / Predict / History)
 *   5. Renders the active tab's content
 *   6. Shows an error banner if the API is unreachable
 *
 * STATE (useState):
 *   - modelData:   Object — full response from GET /model-info
 *   - health:      Object — response from GET /health
 *   - activeTab:   string — which tab is currently visible
 *   - apiError:    string — set if checkHealth() fails
 *   - loading:     boolean — true while initial data loads
 *
 * DATA FLOW (top-down):
 *   App fetches data → stores in state → passes down as props:
 *
 *   App.jsx
 *   ├── MetricsCards  ← receives: metrics (object with accuracy, recall, etc.)
 *   ├── RocCurve      ← receives: rocData (object with fpr[], tpr[], auc)
 *   ├── ConfusionMatrix ← receives: matrix (object with TP, TN, FP, FN)
 *   ├── PredictionForm  ← receives: onPredict callback
 *   └── PredictionHistory ← no props (fetches its own data)
 *
 * WHAT IS useEffect?
 *   useEffect(() => { ... }, []) with empty deps runs once after the
 *   first render — equivalent to "on component mount". This is where we
 *   make the initial API calls to load model data and check health.
 *   We don't want to fetch data on every render, only when the component
 *   first appears on screen — empty [] achieves that.
 */

import React, { useState, useEffect } from "react";
import { getModelInfo, checkHealth }  from "./api/client";
import MetricsCards      from "./components/MetricsCards";
import RocCurve          from "./components/RocCurve";
import ConfusionMatrix   from "./components/ConfusionMatrix";
import PredictionForm    from "./components/PredictionForm";
import PredictionHistory from "./components/PredictionHistory";

// ─── Tab config ───────────────────────────────────────────────────────────────
const TABS = [
  { id: "dashboard", label: "📊 Dashboard" },
  { id: "predict",   label: "🔍 Predict"   },
  { id: "history",   label: "📋 History"   },
];

// ─── Main App ─────────────────────────────────────────────────────────────────
export default function App() {
  // Global state
  const [modelData,  setModelData]  = useState(null);
  const [health,     setHealth]     = useState(null);
  const [activeTab,  setActiveTab]  = useState("dashboard");
  const [apiError,   setApiError]   = useState(null);
  const [loading,    setLoading]    = useState(true);

  /**
   * useEffect with [] runs once on mount.
   * Fetches health and model info in parallel using Promise.all —
   * both requests start simultaneously, we wait for both to finish.
   * This is faster than awaiting them sequentially.
   */
  useEffect(() => {
    async function loadInitialData() {
      setLoading(true);

      // Run both API calls in parallel for faster initial load
      const [healthResult, modelResult] = await Promise.all([
        checkHealth(),
        getModelInfo(),
      ]);

      // Handle health check result
      if (healthResult.error) {
        setApiError(
          "Cannot reach the API. " +
          "Make sure the FastAPI server is running (locally: uvicorn on port 8000, Docker: port 80)."
        );
      } else {
        setHealth(healthResult);
        setApiError(null);
      }

      // Handle model info result
      if (!modelResult.error) {
        setModelData(modelResult);
      }

      setLoading(false);
    }

    loadInitialData();
  }, []); // Empty array = run once on mount only

  // Derived data passed to child components
  const metrics = modelData
    ? {
        accuracy:      modelData.accuracy,
        precision:     modelData.precision,
        recall:        modelData.recall,
        f1:            modelData.f1,
        roc_auc:       modelData.roc_auc,
        model_name:    modelData.model_name,
        training_date: modelData.training_date,
        dataset_size:  modelData.dataset_size,
      }
    : null;

  const rocData = modelData?.roc_curve || null;
  const matrix  = modelData?.confusion_matrix || null;

  // ─── Render ──────────────────────────────────────────────────────────────────
  return (
    <div style={{
      minHeight:  "100vh",
      background: "#f1f5f9",
      fontFamily: "'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif",
      color:      "#1e293b",
    }}>

      {/* ═══ HEADER ═══════════════════════════════════════════════════════════ */}
      <header style={{
        background:   "#0f172a",
        padding:      "0 32px",
        display:      "flex",
        alignItems:   "center",
        height:       "60px",
        gap:          "16px",
        boxShadow:    "0 2px 12px #00000040",
        position:     "sticky",
        top:          0,
        zIndex:       100,
      }}>
        {/* Logo + app name */}
        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          <span style={{ fontSize: "22px" }}>🛡️</span>
          <span style={{ color: "#f1f5f9", fontWeight: 800,
                         fontSize: "18px", letterSpacing: "-0.02em" }}>
            PredictIQ
          </span>
          <span style={{ color: "#475569", fontSize: "13px",
                         fontWeight: 400, marginTop: "2px" }}>
            Fraud Detection
          </span>
        </div>

        {/* Spacer */}
        <div style={{ flex: 1 }} />

        {/* Model name */}
        {health && !health.error && (
          <span style={{ fontSize: "12px", color: "#94a3b8" }}>
            Model: <strong style={{ color: "#cbd5e1" }}>
              {health.model || "—"}
            </strong>
            {" "}| AUC: <strong style={{ color: "#cbd5e1" }}>
              {health.model_auc ?? "—"}
            </strong>
          </span>
        )}

        {/* Status indicator — green dot = connected, red = not reachable */}
        <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
          <span style={{
            width:        "10px",
            height:       "10px",
            borderRadius: "50%",
            background:   apiError ? "#ef4444" : "#22c55e",
            display:      "inline-block",
            boxShadow:    apiError
              ? "0 0 8px #ef444480"
              : "0 0 8px #22c55e80",
            animation:    apiError ? "none" : "pulse 2s infinite",
          }} />
          <span style={{ fontSize: "12px",
                         color: apiError ? "#ef4444" : "#22c55e" }}>
            {apiError ? "Disconnected" : "API Connected"}
          </span>
        </div>
      </header>

      {/* ═══ ERROR BANNER ══════════════════════════════════════════════════════ */}
      {apiError && (
        <div style={{
          background: "#fef2f2",
          borderBottom: "2px solid #fca5a5",
          padding: "12px 32px",
          display: "flex",
          alignItems: "center",
          gap: "10px",
          fontSize: "14px",
          color: "#b91c1c",
        }}>
          <span style={{ fontSize: "18px" }}>⚠️</span>
          <strong>API Unreachable:</strong> {apiError}
          <span style={{ color: "#64748b", marginLeft: "8px" }}>
            Run:{" "}
            <code style={{ background: "#fee2e2", padding: "2px 6px",
                           borderRadius: "4px", fontSize: "12px" }}>
              uvicorn backend.main:app --port 8000
            </code>
            {" "}or{" "}
            <code style={{ background: "#fee2e2", padding: "2px 6px",
                           borderRadius: "4px", fontSize: "12px" }}>
              docker-compose up
            </code>
          </span>
        </div>
      )}

      {/* ═══ TAB NAVIGATION ═══════════════════════════════════════════════════ */}
      <div style={{
        background:   "#ffffff",
        borderBottom: "1px solid #e2e8f0",
        padding:      "0 32px",
        display:      "flex",
        gap:          "0",
      }}>
        {TABS.map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            style={{
              padding:     "16px 24px",
              background:  "none",
              border:      "none",
              borderBottom: activeTab === tab.id
                ? "3px solid #2563eb"
                : "3px solid transparent",
              color:       activeTab === tab.id ? "#2563eb" : "#64748b",
              fontWeight:  activeTab === tab.id ? 700 : 500,
              fontSize:    "14px",
              cursor:      "pointer",
              transition:  "all 0.15s",
              whiteSpace:  "nowrap",
            }}
            onMouseEnter={e => {
              if (activeTab !== tab.id)
                e.target.style.color = "#334155";
            }}
            onMouseLeave={e => {
              if (activeTab !== tab.id)
                e.target.style.color = "#64748b";
            }}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* ═══ TAB CONTENT ══════════════════════════════════════════════════════ */}
      <main style={{ padding: "28px 32px", maxWidth: "1400px", margin: "0 auto" }}>

        {/* ── DASHBOARD TAB ── */}
        {activeTab === "dashboard" && (
          <div>
            {/* Section: Metrics Cards */}
            <section style={{ marginBottom: "28px" }}>
              <h2 style={{ margin: "0 0 16px", fontSize: "18px",
                           fontWeight: 700, color: "#1e293b" }}>
                Model Performance
              </h2>
              <MetricsCards metrics={metrics} />
            </section>

            {/* Section: ROC Curve + Confusion Matrix side by side */}
            <div style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(360px, 1fr))",
              gap: "24px",
            }}>
              <div>
                <h2 style={{ margin: "0 0 14px", fontSize: "18px",
                             fontWeight: 700, color: "#1e293b" }}>
                  ROC Curve
                </h2>
                <RocCurve rocData={rocData} />
              </div>

              <div>
                <h2 style={{ margin: "0 0 14px", fontSize: "18px",
                             fontWeight: 700, color: "#1e293b" }}>
                  Confusion Matrix
                </h2>
                <ConfusionMatrix matrix={matrix} />
              </div>
            </div>
          </div>
        )}

        {/* ── PREDICT TAB ── */}
        {activeTab === "predict" && (
          <div>
            <h2 style={{ margin: "0 0 6px", fontSize: "18px",
                         fontWeight: 700, color: "#1e293b" }}>
              Analyze a Transaction
            </h2>
            <p style={{ margin: "0 0 20px", fontSize: "14px",
                        color: "#64748b" }}>
              Enter transaction features and click "Analyze Transaction"
              to get a real-time fraud prediction from the ML model.
            </p>
            <PredictionForm
              onPredict={() => {
                // After a prediction is made, you could auto-switch to History
                // or refresh model stats. Here we do nothing extra.
              }}
            />
          </div>
        )}

        {/* ── HISTORY TAB ── */}
        {activeTab === "history" && (
          <div>
            <h2 style={{ margin: "0 0 6px", fontSize: "18px",
                         fontWeight: 700, color: "#1e293b" }}>
              Prediction History
            </h2>
            <p style={{ margin: "0 0 20px", fontSize: "14px",
                        color: "#64748b" }}>
              All past predictions stored in the database, newest first.
            </p>
            <PredictionHistory />
          </div>
        )}
      </main>

      {/* Pulse animation for status dot */}
      <style>{`
        @keyframes pulse {
          0%, 100% { opacity: 1; }
          50%       { opacity: 0.5; }
        }
        * { box-sizing: border-box; }
        body { margin: 0; }
      `}</style>
    </div>
  );
}
