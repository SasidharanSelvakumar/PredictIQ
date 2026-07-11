"""
main.py — FastAPI Application Entry Point
==========================================

WHAT IS FASTAPI?
    FastAPI is a modern Python web framework for building APIs.
    It is built on top of Starlette (ASGI web framework) and Pydantic
    (data validation). Key features:

    1. AUTOMATIC DOCS:
       FastAPI reads your route signatures and Pydantic schemas and generates
       an interactive Swagger UI at /docs — no extra code needed.
       Visit http://localhost:8000/docs to test all endpoints in the browser.

    2. TYPE-DRIVEN VALIDATION:
       Function parameters with type hints are automatically validated.
       If a request sends wrong data types, FastAPI returns a 422 error
       with a clear explanation — before your code even runs.

    3. ASYNC SUPPORT:
       Routes can be async def for non-blocking I/O (database queries,
       external API calls). This allows handling many concurrent requests.

    4. OPENAPI SPEC:
       Automatically generates an OpenAPI JSON spec at /openapi.json.
       The React frontend can use this to auto-generate typed API clients.

HOW THE /docs PAGE IS AUTO-GENERATED:
    When FastAPI starts, it inspects every @app.get() / @app.post() route:
      - Route path and HTTP method
      - Request body schema (from Pydantic model type hint)
      - Response schema (from response_model parameter)
      - Docstring → description in UI
    It combines all this into an OpenAPI spec and serves Swagger UI at /docs.
    You write one function, FastAPI generates the documentation. No YAML/JSON
    spec files to maintain manually.
"""

import os
import sys
import json
from datetime import datetime, timezone
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from dotenv import load_dotenv

# -------------------------------------------------------------------------
# LOAD ENVIRONMENT VARIABLES
# -------------------------------------------------------------------------
# python-dotenv reads the .env file and makes all variables available via
# os.getenv(). Must be called before any code that reads env vars.
# The .env file is one level up from backend/ (at predictiq/ root).
load_dotenv(
    dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env")
)

# Read OpenAI key if set (reserved for future AI-powered fraud explanation feature)
# We load it here so it's available app-wide via os.getenv("OPENAI_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# -------------------------------------------------------------------------
# ML MODULE PATH SETUP
# -------------------------------------------------------------------------
# PROBLEM: backend/main.py needs to import from ml/src/predict.py.
# But Python's import system only knows about the current directory and
# installed packages — it doesn't automatically find sibling directories.
#
# SOLUTION: Add the predictiq/ root directory to sys.path so Python can
# find `ml.src.predict` as a module path.
#
# sys.path is a list of directories Python searches when you `import` something.
# By inserting the project root at position 0 (highest priority), we ensure
# `import ml.src.predict` resolves to predictiq/ml/src/predict.py correctly.
#
# __file__  = predictiq/backend/main.py
# dirname   = predictiq/backend/
# dirname.. = predictiq/            ← this is what we add to sys.path
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

# Now we can import from ml/src/ as if they were installed packages
from ml.src.predict   import predict_single, predict_batch, get_model_info
from ml.src.evaluate  import generate_all_reports

# Import our own backend modules
from backend.schemas   import (
    TransactionInput,
    PredictionOutput,
    BatchPredictionInput,
    BatchPredictionOutput,
)
from backend.database  import get_db, init_db, Prediction


# =============================================================================
# FASTAPI APP INSTANCE
# =============================================================================

app = FastAPI(
    title       = "PredictIQ — Credit Card Fraud Detection API",
    description = (
        "ML-powered fraud detection API. "
        "Submit credit card transaction features and get real-time fraud predictions. "
        "Powered by XGBoost trained on 284,807 transactions with MLflow tracking."
    ),
    version     = "1.0.0",
    docs_url    = "/docs",       # Swagger UI endpoint
    redoc_url   = "/redoc",      # ReDoc alternative docs endpoint
    openapi_url = "/openapi.json",
)


# =============================================================================
# CORS MIDDLEWARE
# =============================================================================
#
# WHAT IS CORS?
#   CORS = Cross-Origin Resource Sharing.
#
#   "Origin" = protocol + domain + port.
#   Examples:
#     http://localhost:5173  (React dev server)
#     https://myapp.com      (production frontend)
#     http://localhost:8000  (this FastAPI server)
#
#   BROWSER SECURITY RULE (Same-Origin Policy):
#     By default, browsers BLOCK JavaScript from making requests to a
#     DIFFERENT origin than the page it's running on.
#     So React (localhost:5173) cannot call FastAPI (localhost:8000)
#     without explicit permission.
#
#   WHY DOES THIS EXIST?
#     Prevents malicious websites from making requests to your bank's API
#     using your logged-in cookies. The browser enforces this, not the server.
#
#   HOW CORS FIXES IT:
#     The server adds headers like:
#       Access-Control-Allow-Origin: http://localhost:5173
#     The browser sees this and allows the request.
#     Without this header, the browser blocks the response — the API call fails
#     even though the server processed it fine.
#
#   WHY "*" (ALL ORIGINS)?
#     We allow "*" in development for convenience.
#     In production, restrict to your actual frontend domain only:
#       allow_origins=["https://predictiq.yourcompany.com"]

app.add_middleware(
    CORSMiddleware,
    allow_origins     = ["http://localhost:5173", "*"],  # React dev server + all others
    allow_credentials = True,
    allow_methods     = ["*"],      # Allow GET, POST, PUT, DELETE, OPTIONS, etc.
    allow_headers     = ["*"],      # Allow Content-Type, Authorization, etc.
)


# =============================================================================
# STARTUP EVENT
# =============================================================================
#
# WHAT IS A STARTUP EVENT?
#   @app.on_event("startup") registers a function that FastAPI runs
#   ONCE when the server starts — before it begins accepting any requests.
#
#   Use this for one-time initialization that must succeed before
#   the app can serve traffic:
#     - Database table creation (init_db)
#     - Warming up caches
#     - Validating external service connections
#     - Loading large configuration files
#
#   If the startup function raises an exception, the server refuses to start.
#   This is better than discovering a broken database at the first request.
#
#   LIFECYCLE:
#     Server starts → on_event("startup") runs → app accepts requests
#     Server stops  → on_event("shutdown") runs (if defined) → process exits

@app.on_event("startup")
async def startup_event():
    """
    Runs once when the FastAPI server starts.
    Creates database tables and confirms the ML model is loaded.
    """
    print("\n🚀 PredictIQ API starting up...")

    # Create database tables (safe to call even if tables already exist)
    init_db()

    # Confirm the ML model is loaded and ready
    # predict.py loads the model at module import time, so it's already in memory
    model_info = get_model_info()
    print(f"✅ ML Model ready: {model_info.get('model_name')} "
          f"| AUC: {model_info.get('roc_auc')}")
    print("✅ API ready — visit http://localhost:8000/docs\n")


# =============================================================================
# ROUTE 1: GET /health
# =============================================================================

@app.get(
    "/health",
    tags=["System"],
    summary="Health check — verify API is running",
)
async def health_check():
    """
    Simple health check endpoint.

    Used by:
      - Load balancers to check if the instance is alive
      - Monitoring systems (Prometheus, Datadog) to track uptime
      - Docker health checks in docker-compose.yml
      - CI/CD pipelines to verify the deployment succeeded

    Returns a 200 OK with basic status info.
    If the model isn't loaded, this will raise an exception
    and return 500 — signaling the instance is unhealthy.
    """
    model_info = get_model_info()
    return {
        "status"         : "healthy",
        "model"          : model_info.get("model_name", "Unknown"),
        "model_auc"      : model_info.get("roc_auc"),
        "model_recall"   : model_info.get("recall"),
        "api_version"    : "1.0.0",
        "timestamp"      : datetime.now(timezone.utc).isoformat(),
    }


# =============================================================================
# ROUTE 2: POST /predict
# =============================================================================

@app.post(
    "/predict",
    response_model = PredictionOutput,
    tags           = ["Prediction"],
    summary        = "Predict fraud for a single transaction",
    responses      = {
        422: {"description": "Validation error — missing or wrong-type field"},
        500: {"description": "Internal server error — model inference failed"},
    },
)
async def predict_transaction(
    transaction: TransactionInput,      # FastAPI validates this against TransactionInput schema
    db: Session = Depends(get_db),      # FastAPI injects a DB session via the dependency
):
    """
    Submit a single credit card transaction for fraud detection.

    **Input**: All 30 transaction features (Time, V1–V28, Amount)

    **Output**: Fraud prediction, probability score, risk level, confidence

    **Example use case**: A payment processor calls this endpoint in real-time
    for every transaction, and blocks those with risk_level = "High".

    **Error handling**:
    - 422: Missing fields or wrong data types (Pydantic validation)
    - 500: Model inference failed (unexpected internal error)
    """
    try:
        # Convert the Pydantic model to a plain dict for predict_single()
        # .model_dump() serializes all fields to a Python dict
        features_dict = transaction.model_dump()

        # Call the ML inference function from ml/src/predict.py
        result = predict_single(features_dict)

        # Add timestamp to the result
        timestamp = datetime.now(timezone.utc).isoformat()
        result["timestamp"] = timestamp

        # -----------------------------------------------------------------
        # SAVE TO DATABASE
        # -----------------------------------------------------------------
        # Create a new Prediction ORM object with the results
        db_prediction = Prediction(
            input_features = json.dumps(features_dict),   # Store input as JSON string
            prediction     = result["prediction"],
            probability    = result["probability"],
            risk_level     = result["risk_level"],
            confidence     = result["confidence"],
            timestamp      = datetime.now(timezone.utc),
        )
        db.add(db_prediction)       # Queue the INSERT statement
        db.commit()                 # Execute INSERT and commit the transaction
        db.refresh(db_prediction)   # Reload from DB to get auto-assigned id

        return result

    except ValueError as e:
        # ValueError from our code — e.g., missing feature in the input dict
        raise HTTPException(status_code=422, detail=str(e))

    except Exception as e:
        # Unexpected error — model inference failure, DB error, etc.
        # Log the full error for debugging but return a safe message to the client
        print(f"ERROR in /predict: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Prediction failed: {str(e)}"
        )


# =============================================================================
# ROUTE 3: POST /batch-predict
# =============================================================================

@app.post(
    "/batch-predict",
    response_model = BatchPredictionOutput,
    tags           = ["Prediction"],
    summary        = "Predict fraud for multiple transactions at once",
)
async def batch_predict_transactions(
    batch: BatchPredictionInput,
    db: Session = Depends(get_db),
):
    """
    Submit multiple transactions for fraud detection in a single request.

    More efficient than calling /predict N times for N transactions.

    **Use cases**:
    - End-of-day batch screening of pending transactions
    - Re-scoring historical data with an updated model
    - Loading a CSV of transactions from the frontend dashboard

    **Returns**: All predictions plus summary counts (total, fraud_count)
    """
    try:
        # Convert list of Pydantic models to list of dicts
        features_list = [t.model_dump() for t in batch.transactions]

        # Call batch inference from ml/src/predict.py
        raw_results = predict_batch(features_list)

        # Add timestamps and save each prediction to the database
        timestamp = datetime.now(timezone.utc).isoformat()
        predictions_output = []

        for features_dict, result in zip(features_list, raw_results):
            result["timestamp"] = timestamp

            # Save to database
            db_prediction = Prediction(
                input_features = json.dumps(features_dict),
                prediction     = result["prediction"],
                probability    = result["probability"],
                risk_level     = result["risk_level"],
                confidence     = result["confidence"],
                timestamp      = datetime.now(timezone.utc),
            )
            db.add(db_prediction)

            predictions_output.append(PredictionOutput(**result))

        # Commit all inserts in one transaction — much faster than committing one by one
        db.commit()

        # Count frauds for the summary
        fraud_count = sum(1 for p in predictions_output if p.prediction == "Fraud")

        return BatchPredictionOutput(
            predictions = predictions_output,
            total       = len(predictions_output),
            fraud_count = fraud_count,
        )

    except Exception as e:
        print(f"ERROR in /batch-predict: {e}")
        raise HTTPException(status_code=500, detail=f"Batch prediction failed: {str(e)}")


# =============================================================================
# ROUTE 4: GET /model-info
# =============================================================================

@app.get(
    "/model-info",
    tags    = ["Model"],
    summary = "Get model performance metrics and evaluation data",
)
async def model_info():
    """
    Returns full model performance data for the dashboard.

    **Includes**:
    - Model name, training date, dataset size
    - Accuracy, Precision, Recall, F1, ROC-AUC (from test set evaluation)
    - ROC curve data (fpr, tpr arrays) for rendering the chart in React
    - Confusion matrix values (TP, TN, FP, FN)
    - Top 15 feature importances for the feature importance bar chart

    The React dashboard uses this endpoint to populate all metric cards
    and visualizations on page load.
    """
    try:
        # Base model metrics (from metrics.json saved by train.py)
        metrics = get_model_info()

        # Load evaluation results (from evaluation_results.json saved by evaluate.py)
        # This contains roc_curve, confusion_matrix, feature_importance data
        eval_path = os.path.join(_PROJECT_ROOT, "ml", "models", "evaluation_results.json")

        eval_data = {}
        if os.path.exists(eval_path):
            with open(eval_path, "r") as f:
                eval_data = json.load(f)
        else:
            # evaluation_results.json not found — return metrics only
            print(f"⚠️  evaluation_results.json not found at {eval_path}")
            print("    Run: python ml/src/evaluate.py to generate it")

        # Combine into one response
        return {
            **metrics,                                                  # model_name, accuracy, etc.
            "roc_curve"          : eval_data.get("roc_curve", {}),
            "confusion_matrix"   : eval_data.get("confusion_matrix", {}),
            "feature_importance" : eval_data.get("feature_importance", []),
        }

    except Exception as e:
        print(f"ERROR in /model-info: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to load model info: {str(e)}")


# =============================================================================
# ROUTE 5: GET /predictions
# =============================================================================

@app.get(
    "/predictions",
    tags    = ["History"],
    summary = "Retrieve recent prediction history from database",
)
async def get_predictions(
    limit: int = Query(
        default=100, ge=1, le=1000,
        description="Number of recent predictions to return (1–1000)"
    ),
    prediction_type: Optional[str] = Query(
        default=None,
        description='Filter by prediction type: "Fraud", "Legitimate", or None for all'
    ),
    db: Session = Depends(get_db),
):
    """
    Retrieve recent prediction history from the database.

    **Query parameters**:
    - `limit`: How many records to return (default 100, max 1000)
    - `prediction_type`: Filter to only "Fraud" or "Legitimate" predictions

    **Use cases**:
    - Dashboard history table showing recent transactions
    - Auditing which transactions were flagged as fraud
    - Monitoring fraud rate over time

    **Database query**:
    Returns predictions ordered by timestamp descending (newest first).
    """
    try:
        # Build the base query — all predictions, newest first
        query = db.query(Prediction).order_by(Prediction.timestamp.desc())

        # Apply optional filter
        if prediction_type in ("Fraud", "Legitimate"):
            query = query.filter(Prediction.prediction == prediction_type)

        # Apply limit
        records = query.limit(limit).all()

        # Convert ORM objects to dicts for JSON serialization
        return {
            "total"      : len(records),
            "predictions": [record.to_dict() for record in records],
            "filter"     : prediction_type,
            "limit"      : limit,
        }

    except Exception as e:
        print(f"ERROR in /predictions: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch predictions: {str(e)}")


# =============================================================================
# UVICORN RUNNER — for direct execution
# =============================================================================
#
# When you run `python backend/main.py`, this block executes.
# uvicorn is the ASGI server that serves FastAPI applications.
#
# WHAT IS ASGI?
#   ASGI (Asynchronous Server Gateway Interface) is the Python standard
#   for async web servers. Think of it like WSGI but supports async/await.
#   uvicorn handles the raw HTTP connections; FastAPI handles routing/logic.
#
# reload=True:
#   In development, uvicorn watches your files for changes and automatically
#   restarts the server when you save a file. This is like "hot reload" for
#   the backend — no need to manually restart after every code change.
#   NEVER use reload=True in production (it wastes CPU monitoring files).
#
# host="0.0.0.0":
#   Listen on all network interfaces, not just localhost.
#   Required when running inside Docker so external traffic can reach it.
#   On your local machine, http://localhost:8000 still works.
#
# port=8000:
#   Standard development port for FastAPI/uvicorn.
#   React dev server runs on 5173, so no conflict.

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",     # Module path:variable — tells uvicorn where the app is
        host    = "0.0.0.0",
        port    = 8000,
        reload  = True,         # Auto-restart on code changes (development only)
    )
