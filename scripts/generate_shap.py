from __future__ import annotations

import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ml.explainability.shap_explainer import (
    ShapExplanationService,
    save_global_shap_artifacts,
)
from ml.training.trainer import create_stratified_splits, load_engineered_dataset

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("generate_shap")


def main() -> None:
    dataset_path = PROJECT_ROOT / "data" / "processed" / "features_kaggle_dropout.csv"
    model_path = PROJECT_ROOT / "models" / "dropout_model.joblib"
    figures_dir = PROJECT_ROOT / "docs" / "figures"
    output_json = PROJECT_ROOT / "models" / "global_shap_importance.json"

    df = load_engineered_dataset(dataset_path)
    splits = create_stratified_splits(df, test_size=0.2, val_size=0.1, random_state=42)

    service = ShapExplanationService.from_artifact(
        model_path=model_path,
        background_df=splits.train.sample(n=min(200, len(splits.train)), random_state=42),
    )

    importance, figures = service.generate_shap_visualizations(
        sample_df=splits.val,
        figures_dir=figures_dir,
        max_samples=200,
    )
    save_global_shap_artifacts(importance=importance, figures=figures, output_path=output_json)

    sample_explanation = service.explain_prediction(splits.val.iloc[[0]], top_k=5)
    logger.info("Generated SHAP plots: %s", figures)
    logger.info(
        "Sample prediction: prob=%.4f (%s), top factor=%s (shap=%.4f)",
        sample_explanation["withdrawal_probability"],
        sample_explanation["risk_level"],
        sample_explanation["top_contributing_factors"][0]["display_name"],
        sample_explanation["top_contributing_factors"][0]["shap_value"],
    )


if __name__ == "__main__":
    main()
