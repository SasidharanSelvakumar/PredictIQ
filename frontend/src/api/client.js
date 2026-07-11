/**
 * client.js — API Client for PredictIQ Backend
 * ==============================================
 *
 * WHAT THIS FILE DOES:
 *   Provides a clean JavaScript interface to the FastAPI backend.
 *   All HTTP requests are centralized here.
 *
 * BASE URL STRATEGY:
 *   In development (npm run dev):
 *     Vite proxies /api/* → http://localhost:8000 (configured in vite.config.js).
 *     We use BASE_URL = "" (empty string) so all fetch calls use relative paths
 *     like /api/predict, which Vite's dev proxy rewrites to localhost:8000/predict.
 *
 *   In production (Docker / nginx):
 *     nginx proxies /api/* → http://backend:8000 (strips the /api prefix).
 *     Relative /api/* paths work because the browser hits nginx on port 80.
 *     No CORS issues — browser origin == nginx origin.
 *
 *   Both environments use BASE_URL = "" + /api/* prefix. Never hardcode a port.
 *
 * WHY CENTRALIZE API CALLS?
 *   - Single source of truth for BASE_URL (change once for production)
 *   - Consistent error handling across all API calls
 *   - Each function documents exactly what it sends and returns
 *   - Easy to swap for a mock during testing
 *
 * ERROR HANDLING PATTERN:
 *   Every function wraps fetch() in try/catch.
 *   On failure, returns { error: "message" } instead of throwing.
 *   Components check for result.error before using the data.
 *   This keeps error handling in the component layer, not scattered in
 *   try/catch blocks throughout the app.
 */

// Empty string = use relative URLs.
// All paths below are prefixed with /api/ which routes through nginx → FastAPI.
const BASE_URL = "";

/**
 * Get model performance metrics and evaluation data.
 * Used by Dashboard tab to populate all metric cards and charts.
 *
 * @returns {Promise<Object>}
 *   - model_name, accuracy, precision, recall, f1, roc_auc, training_date
 *   - roc_curve:          { fpr: number[], tpr: number[], auc: number }
 *   - confusion_matrix:   { TP, TN, FP, FN }
 *   - feature_importance: [{ feature: string, importance: number }, ...]
 */
export async function getModelInfo() {
  try {
    const response = await fetch(`${BASE_URL}/api/model-info`);
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }
    return await response.json();
  } catch (error) {
    console.error("getModelInfo failed:", error);
    return { error: error.message || "Failed to fetch model info" };
  }
}

/**
 * Predict fraud for a single transaction.
 * Called by PredictionForm when the user clicks "Analyze Transaction".
 *
 * @param {Object} transactionData  All 30 features: {Time, V1–V28, Amount}
 * @returns {Promise<Object>}
 *   - prediction:  "Fraud" | "Legitimate"
 *   - probability: number  (0.0 – 1.0)
 *   - risk_level:  "High" | "Medium" | "Low"
 *   - confidence:  "High" | "Medium"
 *   - timestamp:   ISO string
 */
export async function predict(transactionData) {
  try {
    const response = await fetch(`${BASE_URL}/api/predict`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(transactionData),
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || `HTTP ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    console.error("predict failed:", error);
    return { error: error.message || "Prediction failed" };
  }
}

/**
 * Predict fraud for multiple transactions in one API call.
 * More efficient than looping over predict() for each transaction.
 *
 * @param {Array<Object>} transactions  Array of transaction feature objects
 * @returns {Promise<Object>}
 *   - predictions:  PredictionOutput[]
 *   - total:        number
 *   - fraud_count:  number
 */
export async function batchPredict(transactions) {
  try {
    const response = await fetch(`${BASE_URL}/api/batch-predict`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transactions }),
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || `HTTP ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    console.error("batchPredict failed:", error);
    return { error: error.message || "Batch prediction failed" };
  }
}

/**
 * Get recent prediction history from the database.
 * Used by PredictionHistory component on mount and on refresh.
 *
 * @param {number} limit            Max records to return (default 100)
 * @param {string|null} predictionType  "Fraud", "Legitimate", or null for all
 * @returns {Promise<Object>}
 *   - predictions: { id, prediction, probability, risk_level, confidence, timestamp }[]
 *   - total:       number
 */
export async function getPredictions(limit = 100, predictionType = null) {
  try {
    const params = new URLSearchParams({ limit: String(limit) });
    if (predictionType) params.append("prediction_type", predictionType);

    const response = await fetch(`${BASE_URL}/api/predictions?${params}`);
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }

    return await response.json();
  } catch (error) {
    console.error("getPredictions failed:", error);
    return { error: error.message || "Failed to fetch prediction history" };
  }
}

/**
 * Check if the FastAPI server is running and healthy.
 * Called on app mount to set the status indicator in the header.
 *
 * @returns {Promise<Object>}
 *   - status:      "healthy"
 *   - model:       model name string
 *   - model_auc:   number
 */
export async function checkHealth() {
  try {
    const response = await fetch(`${BASE_URL}/api/health`);
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }
    return await response.json();
  } catch (error) {
    console.error("checkHealth failed:", error);
    return { error: error.message || "API server is not reachable" };
  }
}
