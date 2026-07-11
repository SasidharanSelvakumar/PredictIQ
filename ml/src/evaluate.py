"""
evaluate.py — Model Evaluation & Visualization
================================================

WHAT THIS FILE DOES:
    After a model is trained (train.py), we need to deeply understand HOW
    it performs — not just a single accuracy number, but the full picture:
      - ROC curve  : How well does it separate fraud from normal at all thresholds?
      - Confusion matrix : Exactly how many frauds did it catch vs miss?
      - Feature importance : Which transaction features matter most?

    This module generates publication-quality plots and structured data dicts
    that the React frontend can consume to render interactive charts.

WHY SEPARATE evaluate.py FROM train.py?
    Separation of concerns — each file has one clear job:
      - preprocess.py  : Prepare data
      - train.py       : Train and select models
      - evaluate.py    : Deep evaluation and visualization
      - predict.py     : Production inference

    This makes the codebase easier to understand, test, and maintain.
    You can re-run evaluation on a saved model without retraining.
"""

import os
import json
import joblib
import numpy as np
import matplotlib
matplotlib.use('Agg')   # Non-interactive backend — saves files without a GUI window
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns

from sklearn.metrics import (
    roc_curve,
    auc,
    confusion_matrix,
    classification_report,
)


# =============================================================================
# CONSTANTS
# =============================================================================

MODELS_DIR = os.path.join(os.path.dirname(__file__), "..", "models")
os.makedirs(MODELS_DIR, exist_ok=True)


# =============================================================================
# FUNCTION 1: generate_roc_curve
# =============================================================================

def generate_roc_curve(model, X_test, y_test, model_name: str) -> dict:
    """
    Calculate and plot the ROC curve for a trained model on test data.

    WHAT IS THE ROC CURVE?
    -----------------------
    ROC stands for Receiver Operating Characteristic.
    It was originally developed during World War II to analyze radar signals —
    how well could an operator distinguish a real enemy plane (signal) from noise?

    The ROC curve plots TWO things at every possible decision threshold:
        Y-axis → True  Positive Rate (TPR) = TP / (TP + FN)  = Recall
                 "What fraction of actual frauds do we CATCH?"
        X-axis → False Positive Rate (FPR) = FP / (FP + TN)
                 "What fraction of normal transactions do we FALSELY flag?"

    WHAT IS A THRESHOLD?
        Our model outputs a probability score (0.0 to 1.0) for each transaction.
        The threshold is the cutoff we use to make a binary decision:
          - If P(fraud) >= threshold → predict FRAUD
          - If P(fraud) <  threshold → predict NORMAL

        Default threshold = 0.5. But we can tune it:
          - Lower threshold (e.g., 0.3) → catch more fraud BUT more false alarms
          - Higher threshold (e.g., 0.7) → fewer false alarms BUT miss more fraud

        The ROC curve shows the trade-off across ALL possible thresholds at once.

    WHAT IS AUC?
        AUC = Area Under the ROC Curve (a number from 0.0 to 1.0)
        - AUC = 0.5 → random guessing (diagonal line, coin flip)
        - AUC = 1.0 → perfect classifier (catches all fraud, zero false alarms)
        - AUC = 0.96 → "given one random fraud and one random normal transaction,
                        the model ranks fraud higher 96% of the time"

    Parameters
    ----------
    model       : Trained sklearn-compatible model with predict_proba()
    X_test      : Test features (numpy array) — never seen during training
    y_test      : True test labels (numpy array)
    model_name  : String used in plot title

    Returns
    -------
    dict with keys:
        "fpr"  : list of false positive rates (x-axis points)
        "tpr"  : list of true positive rates  (y-axis points)
        "auc"  : float AUC score
    """

    print(f"\n[evaluate] Generating ROC curve for: {model_name}")

    # predict_proba returns a 2D array: [[P(normal), P(fraud)], ...]
    # We take column [:, 1] = probability of being fraud (class 1)
    y_scores = model.predict_proba(X_test)[:, 1]

    # roc_curve() returns 3 arrays:
    #   fpr        : False Positive Rate at each threshold
    #   tpr        : True Positive Rate (Recall) at each threshold
    #   thresholds : The actual threshold values used
    # sklearn automatically tries hundreds of thresholds for a smooth curve
    fpr, tpr, thresholds = roc_curve(y_test, y_scores)

    # auc() computes the area under those (fpr, tpr) points using the
    # trapezoidal rule — summing small trapezoids under the curve
    roc_auc = auc(fpr, tpr)

    # -------------------------------------------------------------------------
    # PLOT THE ROC CURVE
    # -------------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(8, 6))

    # The actual ROC curve — blue line
    ax.plot(fpr, tpr, color='#2980b9', lw=2.5,
            label=f'{model_name}  (AUC = {roc_auc:.4f})')

    # The "random classifier" baseline — a coin flip has AUC = 0.5
    # Any useful model should be well above this diagonal line
    ax.plot([0, 1], [0, 1], color='#e74c3c', lw=1.5,
            linestyle='--', label='Random Classifier (AUC = 0.50)')

    # Shade the area under the curve to visually emphasize AUC
    ax.fill_between(fpr, tpr, alpha=0.08, color='#2980b9')

    # Mark the "perfect classifier" point — top-left corner (FPR=0, TPR=1)
    ax.scatter([0], [1], color='#27ae60', zorder=5, s=80,
               label='Perfect Classifier (AUC = 1.00)')

    ax.set_xlim([0.0, 1.0])
    ax.set_ylim([0.0, 1.02])
    ax.set_xlabel('False Positive Rate  (1 - Specificity)\n'
                  '"Fraction of normal transactions wrongly flagged"',
                  fontsize=11)
    ax.set_ylabel('True Positive Rate  (Recall / Sensitivity)\n'
                  '"Fraction of actual frauds correctly detected"',
                  fontsize=11)
    ax.set_title(f'ROC Curve — {model_name}\n'
                 f'AUC = {roc_auc:.4f}  (higher is better, 1.0 = perfect)',
                 fontsize=13, fontweight='bold')
    ax.legend(loc='lower right', fontsize=10)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    save_path = os.path.join(MODELS_DIR, "roc_curve.png")
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"  ✅ ROC curve saved → {save_path}  (AUC = {roc_auc:.4f})")

    return {
        "fpr" : fpr.tolist(),   # Convert numpy arrays to Python lists
        "tpr" : tpr.tolist(),   # (JSON-serializable for the React frontend)
        "auc" : float(roc_auc),
    }


# =============================================================================
# FUNCTION 2: generate_confusion_matrix
# =============================================================================

def generate_confusion_matrix(model, X_test, y_test) -> dict:
    """
    Compute and plot the confusion matrix on test data.

    WHAT IS A CONFUSION MATRIX (deep dive)?
    -----------------------------------------
    For a binary classifier (fraud vs normal), there are exactly 4 outcomes:

        ACTUAL \\ PREDICTED  │  Normal (0)       │  Fraud (1)
        ─────────────────────┼───────────────────┼──────────────────
        Normal (0)           │  True Negative(TN) │  False Positive(FP)
        Fraud  (1)           │  False Negative(FN)│  True Positive (TP)

        TN (True Negative)  : Normal, correctly called Normal   ✅
        TP (True Positive)  : Fraud, correctly called Fraud     ✅ — want MAX
        FP (False Positive) : Normal, wrongly called Fraud      ⚠️  — annoying
        FN (False Negative) : Fraud, wrongly called Normal      ❌ — DANGEROUS

    KEY INSIGHT FOR FRAUD DETECTION:
        FN is the most dangerous error. A fraudster slips through undetected.
        FP is a less severe error. A legitimate customer gets a verification
        call — annoying, but recoverable.

        From these 4 values, we can derive all other metrics:
          Accuracy  = (TP + TN) / (TP + TN + FP + FN)
          Precision = TP / (TP + FP)
          Recall    = TP / (TP + FN)   ← minimize FN to maximize recall
          F1        = 2 × Precision × Recall / (Precision + Recall)

    Parameters
    ----------
    model  : Trained model with predict()
    X_test : Test features
    y_test : True test labels

    Returns
    -------
    dict: {"TP": int, "TN": int, "FP": int, "FN": int}
    """

    print(f"\n[evaluate] Generating confusion matrix...")

    # Get binary predictions (0 or 1), not probabilities
    y_pred = model.predict(X_test)

    # sklearn's confusion_matrix returns a 2x2 array:
    # [[TN, FP],
    #  [FN, TP]]
    cm = confusion_matrix(y_test, y_pred)
    TN, FP, FN, TP = cm.ravel()

    print(f"  Results: TP={TP}, TN={TN}, FP={FP}, FN={FN}")
    print(f"  Frauds caught: {TP} / {TP + FN} ({TP/(TP+FN)*100:.1f}% recall)")
    print(f"  False alarms : {FP} normal transactions flagged as fraud")
    print(f"  Missed frauds: {FN}  ← these are the dangerous ones!")

    # -------------------------------------------------------------------------
    # PLOT THE CONFUSION MATRIX HEATMAP
    # -------------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    # --- Left: Absolute counts ---
    cm_display = np.array([[TN, FP], [FN, TP]])
    cell_labels = np.array([
        [f'TN\n{TN:,}\n(Normal -> Normal OK)',   f'FP\n{FP:,}\n(Normal -> Fraud WARN)'],
        [f'FN\n{FN:,}\n(Fraud -> Normal MISS)',  f'TP\n{TP:,}\n(Fraud -> Fraud OK)'],
    ])

    sns.heatmap(
        cm_display, annot=cell_labels, fmt='', cmap='Blues',
        ax=axes[0],
        xticklabels=['Predicted: Normal', 'Predicted: Fraud'],
        yticklabels=['Actual: Normal',    'Actual: Fraud'],
        linewidths=1, linecolor='white',
        annot_kws={"size": 9},
    )
    axes[0].set_title('Confusion Matrix — Counts', fontsize=12, fontweight='bold')
    axes[0].set_ylabel('Actual Label',    fontsize=10)
    axes[0].set_xlabel('Predicted Label', fontsize=10)

    # Highlight the FN cell in red (most dangerous error)
    axes[0].add_patch(mpatches.Rectangle(
        (0, 1), 1, 1, fill=False, edgecolor='red', lw=3,
        label='FN — Missed fraud (most dangerous)'
    ))
    axes[0].legend(handles=[
        mpatches.Patch(facecolor='white', edgecolor='red', lw=2,
                       label='Red border = FN (missed fraud)')
    ], loc='upper right', fontsize=8)

    # --- Right: Normalized by actual class (rates) ---
    cm_norm = cm_display.astype('float') / cm_display.sum(axis=1, keepdims=True)
    norm_labels = np.array([
        [f'TN Rate\n{cm_norm[0,0]:.2%}', f'FP Rate\n{cm_norm[0,1]:.2%}'],
        [f'FN Rate\n{cm_norm[1,0]:.2%}', f'TP Rate\n{cm_norm[1,1]:.2%}\n(Recall)'],
    ])
    sns.heatmap(
        cm_norm, annot=norm_labels, fmt='', cmap='YlOrRd',
        ax=axes[1], vmin=0, vmax=1,
        xticklabels=['Predicted: Normal', 'Predicted: Fraud'],
        yticklabels=['Actual: Normal',    'Actual: Fraud'],
        linewidths=1, linecolor='white',
        annot_kws={"size": 9},
    )
    axes[1].set_title('Confusion Matrix — Rates\n(row-normalized: % of each actual class)',
                      fontsize=12, fontweight='bold')
    axes[1].set_ylabel('Actual Label',    fontsize=10)
    axes[1].set_xlabel('Predicted Label', fontsize=10)

    plt.tight_layout()
    save_path = os.path.join(MODELS_DIR, "confusion_matrix.png")
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"  ✅ Confusion matrix saved → {save_path}")

    return {
        "TP": int(TP),
        "TN": int(TN),
        "FP": int(FP),
        "FN": int(FN),
    }


# =============================================================================
# FUNCTION 3: generate_feature_importance
# =============================================================================

def generate_feature_importance(model, feature_names: list) -> list:
    """
    Extract, plot, and return feature importances from tree-based models.

    WHAT IS FEATURE IMPORTANCE?
    ----------------------------
    Feature importance answers: "Which input features does the model rely on
    most when making fraud predictions?"

    For tree-based models (Random Forest, XGBoost):
        Each tree splits data at decision nodes. At each split, the model
        chooses the feature that best separates fraud from normal.
        Feature importance = how much a feature reduces impurity (uncertainty)
        across all splits in all trees, averaged over the ensemble.

        A feature with high importance means: the model frequently uses it
        to make decisions, and it significantly improves predictions.

    PRACTICAL VALUE:
        - Understand WHAT drives fraud predictions
        - Detect data drift: if V17's importance drops suddenly, something changed
        - Build trust: can you explain WHY a transaction was flagged?
        - Identify which raw features (behind V1-V28) might be important

    HANDLES MISSING ATTRIBUTE:
        Logistic Regression has no feature_importances_ attribute (it uses
        coefficients instead). This function handles that gracefully.

    Parameters
    ----------
    model         : Trained model (tree-based for importances, or any model)
    feature_names : List of column names in the same order as training features

    Returns
    -------
    list of dicts: [{"feature": str, "importance": float}, ...]
                   Top 15 features sorted by importance descending.
                   Returns empty list if model has no feature importances.
    """

    print(f"\n[evaluate] Generating feature importance plot...")

    # Check if the model supports feature_importances_
    # Logistic Regression uses .coef_ instead — different concept
    # We handle this gracefully rather than crashing
    if not hasattr(model, 'feature_importances_'):
        print(f"  ⚠️  Model type '{type(model).__name__}' has no feature_importances_ attribute.")
        print(f"      (Logistic Regression uses coefficients, not importances)")
        print(f"      Skipping feature importance plot.")
        return []

    # Extract the importances array — one value per feature
    # Values are non-negative and sum to 1.0 (proportional contribution)
    importances = model.feature_importances_

    # Pair each feature name with its importance score, then sort descending
    feature_importance_pairs = sorted(
        zip(feature_names, importances),
        key=lambda x: x[1],
        reverse=True
    )

    # Take top 15 — beyond that the chart gets crowded and importance is tiny
    top_15 = feature_importance_pairs[:15]
    top_features   = [pair[0] for pair in top_15]
    top_importance = [pair[1] for pair in top_15]

    print(f"  Top 5 most important features:")
    for name, imp in top_15[:5]:
        print(f"    {name:<12}: {imp:.4f} ({imp*100:.2f}% of total importance)")

    # -------------------------------------------------------------------------
    # PLOT HORIZONTAL BAR CHART
    # -------------------------------------------------------------------------
    # Horizontal bars are easier to read when feature names are long
    fig, ax = plt.subplots(figsize=(10, 7))

    # Color bars by rank — top features are darker blue
    colors = plt.cm.Blues(np.linspace(0.4, 0.9, len(top_features)))[::-1]

    bars = ax.barh(
        range(len(top_features)),
        top_importance,
        color=colors,
        edgecolor='white',
        height=0.7,
    )

    # Add value labels at end of each bar
    for i, (bar, val) in enumerate(zip(bars, top_importance)):
        ax.text(
            bar.get_width() + 0.001,
            bar.get_y() + bar.get_height() / 2,
            f'{val:.4f}',
            va='center', ha='left', fontsize=9, color='#333333'
        )

    ax.set_yticks(range(len(top_features)))
    ax.set_yticklabels(top_features, fontsize=11)
    ax.invert_yaxis()   # Most important feature at the top

    ax.set_xlabel('Feature Importance\n(fraction of total impurity reduction)',
                  fontsize=11)
    ax.set_title(f'Top {len(top_features)} Most Important Features\n'
                 f'(Model: {type(model).__name__})',
                 fontsize=13, fontweight='bold')
    ax.set_xlim(0, max(top_importance) * 1.15)  # Room for value labels
    ax.grid(axis='x', alpha=0.3)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    plt.tight_layout()
    save_path = os.path.join(MODELS_DIR, "feature_importance.png")
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"  ✅ Feature importance saved → {save_path}")

    # Return as list of dicts — JSON-serializable for the frontend
    return [
        {"feature": name, "importance": float(imp)}
        for name, imp in top_15
    ]


# =============================================================================
# FUNCTION 4: generate_all_reports
# =============================================================================

def generate_all_reports(
    model,
    X_test,
    y_test,
    feature_names: list,
) -> dict:
    """
    Run all 3 evaluation functions and return a combined results dict.

    This is the main entry point used by the FastAPI backend to get all
    evaluation data in one call. The returned dict is JSON-serializable
    and can be sent directly to the React frontend.

    Parameters
    ----------
    model         : Trained, fitted model (loaded from model.pkl)
    X_test        : Test features (numpy array)
    y_test        : True test labels (numpy array)
    feature_names : List of feature column names

    Returns
    -------
    dict with keys: "roc_curve", "confusion_matrix", "feature_importance"
    All plots are saved to ml/models/ as side effects.
    """

    print("\n" + "="*60)
    print("  GENERATING ALL EVALUATION REPORTS")
    print("="*60)

    model_name = type(model).__name__

    # Call all 3 evaluation functions
    roc_data        = generate_roc_curve(model, X_test, y_test, model_name)
    cm_data         = generate_confusion_matrix(model, X_test, y_test)
    fi_data         = generate_feature_importance(model, feature_names)

    # Also print sklearn's full classification report — useful for debugging
    y_pred = model.predict(X_test)
    print(f"\n[evaluate] Classification Report (sklearn):")
    print(classification_report(y_test, y_pred,
                                 target_names=['Normal', 'Fraud'],
                                 digits=4))

    # Combine everything into one dict
    combined = {
        "roc_curve"          : roc_data,
        "confusion_matrix"   : cm_data,
        "feature_importance" : fi_data,
    }

    # Save combined results as JSON for the backend/frontend
    results_path = os.path.join(MODELS_DIR, "evaluation_results.json")
    import json
    with open(results_path, "w") as f:
        # Note: fpr/tpr lists can be large — store as-is for frontend charts
        json.dump(combined, f, indent=2)
    print(f"\n  ✅ All evaluation results saved → {results_path}")
    print("="*60)

    return combined


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    """
    Run full evaluation on the saved model when executed directly.

    WHAT THIS BLOCK DOES:
        1. Loads the saved model.pkl from ml/models/
        2. Re-runs preprocessing to get the test set
           (same random_state=42 ensures identical split every time)
        3. Generates all 3 evaluation reports
        4. Saves plots and JSON to ml/models/

    WHY LOAD THE SAVED MODEL INSTEAD OF RETRAINING?
        We want to evaluate exactly the model that will go into production.
        If we retrained here, even with the same seed, minor differences
        could occur. Loading model.pkl guarantees we evaluate the exact
        same model that was saved by train.py.

    RUN FROM predictiq/ directory:
        python ml/src/evaluate.py
    """
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    from preprocess import load_data, preprocess

    print("\n🚀 PredictIQ Evaluation Pipeline")
    print("="*60)

    # Load saved model
    model_path = os.path.join(MODELS_DIR, "model.pkl")
    print(f"Loading model from: {model_path}")
    model = joblib.load(model_path)
    print(f"Model type: {type(model).__name__}")

    # Re-run preprocessing with the same seed to get the same test split
    print("\nReloading and preprocessing data to recover test set...")
    raw_df = load_data("ml/data/creditcard.csv")
    _, _, X_test, _, _, y_test = preprocess(raw_df)

    # Feature names — same order as training (all columns except Class)
    feature_names = [col for col in raw_df.columns if col != 'Class']

    # Generate all reports
    results = generate_all_reports(model, X_test, y_test, feature_names)

    print(f"\n✅ Evaluation complete!")
    print(f"   ROC-AUC  : {results['roc_curve']['auc']:.4f}")
    print(f"   TP       : {results['confusion_matrix']['TP']}")
    print(f"   FN       : {results['confusion_matrix']['FN']}  ← frauds missed")
    print(f"   Features : {len(results['feature_importance'])} importances computed")
    print("\n   Plots saved to ml/models/")
    print("   Next step: Run the FastAPI backend → backend/main.py")
