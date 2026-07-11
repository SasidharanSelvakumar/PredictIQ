"""
database.py — SQLAlchemy Database Setup & Models
=================================================

WHAT IS SQLALCHEMY ORM vs RAW SQL?
------------------------------------
RAW SQL approach (what you might know):
    cursor.execute("INSERT INTO predictions (prediction, probability) VALUES ('Fraud', 0.99)")
    cursor.execute("SELECT * FROM predictions WHERE prediction = 'Fraud'")

    Problems:
      - You write SQL strings manually → typos cause runtime crashes
      - No type checking — Python doesn't know what columns exist
      - Hard to refactor — rename a column and you miss 10 SQL strings
      - SQL injection risk if you concatenate user input into queries

SQLALCHEMY ORM (Object-Relational Mapper) approach:
    db.add(Prediction(prediction="Fraud", probability=0.99))
    db.query(Prediction).filter(Prediction.prediction == "Fraud").all()

    Benefits:
      - Write Python, not SQL strings — your editor can autocomplete columns
      - Type-safe: ORM knows Prediction.probability is a Float
      - Database-agnostic: swap PostgreSQL → SQLite by changing one URL
      - Automatic SQL injection protection
      - Relationships between tables expressed as Python class attributes

    HOW IT WORKS:
      - You define a Python class (Prediction) that maps to a database table
      - Each class attribute (id, prediction, probability) maps to a column
      - SQLAlchemy translates your Python operations into the correct SQL
        for whichever database backend you're using

DATABASE CHOICE:
    Development  : SQLite (single file, no server needed, perfect for dev/testing)
    Production   : PostgreSQL (via DATABASE_URL in .env — robust, scalable, concurrent)
    The code is identical for both — only the URL changes.
"""

import os
import json
from datetime import datetime, timezone

from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text
from sqlalchemy.orm import declarative_base, sessionmaker
from dotenv import load_dotenv

# Load environment variables from .env file
# python-dotenv reads the .env file and sets them as environment variables
# so os.getenv() can access them. Without this call, .env values aren't loaded.
load_dotenv(
    dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env")
)

# -------------------------------------------------------------------------
# DATABASE URL — read from .env
# -------------------------------------------------------------------------
# In production (Docker): "postgresql://user:pass@db:5432/predictiq"
# In local development:   falls back to SQLite (no PostgreSQL server needed)
#
# SMART FALLBACK LOGIC:
#   The .env file has a Docker PostgreSQL URL ("db" host) which only resolves
#   inside Docker's network. When running locally without Docker, we detect
#   this and fall back to SQLite automatically so development works out of the box.
_raw_db_url = os.getenv("DB_URL", "")

# Use SQLite fallback when:
#   1. DB_URL is not set at all, OR
#   2. DB_URL points to Docker host "db" (only valid inside Docker Compose)
_is_docker_url = "@db:" in _raw_db_url or "@db/" in _raw_db_url
DATABASE_URL = (
    _raw_db_url
    if (_raw_db_url and not _is_docker_url)
    else "sqlite:///./predictiq_dev.db"
)

if _is_docker_url or not _raw_db_url:
    print(f"ℹ️  Using SQLite for local development: predictiq_dev.db")
    print(f"   (Set DB_URL to a reachable PostgreSQL URL for production)")

# If using SQLite (development), we need connect_args to allow multi-threaded
# access from FastAPI's async request handlers.
# PostgreSQL doesn't need this — it handles concurrency natively.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

# -------------------------------------------------------------------------
# ENGINE — the connection to the actual database
# -------------------------------------------------------------------------
# create_engine() sets up the connection pool but doesn't connect immediately.
# The first actual query triggers the real connection.
engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    echo=False,     # Set echo=True to print all SQL statements (useful for debugging)
)

# -------------------------------------------------------------------------
# SESSION FACTORY — creates individual database sessions
# -------------------------------------------------------------------------
# Each HTTP request gets its own database session (think: its own transaction).
# SessionLocal() creates a new session instance for each request.
# autocommit=False → we must explicitly call db.commit() to save changes
# autoflush=False  → don't auto-send SQL until we commit
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# -------------------------------------------------------------------------
# BASE CLASS — all ORM models inherit from this
# -------------------------------------------------------------------------
# declarative_base() creates a base class that tracks all model definitions.
# When we call Base.metadata.create_all(engine), it creates ALL tables
# defined in classes that inherit from Base.
Base = declarative_base()


# =============================================================================
# ORM MODEL: Prediction Table
# =============================================================================

class Prediction(Base):
    """
    SQLAlchemy ORM model representing the 'predictions' database table.

    EVERY prediction made through the API is stored here.
    This gives us:
      - Full audit trail: who was flagged when, with what probability
      - Historical data for retraining future models
      - Analytics: fraud rate over time, model drift detection
      - Compliance: financial systems often legally require audit logs

    HOW ORM MAPPING WORKS:
        This Python class maps 1-to-1 with a database table named 'predictions'.
        Each class attribute with Column() maps to a table column.
        An instance of this class represents one row in the table.
    """

    # SQLAlchemy needs this to know which table this class maps to
    __tablename__ = "predictions"

    # PRIMARY KEY — unique identifier for each prediction
    # autoincrement=True means the DB assigns 1, 2, 3... automatically
    id = Column(Integer, primary_key=True, autoincrement=True, index=True)

    # INPUT FEATURES — stored as JSON string
    # We store the full input dict so we can:
    #   - Debug: "what was the actual transaction that got flagged?"
    #   - Audit: reproduce the exact prediction with the same input
    #   - Retrain: collect real production data for future model versions
    # Text type used for JSON because SQLite doesn't have native JSON column,
    # while PostgreSQL does — Text works for both.
    input_features = Column(Text, nullable=True)

    # PREDICTION RESULT — "Fraud" or "Legitimate"
    prediction = Column(String(20), nullable=False, index=True)

    # FRAUD PROBABILITY — raw model output, 0.0 to 1.0
    probability = Column(Float, nullable=False)

    # RISK CATEGORY — "High", "Medium", or "Low"
    risk_level = Column(String(10), nullable=False)

    # MODEL CONFIDENCE — "High" or "Medium"
    confidence = Column(String(10), nullable=False)

    # WHEN THE PREDICTION WAS MADE
    # default=lambda: datetime.now(timezone.utc) sets the current UTC time
    # automatically when a new row is inserted — you never set this manually
    timestamp = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,     # Index on timestamp speeds up "last N predictions" queries
    )

    def to_dict(self) -> dict:
        """
        Convert this ORM object to a plain Python dict.

        FastAPI needs plain dicts or Pydantic models to serialize responses.
        ORM objects can't be directly JSON-serialized, so we convert them here.
        """
        return {
            "id"            : self.id,
            "input_features": json.loads(self.input_features) if self.input_features else None,
            "prediction"    : self.prediction,
            "probability"   : self.probability,
            "risk_level"    : self.risk_level,
            "confidence"    : self.confidence,
            "timestamp"     : self.timestamp.isoformat() if self.timestamp else None,
        }


# =============================================================================
# DATABASE DEPENDENCY: get_db()
# =============================================================================

def get_db():
    """
    FastAPI dependency that provides a database session per request.

    HOW FASTAPI DEPENDENCIES WORK:
        When you add `db: Session = Depends(get_db)` to a route function,
        FastAPI automatically:
          1. Calls get_db() before your route handler runs
          2. Passes the yielded session as the `db` parameter
          3. After your handler returns (or raises an exception),
             resumes execution after the `yield` to run cleanup

    WHY yield INSTEAD OF return?
        `yield` turns this into a "generator function" — it pauses at yield,
        hands the session to your route, then resumes after the request
        to run the finally block (closing the session).

        This is the "context manager" pattern — guarantees cleanup even
        if an exception is raised inside your route handler.

    CONNECTION LIFECYCLE:
        Request comes in → session opened → route runs → response sent
                                                        → session closed

        Each request gets its own isolated session. Changes in one request
        don't affect another request running simultaneously.
    """
    db = SessionLocal()
    try:
        yield db            # Hand the session to the route handler
    finally:
        db.close()          # Always close, even if an exception was raised


# =============================================================================
# INIT: Create tables if they don't exist
# =============================================================================

def init_db():
    """
    Create all database tables defined in ORM models above.

    WHAT create_all() DOES:
        SQLAlchemy inspects all classes that inherit from Base (currently just
        Prediction), generates the appropriate CREATE TABLE SQL for your
        database, and executes it.

        IF THE TABLE ALREADY EXISTS: it is skipped (not dropped/recreated).
        This makes init_db() safe to call on every app startup —
        it only creates tables that are missing.

    WHEN IS THIS CALLED?
        From main.py's @app.on_event("startup") handler, so the database
        is always ready before the first request hits any endpoint.

    PRODUCTION NOTE:
        For production, you'd use a migration tool like Alembic instead.
        Alembic tracks schema versions and applies incremental changes
        (like adding a column) without recreating the whole table.
        create_all() is fine for development and simple deployments.
    """
    Base.metadata.create_all(bind=engine)
    print(f"✅ Database initialized — tables created if not exist")
    print(f"   Database URL: {DATABASE_URL.split('@')[-1] if '@' in DATABASE_URL else DATABASE_URL}")
