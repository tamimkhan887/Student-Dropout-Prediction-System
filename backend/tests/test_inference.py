from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ml.inference.predictor import (
    DropoutInferenceService,
    InvalidInferenceInputError,
    ModelLoadError,
    RiskThresholdConfig,
)
from ml.training.trainer import run_training_experiments


def _make_inference_test_df(n_students: int = 50) -> pd.DataFrame:
    rng = np.random.default_rng(123)
    rows = []
    for sid in range(1, n_students + 1):
        clicks = int(rng.integers(0, 300))
        score = float(rng.uniform(25, 95))
        rows.append(
            {
                "code_module": "AAA",
                "code_presentation": "2014J",
                "id_student": sid,
                "presentation_semester": "J",
                "highest_education": "A Level or Equivalent",
                "age_band": "0-35",
                "num_of_prev_attempts": 0,
                "studied_credits": 60,
                "date_registration": -15.0,
                "module_presentation_length": 268,
                "total_clicks": clicks,
                "mean_score": score,
                "target": 1 if clicks < 110 else 0,
            }
        )
    return pd.DataFrame(rows)


def test_model_load_failure_raises_model_load_error(tmp_path: Path) -> None:
    with pytest.raises(ModelLoadError, match="Failed to load model artifact"):
        DropoutInferenceService(model_path=tmp_path / "missing.joblib")


def test_invalid_risk_threshold_ordering_raises() -> None:
    with pytest.raises(ValueError, match="must be < high_threshold"):
        RiskThresholdConfig(medium_threshold=0.70, high_threshold=0.50)


def test_inference_service_single_batch_and_validation(tmp_path: Path) -> None:
    df = _make_inference_test_df(50)
    run_training_experiments(df=df, models_dir=tmp_path, cutoff_day=60, random_state=42)

    service = DropoutInferenceService(
        model_path=tmp_path / "dropout_model.joblib",
        config_path=tmp_path / "model_config.json",
        risk_thresholds=RiskThresholdConfig(medium_threshold=0.36, high_threshold=0.65),
        model_version="1.0.0",
    )

    records = df.drop(columns=["target"]).head(5).to_dict(orient="records")

    single = service.predict_one(records[0], top_k=4)
    assert single.student_course.id_student == records[0]["id_student"]
    assert 0.0 <= single.withdrawal_probability <= 1.0
    assert single.predicted_class in (0, 1)
    assert single.risk_category in ("Low Risk", "Medium Risk", "High Risk")
    assert single.model_version == "1.0.0"
    assert len(single.top_contributing_factors) <= 4
    assert single.inference_time_ms >= 0.0

    batch = service.predict_batch(records, top_k=4)
    assert batch.total_records == 5
    assert len(batch.predictions) == 5
    assert batch.avg_latency_ms_per_record >= 0.0

    # Invalid inputs
    with pytest.raises(InvalidInferenceInputError, match="cannot be empty"):
        service.predict_batch([])

    bad_missing = {k: v for k, v in records[0].items() if k != "total_clicks"}
    with pytest.raises(InvalidInferenceInputError, match="missing required features"):
        service.predict_one(bad_missing)

    bad_type = {**records[0], "total_clicks": "not-a-number"}
    with pytest.raises(InvalidInferenceInputError, match="must be a number"):
        service.predict_one(bad_type)

    bad_inf = {**records[0], "total_clicks": float("inf")}
    with pytest.raises(InvalidInferenceInputError, match="cannot be infinite"):
        service.predict_one(bad_inf)
