"""
train.py — Model Training & MLflow Experiment Tracking
========================================================

WHAT THIS FILE DOES:
    This script takes the preprocessed data from preprocess.py and trains
    3 different ML models, tracks every experiment with MLflow, compares
    them, picks the best one, and saves it for production use.

TRAINING WORKFLOW:
    1. Load & preprocess data  (calls preprocess.py)
    2. Train 3 models on training set, evaluate on validation set
    3. Track all params + metrics + plots in MLflow
    4. Compare ROC-AUC scores → pick the best model
    5. Retrain best model on full training data
    6. Final evaluation on test set (never seen before)
    7. Save model.pkl + metrics.json

WHAT IS MLFLOW?
    MLflow is an open-source platform for managing the ML lifecycle.
    Think of it as a "lab notebook" for ML experiments.
    Every time you train a model, MLflow records:
      - Parameters  : What settings did you use? (e.g., n_estimators=100)
      - Metrics     : How well did the model perform? (e.g., AUC=0.98)
      - Artifacts   : Any files produced (plots, saved models)
      - Source code : Which version of your code was used
    This lets you compare experiments side-by-side and reproduce results.
    Run `mlflow ui` in the terminal to view results in a browser dashboard.
"""

import os
import json
import joblib
import warnings
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime

import mlflow
import mlflow.sklearn
import mlflow.xgboost

from sklearn.linear_model    import LogisticRegression
from sklearn.ensemble        import RandomForestClassifier
from sklearn.metrics         import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
)
from xgboost import XGBClassifier

# Import our own preprocessing pipeline from the same package
# sys.path manipulation is not needed because we run from the predictiq/ root
import sys
sys.path.insert(0, os.path.dirname(__file__))
from preprocess import load_data, preprocess

warnings.filterwarnings('ignore')   # Suppress convergence warnings for cleaner output


# =============================================================================
# CONSTANTS
# =============================================================================

MODELS_DIR    = os.path.join(os.path.dirname(__file__), "..", "models")
EXPERIMENT    = "fraud-detection"   # Group all runs under this experiment name

os.makedirs(MODELS_DIR, exist_ok=True)


# =============================================================================
# MLFLOW SETUP
# =============================================================================

# mlflow.set_tracking_uri tells MLflow WHERE to store experiment data.
#
# We use SQLite — a lightweight local database stored as a single file.
# This is the recommended local backend for modern MLflow versions.
# No server or extra software required — SQLite is built into Python.
#
# The URI format is: "sqlite:///path/to/mlflow.db"
# "./mlruns/mlflow.db" puts the database inside a local mlruns/ folder.
#
# In production you'd point this to a remote MLflow server, e.g.:
#   "postgresql://user:pass@host/mlflow_db"  or  "http://mlflow-server:5000"
#
# To view results in a browser, run in your terminal:
#   mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db
# then open  http://127.0.0.1:5000

os.makedirs("./mlruns", exist_ok=True)
mlflow.set_tracking_uri("sqlite:///mlruns/mlflow.db")

# set_experiment groups related runs together.
# All 3 model runs will appear under "fraud-detection" in the MLflow UI.
# If the experiment doesn't exist yet, MLflow creates it automatically.
mlflow.set_experiment(EXPERIMENT)


# =============================================================================
# HELPER: Print a metrics table to the terminal
# =============================================================================

def _print_metrics_table(model_name: str, metrics: dict) -> None:
    """Print a clean formatted table of metrics to the console."""
    width = 50
    print("\n" + "─" * width)
    print(f"  📊 Results for: {model_name}")
    print("─" * width)
    print(f"  {'Metric':<20} {'Value':>10}")
    print("─" * width)
    for metric_name, value in metrics.items():
        print(f"  {metric_name:<20} {value:>10.4f}")
    print("─" * width)


# =============================================================================
# HELPER: Generate and save a confusion matrix plot
# =============================================================================

def _plot_confusion_matrix(y_true, y_pred, model_name: str) -> str:
    """
    Generate a confusion matrix heatmap, save it as PNG, return the path.

    WHAT IS A CONFUSION MATRIX?
        A confusion matrix is a 2×2 table that shows 4 outcomes:

                        Predicted: Normal   Predicted: Fraud
        Actual: Normal  True Negative (TN)  False Positive (FP)
        Actual: Fraud   False Negative (FN) True Positive (TP)

        TN  = Correctly identified as normal       ✅ Good
        TP  = Correctly identified as fraud        ✅ Good
        FP  = Normal transaction flagged as fraud  ⚠️  Annoying (false alarm)
        FN  = Fraud missed, called normal          ❌ DANGEROUS (missed fraud)

        For fraud detection, FN (missed fraud) is the worst outcome.
        A fraudster gets away! We want to minimize FN, which means
        maximizing RECALL (= TP / (TP + FN)).
    """
    cm = confusion_matrix(y_true, y_pred)
    fig, ax = plt.subplots(figsize=(6, 5))
    sns.heatmap(
        cm, annot=True, fmt='d', cmap='Blues', ax=ax,
        xticklabels=['Normal', 'Fraud'],
        yticklabels=['Normal', 'Fraud'],
        linewidths=0.5, linecolor='gray'
    )
    ax.set_title(f'Confusion Matrix — {model_name}', fontsize=13, fontweight='bold', pad=12)
    ax.set_ylabel('Actual Label',    fontsize=11)
    ax.set_xlabel('Predicted Label', fontsize=11)

    # Annotate the 4 cells with their meaning
    labels = [['TN', 'FP'], ['FN\n(missed fraud!)', 'TP']]
    for i in range(2):
        for j in range(2):
            ax.text(j + 0.5, i + 0.75, labels[i][j],
                    ha='center', va='center', fontsize=8,
                    color='red' if labels[i][j].startswith('FN') else 'gray',
                    fontweight='bold' if labels[i][j].startswith('FN') else 'normal')

    plt.tight_layout()
    safe_name = model_name.replace(" ", "_").lower()
    save_path = os.path.join(MODELS_DIR, f"confusion_matrix_{safe_name}.png")
    plt.savefig(save_path, dpi=150)
    plt.close()
    return save_path


# =============================================================================
# CORE FUNCTION: train_and_evaluate
# =============================================================================

def train_and_evaluate(
    model,
    model_name: str,
    params: dict,
    X_train, y_train,
    X_val,   y_val,
) -> float:
    """
    Train one model, evaluate on validation set, log everything to MLflow.

    PARAMETERS EXPLAINED:
        model       : An sklearn-compatible model object (not yet fitted)
        model_name  : Human-readable name used for MLflow run + file names
        params      : Hyperparameter dict — logged to MLflow for reproducibility
        X_train     : Training features  (numpy array, SMOTE-balanced)
        y_train     : Training labels    (numpy array)
        X_val       : Validation features (numpy array, real data)
        y_val       : Validation labels   (numpy array, real data)

    RETURNS:
        roc_auc : float — used to compare models and pick the best one

    WHY VALIDATE ON A SEPARATE SET?
        We train on X_train (SMOTE-balanced) but evaluate on X_val (real data).
        This tells us how the model would actually perform on real transactions —
        not on synthetic SMOTE-created ones.
    """

    print(f"\n{'='*60}")
    print(f"  🚀 Training: {model_name}")
    print(f"{'='*60}")

    # -------------------------------------------------------------------------
    # START AN MLFLOW RUN
    # -------------------------------------------------------------------------
    # Everything inside `with mlflow.start_run(...)` is automatically
    # associated with this run in the MLflow database.
    # Each run gets a unique ID, timestamp, and is grouped under the experiment.
    with mlflow.start_run(run_name=model_name):

        # ---------------------------------------------------------------------
        # LOG HYPERPARAMETERS
        # ---------------------------------------------------------------------
        # WHAT ARE HYPERPARAMETERS?
        #   Hyperparameters are settings you choose BEFORE training begins —
        #   they control how the model learns, not what it learns.
        #   Examples: how many trees, how deep, how fast to learn.
        #   MLflow stores these so you can later ask: "which settings produced
        #   my best model?" and reproduce that exact experiment.
        for param_name, param_value in params.items():
            mlflow.log_param(param_name, param_value)
        mlflow.log_param("model_type", model_name)

        print(f"  Parameters logged to MLflow: {params}")

        # ---------------------------------------------------------------------
        # TRAIN THE MODEL
        # ---------------------------------------------------------------------
        print(f"  Training on {X_train.shape[0]:,} samples (SMOTE-balanced)...")
        model.fit(X_train, y_train)
        print("  ✅ Training complete.")

        # ---------------------------------------------------------------------
        # PREDICT ON VALIDATION SET
        # ---------------------------------------------------------------------
        # predict()       → binary class labels (0 or 1)
        # predict_proba() → probability of each class [P(normal), P(fraud)]
        #                   We take [:, 1] = probability of fraud
        y_pred      = model.predict(X_val)
        y_pred_prob = model.predict_proba(X_val)[:, 1]

        # ---------------------------------------------------------------------
        # CALCULATE METRICS
        # ---------------------------------------------------------------------
        # WHAT DOES EACH METRIC MEAN FOR FRAUD DETECTION?
        # ---------------------------------------------------
        #
        # ACCURACY = (TP + TN) / Total
        #   "What % of all predictions were correct?"
        #   ⚠️  MISLEADING for fraud! With 0.17% fraud, a model predicting
        #   "always normal" gets 99.83% accuracy but catches 0 frauds.
        #   Never use accuracy alone for imbalanced datasets.
        #
        # PRECISION = TP / (TP + FP)
        #   "Of all transactions we flagged as fraud, how many were real fraud?"
        #   Low precision → many false alarms → innocent customers blocked.
        #   Example: Precision=0.90 means 90% of flagged transactions are fraud.
        #
        # RECALL (Sensitivity) = TP / (TP + FN)
        #   "Of all actual frauds, how many did we catch?"
        #   ⚠️  THE MOST IMPORTANT METRIC FOR FRAUD DETECTION.
        #   Low recall → fraudsters escape undetected → financial loss.
        #   Example: Recall=0.85 means we caught 85% of all frauds.
        #
        # WHY RECALL MATTERS MORE THAN PRECISION FOR FRAUD:
        #   The cost of MISSING fraud (FN) >> cost of false alarm (FP).
        #   A missed fraud means a real financial loss — money stolen.
        #   A false alarm means briefly inconveniencing a customer (we can
        #   add a verification step). The bank would rather over-flag than
        #   under-flag. So we optimize for high recall.
        #
        # F1-SCORE = 2 × (Precision × Recall) / (Precision + Recall)
        #   The harmonic mean of precision and recall — a balanced metric.
        #   Useful when you want a single number that considers both.
        #   Harmonic mean is used (not arithmetic) because it punishes
        #   extreme imbalances — e.g., precision=1.0, recall=0.0 gives F1=0.
        #
        # ROC-AUC (Area Under the ROC Curve):
        #   The most reliable metric for comparing models on imbalanced data.
        #   See detailed explanation below.

        accuracy  = accuracy_score (y_val, y_pred)
        precision = precision_score(y_val, y_pred, average='binary', zero_division=0)
        recall    = recall_score   (y_val, y_pred, average='binary', zero_division=0)
        f1        = f1_score       (y_val, y_pred, average='binary', zero_division=0)
        roc_auc   = roc_auc_score  (y_val, y_pred_prob)

        metrics = {
            "accuracy" : accuracy,
            "precision": precision,
            "recall"   : recall,
            "f1"       : f1,
            "roc_auc"  : roc_auc,
        }

        # ---------------------------------------------------------------------
        # LOG METRICS TO MLFLOW
        # ---------------------------------------------------------------------
        # These numbers are stored in the MLflow run database.
        # In the MLflow UI, you can plot these across runs to compare models.
        for metric_name, value in metrics.items():
            mlflow.log_metric(metric_name, value)

        # Print nicely formatted table to terminal
        _print_metrics_table(model_name, metrics)

        # ---------------------------------------------------------------------
        # CONFUSION MATRIX PLOT — save and log as MLflow artifact
        # ---------------------------------------------------------------------
        # WHAT IS AN MLFLOW ARTIFACT?
        #   Artifacts are files associated with a run — not just numbers.
        #   Plots, saved models, CSVs — anything you want to keep.
        #   mlflow.log_artifact() copies the file into the MLflow run folder.
        cm_path = _plot_confusion_matrix(y_val, y_pred, model_name)
        mlflow.log_artifact(cm_path)
        print(f"  📊 Confusion matrix saved and logged → {cm_path}")

        # ---------------------------------------------------------------------
        # LOG THE MODEL ITSELF AS A MLFLOW ARTIFACT
        # ---------------------------------------------------------------------
        # This saves the entire trained model inside the MLflow run.
        # You can later reload any run's model with mlflow.<flavor>.load_model().
        # We use mlflow.xgboost for XGBoost (native format, no security warnings)
        # and mlflow.sklearn for all other sklearn-compatible models.
        if isinstance(model, XGBClassifier):
            mlflow.xgboost.log_model(model, name="model")
        else:
            mlflow.sklearn.log_model(model, name="model")
        print(f"  📦 Model logged to MLflow run.")

    return roc_auc


# =============================================================================
# MAIN TRAINING PIPELINE
# =============================================================================

def run_training_pipeline():
    """
    Full training pipeline:
      1. Preprocess data
      2. Train & evaluate 3 models
      3. Compare → pick best
      4. Retrain on full data → evaluate on test set
      5. Save model.pkl + metrics.json
    """

    # =========================================================================
    # STEP 1: GET PREPROCESSED DATA
    # =========================================================================
    print("\n" + "="*60)
    print("  STEP 1: Loading and Preprocessing Data")
    print("="*60)

    raw_df = load_data("ml/data/creditcard.csv")
    X_train, X_val, X_test, y_train, y_val, y_test = preprocess(raw_df)

    print(f"\n  Data ready:")
    print(f"  X_train: {X_train.shape} (SMOTE-balanced)")
    print(f"  X_val:   {X_val.shape}")
    print(f"  X_test:  {X_test.shape}")

    # =========================================================================
    # STEP 2: DEFINE 3 MODELS WITH THEIR HYPERPARAMETERS
    # =========================================================================
    #
    # WHY THESE 3 MODELS?
    #   We train multiple model types to find which algorithm works best
    #   for this specific problem. Each has different strengths:
    #
    #   LOGISTIC REGRESSION — Simple linear model
    #     Draws a decision boundary as a straight line (hyperplane) in
    #     feature space. Fast, interpretable, good baseline. Works well
    #     when fraud is linearly separable from normal transactions.
    #     C=1.0: regularization strength (prevents overfitting).
    #     max_iter=1000: how many optimization steps to take.
    #
    #   RANDOM FOREST — Ensemble of decision trees
    #     Builds many decision trees on random subsets of data and features,
    #     then averages their predictions. "The wisdom of crowds" — individual
    #     trees may be wrong but collectively they're robust.
    #     n_estimators=100: number of trees.
    #     max_depth=10: how deep each tree can grow (prevents overfitting).
    #     n_jobs=-1: use all CPU cores for parallel training.
    #
    #   XGBOOST — Gradient Boosted Trees
    #     WHAT IS GRADIENT BOOSTING?
    #       Regular Random Forest builds trees independently in parallel.
    #       XGBoost builds trees SEQUENTIALLY — each new tree focuses on
    #       correcting the mistakes of all previous trees combined.
    #
    #       Analogy: Imagine a team of students grading papers.
    #       - Random Forest: each student grades independently, average results.
    #       - XGBoost: student 1 grades, student 2 only looks at the ones
    #         student 1 got wrong, student 3 fixes what 1 and 2 missed, etc.
    #
    #       "Gradient" refers to using gradient descent (calculus) to
    #       minimize prediction error at each step.
    #       "Boosting" means sequentially boosting weak learners into a
    #       strong learner.
    #
    #     XGBoost is often the best performer on tabular data like this.
    #     learning_rate=0.1: how much each tree corrects the previous ones.
    #     eval_metric="logloss": loss function for binary classification.

    models_config = [
        {
            "name"  : "Logistic Regression",
            "model" : LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs",
                                         random_state=42),
            "params": {"C": 1.0, "max_iter": 1000, "solver": "lbfgs"},
        },
        {
            "name"  : "Random Forest",
            "model" : RandomForestClassifier(n_estimators=100, max_depth=10,
                                             random_state=42, n_jobs=-1),
            "params": {"n_estimators": 100, "max_depth": 10,
                       "random_state": 42, "n_jobs": -1},
        },
        {
            "name"  : "XGBoost",
            "model" : XGBClassifier(n_estimators=100, max_depth=6,
                                    learning_rate=0.1, random_state=42,
                                    eval_metric="logloss",
                                    verbosity=0),
            "params": {"n_estimators": 100, "max_depth": 6,
                       "learning_rate": 0.1, "random_state": 42,
                       "eval_metric": "logloss"},
        },
    ]

    # =========================================================================
    # STEP 3: TRAIN ALL 3 MODELS, COLLECT ROC-AUC SCORES
    # =========================================================================
    #
    # WHY ROC-AUC FOR MODEL COMPARISON?
    #   ROC = Receiver Operating Characteristic curve
    #   AUC = Area Under the Curve
    #
    #   The ROC curve plots:
    #     X-axis: False Positive Rate = FP / (FP + TN)  (false alarm rate)
    #     Y-axis: True  Positive Rate = TP / (TP + FN)  (recall / detection rate)
    #   ...at every possible classification threshold.
    #
    #   A random model (flipping a coin) gets AUC = 0.5 → diagonal line.
    #   A perfect model gets AUC = 1.0 → top-left corner.
    #
    #   WHY IS ROC-AUC BEST FOR IMBALANCED DATASETS?
    #     Unlike accuracy, ROC-AUC is independent of class distribution.
    #     It measures how well the model RANKS fraud above normal, regardless
    #     of whether there are 100 or 100,000 normal transactions.
    #     AUC of 0.95 means: given one random fraud and one random normal
    #     transaction, the model correctly ranks fraud higher 95% of the time.
    #     This is the most honest comparison metric for imbalanced problems.

    print("\n" + "="*60)
    print("  STEP 2: Training 3 Models (tracked in MLflow)")
    print("="*60)

    results = []  # Will hold {"name": ..., "model": ..., "roc_auc": ...}

    for config in models_config:
        auc = train_and_evaluate(
            model       = config["model"],
            model_name  = config["name"],
            params      = config["params"],
            X_train     = X_train,
            y_train     = y_train,
            X_val       = X_val,
            y_val       = y_val,
        )
        results.append({
            "name"   : config["name"],
            "model"  : config["model"],
            "roc_auc": auc,
        })

    # =========================================================================
    # STEP 4: COMPARE MODELS — SELECT BEST BY ROC-AUC
    # =========================================================================

    print("\n" + "="*60)
    print("  STEP 3: Model Comparison (Validation ROC-AUC)")
    print("="*60)
    print(f"\n  {'Model':<25} {'ROC-AUC':>10}")
    print("  " + "-"*35)
    for r in sorted(results, key=lambda x: x["roc_auc"], reverse=True):
        marker = " ← BEST" if r == max(results, key=lambda x: x["roc_auc"]) else ""
        print(f"  {r['name']:<25} {r['roc_auc']:>10.4f}{marker}")

    best = max(results, key=lambda x: x["roc_auc"])
    print(f"\n  🏆 Best model: {best['name']} (ROC-AUC = {best['roc_auc']:.4f})")

    # =========================================================================
    # STEP 5: RETRAIN BEST MODEL ON FULL TRAINING DATA
    # =========================================================================
    #
    # WHY RETRAIN ON FULL DATA BEFORE SAVING?
    #   During the comparison phase, we trained on X_train (70%) and validated
    #   on X_val (15%). The validation set was held out to give us honest
    #   feedback for model selection — we never trained on it.
    #
    #   Now that we've CHOSEN our best model, we no longer need X_val as a
    #   separate evaluation set. We can combine X_train + X_val into a larger
    #   training set and retrain.
    #
    #   MORE DATA = BETTER MODEL (generally).
    #   The final saved model has seen 85% of data during training instead of
    #   just 70%, making it more robust for production use.
    #
    #   The test set (X_test, 15%) is still held out — we evaluate on it
    #   ONCE at the end to get our honest final performance estimate.
    #
    #   ANALOGY: You studied from textbooks (X_train), did practice tests
    #   (X_val) to compare which study method works best, chose the best method,
    #   then studied ALL the material before the final exam (X_test).

    print("\n" + "="*60)
    print(f"  STEP 4: Retraining {best['name']} on Full Training Data")
    print("="*60)

    # Combine train + val sets
    X_full_train = np.vstack([X_train, X_val])
    y_full_train = np.concatenate([y_train, y_val])

    print(f"\n  Full training set size: {X_full_train.shape[0]:,}")
    print(f"  (X_train {X_train.shape[0]:,} + X_val {X_val.shape[0]:,})")

    # Re-instantiate the model with the same params (fresh, unfitted)
    best_model_config = next(c for c in models_config if c["name"] == best["name"])
    final_model = best_model_config["model"].__class__(**best_model_config["params"])

    print(f"  Fitting {best['name']} on {X_full_train.shape[0]:,} samples...")
    final_model.fit(X_full_train, y_full_train)
    print("  ✅ Retraining complete.")

    # =========================================================================
    # STEP 6: FINAL EVALUATION ON TEST SET
    # =========================================================================
    #
    # This is the ONLY time we use the test set.
    # These numbers represent the model's expected real-world performance.
    # The test set contains only REAL transactions (no SMOTE), so this
    # evaluation simulates what happens when the model goes into production.

    print("\n" + "="*60)
    print(f"  STEP 5: Final Evaluation on Test Set")
    print("="*60)

    y_test_pred      = final_model.predict(X_test)
    y_test_pred_prob = final_model.predict_proba(X_test)[:, 1]

    test_accuracy  = accuracy_score (y_test, y_test_pred)
    test_precision = precision_score(y_test, y_test_pred, average='binary', zero_division=0)
    test_recall    = recall_score   (y_test, y_test_pred, average='binary', zero_division=0)
    test_f1        = f1_score       (y_test, y_test_pred, average='binary', zero_division=0)
    test_roc_auc   = roc_auc_score  (y_test, y_test_pred_prob)

    test_metrics = {
        "accuracy" : test_accuracy,
        "precision": test_precision,
        "recall"   : test_recall,
        "f1"       : test_f1,
        "roc_auc"  : test_roc_auc,
    }

    _print_metrics_table(f"{best['name']} — TEST SET (Final)", test_metrics)

    # Log final test metrics to a dedicated MLflow run
    with mlflow.start_run(run_name=f"{best['name']}_FINAL_TEST"):
        mlflow.log_param("model_type",    best["name"])
        mlflow.log_param("evaluation_on", "test_set")
        mlflow.log_param("trained_on",    "train+val (full)")
        for k, v in test_metrics.items():
            mlflow.log_metric(f"test_{k}", v)

        # Save + log final confusion matrix
        cm_path = _plot_confusion_matrix(y_test, y_test_pred,
                                         f"{best['name']}_Final_Test")
        mlflow.log_artifact(cm_path)
        if isinstance(final_model, XGBClassifier):
            mlflow.xgboost.log_model(final_model, name="best_model")
        else:
            mlflow.sklearn.log_model(final_model, name="best_model")

    # =========================================================================
    # STEP 7: SAVE MODEL AND METRICS TO DISK
    # =========================================================================

    print("\n" + "="*60)
    print("  STEP 6: Saving Model and Metrics")
    print("="*60)

    # Save trained model as .pkl (pickle format via joblib)
    # joblib is preferred over pickle for sklearn models because it handles
    # large numpy arrays more efficiently.
    model_path = os.path.join(MODELS_DIR, "model.pkl")
    joblib.dump(final_model, model_path)
    print(f"\n  💾 Model saved → {model_path}")

    # Save metrics as JSON so the FastAPI backend can load and serve them
    # without needing to re-run the model
    metrics_payload = {
        "model_name"    : best["name"],
        "accuracy"      : round(test_accuracy,  4),
        "precision"     : round(test_precision, 4),
        "recall"        : round(test_recall,    4),
        "f1"            : round(test_f1,        4),
        "roc_auc"       : round(test_roc_auc,   4),
        "training_date" : datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "dataset_size"  : int(X_full_train.shape[0]),
    }

    metrics_path = os.path.join(MODELS_DIR, "metrics.json")
    with open(metrics_path, "w") as f:
        json.dump(metrics_payload, f, indent=2)
    print(f"  📄 Metrics saved → {metrics_path}")
    print(f"\n  Saved metrics:")
    for k, v in metrics_payload.items():
        print(f"    {k:<20}: {v}")

    print("\n" + "="*60)
    print("  ✅ Training pipeline complete!")
    print(f"  Best model : {best['name']}")
    print(f"  Test AUC   : {test_roc_auc:.4f}")
    print(f"  Test Recall: {test_recall:.4f}  ← most important for fraud!")
    print("="*60)
    print("\n  View all experiments: run  `mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db`")
    print("  then open  http://127.0.0.1:5000  in your browser.\n")

    return final_model, metrics_payload


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    """
    This block runs automatically when you execute: python ml/src/train.py
    It will NOT run if train.py is imported by another module (e.g., evaluate.py).

    WHY `if __name__ == "__main__"`?
        Python sets __name__ = "__main__" only when the file is run directly.
        When imported as a module, __name__ = "train" (the module name).
        This pattern lets a file be both a runnable script AND an importable
        module — so other scripts can call run_training_pipeline() directly.

    WHAT HAPPENS WHEN YOU RUN THIS:
        Step 1 → Loads creditcard.csv and runs the full preprocessing pipeline
        Step 2 → Trains Logistic Regression, Random Forest, and XGBoost
                 Each run is tracked in MLflow (params, metrics, plots, model)
        Step 3 → Compares all 3 models by ROC-AUC on the validation set
        Step 4 → Retrains the best model on train + val combined
        Step 5 → Evaluates the final model on the held-out test set
        Step 6 → Saves ml/models/model.pkl and ml/models/metrics.json

    RUN FROM predictiq/ directory:
        python ml/src/train.py

    VIEW MLFLOW RESULTS IN BROWSER:
        mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db
        then open → http://127.0.0.1:5000
    """
    run_training_pipeline()
