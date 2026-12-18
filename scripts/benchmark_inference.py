from __future__ import annotations

import logging
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ml.inference.predictor import DropoutInferenceService

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("benchmark_inference")


def main() -> None:
    model_path = PROJECT_ROOT / "models" / "dropout_model.joblib"
    config_path = PROJECT_ROOT / "models" / "model_config.json"
    dataset_path = PROJECT_ROOT / "data" / "processed" / "features_kaggle_dropout.csv"

    service = DropoutInferenceService(model_path=model_path, config_path=config_path)
    df = pd.read_csv(dataset_path).head(100)
    records = df.drop(columns=["target"]).to_dict(orient="records")

    single_res = service.predict_one(records[0], top_k=5)
    batch_res = service.predict_batch(records, top_k=5)

    logger.info(
        "Single record inference: %.3f ms | prob=%.4f | risk=%s | model=%s v%s",
        single_res.inference_time_ms,
        single_res.withdrawal_probability,
        single_res.risk_category,
        single_res.algorithm,
        single_res.model_version,
    )
    logger.info(
        "Batch (%d records): total=%.3f ms | avg=%.3f ms/record",
        batch_res.total_records,
        batch_res.total_inference_time_ms,
        batch_res.avg_latency_ms_per_record,
    )


if __name__ == "__main__":
    main()
