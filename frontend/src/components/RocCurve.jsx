/**
 * RocCurve.jsx — ROC Curve Chart using Recharts
 * ===============================================
 *
 * WHAT THIS COMPONENT DOES:
 *   Renders an interactive ROC (Receiver Operating Characteristic) curve
 *   using Recharts LineChart. Shows how well the model separates fraud from
 *   legitimate transactions at all possible decision thresholds.
 *
 * PROPS:
 *   rocData (Object | null)
 *     - fpr: number[]   — False Positive Rate at each threshold (X axis)
 *     - tpr: number[]   — True Positive Rate at each threshold (Y axis)
 *     - auc: number     — Area Under the Curve score (0.5–1.0)
 *   When null, renders a loading placeholder.
 *
 * WHAT RECHARTS LineChart EXPECTS AS DATA:
 *   Recharts does NOT accept two separate arrays (fpr[], tpr[]).
 *   It needs an ARRAY OF OBJECTS where each object is one data point:
 *     [
 *       { fpr: 0.0, tpr: 0.0 },
 *       { fpr: 0.01, tpr: 0.72 },
 *       ...
 *       { fpr: 1.0, tpr: 1.0 }
 *     ]
 *   We transform fpr[] + tpr[] → this format using .map() below.
 *   Then we tell Recharts:
 *     dataKey="fpr"  for the X axis
 *     dataKey="tpr"  for the Line
 *
 * DATA FLOW:
 *   App.jsx → getModelInfo() → rocData.roc_curve → passed as prop here.
 *
 * DOWNSAMPLING:
 *   The ROC curve from sklearn has hundreds of points (one per threshold).
 *   We sample every Nth point to keep the chart performant in the browser.
 */

import { useMemo } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";

// ─── Custom Tooltip ────────────────────────────────────────────────────────
/**
 * Custom tooltip component shown when the user hovers over a data point.
 * Recharts passes { active, payload } to this component automatically.
 */
function CustomTooltip({ active, payload }) {
  if (!active || !payload || payload.length === 0) return null;
  const d = payload[0].payload;
  return (
    <div style={{
      background: "#1e293b",
      border:     "1px solid #334155",
      borderRadius: "8px",
      padding:    "10px 14px",
      fontSize:   "12px",
      color:      "#f1f5f9",
    }}>
      <div><strong>FPR:</strong> {d.fpr.toFixed(4)}</div>
      <div><strong>TPR:</strong> {d.tpr.toFixed(4)}</div>
    </div>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────
export default function RocCurve({ rocData }) {

  /**
   * useMemo transforms the raw fpr[] + tpr[] arrays into the array-of-objects
   * format Recharts needs. We run this transformation only when rocData changes,
   * not on every render — that's what useMemo does.
   *
   * WHAT IS useMemo?
   *   useMemo(fn, [deps]) caches the result of fn and only recomputes when
   *   one of the deps values changes. Like a computed property that's lazy.
   *   Without it, we'd rebuild the data array on every keystroke/hover.
   *
   * We also add a "diagonal" key to each point for the random classifier line.
   * Recharts requires all data series to share the same data array when using
   * a numeric XAxis — separate data props on Line break X-axis alignment.
   */
  const chartData = useMemo(() => {
    if (!rocData?.fpr || !rocData?.tpr) return [];

    const fpr = rocData.fpr;
    const tpr = rocData.tpr;

    // Downsample: take every Nth point so chart isn't sluggish
    // sklearn typically gives 300–500 threshold points for this dataset
    const step = Math.max(1, Math.floor(fpr.length / 200));

    const points = [];
    for (let i = 0; i < fpr.length; i += step) {
      const x = parseFloat(fpr[i].toFixed(4));
      points.push({
        fpr:      x,
        tpr:      parseFloat(tpr[i].toFixed(4)),
        diagonal: parseFloat(x.toFixed(4)), // y = x for the random classifier line
      });
    }

    // Always include the last point (1.0, 1.0) to complete the curve
    const last = fpr.length - 1;
    if (points[points.length - 1]?.fpr !== fpr[last]) {
      points.push({
        fpr:      fpr[last],
        tpr:      tpr[last],
        diagonal: fpr[last],
      });
    }

    return points;
  }, [rocData]);

  // Diagonal "random classifier" reference line points: (0,0) → (1,1)
  // Uses the same fpr/tpr keys as chartData so Recharts plots it correctly

  // ── Loading state ──
  if (!rocData) {
    return (
      <div style={{ height: "320px", display: "flex", alignItems: "center",
                    justifyContent: "center", color: "#94a3b8",
                    background: "#f8fafc", borderRadius: "12px",
                    border: "2px dashed #e2e8f0" }}>
        Loading ROC curve…
      </div>
    );
  }

  const auc = rocData.auc != null ? rocData.auc.toFixed(4) : "—";

  return (
    <div style={{ background: "#ffffff", borderRadius: "12px",
                  border: "1px solid #e2e8f0", padding: "20px" }}>

      {/* ── Title ── */}
      <div style={{ marginBottom: "4px" }}>
        <h3 style={{ margin: 0, fontSize: "16px", fontWeight: 700,
                     color: "#1e293b" }}>
          ROC Curve
        </h3>
        <p style={{ margin: "4px 0 16px", fontSize: "13px", color: "#64748b" }}>
          AUC = <strong style={{ color: "#2563eb" }}>{auc}</strong>
          {" "}— closer to 1.0 is better. The diagonal line = random guessing (AUC = 0.50).
        </p>
      </div>

      {/* ── Recharts Chart ── */}
      {/*
        ResponsiveContainer makes the chart fill its parent width.
        Without it, the chart has a fixed pixel width.
        width="100%" + height={300} is the standard pattern.
      */}
      <ResponsiveContainer width="100%" height={300}>
        <LineChart
          data={chartData}
          margin={{ top: 5, right: 20, left: 0, bottom: 20 }}
        >
          {/* Light grid lines for readability */}
          <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />

          {/*
            XAxis: uses the "fpr" key from each data object.
            domain forces the axis to start at 0 and end at 1.
            tickFormatter rounds the displayed values.
          */}
          <XAxis
            dataKey="fpr"
            type="number"
            domain={[0, 1]}
            tickCount={6}
            tickFormatter={v => v.toFixed(1)}
            label={{
              value: "False Positive Rate",
              position: "insideBottom",
              offset: -12,
              style: { fontSize: "12px", fill: "#64748b" },
            }}
          />

          {/*
            YAxis: values come from the "tpr" key.
            For a LineChart where X and Y are independent numeric values
            (not a shared domain), we set type="number" on both axes.
          */}
          <YAxis
            domain={[0, 1]}
            tickCount={6}
            tickFormatter={v => v.toFixed(1)}
            label={{
              value: "True Positive Rate (Recall)",
              angle: -90,
              position: "insideLeft",
              offset: 10,
              style: { fontSize: "12px", fill: "#64748b" },
            }}
          />

          {/* Hover tooltip */}
          <Tooltip content={<CustomTooltip />} />

          {/* Legend at top */}
          <Legend verticalAlign="top" height={30} />

          {/*
            The actual ROC curve line.
            dataKey="tpr" tells Recharts to plot the "tpr" value on the Y axis
            for each data point (which already has "fpr" as the X axis).
            dot={false} hides individual data point dots — too many to show.
            activeDot shows a dot only on hover.
          */}
          <Line
            type="monotone"
            dataKey="tpr"
            name={`ROC Curve (AUC = ${auc})`}
            stroke="#2563eb"
            strokeWidth={2.5}
            dot={false}
            activeDot={{ r: 5, fill: "#2563eb" }}
          />

          {/*
            The random classifier diagonal reference line.
            "diagonal" key in each data point equals fpr (y = x), so this
            line draws from (0,0) to (1,1) — the coin-flip baseline.
            Both Line components share the same chartData array, which keeps
            X-axis alignment correct (Recharts requirement for numeric XAxis).
          */}
          <Line
            type="monotone"
            dataKey="diagonal"
            name="Random Classifier (AUC = 0.50)"
            stroke="#ef4444"
            strokeWidth={1.5}
            strokeDasharray="6 4"
            dot={false}
            legendType="plainline"
          />
        </LineChart>
      </ResponsiveContainer>

      {/* ── Interpretation note ── */}
      <p style={{ margin: "12px 0 0", fontSize: "12px", color: "#94a3b8",
                  textAlign: "center" }}>
        Blue line = model performance · Red dashed = coin flip baseline ·
        Top-left corner = perfect classifier
      </p>
    </div>
  );
}
