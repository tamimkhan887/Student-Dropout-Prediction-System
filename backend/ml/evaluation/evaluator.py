from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import joblib
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    fbeta_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from ml.training.trainer import TARGET_COLUMN, create_group_splits, load_engineered_dataset

matplotlib.use("Agg")

logger = logging.getLogger(__name__)

MODEL_NAMES: tuple[str, ...] = ("logistic_regression", "random_forest", "xgboost")


def select_optimal_threshold(
    y_val: np.ndarray,
    y_val_prob: np.ndarray,
    beta: float = 1.5,
    min_threshold: float = 0.20,
    max_threshold: float = 0.75,
    step: float = 0.01,
) -> dict[str, float]:
    """Select operating threshold on validation data using F-beta score.

    Using beta=1.5 prioritizes withdrawal-class recall while penalizing excessive
    false positives, without touching the held-out test set.
    """
    thresholds = np.arange(min_threshold, max_threshold + 1e-9, step)
    best_threshold = 0.50
    best_score = -1.0

    for thr in thresholds:
        y_pred = (y_val_prob >= thr).astype(int)
        score = float(fbeta_score(y_val, y_pred, beta=beta, zero_division=0))
        if score > best_score:
            best_score = score
            best_threshold = float(round(thr, 4))

    return {
        "selected_threshold": best_threshold,
        "val_fbeta_score": float(best_score),
        "beta": float(beta),
    }


def compute_detailed_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float,
) -> dict[str, Any]:
    """Compute confusion matrix, classification metrics, ROC-AUC, PR-AUC, and Brier score."""
    y_pred = (y_prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()

    return {
        "threshold": float(threshold),
        "confusion_matrix": {
            "tn": int(tn),
            "fp": int(fp),
            "fn": int(fn),
            "tp": int(tp),
        },
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1_score": float(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_true, y_prob)),
        "pr_auc": float(average_precision_score(y_true, y_prob)),
        "brier_score": float(brier_score_loss(y_true, y_prob)),
    }


def generate_evaluation_plots(
    y_test: np.ndarray,
    test_probs_by_model: dict[str, np.ndarray],
    test_metrics_by_model: dict[str, dict[str, Any]],
    figures_dir: Path,
) -> list[str]:
    """Generate ROC, Precision-Recall, Calibration, and Confusion Matrix plots."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []

    display_names = {
        "logistic_regression": "Logistic Regression",
        "random_forest": "Random Forest",
        "xgboost": "XGBoost",
    }

    # 1. ROC Curves
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    for name, probs in test_probs_by_model.items():
        fpr, tpr, _ = roc_curve(y_test, probs)
        auc_val = test_metrics_by_model[name]["roc_auc"]
        ax.plot(fpr, tpr, linewidth=2, label=f"{display_names[name]} (AUC = {auc_val:.4f})")
    ax.plot([0, 1], [0, 1], linestyle="--", color="gray", label="Random Baseline")
    ax.set_title("ROC Curve Comparison (Held-Out Test Set)")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate (Withdrawal Recall)")
    ax.legend(loc="lower right")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    roc_path = figures_dir / "roc_curves_comparison.png"
    fig.savefig(roc_path, dpi=150)
    plt.close(fig)
    saved.append(str(roc_path.as_posix()))

    # 2. Precision-Recall Curves
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    baseline_rate = float(y_test.mean())
    for name, probs in test_probs_by_model.items():
        prec, rec, _ = precision_recall_curve(y_test, probs)
        pr_auc = test_metrics_by_model[name]["pr_auc"]
        ax.plot(rec, prec, linewidth=2, label=f"{display_names[name]} (PR-AUC = {pr_auc:.4f})")
    ax.axhline(
        baseline_rate,
        linestyle="--",
        color="gray",
        label=f"Positive Prevalence ({baseline_rate:.2f})",
    )
    ax.set_title("Precision-Recall Curve Comparison (Held-Out Test Set)")
    ax.set_xlabel("Recall (Withdrawn Class)")
    ax.set_ylabel("Precision (Withdrawn Class)")
    ax.legend(loc="lower left")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    pr_path = figures_dir / "pr_curves_comparison.png"
    fig.savefig(pr_path, dpi=150)
    plt.close(fig)
    saved.append(str(pr_path.as_posix()))

    # 3. Probability Calibration Curves
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    for name, probs in test_probs_by_model.items():
        frac_pos, mean_pred = calibration_curve(y_test, probs, n_bins=10, strategy="uniform")
        brier = test_metrics_by_model[name]["brier_score"]
        ax.plot(
            mean_pred,
            frac_pos,
            marker="o",
            linewidth=2,
            label=f"{display_names[name]} (Brier = {brier:.4f})",
        )
    ax.plot([0, 1], [0, 1], linestyle="--", color="gray", label="Perfect Calibration")
    ax.set_title("Probability Calibration Comparison (Held-Out Test Set)")
    ax.set_xlabel("Mean Predicted Probability")
    ax.set_ylabel("Observed Fraction of Withdrawals")
    ax.legend(loc="upper left")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    cal_path = figures_dir / "calibration_curves_comparison.png"
    fig.savefig(cal_path, dpi=150)
    plt.close(fig)
    saved.append(str(cal_path.as_posix()))

    # 4. Confusion Matrices side-by-side
    fig, axes = plt.subplots(1, len(test_probs_by_model), figsize=(14, 4.2))
    if len(test_probs_by_model) == 1:
        axes = [axes]
    for ax, (name, metrics) in zip(axes, test_metrics_by_model.items()):
        cm = metrics["confusion_matrix"]
        mat = np.array([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]])
        im = ax.imshow(mat, cmap="Blues")
        ax.set_xticks([0, 1], labels=["Pred 0", "Pred 1"])
        ax.set_yticks([0, 1], labels=["True 0", "True 1"])
        ax.set_title(f"{display_names[name]}\n(thr={metrics['threshold']:.2f})")
        for i in range(2):
            for j in range(2):
                ax.text(j, i, f"{mat[i, j]:,}", ha="center", va="center", color="black")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    cm_path = figures_dir / "confusion_matrices_comparison.png"
    fig.savefig(cm_path, dpi=150)
    plt.close(fig)
    saved.append(str(cm_path.as_posix()))

    return saved


def evaluate_all_models(
    dataset_path: Path,
    models_dir: Path,
    figures_dir: Path,
    random_state: int = 42,
    threshold_beta: float = 1.5,
) -> dict[str, Any]:
    """Evaluate LR, RF, and XGBoost on validation (threshold) and held-out test set."""
    df = load_engineered_dataset(dataset_path)
    splits = create_group_splits(df, test_size=0.2, val_size=0.1, random_state=random_state)

    y_val = splits.val[TARGET_COLUMN].to_numpy(dtype=int)
    y_test = splits.test[TARGET_COLUMN].to_numpy(dtype=int)

    model_evaluations: dict[str, Any] = {}
    test_probs_by_model: dict[str, np.ndarray] = {}
    test_metrics_by_model: dict[str, dict[str, Any]] = {}

    for name in MODEL_NAMES:
        bundle_path = models_dir / f"{name}.joblib"
        if not bundle_path.exists():
            raise FileNotFoundError(f"Trained model artifact not found: {bundle_path}")

        bundle = joblib.load(bundle_path)
        pipeline = bundle["pipeline"]
        feature_cols = bundle["feature_columns"]

        val_probs = pipeline.predict_proba(splits.val[feature_cols])[:, 1]
        test_probs = pipeline.predict_proba(splits.test[feature_cols])[:, 1]

        thr_info = select_optimal_threshold(y_val, val_probs, beta=threshold_beta)
        tuned_thr = thr_info["selected_threshold"]

        val_metrics_tuned = compute_detailed_metrics(y_val, val_probs, threshold=tuned_thr)
        test_metrics_default = compute_detailed_metrics(y_test, test_probs, threshold=0.50)
        test_metrics_tuned = compute_detailed_metrics(y_test, test_probs, threshold=tuned_thr)

        test_probs_by_model[name] = test_probs
        test_metrics_by_model[name] = test_metrics_tuned

        model_evaluations[name] = {
            "threshold_selection": thr_info,
            "validation_metrics_at_tuned_threshold": val_metrics_tuned,
            "test_metrics_at_default_0_50": test_metrics_default,
            "test_metrics_at_tuned_threshold": test_metrics_tuned,
        }

    figures = generate_evaluation_plots(
        y_test=y_test,
        test_probs_by_model=test_probs_by_model,
        test_metrics_by_model=test_metrics_by_model,
        figures_dir=figures_dir,
    )

    # Select final model based on validation ROC-AUC & PR-AUC (never test set)
    selected_model = max(
        MODEL_NAMES,
        key=lambda m: (
            model_evaluations[m]["validation_metrics_at_tuned_threshold"]["roc_auc"],
            model_evaluations[m]["validation_metrics_at_tuned_threshold"]["pr_auc"],
        ),
    )

    # Persist selected threshold into dropout_model.joblib
    best_bundle_path = models_dir / f"{selected_model}.joblib"
    best_bundle = joblib.load(best_bundle_path)
    best_bundle["operating_threshold"] = model_evaluations[selected_model][
        "threshold_selection"
    ]["selected_threshold"]
    joblib.dump(best_bundle, models_dir / "dropout_model.joblib")

    report = {
        "test_set_size": int(len(y_test)),
        "test_withdrawn_count": int((y_test == 1).sum()),
        "test_non_withdrawn_count": int((y_test == 0).sum()),
        "selected_final_model": selected_model,
        "selected_operating_threshold": best_bundle["operating_threshold"],
        "models": model_evaluations,
        "generated_figures": figures,
    }

    (models_dir / "evaluation_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    return report
