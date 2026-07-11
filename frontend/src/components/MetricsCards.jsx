/**
 * MetricsCards.jsx — Model Performance Summary Cards
 * ====================================================
 *
 * WHAT THIS COMPONENT DOES:
 *   Displays 5 metric cards (Accuracy, Precision, Recall, F1, ROC-AUC)
 *   in a horizontal row. Each card shows the metric name, its value as a
 *   large percentage, and is color-coded based on performance thresholds.
 *   Also shows model name and training date below the cards.
 *
 * PROPS:
 *   metrics (Object | null)
 *     - accuracy, precision, recall, f1, roc_auc (all 0.0–1.0 floats)
 *     - model_name (string)
 *     - training_date (string)
 *   When null, renders a loading skeleton.
 *
 * DATA FLOW:
 *   App.jsx fetches getModelInfo() → stores in state → passes metrics prop here
 *   This component is purely presentational — it never fetches data itself.
 *
 * COLOR CODING LOGIC:
 *   > 90% → green  (excellent performance)
 *   80–90% → yellow (acceptable, room to improve)
 *   < 80%  → red   (poor, needs attention)
 */

import React from "react";

// ─── Color helper ────────────────────────────────────────────────────────────
/**
 * Returns CSS color string based on metric value (0.0–1.0 scale).
 * Thresholds: >0.90 = green, 0.80–0.90 = amber, <0.80 = red.
 */
function getColor(value) {
  if (value == null) return "#94a3b8";
  if (value > 0.90) return "#22c55e";  // green-500
  if (value > 0.80) return "#f59e0b";  // amber-500
  return "#ef4444";                     // red-500
}

function getBgColor(value) {
  if (value == null) return "#f1f5f9";
  if (value > 0.90) return "#f0fdf4";  // green-50
  if (value > 0.80) return "#fffbeb";  // amber-50
  return "#fef2f2";                    // red-50
}

// ─── Single card ─────────────────────────────────────────────────────────────
function MetricCard({ label, value, description }) {
  const pct  = value != null ? (value * 100).toFixed(2) + "%" : "—";
  const color = getColor(value);
  const bg    = getBgColor(value);

  return (
    <div style={{
      background:   bg,
      border:       `2px solid ${color}`,
      borderRadius: "12px",
      padding:      "20px 16px",
      textAlign:    "center",
      flex:         "1",
      minWidth:     "140px",
      transition:   "transform 0.15s ease, box-shadow 0.15s ease",
      cursor:       "default",
    }}
    onMouseEnter={e => {
      e.currentTarget.style.transform  = "translateY(-3px)";
      e.currentTarget.style.boxShadow  = `0 6px 20px ${color}40`;
    }}
    onMouseLeave={e => {
      e.currentTarget.style.transform  = "translateY(0)";
      e.currentTarget.style.boxShadow  = "none";
    }}
    title={description}
    >
      {/* Metric name */}
      <div style={{ fontSize: "12px", fontWeight: 600, color: "#64748b",
                    textTransform: "uppercase", letterSpacing: "0.05em",
                    marginBottom: "10px" }}>
        {label}
      </div>

      {/* Big percentage value */}
      <div style={{ fontSize: "32px", fontWeight: 800, color, lineHeight: 1 }}>
        {pct}
      </div>

      {/* Small description */}
      {description && (
        <div style={{ fontSize: "11px", color: "#94a3b8", marginTop: "8px",
                      lineHeight: "1.4" }}>
          {description}
        </div>
      )}
    </div>
  );
}

// ─── Skeleton card (shown while loading) ─────────────────────────────────────
function SkeletonCard() {
  return (
    <div style={{
      background:   "#f1f5f9",
      borderRadius: "12px",
      padding:      "20px 16px",
      flex:         "1",
      minWidth:     "140px",
      border:       "2px solid #e2e8f0",
    }}>
      {/* Animated shimmer effect using CSS animation */}
      <div style={{ height: "14px", background: "linear-gradient(90deg,#e2e8f0 25%,#f1f5f9 50%,#e2e8f0 75%)",
                    backgroundSize: "200% 100%", borderRadius: "6px",
                    marginBottom: "16px", animation: "shimmer 1.5s infinite" }} />
      <div style={{ height: "36px", background: "linear-gradient(90deg,#e2e8f0 25%,#f1f5f9 50%,#e2e8f0 75%)",
                    backgroundSize: "200% 100%", borderRadius: "6px",
                    animation: "shimmer 1.5s infinite 0.1s" }} />
    </div>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────
export default function MetricsCards({ metrics }) {
  // Define which metrics to show, their labels and descriptions
  const cards = [
    {
      key:         "accuracy",
      label:       "Accuracy",
      description: "% of all predictions correct (misleading for fraud — see Recall)",
    },
    {
      key:         "precision",
      label:       "Precision",
      description: "Of flagged fraud, % that are real fraud (false alarm rate)",
    },
    {
      key:         "recall",
      label:       "Recall",
      description: "Of all real frauds, % caught (most critical metric!)",
    },
    {
      key:         "f1",
      label:       "F1 Score",
      description: "Harmonic mean of Precision & Recall — balanced measure",
    },
    {
      key:         "roc_auc",
      label:       "ROC-AUC",
      description: "Overall discrimination ability (1.0 = perfect, 0.5 = random)",
    },
  ];

  return (
    <div>
      {/* ── Shimmer keyframe (injected once) ── */}
      <style>{`
        @keyframes shimmer {
          0%   { background-position: -200% 0; }
          100% { background-position:  200% 0; }
        }
      `}</style>

      {/* ── Five metric cards in a row ── */}
      <div style={{ display: "flex", gap: "16px", flexWrap: "wrap" }}>
        {metrics == null
          ? cards.map((_, i) => <SkeletonCard key={i} />)
          : cards.map(c => (
              <MetricCard
                key={c.key}
                label={c.label}
                value={metrics[c.key]}
                description={c.description}
              />
            ))}
      </div>

      {/* ── Model name + training date ── */}
      <div style={{ marginTop: "16px", display: "flex", gap: "24px",
                    flexWrap: "wrap", alignItems: "center" }}>
        {metrics == null ? (
          <div style={{ height: "14px", width: "240px",
                        background: "#e2e8f0", borderRadius: "6px" }} />
        ) : (
          <>
            <span style={{ fontSize: "13px", color: "#64748b" }}>
              <strong style={{ color: "#334155" }}>Model:</strong>{" "}
              {metrics.model_name || "Unknown"}
            </span>
            <span style={{ fontSize: "13px", color: "#64748b" }}>
              <strong style={{ color: "#334155" }}>Trained:</strong>{" "}
              {metrics.training_date || "—"}
            </span>
            <span style={{ fontSize: "13px", color: "#64748b" }}>
              <strong style={{ color: "#334155" }}>Dataset:</strong>{" "}
              {metrics.dataset_size != null
                ? Number(metrics.dataset_size).toLocaleString() + " transactions"
                : "—"}
            </span>
          </>
        )}
      </div>
    </div>
  );
}
