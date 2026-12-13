from __future__ import annotations

import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ml.training.trainer import load_engineered_dataset, run_training_experiments

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("train_models")


def main() -> None:
    dataset_path = PROJECT_ROOT / "data" / "processed" / "features_cutoff_60.csv"
    models_dir = PROJECT_ROOT / "models"

    df = load_engineered_dataset(dataset_path)
    results = run_training_experiments(
        df=df,
        models_dir=models_dir,
        cutoff_day=60,
        random_state=42,
    )

    logger.info("Best model: %s", results["selected_best_algorithm"])
    for algo, info in results["model_comparison"].items():
        logger.info(
            "%s | Val ROC-AUC=%.4f PR-AUC=%.4f | Test ROC-AUC=%.4f PR-AUC=%.4f F1=%.4f",
            algo,
            info["val_metrics"]["roc_auc"],
            info["val_metrics"]["pr_auc"],
            info["test_metrics"]["roc_auc"],
            info["test_metrics"]["pr_auc"],
            info["test_metrics"]["f1"],
        )


if __name__ == "__main__":
    main()
