"""
schemas.py — Pydantic Data Validation Models
=============================================

WHAT ARE PYDANTIC SCHEMAS?
    Pydantic is a data validation library built into FastAPI.
    A "schema" is a blueprint that defines the exact shape of data
    flowing IN and OUT of your API endpoints.

    WHAT PYDANTIC DOES FOR YOU AUTOMATICALLY:
    1. VALIDATION   : If a client sends "Amount": "hello" (string instead of
                      float), Pydantic rejects it immediately with a clear
                      422 Unprocessable Entity error — before your code even
                      runs. You never write "if type(Amount) != float" manually.

    2. SERIALIZATION: Pydantic converts Python objects (like a SQLAlchemy row)
                      into clean JSON for the HTTP response automatically.

    3. DOCUMENTATION: FastAPI reads these schemas and auto-generates an
                      interactive API docs page at /docs — including all field
                      names, types, and example values. Zero extra work.

    4. TYPE SAFETY  : Your editor can autocomplete fields and catch bugs
                      before runtime because Python knows the exact shape.

    ANALOGY:
        Think of a schema like a customs form at an airport.
        Every passenger (request) must fill it out exactly right.
        If a field is missing or wrong type, you're turned away at the gate
        before you ever reach the destination (your route handler function).
"""

from typing import List, Optional
from pydantic import BaseModel, Field
from datetime import datetime


# =============================================================================
# SCHEMA 1: TransactionInput
# =============================================================================

class TransactionInput(BaseModel):
    """
    Defines the exact shape of a fraud detection request.

    Every POST /predict request body must match this schema exactly.
    All 30 fields are required — no field can be omitted.

    WHY 30 FIELDS?
        The creditcard.csv dataset has 30 feature columns:
          - Time   : Seconds elapsed since first transaction in dataset
          - V1–V28 : PCA-transformed features (anonymized for privacy)
          - Amount : Transaction dollar amount

        These match exactly what our trained model expects as input.
        If you send 29 fields, Pydantic raises 422 before predict_single() runs.
    """

    # Transaction timing — seconds since start of dataset recording
    Time:   float = Field(..., example=406.0,
                          description="Seconds elapsed since first transaction")

    # PCA-transformed features V1 through V28
    # These are anonymized — we don't know what the original features were
    # The ... means "required" (no default value)
    V1:     float = Field(..., example=-1.3598071336738)
    V2:     float = Field(..., example=-0.0727811733098497)
    V3:     float = Field(..., example=2.53634673796914)
    V4:     float = Field(..., example=1.37815522427443)
    V5:     float = Field(..., example=-0.338320769942518)
    V6:     float = Field(..., example=0.462387777762292)
    V7:     float = Field(..., example=0.239598554061257)
    V8:     float = Field(..., example=0.0986979012610507)
    V9:     float = Field(..., example=0.363786969611213)
    V10:    float = Field(..., example=0.0907941719789316)
    V11:    float = Field(..., example=-0.551599533260813)
    V12:    float = Field(..., example=-0.617800855762348)
    V13:    float = Field(..., example=-0.991389847235408)
    V14:    float = Field(..., example=-0.311169353699879)
    V15:    float = Field(..., example=1.46817697209427)
    V16:    float = Field(..., example=-0.470400525259478)
    V17:    float = Field(..., example=0.207971241929242)
    V18:    float = Field(..., example=0.0257905801985591)
    V19:    float = Field(..., example=0.403992960255733)
    V20:    float = Field(..., example=0.251412098239705)
    V21:    float = Field(..., example=-0.018306777944153)
    V22:    float = Field(..., example=0.277837575558899)
    V23:    float = Field(..., example=-0.110473910188767)
    V24:    float = Field(..., example=0.0669280749146731)
    V25:    float = Field(..., example=0.128539358273528)
    V26:    float = Field(..., example=-0.189114843888824)
    V27:    float = Field(..., example=0.133558376740387)
    V28:    float = Field(..., example=-0.0210530534538215)

    # Dollar amount of the transaction
    Amount: float = Field(..., example=149.62,
                          description="Transaction amount in dollars")

    class Config:
        """
        Pydantic Config class customizes model behavior.

        json_schema_extra provides example values that appear in:
          1. The /docs Swagger UI — shows users exactly what to send
          2. The /openapi.json spec — consumed by frontend API clients
          3. Testing tools like Postman or curl

        These example values are from the first row of creditcard.csv
        which is actually a real fraudulent transaction from the dataset.
        """
        json_schema_extra = {
            "example": {
                "Time": 406.0, "Amount": 149.62,
                "V1": -1.3598, "V2": -0.0728, "V3": 2.5363,
                "V4": 1.3782, "V5": -0.3383, "V6": 0.4624,
                "V7": 0.2396, "V8": 0.0987, "V9": 0.3638,
                "V10": 0.0908, "V11": -0.5516, "V12": -0.6178,
                "V13": -0.9914, "V14": -0.3112, "V15": 1.4682,
                "V16": -0.4704, "V17": 0.2080, "V18": 0.0258,
                "V19": 0.4040, "V20": 0.2514, "V21": -0.0183,
                "V22": 0.2778, "V23": -0.1105, "V24": 0.0669,
                "V25": 0.1285, "V26": -0.1891, "V27": 0.1336,
                "V28": -0.0211,
            }
        }


# =============================================================================
# SCHEMA 2: PredictionOutput
# =============================================================================

class PredictionOutput(BaseModel):
    """
    Defines the exact shape of a fraud detection response.

    Every POST /predict response body will match this schema.
    FastAPI uses this to validate the data your route handler returns
    AND to serialize it into JSON for the HTTP response.

    The frontend knows exactly what fields to expect, making integration
    between React and FastAPI reliable and self-documenting.
    """

    # "Fraud" or "Legitimate" — human-readable verdict
    prediction:  str   = Field(..., example="Fraud",
                               description="Fraud or Legitimate")

    # Probability of fraud — 0.0 (definitely normal) to 1.0 (definitely fraud)
    # This is the raw output of model.predict_proba()[:, 1]
    probability: float = Field(..., example=0.9997,
                               description="Probability of fraud (0.0 to 1.0)")

    # Business risk category derived from probability
    risk_level:  str   = Field(..., example="High",
                               description="High / Medium / Low")

    # Model certainty about its prediction
    confidence:  str   = Field(..., example="High",
                               description="High or Medium confidence")

    # ISO timestamp of when the prediction was made
    timestamp:   str   = Field(..., example="2026-07-02T10:30:00",
                               description="UTC timestamp of prediction")


# =============================================================================
# SCHEMA 3: BatchPredictionInput
# =============================================================================

class BatchPredictionInput(BaseModel):
    """
    Input schema for POST /batch-predict endpoint.

    Accepts a list of transactions to score in one API call.
    Useful for:
      - Processing a CSV file of transactions
      - End-of-day batch fraud screening
      - Re-scoring historical transactions with a new model

    WHY BATCH INSTEAD OF MULTIPLE SINGLE CALLS?
        1 HTTP request with 100 transactions is much more efficient than
        100 separate HTTP requests. Reduces latency, server overhead,
        and network round-trips.
    """

    transactions: List[TransactionInput] = Field(
        ...,
        description="List of transactions to score for fraud",
        min_length=1,       # Must send at least 1 transaction
    )


# =============================================================================
# SCHEMA 4: BatchPredictionOutput
# =============================================================================

class BatchPredictionOutput(BaseModel):
    """
    Output schema for POST /batch-predict endpoint.

    Returns all predictions plus summary statistics so the frontend
    can immediately display fraud counts without counting the list itself.
    """

    # List of individual prediction results — same order as input
    predictions: List[PredictionOutput] = Field(
        ...,
        description="Prediction result for each input transaction"
    )

    # Total number of transactions processed
    total: int = Field(..., example=10,
                       description="Total transactions processed")

    # How many were flagged as fraud — useful for dashboard summary cards
    fraud_count: int = Field(..., example=2,
                             description="Number of transactions predicted as Fraud")
