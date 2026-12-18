from __future__ import annotations

import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ml.evaluation.evaluator import evaluate_all_models

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("evaluate_models")


def main() -> None:
    dataset_path = PROJECT_ROOT / "data" / "processed" / "features_kaggle_dropout.csv"
    models_dir = PROJECT_ROOT / "models"
    figures_dir = PROJECT_ROOT / "docs" / "figures"

    report = evaluate_all_models(
        dataset_path=dataset_path,
        models_dir=models_dir,
        figures_dir=figures_dir,
        random_state=42,
        threshold_beta=1.5,
    )

    logger.info(
        "Selected final model: %s (operating threshold=%.2f)",
        report["selected_final_model"],
        report["selected_operating_threshold"],
    )
    for name, info in report["models"].items():
        m = info["test_metrics_at_tuned_threshold"]
        cm = m["confusion_matrix"]
        logger.info(
            "%s | thr=%.2f | ROC-AUC=%.4f PR-AUC=%.4f Recall=%.4f Prec=%.4f F1=%.4f Acc=%.4f | FP=%d FN=%d",
            name,
            m["threshold"],
            m["roc_auc"],
            m["pr_auc"],
            m["recall"],
            m["precision"],
            m["f1_score"],
            m["accuracy"],
            cm["fp"],
            cm["fn"],
        )


if __name__ == "__main__":
    main()
