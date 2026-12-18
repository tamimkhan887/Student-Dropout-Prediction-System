from pathlib import Path

import pytest

from ml.features.engineering import build_feature_dataset
from ml.inference.predictor import (
    DropoutInferenceService,
    InvalidInferenceInputError,
    ModelLoadError,
    RiskThresholdConfig,
)
from ml.training.trainer import run_training_experiments
from tests.test_preprocessing import make_synthetic_kaggle_df


def test_model_load_failure_raises_model_load_error(tmp_path: Path) -> None:
    with pytest.raises(ModelLoadError, match="Failed to load model artifact"):
        DropoutInferenceService(model_path=tmp_path / "missing.joblib")


def test_invalid_risk_threshold_ordering_raises() -> None:
    with pytest.raises(ValueError, match="must be < high_threshold"):
        RiskThresholdConfig(medium_threshold=0.70, high_threshold=0.50)


def test_inference_service_single_batch_and_validation(tmp_path: Path) -> None:
    df = build_feature_dataset(make_synthetic_kaggle_df(50))
    run_training_experiments(df=df, models_dir=tmp_path, random_state=42)

    service = DropoutInferenceService(
        model_path=tmp_path / "dropout_model.joblib",
        config_path=tmp_path / "model_config.json",
        risk_thresholds=RiskThresholdConfig(medium_threshold=0.46, high_threshold=0.70),
        model_version="2.0.0",
    )

    records = df.drop(columns=["target"]).head(5).to_dict(orient="records")

    single = service.predict_one(records[0], top_k=4)
    assert single.student_course.id_student == records[0]["id_student"]
    assert single.student_course.course_reference in ("GP", "MS")
    assert 0.0 <= single.withdrawal_probability <= 1.0
    assert single.predicted_class in (0, 1)
    assert single.risk_category in ("Low Risk", "Medium Risk", "High Risk")
    assert single.model_version == "2.0.0"

    batch = service.predict_batch(records, top_k=4)
    assert batch.total_records == 5

    with pytest.raises(InvalidInferenceInputError, match="cannot be empty"):
        service.predict_batch([])

    bad_missing = {k: v for k, v in records[0].items() if k != "Grade_1"}
    with pytest.raises(InvalidInferenceInputError, match="missing required features"):
        service.predict_one(bad_missing)

    bad_type = {**records[0], "Grade_1": "not-a-number"}
    with pytest.raises(InvalidInferenceInputError, match="must be a number"):
        service.predict_one(bad_type)
