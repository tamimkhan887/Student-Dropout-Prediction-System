import numpy as np

from ml.evaluation.evaluator import compute_detailed_metrics, select_optimal_threshold


def test_select_optimal_threshold_respects_bounds() -> None:
    y_val = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    y_prob = np.array([0.10, 0.20, 0.30, 0.45, 0.38, 0.60, 0.80, 0.90])

    res = select_optimal_threshold(y_val, y_prob, beta=1.5)
    assert 0.20 <= res["selected_threshold"] <= 0.75
    assert res["val_fbeta_score"] > 0.0


def test_compute_detailed_metrics_returns_all_required_fields() -> None:
    y_true = np.array([0, 0, 1, 1])
    y_prob = np.array([0.1, 0.6, 0.4, 0.9])

    metrics = compute_detailed_metrics(y_true, y_prob, threshold=0.5)
    assert metrics["confusion_matrix"] == {"tn": 1, "fp": 1, "fn": 1, "tp": 1}
    assert metrics["accuracy"] == 0.5
    assert metrics["precision"] == 0.5
    assert metrics["recall"] == 0.5
    assert metrics["f1_score"] == 0.5
    assert "roc_auc" in metrics
    assert "pr_auc" in metrics
    assert "brier_score" in metrics
