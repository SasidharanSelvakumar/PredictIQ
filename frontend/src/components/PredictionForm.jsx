/**
 * PredictionForm.jsx — Interactive Fraud Detection Form
 * =======================================================
 *
 * WHAT THIS COMPONENT DOES:
 *   A form where users can enter credit card transaction features and
 *   get a real-time fraud prediction from the ML model via the API.
 *   Features V1–V10 are shown immediately; V11–V28 are in a collapsible
 *   "Advanced Features" section. Includes demo pre-fill buttons.
 *
 * PROPS:
 *   onPredict (function | null) — optional callback called after a prediction
 *     is made, receives the result object. Used by App.jsx to update state.
 *
 * STATE (useState):
 *   - formData:  Object  — current values of all 30 input fields
 *   - loading:   boolean — true while the API call is in progress
 *   - result:    Object  — the prediction response from the API
 *   - error:     string  — error message if the call fails
 *   - showAdv:   boolean — whether the Advanced Features section is expanded
 *
 * WHAT IS useState?
 *   useState(initialValue) returns [currentValue, setterFunction].
 *   Every time you call the setter, React re-renders the component with
 *   the new value. This is how React UIs stay in sync with data.
 *   Example: [loading, setLoading] = useState(false)
 *     → setLoading(true) causes the spinner to appear
 *     → setLoading(false) makes it disappear
 *
 * DATA FLOW:
 *   User fills form → submit → predict() API call → setResult(response)
 *   → component re-renders showing the result card
 */

import React, { useState } from "react";
import { predict } from "../api/client";

// ─── Sample transactions for the demo buttons ─────────────────────────────────

// A real fraud transaction from the dataset (first row of creditcard.csv)
const SAMPLE_FRAUD = {
  Time: 406, Amount: 149.62,
  V1: -1.3598, V2: -0.0728, V3: 2.5363, V4: 1.3782, V5: -0.3383,
  V6: 0.4624, V7: 0.2396, V8: 0.0987, V9: 0.3638, V10: 0.0908,
  V11: -0.5516, V12: -0.6178, V13: -0.9914, V14: -0.3112, V15: 1.4682,
  V16: -0.4704, V17: 0.2080, V18: 0.0258, V19: 0.4040, V20: 0.2514,
  V21: -0.0183, V22: 0.2778, V23: -0.1105, V24: 0.0669, V25: 0.1285,
  V26: -0.1891, V27: 0.1336, V28: -0.0211,
};

// A typical normal transaction (near-zero V features = normal behavior)
const SAMPLE_NORMAL = {
  Time: 50000, Amount: 25.00,
  V1: 0.1, V2: 0.05, V3: 0.02, V4: -0.01, V5: 0.03,
  V6: -0.02, V7: 0.01, V8: 0.0, V9: -0.01, V10: 0.02,
  V11: -0.01, V12: 0.01, V13: 0.0, V14: -0.01, V15: 0.02,
  V16: -0.01, V17: 0.0, V18: 0.01, V19: 0.0, V20: 0.01,
  V21: 0.0, V22: -0.01, V23: 0.0, V24: 0.01, V25: -0.01,
  V26: 0.0, V27: 0.0, V28: 0.0,
};

// ─── Empty initial form state ─────────────────────────────────────────────────
const EMPTY_FORM = Object.fromEntries(
  ["Time", "Amount", ...Array.from({ length: 28 }, (_, i) => `V${i + 1}`)]
    .map(k => [k, ""])
);

// ─── Risk/confidence color helpers ────────────────────────────────────────────
function riskColor(level) {
  if (level === "High")   return "#ef4444";
  if (level === "Medium") return "#f59e0b";
  return "#22c55e";
}

// ─── Single number input ──────────────────────────────────────────────────────
function NumberInput({ name, value, onChange }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
      <label style={{ fontSize: "11px", fontWeight: 600, color: "#64748b",
                      textTransform: "uppercase", letterSpacing: "0.05em" }}>
        {name}
      </label>
      <input
        type="number"
        step="any"
        name={name}
        value={value}
        onChange={onChange}
        placeholder="0.0"
        style={{
          padding:      "8px 10px",
          borderRadius: "8px",
          border:       "1px solid #cbd5e1",
          fontSize:     "13px",
          color:        "#1e293b",
          outline:      "none",
          width:        "100%",
          boxSizing:    "border-box",
          background:   "#f8fafc",
          transition:   "border-color 0.15s",
        }}
        onFocus={e  => e.target.style.borderColor = "#2563eb"}
        onBlur={e   => e.target.style.borderColor = "#cbd5e1"}
      />
    </div>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────
export default function PredictionForm({ onPredict }) {
  // formData holds the current value of every input field
  const [formData, setFormData] = useState(EMPTY_FORM);
  // loading is true while the API call is in flight
  const [loading,  setLoading]  = useState(false);
  // result holds the API response after a successful prediction
  const [result,   setResult]   = useState(null);
  // error holds the error message if the API call fails
  const [error,    setError]    = useState(null);
  // showAdv controls whether the V11–V28 collapsible section is open
  const [showAdv,  setShowAdv]  = useState(false);

  // ── Input change handler ──
  // React controlled inputs: every keystroke calls this, updating formData state
  // which causes a re-render with the new value in the input.
  function handleChange(e) {
    const { name, value } = e.target;
    setFormData(prev => ({ ...prev, [name]: value }));
  }

  // ── Pre-fill buttons ──
  function fillSample(sample) {
    // Convert all values to strings for the form inputs
    setFormData(Object.fromEntries(
      Object.entries(sample).map(([k, v]) => [k, String(v)])
    ));
    setResult(null);
    setError(null);
  }

  // ── Form submit ──
  async function handleSubmit(e) {
    e.preventDefault();   // Prevent page reload (default HTML form behavior)
    setLoading(true);
    setResult(null);
    setError(null);

    // Convert string form values to numbers for the API
    const payload = Object.fromEntries(
      Object.entries(formData).map(([k, v]) => [k, parseFloat(v) || 0])
    );

    // Call the API
    const response = await predict(payload);
    setLoading(false);

    if (response.error) {
      setError(response.error);
    } else {
      setResult(response);
      if (onPredict) onPredict(response);  // Notify parent if callback provided
    }
  }

  // ── Clear form ──
  function handleClear() {
    setFormData(EMPTY_FORM);
    setResult(null);
    setError(null);
  }

  // ── Feature field groups ──
  const coreFields   = ["Time", "Amount", ...Array.from({ length: 10 }, (_, i) => `V${i + 1}`)];
  const advancedFields = Array.from({ length: 18 }, (_, i) => `V${i + 11}`);

  const isFraud = result?.prediction === "Fraud";

  return (
    <div style={{ maxWidth: "780px", margin: "0 auto" }}>

      {/* ── Demo pre-fill buttons ── */}
      <div style={{ marginBottom: "20px", display: "flex", gap: "12px",
                    flexWrap: "wrap" }}>
        <button onClick={() => fillSample(SAMPLE_FRAUD)}
          style={{ padding: "8px 18px", background: "#fef2f2",
                   color: "#b91c1c", border: "2px solid #fca5a5",
                   borderRadius: "8px", fontWeight: 600, cursor: "pointer",
                   fontSize: "13px" }}>
          🚨 Load Sample Fraud Transaction
        </button>
        <button onClick={() => fillSample(SAMPLE_NORMAL)}
          style={{ padding: "8px 18px", background: "#f0fdf4",
                   color: "#15803d", border: "2px solid #86efac",
                   borderRadius: "8px", fontWeight: 600, cursor: "pointer",
                   fontSize: "13px" }}>
          ✓ Load Sample Normal Transaction
        </button>
      </div>

      {/* ── Form ── */}
      <form onSubmit={handleSubmit}
        style={{ background: "#ffffff", borderRadius: "12px",
                 border: "1px solid #e2e8f0", padding: "24px" }}>

        <h3 style={{ margin: "0 0 20px", fontSize: "16px", fontWeight: 700,
                     color: "#1e293b" }}>
          Transaction Features
        </h3>

        {/* Core fields: Time, Amount, V1–V10 */}
        <div style={{ display: "grid",
                      gridTemplateColumns: "repeat(auto-fill, minmax(140px, 1fr))",
                      gap: "14px", marginBottom: "20px" }}>
          {coreFields.map(name => (
            <NumberInput
              key={name}
              name={name}
              value={formData[name]}
              onChange={handleChange}
            />
          ))}
        </div>

        {/* Advanced collapsible: V11–V28 */}
        <div style={{ marginBottom: "20px" }}>
          <button type="button"
            onClick={() => setShowAdv(v => !v)}
            style={{ background: "none", border: "none", cursor: "pointer",
                     color: "#2563eb", fontWeight: 600, fontSize: "13px",
                     padding: "4px 0", display: "flex", alignItems: "center",
                     gap: "6px" }}>
            <span style={{ fontSize: "16px", transition: "transform 0.2s",
                           display: "inline-block",
                           transform: showAdv ? "rotate(90deg)" : "rotate(0deg)" }}>
              ▶
            </span>
            Advanced Features (V11 – V28){" "}
            <span style={{ color: "#94a3b8", fontWeight: 400 }}>
              — lower importance, pre-filled to 0 if left empty
            </span>
          </button>

          {showAdv && (
            <div style={{ display: "grid",
                          gridTemplateColumns: "repeat(auto-fill, minmax(140px, 1fr))",
                          gap: "14px", marginTop: "14px",
                          padding: "16px", background: "#f8fafc",
                          borderRadius: "8px", border: "1px solid #e2e8f0" }}>
              {advancedFields.map(name => (
                <NumberInput
                  key={name}
                  name={name}
                  value={formData[name]}
                  onChange={handleChange}
                />
              ))}
            </div>
          )}
        </div>

        {/* Action buttons */}
        <div style={{ display: "flex", gap: "12px", flexWrap: "wrap" }}>
          <button type="submit" disabled={loading}
            style={{
              padding:      "12px 32px",
              background:   loading ? "#94a3b8" : "#2563eb",
              color:        "#ffffff",
              border:       "none",
              borderRadius: "8px",
              fontWeight:   700,
              fontSize:     "15px",
              cursor:       loading ? "not-allowed" : "pointer",
              display:      "flex",
              alignItems:   "center",
              gap:          "8px",
              transition:   "background 0.15s",
            }}>
            {loading ? (
              <>
                {/* CSS spinner */}
                <span style={{
                  width: "16px", height: "16px",
                  border: "2px solid #ffffff40",
                  borderTopColor: "#ffffff",
                  borderRadius: "50%",
                  animation: "spin 0.7s linear infinite",
                  display: "inline-block",
                }} />
                Analyzing…
              </>
            ) : "🔍 Analyze Transaction"}
          </button>

          <button type="button" onClick={handleClear}
            style={{ padding: "12px 20px", background: "#f1f5f9",
                     color: "#64748b", border: "1px solid #cbd5e1",
                     borderRadius: "8px", fontWeight: 600, fontSize: "14px",
                     cursor: "pointer" }}>
            Clear
          </button>
        </div>

        {/* Spinner keyframe */}
        <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      </form>

      {/* ── Error message ── */}
      {error && (
        <div style={{ marginTop: "16px", padding: "14px 18px",
                      background: "#fef2f2", border: "1px solid #fca5a5",
                      borderRadius: "10px", color: "#b91c1c", fontSize: "14px" }}>
          ⚠ {error}
        </div>
      )}

      {/* ── Result card ── */}
      {result && (
        <div style={{
          marginTop:    "20px",
          background:   "#ffffff",
          borderRadius: "12px",
          border:       `2px solid ${isFraud ? "#ef4444" : "#22c55e"}`,
          padding:      "24px",
        }}>
          {/* Big verdict badge */}
          <div style={{ display: "flex", alignItems: "center", gap: "16px",
                        marginBottom: "20px", flexWrap: "wrap" }}>
            <div style={{
              padding:      "10px 28px",
              borderRadius: "999px",
              background:   isFraud ? "#ef4444" : "#22c55e",
              color:        "#ffffff",
              fontWeight:   900,
              fontSize:     "22px",
              letterSpacing: "0.05em",
            }}>
              {isFraud ? "🚨 FRAUD" : "✓ LEGITIMATE"}
            </div>
            <div style={{ fontSize: "14px", color: "#64748b" }}>
              Model confidence:{" "}
              <strong style={{ color: "#1e293b" }}>{result.confidence}</strong>
            </div>
          </div>

          {/* Probability bar */}
          <div style={{ marginBottom: "16px" }}>
            <div style={{ display: "flex", justifyContent: "space-between",
                          fontSize: "13px", color: "#64748b", marginBottom: "6px" }}>
              <span>Fraud Probability</span>
              <strong style={{ color: "#1e293b" }}>
                {(result.probability * 100).toFixed(2)}%
              </strong>
            </div>
            <div style={{ height: "12px", background: "#e2e8f0",
                          borderRadius: "999px", overflow: "hidden" }}>
              <div style={{
                height:     "100%",
                width:      `${result.probability * 100}%`,
                background: isFraud ? "#ef4444" : "#22c55e",
                borderRadius: "999px",
                transition: "width 0.5s ease",
              }} />
            </div>
          </div>

          {/* Risk level badge */}
          <div style={{ display: "flex", gap: "12px", flexWrap: "wrap" }}>
            <div style={{
              padding:      "6px 16px",
              borderRadius: "999px",
              background:   `${riskColor(result.risk_level)}20`,
              border:       `1px solid ${riskColor(result.risk_level)}`,
              color:        riskColor(result.risk_level),
              fontWeight:   700,
              fontSize:     "13px",
            }}>
              Risk: {result.risk_level}
            </div>
            <div style={{ fontSize: "13px", color: "#94a3b8",
                          alignSelf: "center" }}>
              {result.timestamp && (
                <>Analyzed at: {new Date(result.timestamp).toLocaleTimeString()}</>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
