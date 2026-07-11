/**
 * PredictionHistory.jsx — Prediction History Table
 * ==================================================
 *
 * WHAT THIS COMPONENT DOES:
 *   Fetches and displays a table of past fraud predictions from the database.
 *   Includes a filter dropdown (All / Fraud / Legitimate), a refresh button,
 *   and color-coded rows for quick visual scanning.
 *
 * PROPS: none
 *   This component manages its own data fetching — it doesn't receive
 *   predictions as a prop. This is intentional: the History tab should
 *   always show the latest DB state, not a stale snapshot from App.jsx.
 *
 * STATE (useState):
 *   - records:   Array — prediction rows from the database
 *   - loading:   boolean — true while fetching
 *   - error:     string — error message if fetch fails
 *   - filter:    string — "All" / "Fraud" / "Legitimate"
 *   - limit:     number — how many records to show
 *
 * WHAT IS useEffect?
 *   useEffect(fn, [deps]) runs fn after the component renders.
 *   If deps is empty [], it runs once on mount (like componentDidMount).
 *   If deps has values, it runs whenever those values change.
 *   We use it to fetch data automatically when filter or limit changes —
 *   so changing the dropdown immediately reloads with the new filter applied.
 *
 * DATA FLOW:
 *   Component mounts → useEffect runs → getPredictions() API call
 *   → setRecords(data) → re-render with table populated
 *   User changes filter → useEffect dependency changes → fetch runs again
 */

import React, { useState, useEffect, useCallback } from "react";
import { getPredictions } from "../api/client";

// ─── Helpers ─────────────────────────────────────────────────────────────────
function predColor(pred) {
  return pred === "Fraud" ? "#ef4444" : "#22c55e";
}

function riskColor(level) {
  if (level === "High")   return { bg: "#fef2f2", color: "#b91c1c", border: "#fca5a5" };
  if (level === "Medium") return { bg: "#fffbeb", color: "#92400e", border: "#fde68a" };
  return                         { bg: "#f0fdf4", color: "#15803d", border: "#86efac" };
}

function formatTimestamp(ts) {
  if (!ts) return "—";
  try {
    return new Date(ts).toLocaleString();
  } catch {
    return ts;
  }
}

// ─── Table header cell ────────────────────────────────────────────────────────
function Th({ children, style = {} }) {
  return (
    <th style={{
      padding:     "10px 14px",
      textAlign:   "left",
      fontSize:    "11px",
      fontWeight:  700,
      color:       "#64748b",
      textTransform: "uppercase",
      letterSpacing: "0.05em",
      background:  "#f8fafc",
      borderBottom: "2px solid #e2e8f0",
      whiteSpace:  "nowrap",
      ...style,
    }}>
      {children}
    </th>
  );
}

// ─── Table data cell ──────────────────────────────────────────────────────────
function Td({ children, style = {} }) {
  return (
    <td style={{
      padding:     "10px 14px",
      fontSize:    "13px",
      color:       "#334155",
      borderBottom: "1px solid #f1f5f9",
      ...style,
    }}>
      {children}
    </td>
  );
}

// ─── Main component ───────────────────────────────────────────────────────────
export default function PredictionHistory() {
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error,   setError]   = useState(null);
  const [filter,  setFilter]  = useState("All");
  const [limit,   setLimit]   = useState(100);

  /**
   * fetchData is memoized with useCallback so it doesn't get recreated
   * on every render — only when filter or limit changes.
   * We pass it as a dependency to useEffect.
   */
  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);

    // Map filter dropdown value to API query param
    const predType = filter === "All" ? null : filter;
    const result   = await getPredictions(limit, predType);

    setLoading(false);

    if (result.error) {
      setError(result.error);
      setRecords([]);
    } else {
      // getPredictions returns { predictions: [...], total, filter, limit }
      setRecords(result.predictions || []);
    }
  }, [filter, limit]);

  /**
   * useEffect with [fetchData] as dependency:
   *   - Runs once on mount (initial data load)
   *   - Runs again whenever filter or limit changes (fetchData is recreated)
   * This is the React pattern for "fetch data when something changes".
   */
  useEffect(() => {
    fetchData();
  }, [fetchData]);

  // Counts for the summary row
  const fraudCount = records.filter(r => r.prediction === "Fraud").length;

  return (
    <div>
      {/* ── Controls bar ── */}
      <div style={{ display: "flex", gap: "12px", alignItems: "center",
                    flexWrap: "wrap", marginBottom: "16px" }}>

        {/* Summary counts */}
        <div style={{ fontSize: "14px", color: "#64748b", marginRight: "8px" }}>
          Showing <strong style={{ color: "#1e293b" }}>{records.length}</strong> records
          {" · "}
          <span style={{ color: "#ef4444", fontWeight: 600 }}>
            {fraudCount} Fraud
          </span>
          {" · "}
          <span style={{ color: "#22c55e", fontWeight: 600 }}>
            {records.length - fraudCount} Legitimate
          </span>
        </div>

        {/* Filter dropdown */}
        <select
          value={filter}
          onChange={e => setFilter(e.target.value)}
          style={{
            padding:      "7px 12px",
            borderRadius: "8px",
            border:       "1px solid #cbd5e1",
            fontSize:     "13px",
            color:        "#334155",
            background:   "#ffffff",
            cursor:       "pointer",
          }}>
          <option value="All">All Transactions</option>
          <option value="Fraud">Fraud Only</option>
          <option value="Legitimate">Legitimate Only</option>
        </select>

        {/* Limit dropdown */}
        <select
          value={limit}
          onChange={e => setLimit(Number(e.target.value))}
          style={{
            padding:      "7px 12px",
            borderRadius: "8px",
            border:       "1px solid #cbd5e1",
            fontSize:     "13px",
            color:        "#334155",
            background:   "#ffffff",
            cursor:       "pointer",
          }}>
          <option value={25}>Last 25</option>
          <option value={50}>Last 50</option>
          <option value={100}>Last 100</option>
          <option value={500}>Last 500</option>
        </select>

        {/* Refresh button */}
        <button
          onClick={fetchData}
          disabled={loading}
          style={{
            padding:      "7px 16px",
            background:   loading ? "#e2e8f0" : "#2563eb",
            color:        loading ? "#94a3b8" : "#ffffff",
            border:       "none",
            borderRadius: "8px",
            fontWeight:   600,
            fontSize:     "13px",
            cursor:       loading ? "not-allowed" : "pointer",
          }}>
          {loading ? "Loading…" : "↻ Refresh"}
        </button>
      </div>

      {/* ── Error state ── */}
      {error && (
        <div style={{ padding: "14px 18px", background: "#fef2f2",
                      border: "1px solid #fca5a5", borderRadius: "10px",
                      color: "#b91c1c", fontSize: "14px", marginBottom: "16px" }}>
          ⚠ {error}
        </div>
      )}

      {/* ── Empty state ── */}
      {!loading && !error && records.length === 0 && (
        <div style={{ padding: "48px", textAlign: "center", color: "#94a3b8",
                      background: "#f8fafc", borderRadius: "12px",
                      border: "2px dashed #e2e8f0" }}>
          <div style={{ fontSize: "32px", marginBottom: "12px" }}>📭</div>
          No predictions yet. Use the{" "}
          <strong>Predict</strong> tab to analyze a transaction.
        </div>
      )}

      {/* ── Table ── */}
      {(loading || records.length > 0) && (
        <div style={{ background: "#ffffff", borderRadius: "12px",
                      border: "1px solid #e2e8f0", overflow: "hidden" }}>
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr>
                  <Th>#</Th>
                  <Th>Time</Th>
                  <Th>Amount</Th>
                  <Th>Prediction</Th>
                  <Th>Probability</Th>
                  <Th>Risk Level</Th>
                  <Th>Timestamp</Th>
                </tr>
              </thead>
              <tbody>
                {/* Loading skeleton rows */}
                {loading && Array.from({ length: 5 }).map((_, i) => (
                  <tr key={`skel-${i}`}>
                    {Array.from({ length: 7 }).map((_, j) => (
                      <Td key={j}>
                        <div style={{
                          height: "14px", background: "#f1f5f9",
                          borderRadius: "6px",
                          animation: "shimmer 1.5s infinite",
                        }} />
                      </Td>
                    ))}
                  </tr>
                ))}

                {/* Data rows */}
                {!loading && records.map((rec, idx) => {
                  const risk  = riskColor(rec.risk_level);
                  const isFrd = rec.prediction === "Fraud";

                  // Extract Amount and Time from stored input_features if available
                  const amount = rec.input_features?.Amount ?? "—";
                  const time   = rec.input_features?.Time   ?? "—";

                  return (
                    <tr key={rec.id || idx}
                      style={{ background: isFrd ? "#fff5f5" : "#ffffff",
                               transition: "background 0.1s" }}
                      onMouseEnter={e => e.currentTarget.style.background = isFrd ? "#fee2e2" : "#f8fafc"}
                      onMouseLeave={e => e.currentTarget.style.background = isFrd ? "#fff5f5" : "#ffffff"}>

                      {/* Row number */}
                      <Td style={{ color: "#94a3b8", fontWeight: 600 }}>
                        {rec.id || idx + 1}
                      </Td>

                      {/* Time */}
                      <Td>{typeof time === "number" ? time.toFixed(0) : time}</Td>

                      {/* Amount */}
                      <Td style={{ fontWeight: 600 }}>
                        {typeof amount === "number"
                          ? `$${amount.toFixed(2)}`
                          : amount}
                      </Td>

                      {/* Prediction — color coded */}
                      <Td>
                        <span style={{
                          color:      predColor(rec.prediction),
                          fontWeight: 700,
                          fontSize:   "13px",
                        }}>
                          {isFrd ? "🚨 " : "✓ "}
                          {rec.prediction}
                        </span>
                      </Td>

                      {/* Probability bar */}
                      <Td>
                        <div style={{ display: "flex", alignItems: "center",
                                      gap: "8px" }}>
                          <div style={{ flex: 1, height: "8px",
                                        background: "#e2e8f0",
                                        borderRadius: "999px", minWidth: "60px" }}>
                            <div style={{
                              height:     "100%",
                              width:      `${(rec.probability || 0) * 100}%`,
                              background: predColor(rec.prediction),
                              borderRadius: "999px",
                            }} />
                          </div>
                          <span style={{ fontSize: "12px", color: "#64748b",
                                         minWidth: "38px" }}>
                            {((rec.probability || 0) * 100).toFixed(1)}%
                          </span>
                        </div>
                      </Td>

                      {/* Risk level badge */}
                      <Td>
                        <span style={{
                          padding:      "3px 10px",
                          borderRadius: "999px",
                          background:   risk.bg,
                          color:        risk.color,
                          border:       `1px solid ${risk.border}`,
                          fontWeight:   600,
                          fontSize:     "12px",
                        }}>
                          {rec.risk_level}
                        </span>
                      </Td>

                      {/* Timestamp */}
                      <Td style={{ color: "#94a3b8", fontSize: "12px" }}>
                        {formatTimestamp(rec.timestamp)}
                      </Td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Shimmer animation */}
      <style>{`
        @keyframes shimmer {
          0%   { background-position: -200% 0; }
          100% { background-position:  200% 0; }
        }
      `}</style>
    </div>
  );
}
