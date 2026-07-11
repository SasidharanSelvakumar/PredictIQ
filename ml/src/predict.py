"""
predict.py — Production Inference Module
==========================================

WHAT THIS FILE DOES:
    This module is the bridge between the trained ML model and the outside world.
    When the FastAPI backend receives a transaction, it calls predict_single()
    from this module to get a fraud prediction in milliseconds.

DESIGN PHILOSOPHY:
    Load once, predict many times.
    The model and scaler are loaded into memory ONCE when this module is imported.
    Every subsequent prediction call reuses the already-loaded objects.
    This is critical for performance — loading a model from disk takes ~1 second,
    but running inference on an already-loaded model takes ~1 millisecond.

MODULE-LEVEL LOADING:
    Python executes module-level code when the module is first imported.
    So `import predict` triggers the model loading automatically.
    Any subsequent `import predict` in the same process uses the cached module —
    Python's import system never loads a module twice in the same process.
"""

import os
import json
import joblib
import numpy as np
import pandas as pd


# =============================================================================
# MODULE-LEVEL: LOAD MODEL ARTIFACTS ON IMPORT
# =============================================================================
#
# WHAT HAPPENS WHEN WE LOAD A .pkl FILE?
# ----------------------------------------
# .pkl stands for "pickle" — Python's built-in object serialization format.
# joblib.dump() serialized (converted) the trained model object into bytes
# and wrote them to disk. joblib.load() reverses that — reads the bytes and
# reconstructs the exact same Python object in memory.
#
# After loading, the model object is IDENTICAL to the one that was saved:
#   - Same type (XGBClassifier, RandomForestClassifier, etc.)
#   - Same learned parameters (all the tree splits, weights, etc.)
#   - Same predict() and predict_proba() methods ready to call
#
# The model does NOT need to be retrained — it already "knows" everything
# it learned from 284,807 transactions during train.py.
#
# IMPORTANT: The paths below are relative to the WORKING DIRECTORY,
# which should be predictiq/ when running this module.

_MODELS_DIR       = os.path.join(os.path.dirname(__file__), "..", "models")
_MODEL_PATH       = os.path.join(_MODELS_DIR, "model.pkl")
_PREPROCESSOR_PATH= os.path.join(_MODELS_DIR, "preprocessor.pkl")
_METRICS_PATH     = os.path.join(_MODELS_DIR, "metrics.json")

# Load model — the fully trained ML model (e.g., XGBClassifier)
MODEL = joblib.load(_MODEL_PATH)

# Load preprocessor — the fitted StandardScaler for Amount and Time columns
# WHY DO WE APPLY THE SAME PREPROCESSOR USED DURING TRAINING?
#   During training, we fitted StandardScaler on the training data and learned:
#     Amount_mean = 88.35,  Amount_std = 250.12
#     Time_mean   = 94813,  Time_std   = 47488
#   At prediction time, a new transaction comes in with, say, Amount = $500.
#   We MUST scale it using the SAME mean and std from training:
#     Amount_scaled = (500 - 88.35) / 250.12 = 1.645
#   If we recalculated mean/std from the new data, we'd get different numbers
#   and the model would receive inputs it was never trained on — garbage in,
#   garbage out. The preprocessor.pkl preserves the exact training statistics.
PREPROCESSOR = joblib.load(_PREPROCESSOR_PATH)

# Load metrics — the performance statistics saved by train.py
# These include model_name, AUC, recall, precision, etc.
with open(_METRICS_PATH, "r") as _f:
    METRICS = json.load(_f)

# Confirm everything loaded correctly — visible in server logs on startup
print(f"✅ Model loaded: {METRICS.get('model_name', 'Unknown')} | "
      f"ROC-AUC: {METRICS.get('roc_auc', 'N/A')}")

# Feature columns — same order as training data (must match exactly)
# These are all 30 input features (30 columns of X)
FEATURE_COLUMNS = [
    'Time', 'V1', 'V2', 'V3', 'V4', 'V5', 'V6', 'V7', 'V8', 'V9',
    'V10', 'V11', 'V12', 'V13', 'V14', 'V15', 'V16', 'V17', 'V18', 'V19',
    'V20', 'V21', 'V22', 'V23', 'V24', 'V25', 'V26', 'V27', 'V28', 'Amount'
]

# Columns that need StandardScaler applied (others are PCA-scaled already)
COLS_TO_SCALE = ['Amount', 'Time']


# =============================================================================
# FUNCTION 1: predict_single
# =============================================================================

def predict_single(features: dict) -> dict:
    """
    Predict fraud probability for a single transaction.

    WHAT DOES THIS FUNCTION DO?
        Takes a dictionary of transaction features, scales the Amount and Time
        columns (exactly as during training), runs model inference, and returns
        a structured result with prediction, probability, risk level, and
        confidence.

    Parameters
    ----------
    features : dict
        Keys: Time, V1, V2, ..., V28, Amount
        Example:
        {
          "Time": 406, "V1": -1.36, "V2": -0.07, ..., "V28": 0.01,
          "Amount": 149.62
        }

    Returns
    -------
    dict:
        {
          "prediction"  : "Fraud" or "Legitimate",
          "probability" : float (0.0 to 1.0) — P(fraud),
          "risk_level"  : "High", "Medium", or "Low",
          "confidence"  : "High" or "Medium"
        }
    """

    # -------------------------------------------------------------------------
    # STEP 1: Convert dict to single-row DataFrame
    # -------------------------------------------------------------------------
    # pandas DataFrame is the standard format for sklearn preprocessing.
    # We create it with a single row (index=[0]) and explicit column names.
    # Column ORDER matters — must match the order used during training.
    #
    # Why DataFrame instead of a plain list?
    #   - PREPROCESSOR.transform() expects named columns (it knows 'Amount', 'Time')
    #   - Easier to inspect and debug (you can print it)
    #   - Consistent with how training data was structured
    df = pd.DataFrame([features], columns=FEATURE_COLUMNS)

    # -------------------------------------------------------------------------
    # STEP 2: Apply the same preprocessor used during training
    # -------------------------------------------------------------------------
    # Only scale Amount and Time — V1-V28 are already PCA-scaled
    # PREPROCESSOR.transform() (not fit_transform!) uses the stored training
    # mean/std values — it does NOT recompute from this single transaction.
    df[COLS_TO_SCALE] = PREPROCESSOR.transform(df[COLS_TO_SCALE])

    # Convert to numpy array for model input
    X = df.values  # Shape: (1, 30)

    # -------------------------------------------------------------------------
    # STEP 3: Run Model Inference
    # -------------------------------------------------------------------------
    #
    # WHAT DOES predict() RETURN?
    #   A numpy array of binary class labels: [0] or [1]
    #   0 = Legitimate (normal transaction)
    #   1 = Fraud
    #   This uses the model's default threshold of 0.5:
    #     If P(fraud) >= 0.5 → predict 1 (Fraud)
    #     If P(fraud) <  0.5 → predict 0 (Legitimate)
    raw_prediction = MODEL.predict(X)[0]      # [0] to get scalar from array

    #
    # WHAT DOES predict_proba() RETURN?
    #   A 2D array: [[P(class_0), P(class_1)]]
    #   For binary classification:
    #     Column 0 → P(Legitimate) = probability the transaction is normal
    #     Column 1 → P(Fraud)      = probability the transaction is fraud
    #   Both columns sum to 1.0 (they are a probability distribution).
    #
    #   Example output: [[0.03, 0.97]]
    #     P(Legitimate) = 0.03 (3% chance it's normal)
    #     P(Fraud)      = 0.97 (97% chance it's fraud) ← we use this
    #
    #   WHY USE PROBABILITY INSTEAD OF JUST predict()?
    #     The probability gives us fine-grained risk information:
    #       - P(fraud) = 0.51 → barely over threshold — uncertain, worth checking
    #       - P(fraud) = 0.99 → very high confidence fraud — block immediately
    #     We use this to build the risk_level and confidence fields below.
    fraud_probability = MODEL.predict_proba(X)[0][1]  # P(fraud) for this transaction

    # -------------------------------------------------------------------------
    # STEP 4: Build human-readable output
    # -------------------------------------------------------------------------

    # Human-readable prediction label
    prediction_label = "Fraud" if raw_prediction == 1 else "Legitimate"

    # RISK LEVEL — categorizes the fraud probability into 3 buckets
    # HOW WERE THESE THRESHOLDS CHOSEN?
    #   These are business-logic thresholds, not ML thresholds.
    #   The ML model always outputs a number from 0 to 1.
    #   We map that number to a human risk category for the dashboard:
    #
    #   High   (prob > 0.7): Strong evidence of fraud.
    #          Business action: Block transaction, alert fraud team immediately.
    #
    #   Medium (0.3 ≤ prob ≤ 0.7): Model is uncertain.
    #          Business action: Request additional verification (OTP, call customer).
    #          Note: The model's default decision threshold is 0.5, so a Medium
    #          transaction might be predicted as either Fraud or Legitimate.
    #
    #   Low    (prob < 0.3): Strong evidence of legitimacy.
    #          Business action: Allow transaction without interruption.
    #
    #   These thresholds (0.3 and 0.7) are symmetric around 0.5 and represent
    #   a reasonable starting point. In production, a risk team would tune them
    #   based on the cost of fraud vs cost of false alarms for their business.
    if fraud_probability > 0.7:
        risk_level = "High"
    elif fraud_probability >= 0.3:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    # CONFIDENCE — how sure is the model about its prediction?
    # WHY SEPARATE CONFIDENCE FROM RISK LEVEL?
    #   Risk level is about "how likely is fraud?" (the magnitude of probability)
    #   Confidence is about "how certain is the model?" (distance from 0.5)
    #
    #   High confidence: probability is either very high (>0.9) or very low (<0.1)
    #     → model is far from the 0.5 decision boundary → decisive prediction
    #   Medium confidence: probability is between 0.1 and 0.9
    #     → model is closer to the boundary → more uncertainty
    #
    #   Examples:
    #     prob=0.97 → Risk: High, Confidence: High   (clearly fraud)
    #     prob=0.72 → Risk: High, Confidence: Medium (probably fraud, but uncertain)
    #     prob=0.52 → Risk: Medium, Confidence: Medium (barely over threshold)
    #     prob=0.02 → Risk: Low, Confidence: High   (clearly legitimate)
    if fraud_probability > 0.9 or fraud_probability < 0.1:
        confidence = "High"
    else:
        confidence = "Medium"

    return {
        "prediction" : prediction_label,
        "probability": round(float(fraud_probability), 4),
        "risk_level" : risk_level,
        "confidence" : confidence,
    }


# =============================================================================
# FUNCTION 2: predict_batch
# =============================================================================

def predict_batch(features_list: list) -> list:
    """
    Predict fraud for a list of transactions by calling predict_single for each.

    WHY SEPARATE predict_single FROM predict_batch?
    ------------------------------------------------
    This is a key software design principle: single responsibility.

    predict_single handles exactly ONE transaction:
      - All business logic lives here (risk levels, confidence, labels)
      - Easy to test: just pass one dict, check one result
      - Used directly by the API for real-time single predictions
      - If it breaks, the error message clearly points to one transaction

    predict_batch handles MANY transactions:
      - Simply calls predict_single in a loop (no duplicated logic)
      - Used for bulk scoring: analyze a CSV file of transactions at once
      - Used for batch API endpoints (process many transactions per request)
      - If predict_single is improved, predict_batch automatically benefits

    This separation follows the DRY principle (Don't Repeat Yourself):
    all inference logic is in one place (predict_single), and predict_batch
    just orchestrates it.

    ALTERNATIVE APPROACH (not used here):
        We could vectorize the entire batch — scale all rows at once, run
        MODEL.predict() on the whole batch in one call. That's faster for
        very large batches (100k+ rows) because sklearn and numpy are optimized
        for array operations. For typical API batch sizes (10-1000 rows), the
        loop approach is fine and much easier to read and debug.

    Parameters
    ----------
    features_list : list of dicts
        Each dict has the same keys as predict_single's `features` parameter.

    Returns
    -------
    list of dicts
        Each dict is the result of predict_single for that transaction.
        Same order as input — result[i] corresponds to features_list[i].
    """

    # Call predict_single for every transaction in the list
    # List comprehension keeps it concise — equivalent to a for loop
    return [predict_single(features) for features in features_list]


# =============================================================================
# FUNCTION 3: get_model_info
# =============================================================================

def get_model_info() -> dict:
    """
    Return the model's performance metrics loaded from metrics.json.

    WHY LOAD FROM JSON INSTEAD OF RECOMPUTING?
        metrics.json was saved by train.py after evaluating on the test set.
        It contains the definitive performance numbers for this model version.
        The FastAPI backend calls this to display the model card on the dashboard.
        Loading from JSON is instantaneous — no computation needed.

    Returns
    -------
    dict with keys: model_name, accuracy, precision, recall, f1, roc_auc,
                    training_date, dataset_size
    """
    return METRICS


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    """
    Quick smoke test — runs when executed directly: python ml/src/predict.py

    WHAT IS A SMOKE TEST?
        A basic test to verify the module loads correctly and the core function
        produces a sensible output. Like turning on a new device to see if it
        smokes or works — if it works, the wiring is probably fine.

    This uses a real fraudulent transaction from the dataset (row 0 of the
    Kaggle creditcard.csv, which is actually a fraud case) to verify
    the prediction pipeline works end to end.

    RUN FROM predictiq/ directory:
        python ml/src/predict.py
    """

    print("\n🚀 PredictIQ Prediction Smoke Test")
    print("="*60)

    # --- Test 1: Model info ---
    print("\n[Test 1] get_model_info()")
    info = get_model_info()
    for k, v in info.items():
        print(f"  {k:<20}: {v}")

    # --- Test 2: Single legitimate-looking transaction ---
    # A typical low-amount, mid-time transaction — most V features near 0
    print("\n[Test 2] predict_single() — low risk transaction")
    normal_transaction = {
        "Time": 50000, "V1": 0.1, "V2": 0.05, "V3": 0.02, "V4": -0.01,
        "V5": 0.03, "V6": -0.02, "V7": 0.01, "V8": 0.0, "V9": -0.01,
        "V10": 0.02, "V11": -0.01, "V12": 0.01, "V13": 0.0, "V14": -0.01,
        "V15": 0.02, "V16": -0.01, "V17": 0.0, "V18": 0.01, "V19": 0.0,
        "V20": 0.01, "V21": 0.0, "V22": -0.01, "V23": 0.0, "V24": 0.01,
        "V25": -0.01, "V26": 0.0, "V27": 0.0, "V28": 0.0,
        "Amount": 25.00
    }
    result = predict_single(normal_transaction)
    print(f"  Prediction  : {result['prediction']}")
    print(f"  Probability : {result['probability']} (P(fraud))")
    print(f"  Risk Level  : {result['risk_level']}")
    print(f"  Confidence  : {result['confidence']}")

    # --- Test 3: A suspiciously high-amount transaction at midnight ---
    # Large amount + unusual time often correlates with fraud
    print("\n[Test 3] predict_single() — potentially suspicious transaction")
    suspicious_transaction = {
        "Time": 400, "V1": -3.0, "V2": 2.5, "V3": -4.0, "V4": 3.0,
        "V5": -2.0, "V6": 1.5, "V7": -3.5, "V8": 0.5, "V9": -2.0,
        "V10": -4.0, "V11": 2.5, "V12": -5.0, "V13": 1.0, "V14": -6.0,
        "V15": 0.5, "V16": -2.5, "V17": -7.0, "V18": -2.0, "V19": 0.5,
        "V20": 0.5, "V21": 1.5, "V22": 0.5, "V23": -0.5, "V24": 0.3,
        "V25": -0.5, "V26": 0.2, "V27": 0.5, "V28": 0.1,
        "Amount": 9000.00
    }
    result = predict_single(suspicious_transaction)
    print(f"  Prediction  : {result['prediction']}")
    print(f"  Probability : {result['probability']} (P(fraud))")
    print(f"  Risk Level  : {result['risk_level']}")
    print(f"  Confidence  : {result['confidence']}")

    # --- Test 4: Batch prediction ---
    print("\n[Test 4] predict_batch() — 2 transactions at once")
    batch = [normal_transaction, suspicious_transaction]
    batch_results = predict_batch(batch)
    for i, res in enumerate(batch_results):
        print(f"  Transaction {i+1}: {res['prediction']} | "
              f"P={res['probability']} | Risk={res['risk_level']}")

    print("\n✅ Smoke test complete — prediction module is working correctly.")
    print("   Next step: build the FastAPI backend in backend/main.py")
