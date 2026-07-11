/**
 * ConfusionMatrix.jsx — 2×2 Confusion Matrix Visualization
 * ==========================================================
 *
 * WHAT THIS COMPONENT DOES:
 *   Renders a color-coded 2×2 confusion matrix showing how the model's
 *   predictions compare to actual fraud/legitimate labels on the test set.
 *   Each cell is color-coded by outcome severity and shows count + percentage.
 *   Plain-English explanations appear below the grid.
 *
 * PROPS:
 *   matrix (Object | null)
 *     - TP: int  — True Positives  (fraud correctly flagged)
 *     - TN: int  — True Negatives  (normal correctly cleared)
 *     - FP: int  — False Positives (normal wrongly flagged)
 *     - FN: int  — False Negatives (fraud missed — most dangerous!)
 *   When null, renders a loading placeholder.
 *
 * COLOR CODING:
 *   TP = dark green  — correctly caught fraud ✓
 *   TN = light green — correctly cleared normal ✓
 *   FP = amber/yellow — false alarm (annoying but recoverable)
 *   FN = red         — missed fraud (dangerous — money stolen!)
 *
 * DATA FLOW:
 *   App.jsx → getModelInfo() → data.confusion_matrix → passed as prop here.
 */

import React from "react";

// ─── Cell config ─────────────────────────────────────────────────────────────
const CELL_CONFIG = {
  TN: {
    label:       "TN",
    title:       "True Negative",
    bg:          "#dcfce7",   // green-100
    border:      "#16a34a",   // green-600
    color:       "#15803d",   // green-700
    explanation: "Normal transaction correctly identified as normal.",
  },
  FP: {
    label:       "FP",
    title:       "False Positive",
    bg:          "#fef9c3",   // yellow-100
    border:      "#ca8a04",   // yellow-600
    color:       "#a16207",   // yellow-700
    explanation: "Normal transaction wrongly flagged as fraud. Customer may be briefly inconvenienced.",
  },
  FN: {
    label:       "FN",
    title:       "False Negative",
    bg:          "#fee2e2",   // red-100
    border:      "#dc2626",   // red-600
    color:       "#b91c1c",   // red-700
    explanation: "⚠ Fraud transaction missed — called normal. Real financial loss occurs here!",
  },
  TP: {
    label:       "TP",
    title:       "True Positive",
    bg:          "#bbf7d0",   // green-200
    border:      "#15803d",   // green-700
    color:       "#14532d",   // green-900
    explanation: "Fraud transaction correctly flagged. The model did its job!",
  },
};

// ─── Single cell ─────────────────────────────────────────────────────────────
function Cell({ type, count, total }) {
  const cfg = CELL_CONFIG[type];
  const pct = total > 0 ? ((count / total) * 100).toFixed(1) + "%" : "—";

  return (
    <div style={{
      background:   cfg.bg,
      border:       `2px solid ${cfg.border}`,
      borderRadius: "10px",
      padding:      "18px 12px",
      textAlign:    "center",
      flex:         1,
    }}>
      {/* Cell type label */}
      <div style={{ fontSize: "22px", fontWeight: 800, color: cfg.color }}>
        {cfg.label}
      </div>

      {/* Full name */}
      <div style={{ fontSize: "11px", color: cfg.color, fontWeight: 600,
                    marginBottom: "8px", textTransform: "uppercase",
                    letterSpacing: "0.05em" }}>
        {cfg.title}
      </div>

      {/* Count */}
      <div style={{ fontSize: "28px", fontWeight: 900, color: cfg.color,
                    lineHeight: 1 }}>
        {count != null ? count.toLocaleString() : "—"}
      </div>

      {/* Percentage */}
      <div style={{ fontSize: "13px", color: cfg.color, marginTop: "4px",
                    opacity: 0.8 }}>
        {pct}
      </div>
    </div>
  );
}

// ─── Explanation row ──────────────────────────────────────────────────────────
function ExplanationRow({ type }) {
  const cfg = CELL_CONFIG[type];
  return (
    <div style={{ display: "flex", alignItems: "flex-start", gap: "10px",
                  padding: "10px 14px", background: cfg.bg,
                  borderLeft: `4px solid ${cfg.border}`,
                  borderRadius: "6px" }}>
      <span style={{ fontWeight: 700, color: cfg.color,
                     minWidth: "30px", fontSize: "14px" }}>
        {cfg.label}
      </span>
      <span style={{ fontSize: "13px", color: "#334155", lineHeight: "1.5" }}>
        <strong style={{ color: cfg.color }}>{cfg.title}:</strong>{" "}
        {cfg.explanation}
      </span>
    </div>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────
export default function ConfusionMatrix({ matrix }) {

  if (!matrix) {
    return (
      <div style={{ height: "240px", display: "flex", alignItems: "center",
                    justifyContent: "center", color: "#94a3b8",
                    background: "#f8fafc", borderRadius: "12px",
                    border: "2px dashed #e2e8f0" }}>
        Loading confusion matrix…
      </div>
    );
  }

  const { TP, TN, FP, FN } = matrix;
  const total = (TP || 0) + (TN || 0) + (FP || 0) + (FN || 0);

  // Derived metrics for quick reference
  const recall    = TP + FN > 0 ? ((TP / (TP + FN)) * 100).toFixed(1) : "—";
  const precision = TP + FP > 0 ? ((TP / (TP + FP)) * 100).toFixed(1) : "—";

  return (
    <div style={{ background: "#ffffff", borderRadius: "12px",
                  border: "1px solid #e2e8f0", padding: "20px" }}>

      {/* ── Title ── */}
      <h3 style={{ margin: "0 0 4px", fontSize: "16px", fontWeight: 700,
                   color: "#1e293b" }}>
        Confusion Matrix
      </h3>
      <p style={{ margin: "0 0 16px", fontSize: "13px", color: "#64748b" }}>
        Test set results — {total.toLocaleString()} transactions ·{" "}
        Recall: <strong style={{ color: "#16a34a" }}>{recall}%</strong> ·{" "}
        Precision: <strong style={{ color: "#2563eb" }}>{precision}%</strong>
      </p>

      {/* ── Axis labels + grid ── */}

      {/* Column headers (Predicted) */}
      <div style={{ display: "flex", marginLeft: "80px", marginBottom: "6px",
                    gap: "12px" }}>
        <div style={{ flex: 1, textAlign: "center", fontSize: "12px",
                      fontWeight: 600, color: "#64748b",
                      textTransform: "uppercase" }}>
          Predicted: Normal
        </div>
        <div style={{ flex: 1, textAlign: "center", fontSize: "12px",
                      fontWeight: 600, color: "#64748b",
                      textTransform: "uppercase" }}>
          Predicted: Fraud
        </div>
      </div>

      {/* Row: Actual Normal */}
      <div style={{ display: "flex", alignItems: "center",
                    gap: "12px", marginBottom: "12px" }}>
        <div style={{ width: "72px", textAlign: "right", fontSize: "12px",
                      fontWeight: 600, color: "#64748b", flexShrink: 0,
                      textTransform: "uppercase", lineHeight: "1.3" }}>
          Actual<br />Normal
        </div>
        <Cell type="TN" count={TN} total={total} />
        <Cell type="FP" count={FP} total={total} />
      </div>

      {/* Row: Actual Fraud */}
      <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
        <div style={{ width: "72px", textAlign: "right", fontSize: "12px",
                      fontWeight: 600, color: "#64748b", flexShrink: 0,
                      textTransform: "uppercase", lineHeight: "1.3" }}>
          Actual<br />Fraud
        </div>
        <Cell type="FN" count={FN} total={total} />
        <Cell type="TP" count={TP} total={total} />
      </div>

      {/* ── Plain-English explanations ── */}
      <div style={{ marginTop: "20px", display: "flex", flexDirection: "column",
                    gap: "8px" }}>
        <div style={{ fontSize: "12px", fontWeight: 700, color: "#64748b",
                      textTransform: "uppercase", letterSpacing: "0.05em",
                      marginBottom: "4px" }}>
          What each cell means:
        </div>
        <ExplanationRow type="TP" />
        <ExplanationRow type="TN" />
        <ExplanationRow type="FP" />
        <ExplanationRow type="FN" />
      </div>
    </div>
  );
}
