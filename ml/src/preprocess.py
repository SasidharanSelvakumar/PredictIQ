"""
preprocess.py — Data Preprocessing Pipeline for Credit Card Fraud Detection
=============================================================================

WHAT THIS FILE DOES:
    This module handles everything that needs to happen to raw data BEFORE
    we can feed it into a machine learning model. Raw data is almost never
    ready to use directly — it needs cleaning, scaling, and balancing.

WHY PREPROCESSING MATTERS:
    Think of it like preparing ingredients before cooking. You wouldn't throw
    unwashed, uncut vegetables into a pot. Similarly, ML models need data
    that is clean, consistently scaled, and representative of all classes.

DATASET OVERVIEW:
    - Source: Kaggle Credit Card Fraud Detection dataset
    - 284,807 transactions made by European cardholders in September 2013
    - Features: Time, V1–V28 (PCA-transformed), Amount, Class
    - Target: Class (0 = legitimate, 1 = fraud)
    - Only 492 fraud cases out of 284,807 → severely imbalanced!
"""

import os
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend so plots save without a display window
import matplotlib.pyplot as plt
import seaborn as sns
import joblib

from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from imblearn.over_sampling import SMOTE


# =============================================================================
# CONSTANTS
# =============================================================================

# Path where we save trained artifacts (scaler, plots, models)
MODELS_DIR = os.path.join(os.path.dirname(__file__), "..", "models")

# Make sure the models directory exists before we try to save anything there
os.makedirs(MODELS_DIR, exist_ok=True)


# =============================================================================
# FUNCTION 1: load_data
# =============================================================================

def load_data(filepath: str) -> pd.DataFrame:
    """
    Load the raw CSV dataset and print a summary of its contents.

    WHY WE EXPLORE DATA FIRST:
        Before doing anything to data, we need to understand what we have.
        This is called "sanity checking" — verifying the data matches our
        expectations (correct shape, column names, data types, no surprises).

    Parameters
    ----------
    filepath : str
        Path to the creditcard.csv file.

    Returns
    -------
    pd.DataFrame
        The raw, unmodified dataframe loaded from CSV.
    """

    print("=" * 60)
    print("STEP 1: LOADING DATA")
    print("=" * 60)

    # pd.read_csv reads the CSV file into a DataFrame — a table-like structure
    # where rows = transactions and columns = features
    df = pd.read_csv(filepath)

    # --- Shape tells us (rows, columns) ---
    # We expect (284807, 31): 30 features + 1 target column
    print(f"\n📊 Dataset Shape: {df.shape}")
    print(f"   → {df.shape[0]:,} transactions (rows)")
    print(f"   → {df.shape[1]} columns (features + target)")

    # --- Column names ---
    print(f"\n📋 Columns: {list(df.columns)}")

    # --- Data types ---
    # All columns should be float64. If any were strings, we'd need to fix that.
    print(f"\n🔢 Data Types:\n{df.dtypes}")

    # --- Class Distribution ---
    # WHAT IS CLASS IMBALANCE?
    #   In a balanced dataset, we might have 50% fraud and 50% legitimate.
    #   But in reality, fraud is RARE. Here, only ~0.17% of transactions are
    #   fraudulent. This is called "class imbalance."
    #
    # WHY IS CLASS IMBALANCE A PROBLEM?
    #   Imagine training a model on this data without fixing the imbalance.
    #   The model could achieve 99.83% accuracy by simply predicting
    #   "legitimate" for EVERY transaction — it never learns to detect fraud!
    #   Accuracy becomes a misleading metric. We need precision, recall, and
    #   F1-score, and we need to fix the imbalance before training.
    class_counts = df['Class'].value_counts()
    total = len(df)
    fraud_count = class_counts[1]
    normal_count = class_counts[0]
    fraud_pct = (fraud_count / total) * 100

    print("\n⚠️  CLASS DISTRIBUTION (This reveals the imbalance problem):")
    print(f"   Normal transactions (Class=0): {normal_count:,}  ({100 - fraud_pct:.2f}%)")
    print(f"   Fraud  transactions (Class=1): {fraud_count:,}    ({fraud_pct:.4f}%)")
    print(f"\n   ‼️  Fraud is only {fraud_pct:.4f}% of all transactions!")
    print(f"   ‼️  For every 1 fraud, there are ~{normal_count // fraud_count} legitimate transactions.")
    print(f"   ‼️  A naive model saying 'always normal' gets {100 - fraud_pct:.2f}% accuracy — but detects 0 frauds!")

    return df


# =============================================================================
# FUNCTION 2: explore_data
# =============================================================================

def explore_data(df: pd.DataFrame) -> None:
    """
    Perform exploratory data analysis (EDA) and save visualizations.

    WHAT IS EDA?
        EDA is detective work on your data. Before building any model, we
        look at statistical summaries and visualizations to understand:
        - What does the data look like?
        - Are there any anomalies or missing values?
        - Which features correlate with our target (Class)?
        - How does fraud differ from normal transactions in Amount?

    Parameters
    ----------
    df : pd.DataFrame
        The raw dataframe returned by load_data().

    Returns
    -------
    None
        This function only prints and saves plots — no data transformation.
    """

    print("\n" + "=" * 60)
    print("STEP 2: EXPLORATORY DATA ANALYSIS (EDA)")
    print("=" * 60)

    # --- Basic Statistics ---
    # describe() gives: count, mean, std, min, 25%, 50%, 75%, max
    # This helps spot outliers — e.g., Amount has a huge max value
    print("\n📈 Basic Statistics (df.describe()):")
    print(df.describe().round(2).to_string())

    # --- Missing Values ---
    # ML models generally can't handle NaN (missing) values.
    # Fortunately, this dataset is clean — no missing values.
    # In real-world data, you'd need strategies like imputation.
    missing = df.isnull().sum()
    print(f"\n🔍 Missing Values per Column:")
    if missing.sum() == 0:
        print("   ✅ No missing values found! Dataset is clean.")
    else:
        print(missing[missing > 0])

    # --- Feature Correlation with Class ---
    # Correlation measures the linear relationship between two variables.
    # Range: -1 (perfect negative) to +1 (perfect positive), 0 = no linear relationship.
    # Features with high |correlation| with Class are more informative for the model.
    print("\n🔗 Feature Correlations with 'Class' (sorted by absolute value):")
    correlations = df.corr()['Class'].drop('Class')
    correlations_sorted = correlations.abs().sort_values(ascending=False)
    print(correlations_sorted.round(4).to_string())
    print("\n   → Features with higher absolute correlation are more predictive of fraud.")
    print("   → V17, V14, V12 etc. tend to be most correlated with fraud in this dataset.")

    # -------------------------------------------------------------------------
    # PLOT 1: Class Distribution Bar Chart
    # -------------------------------------------------------------------------
    # This visually shows HOW extreme the imbalance is.
    # The fraud bar will look almost invisible compared to normal transactions.

    fig, ax = plt.subplots(figsize=(7, 5))

    class_labels = ['Normal (0)', 'Fraud (1)']
    class_counts = df['Class'].value_counts().sort_index()
    colors = ['#2ecc71', '#e74c3c']  # green for normal, red for fraud

    bars = ax.bar(class_labels, class_counts.values, color=colors, edgecolor='black', width=0.5)

    # Annotate bars with exact counts
    for bar, count in zip(bars, class_counts.values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 500,
            f'{count:,}',
            ha='center', va='bottom', fontweight='bold', fontsize=12
        )

    ax.set_title('Class Distribution: Normal vs Fraud Transactions', fontsize=14, fontweight='bold')
    ax.set_xlabel('Transaction Class', fontsize=12)
    ax.set_ylabel('Number of Transactions', fontsize=12)
    ax.set_yscale('log')  # Log scale so fraud bar is visible at all
    ax.annotate(
        'Log scale used — fraud bar would be\nalmost invisible on linear scale!',
        xy=(0.5, 0.5), xycoords='axes fraction',
        ha='center', fontsize=9, color='gray', style='italic'
    )

    plt.tight_layout()
    save_path = os.path.join(MODELS_DIR, "class_dist.png")
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"\n📊 Plot saved → {save_path}")

    # -------------------------------------------------------------------------
    # PLOT 2: Amount Distribution — Fraud vs Normal
    # -------------------------------------------------------------------------
    # Do fraudulent transactions tend to have different amounts than normal ones?
    # This plot overlays two histograms so we can compare their distributions.
    # If their distributions differ, "Amount" is a useful feature for detection.

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    fraud_amounts   = df[df['Class'] == 1]['Amount']
    normal_amounts  = df[df['Class'] == 0]['Amount']

    # Left plot: overlapping distributions
    axes[0].hist(normal_amounts, bins=80, alpha=0.6, color='#2ecc71',
                 label=f'Normal (n={len(normal_amounts):,})', density=True)
    axes[0].hist(fraud_amounts,  bins=80, alpha=0.7, color='#e74c3c',
                 label=f'Fraud (n={len(fraud_amounts):,})',  density=True)
    axes[0].set_title('Transaction Amount Distribution\n(Fraud vs Normal)', fontweight='bold')
    axes[0].set_xlabel('Amount ($)')
    axes[0].set_ylabel('Density')
    axes[0].set_xlim(0, 2000)  # Zoom in — most transactions are < $2000
    axes[0].legend()

    # Right plot: Box plot comparison
    # Box plot shows median, quartiles, and outliers for each group
    plot_data = pd.DataFrame({
        'Amount': pd.concat([normal_amounts.sample(5000, random_state=42), fraud_amounts]),
        'Class':  ['Normal'] * 5000 + ['Fraud'] * len(fraud_amounts)
    })
    axes[1].set_title('Amount Boxplot\n(Fraud vs Normal — sampled)', fontweight='bold')
    plot_data.boxplot(column='Amount', by='Class', ax=axes[1],
                      boxprops=dict(color='steelblue'),
                      medianprops=dict(color='red', linewidth=2))
    axes[1].set_xlabel('Class')
    axes[1].set_ylabel('Amount ($)')
    plt.suptitle('')  # Remove auto-generated suptitle from boxplot

    plt.tight_layout()
    save_path = os.path.join(MODELS_DIR, "amount_dist.png")
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"📊 Plot saved → {save_path}")

    print("\n✅ EDA complete. Insights saved as plots in ml/models/")

    # Explicitly return None as this function is only for analysis/visualization
    return None


# =============================================================================
# FUNCTION 3: preprocess
# =============================================================================

def preprocess(df: pd.DataFrame):
    """
    Full preprocessing pipeline: scale → split → SMOTE.

    This function transforms raw data into ML-ready train/val/test sets.

    WHY THREE SETS (train / val / test) AND NOT JUST TWO?
    -------------------------------------------------------
        TRAINING SET   (~70%): The model LEARNS from this data.
                               Think of it as studying for an exam.

        VALIDATION SET (~15%): Used to TUNE the model during development.
                               We try different hyperparameters (settings)
                               and pick the ones that work best on val set.
                               This is like doing practice tests while studying.

        TEST SET       (~15%): Used ONCE at the very end to evaluate
                               final performance. The model never sees this
                               during training or tuning. This simulates
                               real-world unseen data — the actual exam.

        If we only used train/test, we'd tune our model on the test set
        (indirectly) and get an overly optimistic performance estimate.
        The val set prevents this — it's a held-out "practice" evaluation.

    Parameters
    ----------
    df : pd.DataFrame
        The raw dataframe from load_data().

    Returns
    -------
    tuple
        (X_train, X_val, X_test, y_train, y_val, y_test)
        All as numpy arrays, ready for model training.
    """

    print("\n" + "=" * 60)
    print("STEP 3: PREPROCESSING PIPELINE")
    print("=" * 60)

    # =========================================================================
    # 3A. SEPARATE FEATURES (X) AND TARGET (y)
    # =========================================================================
    # X = everything the model uses to make a prediction (inputs)
    # y = what we want to predict (output / label)

    print("\n[3A] Separating features (X) and target (y)...")

    X = df.drop(columns=['Class'])   # All columns except the target
    y = df['Class']                  # Only the target column

    print(f"   X shape: {X.shape}  ← features matrix")
    print(f"   y shape: {y.shape}  ← target vector")
    print(f"   Feature columns: {list(X.columns)}")

    # =========================================================================
    # 3B. FEATURE SCALING — StandardScaler on Amount and Time ONLY
    # =========================================================================
    #
    # WHAT DOES StandardScaler DO MATHEMATICALLY?
    #   For each value x in a column, StandardScaler computes:
    #       x_scaled = (x - mean) / standard_deviation
    #
    #   This transforms the column so that:
    #       - mean  = 0
    #       - std   = 1
    #   This is called "standardization" or "Z-score normalization."
    #
    # WHY DO WE SCALE?
    #   Many ML algorithms (like Logistic Regression, SVM, Neural Networks)
    #   are sensitive to the scale of features. If "Amount" ranges from
    #   $0 to $25,000 and "V1" ranges from -5 to +5, the model might
    #   incorrectly give more weight to Amount just because its numbers
    #   are larger. Scaling puts all features on equal footing.
    #
    # WHY ONLY Amount AND Time? WHY NOT V1-V28?
    #   The V1–V28 features are the result of PCA (Principal Component
    #   Analysis) transformation applied by the dataset creators.
    #
    #   WHAT IS PCA?
    #     PCA is a dimensionality reduction technique that transforms
    #     the original 28 raw transaction features into 28 new features
    #     (called principal components) that:
    #       1. Are uncorrelated with each other
    #       2. Capture the most variance in the data
    #     As a side effect, PCA output is already centered and scaled —
    #     the V features already have roughly mean≈0 and std≈1.
    #
    #   Amount and Time were NOT included in the PCA transformation,
    #   so they still have their original scale and NEED to be standardized.
    #
    # IMPORTANT — FIT ON TRAIN, TRANSFORM ALL:
    #   The scaler must be FIT (learn mean and std) ONLY on the training set.
    #   Then we apply that same scaler to val and test sets.
    #   WHY? Because in real deployment, you won't know the mean/std of
    #   future data — you can only use statistics from training data.
    #   Fitting on all data would cause "data leakage" — letting future
    #   information influence the model.

    print("\n[3B] Scaling 'Amount' and 'Time' features...")
    print("     (V1-V28 are already PCA-scaled, so we leave them as-is)")

    scaler = StandardScaler()

    # We scale BEFORE splitting so we can show the shape clearly,
    # BUT we will re-fit the scaler ONLY on the training portion below.
    # For now, let's mark the columns to scale.
    cols_to_scale = ['Amount', 'Time']
    print(f"     Columns to scale: {cols_to_scale}")
    print(f"     Before scaling — Amount stats: mean={X['Amount'].mean():.2f}, std={X['Amount'].std():.2f}")
    print(f"     Before scaling — Time   stats: mean={X['Time'].mean():.2f}, std={X['Time'].std():.2f}")

    # =========================================================================
    # 3C. TRAIN / VALIDATION / TEST SPLIT
    # =========================================================================
    #
    # WHY STRATIFY?
    #   Remember: fraud is only 0.17% of data. If we split randomly without
    #   stratification, we might get very few (or zero!) fraud cases in the
    #   test set purely by chance. This would make evaluation unreliable.
    #
    #   stratify=y tells sklearn to maintain the SAME class proportion
    #   (0.17% fraud) in EACH of the three sets. This ensures that each
    #   set is a representative sample of the full dataset.
    #
    # SPLIT STRATEGY:
    #   We can't do a 3-way split directly in one call, so we do it in 2 steps:
    #     Step 1: Split into TRAIN (70%) and TEMP (30%)
    #     Step 2: Split TEMP into VAL (50% of 30% = 15%) and TEST (50% of 30% = 15%)

    print("\n[3C] Splitting into Train (70%) / Val (15%) / Test (15%)...")
    print("     Using stratify=y to maintain fraud ratio in each split")

    # Step 1: 70% train, 30% temp
    X_train, X_temp, y_train, y_temp = train_test_split(
        X, y,
        test_size=0.30,      # 30% goes to temp (will be split into val + test)
        random_state=42,     # Seed for reproducibility — same split every run
        stratify=y           # Maintain class ratio!
    )

    # Step 2: Split temp 50/50 into val and test (each = 15% of total)
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp, y_temp,
        test_size=0.50,      # 50% of temp = 15% of total
        random_state=42,
        stratify=y_temp      # Stratify this split too!
    )

    print(f"\n     BEFORE SMOTE — Shapes:")
    print(f"     X_train: {X_train.shape}, y_train fraud count: {y_train.sum()}")
    print(f"     X_val:   {X_val.shape},   y_val   fraud count: {y_val.sum()}")
    print(f"     X_test:  {X_test.shape},  y_test  fraud count: {y_test.sum()}")

    # =========================================================================
    # 3D. FIT SCALER ON TRAINING DATA ONLY, THEN TRANSFORM ALL SETS
    # =========================================================================
    # Now that we have the split, we fit the scaler on X_train only.

    print("\n[3D] Fitting StandardScaler on training data only...")

    # fit_transform: learns mean/std from X_train, then scales X_train
    X_train[cols_to_scale] = scaler.fit_transform(X_train[cols_to_scale])

    # transform only (don't re-fit): applies the training mean/std to val/test
    X_val[cols_to_scale]   = scaler.transform(X_val[cols_to_scale])
    X_test[cols_to_scale]  = scaler.transform(X_test[cols_to_scale])

    print(f"     After scaling — Amount stats in train: mean={X_train['Amount'].mean():.4f}, std={X_train['Amount'].std():.4f}")
    print("     ✅ Scaler fitted on train, applied to val and test (no data leakage)")

    # =========================================================================
    # 3E. SAVE THE FITTED SCALER
    # =========================================================================
    # We save the scaler so we can reuse it at prediction time.
    # When a new transaction comes in for fraud detection, we MUST scale it
    # using the SAME mean and std from training — not recompute from scratch.
    # joblib is efficient for saving numpy-based sklearn objects.

    scaler_path = os.path.join(MODELS_DIR, "preprocessor.pkl")
    joblib.dump(scaler, scaler_path)
    print(f"\n[3E] Scaler saved → {scaler_path}")
    print("     (Load with: scaler = joblib.load('ml/models/preprocessor.pkl'))")

    # =========================================================================
    # 3F. SMOTE — Synthetic Minority Oversampling Technique
    # =========================================================================
    #
    # WHAT IS SMOTE?
    #   SMOTE is an oversampling algorithm that creates SYNTHETIC (artificial)
    #   fraud examples to balance the training set.
    #
    #   HOW DOES IT WORK?
    #     1. Take a real fraud transaction (minority class sample)
    #     2. Find its k nearest neighbors in feature space (other fraud samples)
    #     3. Randomly pick one neighbor
    #     4. Create a new point ALONG THE LINE between the original and
    #        the neighbor: new_point = original + λ × (neighbor - original)
    #        where λ is a random number between 0 and 1
    #     5. Repeat until classes are balanced
    #
    #   SMOTE is better than simple oversampling (just copying fraud records)
    #   because it creates diverse synthetic examples rather than exact copies,
    #   which helps the model generalize better.
    #
    # WHY APPLY SMOTE ONLY ON TRAINING DATA?
    #   THIS IS CRITICALLY IMPORTANT — a very common mistake beginners make!
    #
    #   ❌ WRONG approach: Apply SMOTE to ALL data, then split.
    #      Problem: Synthetic fraud samples from training end up in the
    #      test set. The test set no longer represents real-world data.
    #      Your model appears to perform well but will fail in production.
    #      This is called "data leakage."
    #
    #   ✅ CORRECT approach: Split FIRST, then apply SMOTE to training only.
    #      - Validation set: real data, real class distribution → honest
    #        feedback during hyperparameter tuning
    #      - Test set: real data, real class distribution → honest final
    #        evaluation of how the model performs in the real world
    #
    #   The goal of val/test sets is to SIMULATE FUTURE DATA.
    #   Future data will NOT contain synthetic SMOTE samples — only real
    #   transactions. So val and test should stay as real data.
    #
    # AFTER SMOTE:
    #   Training set will have roughly equal fraud and normal transactions.
    #   The model will now learn to recognize fraud patterns properly
    #   instead of just predicting "normal" for everything.

    print("\n[3F] Applying SMOTE to training data only...")
    print("     (Val and Test sets are left untouched — they represent real-world data)")
    print(f"\n     Class distribution in training set BEFORE SMOTE:")
    print(f"     Normal (0): {(y_train == 0).sum():,}")
    print(f"     Fraud  (1): {(y_train == 1).sum():,}")

    # Convert to numpy for SMOTE (sklearn's SMOTE works with numpy arrays)
    X_train_np = X_train.values
    X_val_np   = X_val.values
    X_test_np  = X_test.values
    y_train_np = y_train.values
    y_val_np   = y_val.values
    y_test_np  = y_test.values

    # Apply SMOTE
    # random_state=42 ensures reproducibility — same synthetic samples each run
    smote = SMOTE(random_state=42)
    X_train_resampled, y_train_resampled = smote.fit_resample(X_train_np, y_train_np)

    print(f"\n     Class distribution in training set AFTER SMOTE:")
    print(f"     Normal (0): {(y_train_resampled == 0).sum():,}")
    print(f"     Fraud  (1): {(y_train_resampled == 1).sum():,}")
    print(f"     Total training samples: {len(X_train_resampled):,}")

    # =========================================================================
    # 3G. FINAL SUMMARY
    # =========================================================================

    print("\n" + "=" * 60)
    print("PREPROCESSING COMPLETE — Final Dataset Shapes")
    print("=" * 60)
    print(f"  X_train (after SMOTE): {X_train_resampled.shape}")
    print(f"  y_train (after SMOTE): {y_train_resampled.shape}")
    print(f"  X_val:                 {X_val_np.shape}")
    print(f"  y_val:                 {y_val_np.shape}")
    print(f"  X_test:                {X_test_np.shape}")
    print(f"  y_test:                {y_test_np.shape}")
    print()
    print("  📌 Val and Test sets contain REAL transactions only.")
    print("  📌 Only the training set was balanced using SMOTE.")
    print("  📌 Scaler was fitted on training data and saved to disk.")
    print("=" * 60)

    return X_train_resampled, X_val_np, X_test_np, y_train_resampled, y_val_np, y_test_np


# =============================================================================
# ENTRY POINT — runs when you execute: python preprocess.py
# =============================================================================

if __name__ == "__main__":
    """
    This block only runs when the script is executed directly.
    It won't run when this module is imported by other scripts (e.g., train.py).

    WHY `if __name__ == "__main__"`?
        Python sets __name__ = "__main__" when a file is run directly.
        When imported, __name__ = "preprocess" (the module name).
        This lets us have runnable scripts that are also importable modules.
    """

    print("\n🚀 Starting PredictIQ Preprocessing Pipeline")
    print("=" * 60)

    # Step 1: Load the raw data
    # Using the exact path as specified — relative to project root
    df = load_data("ml/data/creditcard.csv")

    # Step 2: Explore and visualize the data
    explore_data(df)

    # Step 3: Run the full preprocessing pipeline
    X_train, X_val, X_test, y_train, y_val, y_test = preprocess(df)

    # Exact string as required
    print("Preprocessing complete!")
